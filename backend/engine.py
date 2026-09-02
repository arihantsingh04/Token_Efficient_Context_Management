"""Core engine: index a repository once, then answer
"what do I need to touch for this task?" cheaply.

Pipeline for a task/query:
  hybrid retrieval (UniXcoder cosine + identifier BM25)
    -> dependency expansion (callers / callees / imports via the graph)
    -> ranking
    -> change plan  (edit targets with code, impacted callers, files to open)
    -> compressed context / token stats
"""
import hashlib
import json
import os
import time

from parser import RepositoryParser
from graph import DependencyGraph
from embeddings import EmbeddingEngine
from lexical import BM25Index

CACHE_ROOT = os.environ.get("REPO_CHAT_CACHE",
                            os.path.join(os.path.expanduser("~"), ".repo_chat"))
CACHE_VERSION = 4


def estimate_tokens(text):
    """Rough token estimate (~4 characters per token)."""
    return max(1, len(text) // 4)


class RepoEngine:
    def __init__(self):
        self.parser = RepositoryParser()
        self.graph = DependencyGraph()
        self.embedder = EmbeddingEngine()
        self.bm25 = BM25Index()
        self.snippet_store = {}   # node_id -> full source of the function/class
        self.file_sizes = {}      # file_path -> total characters
        self.repo_path = None
        self.indexed_at = None

    # ------------------------------------------------------------------ index
    @property
    def is_indexed(self):
        return bool(self.snippet_store)

    def _reset(self):
        self.graph.reset()
        self.embedder.reset()
        self.bm25.reset()
        self.snippet_store.clear()
        self.file_sizes.clear()

    def _manifest(self, files):
        m = {}
        for f in files:
            try:
                st = os.stat(f)
                m[f] = [int(st.st_mtime), st.st_size]
            except OSError:
                pass
        return m

    def _cache_dir(self, repo_path):
        key = hashlib.sha1(os.path.abspath(repo_path).lower().encode()).hexdigest()[:16]
        return os.path.join(CACHE_ROOT, key)

    def _try_load_cache(self, repo_path, manifest):
        d = self._cache_dir(repo_path)
        meta_path = os.path.join(d, "meta.json")
        if not os.path.exists(meta_path):
            return False
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("version") != CACHE_VERSION or meta.get("manifest") != manifest:
                return False
            if not self.embedder.load(d, meta["embedder"]):
                return False
            with open(os.path.join(d, "data.json"), encoding="utf-8") as f:
                data = json.load(f)
            self.graph.load_dict(data["graph"])
            self.bm25 = BM25Index.from_dict(data["bm25"])
            self.snippet_store = data["snippets"]
            self.file_sizes = data["file_sizes"]
            return True
        except Exception:
            return False

    def _save_cache(self, repo_path, manifest):
        d = self._cache_dir(repo_path)
        os.makedirs(d, exist_ok=True)
        emb_meta = self.embedder.save(d)
        with open(os.path.join(d, "data.json"), "w", encoding="utf-8") as f:
            json.dump({"graph": self.graph.to_dict(), "bm25": self.bm25.to_dict(),
                       "snippets": self.snippet_store, "file_sizes": self.file_sizes}, f)
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"version": CACHE_VERSION, "repo_path": os.path.abspath(repo_path),
                       "manifest": manifest, "embedder": emb_meta,
                       "indexed_at": time.time()}, f)

    def index(self, repo_path, force=False):
        """Parse a repo, build graph + indexes. Uses the on-disk cache when no
        file changed since last time (so agent restarts are instant)."""
        repo_path = os.path.abspath(repo_path)
        if not os.path.isdir(repo_path):
            raise ValueError(f"Invalid repository path: {repo_path}")
        t0 = time.time()
        source_files = self.parser.get_all_source_files(repo_path)
        manifest = self._manifest(source_files)

        self._reset()
        self.repo_path = repo_path
        if not force and self._try_load_cache(repo_path, manifest):
            self.indexed_at = time.time()
            return {"repo_path": repo_path, "files_parsed": len(self.file_sizes),
                    "files_failed": 0, "snippets_indexed": len(self.snippet_store),
                    "languages": self.languages(),
                    "graph": self.graph.stats(), "from_cache": True,
                    "seconds": round(time.time() - t0, 2), "status": "Index loaded from cache."}

        parsed_data, imports_data, errors = {}, {}, {}
        for file in source_files:
            try:
                parsed_data[file] = self.parser.extract_functions_and_classes(file)
                imports_data[file] = self.parser.extract_imports(file)
                self.file_sizes[file] = len(self.parser.read_file(file))
            except Exception as e:
                errors[file] = str(e)

        self.graph.build_from_parsed_data(parsed_data, imports_data, repo_path)

        ids, dense_texts = [], []
        for file_path, items in parsed_data.items():
            rel = os.path.relpath(file_path, repo_path)
            for item in items:
                node_id = f"{file_path}::{item['qualname']}"
                self.snippet_store[node_id] = item["content"]
                ids.append(node_id)
                # What the embedder sees: where it lives + what it's called +
                # what it says about itself + the code. Names/paths matter a
                # lot for "edit X in Y" style tasks.
                header = f"# {rel} :: {item['qualname']}\n"
                doc = ('"""' + item["docstring"] + '"""\n') if item["docstring"] else ""
                dense_texts.append(header + doc + item["content"][:3000])
                self.bm25.add(node_id, f"{rel} {item['qualname']} {item['signature']} "
                                       f"{item['docstring']} {' '.join(item['calls'])} "
                                       f"{item['content'][:2000]}")
        if ids:
            self._embed_with_cache(repo_path, ids, dense_texts)

        self._save_cache(repo_path, manifest)
        self.indexed_at = time.time()
        return {"repo_path": repo_path, "files_parsed": len(parsed_data),
                "files_failed": len(errors), "snippets_indexed": len(ids),
                "languages": self.languages(),
                "graph": self.graph.stats(), "from_cache": False,
                "seconds": round(time.time() - t0, 2), "status": "Index successfully built."}

    def _embed_with_cache(self, repo_path, ids, texts):
        """Embed only snippets whose text is not in the content cache
        (incremental indexing: a re-index after small edits embeds a handful
        of symbols instead of all of them)."""
        import numpy as np
        # One cache per embedding model, shared by every repository path, so a
        # clone / worktree / moved checkout of an indexed repo embeds nothing new.
        d = os.path.join(CACHE_ROOT, "emb")
        os.makedirs(d, exist_ok=True)
        safe = "".join(ch if ch.isalnum() else "_" for ch in self.embedder.model_name)
        path = os.path.join(d, f"{safe}.npz")
        keys, mat = [], None
        if os.path.exists(path):
            try:
                z = np.load(path, allow_pickle=False)
                if str(z["model"]) == self.embedder.model_name:
                    keys, mat = list(z["keys"]), z["vectors"]
            except Exception:
                keys, mat = [], None
        lookup = {k: i for i, k in enumerate(keys)}
        hashes = [hashlib.sha1(t.encode("utf-8", "replace")).hexdigest() for t in texts]
        miss = [i for i, h in enumerate(hashes) if h not in lookup]
        self.last_embed_stats = {"total": len(texts), "embedded": len(miss), "cached": len(texts) - len(miss)}
        if miss:
            new = self.embedder.get_embeddings([texts[i] for i in miss])
            mat = new if mat is None else np.vstack([mat, new])
            for j, i in enumerate(miss):
                lookup[hashes[i]] = len(keys)
                keys.append(hashes[i])
            np.savez(path, model=np.array(self.embedder.model_name), keys=np.array(keys), vectors=mat)
        vecs = mat[[lookup[h] for h in hashes]].astype("float32")
        self.embedder.index.add(vecs)
        for sid in ids:
            self.embedder.id_mapping[self.embedder.current_id] = sid
            self.embedder.current_id += 1

    def languages(self):
        """{language: number of files} for the indexed repo."""
        counts = {}
        for _, d in self.graph.graph.nodes(data=True):
            if d.get("type") == "file":
                counts[d.get("lang") or "unknown"] = counts.get(d.get("lang") or "unknown", 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: -kv[1]))

    def _fence(self, node_id):
        return self.graph.get_node_data(node_id).get("lang", "")

    # -------------------------------------------------------------- retrieval
    def _rel(self, file_path):
        try:
            return os.path.relpath(file_path, self.repo_path)
        except ValueError:
            return file_path

    def _label(self, node_id):
        d = self.graph.get_node_data(node_id)
        if d.get("qualname"):
            return f"{self._rel(d.get('file', node_id))}::{d['qualname']}"
        return self._rel(node_id)

    def retrieve(self, query, top_k=6, dense_w=0.6, lex_w=0.4, expand=True, graph_mode="blend"):
        """Hybrid semantic + lexical retrieval, expanded through the graph.

        dense_w / lex_w weight the two retrievers (set one to 0 for an
        ablation); expand=False skips the dependency expansion.
        graph_mode="blend": graph neighbours compete with direct hits on the
        blended score (Eq. 3); "append": direct hits keep their order and
        graph-only neighbours are appended after them.
        Returns ranked [(node_id, meta)], meta has semantic_similarity,
        lexical_score, dependency_score, score, source, reasons.
        """
        pool = max(top_k * 3, 10)
        dense = {r["id"]: r["similarity"] for r in self.embedder.search(query, pool)} if dense_w > 0 else {}
        lex = dict(self.bm25.search(query, pool)) if lex_w > 0 else {}

        cands = {}
        for nid in set(dense) | set(lex):
            ds, ls = dense.get(nid, 0.0), lex.get(nid, 0.0)
            reasons = []
            if ds > 0:
                reasons.append(f"semantic match {ds:.2f}")
            if ls > 0:
                reasons.append(f"identifier match {ls:.2f}")
            cands[nid] = {"semantic_similarity": round(ds, 4), "lexical_score": round(ls, 4),
                          "dependency_score": 0.0, "hybrid": dense_w * ds + lex_w * ls,
                          "source": "retrieval", "reasons": reasons}

        seeds = sorted(cands.items(), key=lambda kv: -kv[1]["hybrid"])[:top_k] if expand else []

        # Dependency expansion: callers/callees of the seeds inherit part of
        # the seed's relevance. Callers matter most for change tasks (they
        # break when the seed changes).
        for seed_id, seed_meta in seeds:
            # callers(seed) are nodes that CALL the seed; callees are nodes the seed calls.
            for rel, neighbours, w in (("calls", self.graph.callers(seed_id), 0.9),
                                       ("called by", self.graph.callees(seed_id), 0.6)):
                for nb in neighbours:
                    if nb not in self.snippet_store:
                        continue
                    inherit = seed_meta["hybrid"] * w
                    reason = f"{rel} {self._label(seed_id)}"
                    if nb in cands:
                        if inherit > cands[nb]["dependency_score"]:
                            cands[nb]["dependency_score"] = inherit
                        if reason not in cands[nb]["reasons"]:
                            cands[nb]["reasons"].append(reason)
                    else:
                        cands[nb] = {"semantic_similarity": 0.0, "lexical_score": 0.0,
                                     "dependency_score": inherit, "hybrid": 0.0,
                                     "source": f"dependency_of::{seed_id}", "reasons": [reason]}

        for nid, m in cands.items():
            m["score"] = round(0.7 * m["hybrid"] + 0.3 * m["dependency_score"], 4)
            m["dependency_score"] = round(m["dependency_score"], 4)
            m["hybrid"] = round(m["hybrid"], 4)
        if graph_mode == "append":
            ranked = sorted(cands.items(), key=lambda kv: (kv[1]["hybrid"] <= 0, -kv[1]["score"]))
        else:
            ranked = sorted(cands.items(), key=lambda kv: -kv[1]["score"])
        return ranked

    # ---------------------------------------------------------------- planning
    def _node_info(self, node_id):
        d = self.graph.get_node_data(node_id)
        return {"file": self._rel(d.get("file", node_id)), "abs_file": d.get("file", node_id),
                "symbol": d.get("qualname", ""), "type": d.get("type", "").replace("_definition", ""),
                "lines": f"{d.get('start_line', '?')}-{d.get('end_line', '?')}",
                "signature": d.get("signature", ""), "lang": d.get("lang", "")}

    def plan_change(self, task, top_k=6, max_targets=5, max_code_chars=4000,
                    dense_w=0.6, lex_w=0.4, expand=True, graph_mode="blend"):
        """Turn a task description into a concrete change plan for an agent."""
        ranked = self.retrieve(task, top_k=top_k, dense_w=dense_w, lex_w=lex_w, expand=expand,
                               graph_mode=graph_mode)
        if not ranked:
            return {"task": task, "edit_targets": [], "impacted": [], "related": [],
                    "files_to_edit": [], "files_to_read": [], "agent_brief": "No relevant code found.",
                    "token_stats": {}}

        # Edit targets = strongest direct matches (not pure graph neighbours),
        # skipping a class when one of its own methods already made the cut.
        targets, chosen = [], set()
        for nid, m in ranked:
            if len(targets) >= max_targets:
                break
            if m["hybrid"] <= 0 and m["dependency_score"] < 0.35:
                continue
            info = self._node_info(nid)
            if info["type"] == "class" and any(c.startswith(nid + ".") for c in chosen):
                continue
            code = self.snippet_store.get(nid, "")
            truncated = len(code) > max_code_chars
            targets.append({**info, "node_id": nid, "score": m["score"],
                            "why": "; ".join(m["reasons"]),
                            "code": code[:max_code_chars] + ("\n# ...(truncated)" if truncated else "")})
            chosen.add(nid)

        # Impacted = callers of the targets + files importing the target files
        impacted, seen = [], set(chosen)
        for t in targets:
            for c in self.graph.callers(t["node_id"]):
                if c in seen or c not in self.snippet_store:
                    continue
                seen.add(c)
                impacted.append({**self._node_info(c), "node_id": c,
                                 "relation": f"calls {t['symbol']}"})
        target_files = []
        for t in targets:
            if t["abs_file"] not in target_files:
                target_files.append(t["abs_file"])
        for f in target_files:
            for imp in self.graph.imported_by(f):
                if imp in seen:
                    continue
                seen.add(imp)
                impacted.append({"file": self._rel(imp), "abs_file": imp, "symbol": "",
                                 "type": "file", "lines": "", "signature": "",
                                 "node_id": imp, "relation": f"imports {self._rel(f)}"})

        # Related = the rest of the ranked list, signature-only
        related = []
        for nid, m in ranked:
            if nid in seen or len(related) >= 10:
                continue
            seen.add(nid)
            related.append({**self._node_info(nid), "node_id": nid, "score": m["score"],
                            "why": "; ".join(m["reasons"])})

        files_to_edit = [self._rel(f) for f in target_files]
        files_to_read = []
        for x in impacted + related:
            if x["file"] not in files_to_edit and x["file"] not in files_to_read:
                files_to_read.append(x["file"])

        brief = self._brief(task, targets, impacted, related, files_to_edit, files_to_read)
        stats = self._token_stats([t["abs_file"] for t in targets] +
                                  [x["abs_file"] for x in impacted + related], brief)
        return {"task": task, "edit_targets": targets, "impacted": impacted, "related": related,
                "files_to_edit": files_to_edit, "files_to_read": files_to_read,
                "agent_brief": brief, "token_stats": stats}

    def _brief(self, task, targets, impacted, related, files_to_edit, files_to_read):
        """Compact markdown an agent can consume directly."""
        out = [f"# Change plan for: {task}", ""]
        out.append("## Files to edit")
        out += [f"- {f}" for f in files_to_edit] or ["- (none found)"]
        out.append("")
        out.append("## Edit targets (full code)")
        for t in targets:
            out.append(f"### {t['file']} :: {t['symbol']}  (lines {t['lines']}, score {t['score']})")
            out.append(f"why: {t['why']}")
            out.append("```python\n" + t["code"] + "\n```")
        if impacted:
            out.append("## Impacted - check these after editing (callers / importers)")
            for x in impacted:
                loc = f" lines {x['lines']}" if x["lines"] else ""
                sig = f" - `{x['signature']}`" if x["signature"] else ""
                out.append(f"- {x['file']} :: {x['symbol'] or '(module)'}{loc} - {x['relation']}{sig}")
        if related:
            out.append("")
            out.append("## Related context (signatures only)")
            for x in related:
                out.append(f"- {x['file']} :: {x['symbol']} lines {x['lines']} - `{x['signature']}`")
        if files_to_read:
            out.append("")
            out.append("## Files you may need to read: " + ", ".join(files_to_read))
        return "\n".join(out)

    # ----------------------------------------------------------- Q&A context
    def compress_context(self, ranked, full_code_top_n=3):
        """Top-ranked snippets keep full source; the rest are signature-only."""
        parts = []
        for rank, (node_id, meta) in enumerate(ranked):
            label = self._label(node_id)
            d = self.graph.get_node_data(node_id)
            loc = f"lines {d.get('start_line')}-{d.get('end_line')}"
            if rank < full_code_top_n:
                code = self.snippet_store.get(node_id, "")
                parts.append(f"### {label} ({loc}, score={meta['score']})\n```python\n{code}\n```")
            else:
                sig = d.get("signature") or self.snippet_store.get(node_id, "").split("\n")[0]
                parts.append(f"### {label} ({loc}, score={meta['score']}, compressed)\n`{sig}`")
        return "\n\n".join(parts)

    def _token_stats(self, files, context):
        baseline_chars = sum(self.file_sizes.get(f, 0) for f in set(files))
        baseline_tokens = baseline_chars // 4
        sent_tokens = estimate_tokens(context)
        reduction = round(100 * (1 - sent_tokens / baseline_tokens), 1) if baseline_tokens else 0
        return {"context_tokens": sent_tokens, "full_files_tokens": baseline_tokens,
                "token_reduction_percent": reduction}

    def token_stats(self, ranked, context):
        return self._token_stats([n.split("::")[0] for n, _ in ranked], context)

    # ---------------------------------------------------------- symbol tools
    def get_symbol(self, name):
        """Full code + location for a symbol name (e.g. 'build_index' or
        'DependencyGraph.callers') or a 'file.py::qualname' label."""
        hits = []
        if "::" in name:
            rel, qual = name.split("::", 1)
            for nid in self.snippet_store:
                if self._label(nid) == f"{rel}::{qual}":
                    hits.append(nid)
        if not hits:
            hits = self.graph.find_symbols(name)
        return [{**self._node_info(h), "node_id": h, "code": self.snippet_store.get(h, "")} for h in hits]

    def find_references(self, name):
        """Who calls this symbol / who imports its file."""
        out = []
        for nid in self.graph.find_symbols(name):
            info = self._node_info(nid)
            out.append({"symbol": info,
                        "callers": [self._node_info(c) for c in self.graph.callers(nid)],
                        "callees": [self._node_info(c) for c in self.graph.callees(nid)],
                        "file_imported_by": [self._rel(f) for f in self.graph.imported_by(info["abs_file"])]})
        return out

    def file_outline(self, rel_or_abs):
        """Signatures of everything in a file - a cheap way to 'read' a file."""
        path = rel_or_abs if os.path.isabs(rel_or_abs) else os.path.join(self.repo_path or "", rel_or_abs)
        path = os.path.abspath(path)
        nodes = self.graph.contains(path)
        nodes = sorted(nodes, key=lambda n: self.graph.get_node_data(n).get("start_line", 0))
        return [self._node_info(n) for n in nodes]

    def repo_summary(self, max_files=60):
        files = [n for n, d in self.graph.graph.nodes(data=True) if d.get("type") == "file"]
        rows = []
        for f in sorted(files, key=lambda x: -len(self.graph.contains(x)))[:max_files]:
            rows.append({"file": self._rel(f), "symbols": len(self.graph.contains(f)),
                         "imports": [self._rel(x) for x in self.graph.imports(f)],
                         "imported_by": len(self.graph.imported_by(f))})
        return {"repo_path": self.repo_path, "files": len(files), "symbols": len(self.snippet_store),
                "graph": self.graph.stats(), "top_files": rows}
