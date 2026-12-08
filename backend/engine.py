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
from compression import pack, skeleton, LEVELS

CACHE_ROOT = os.environ.get("REPO_CHAT_CACHE",
                            os.path.join(os.path.expanduser("~"), ".repo_chat"))
CACHE_VERSION = 4
# Plan confidence gate (top fused score, calibrated for UniXcoder + BM25 on the
# dev tasks; recalibrate if the embedding model changes) and the size of the
# low-confidence "leads" brief.
CONFIDENT_SCORE = float(os.environ.get("REPO_CHAT_CONFIDENT", "0.6"))
LEADS_BUDGET = 600


def estimate_tokens(text):
    """Rough token estimate (~4 characters per token)."""
    return max(1, len(text) // 4)


class _FileLock:
    """Cross-process lock via an exclusively created lock file (works on
    Windows and POSIX). A lock older than `stale` seconds is assumed to be left
    behind by a crashed process and is broken."""

    def __init__(self, path, timeout=600, stale=900):
        self.path, self.timeout, self.stale = path, timeout, stale

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.path) > self.stale:
                        os.remove(self.path)
                        continue
                except OSError:
                    pass
                if time.time() - t0 > self.timeout:
                    raise TimeoutError(f"could not acquire {self.path}")
                time.sleep(0.05)

    def __exit__(self, *exc):
        try:
            os.remove(self.path)
        except OSError:
            pass


def _replace(src, dst, tries=50):
    """os.replace with retries: on Windows it fails while a reader has dst open."""
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(0.1)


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

    def _load_emb_cache(self, path):
        """(keys, vectors) from the shared embedding cache, ([], None) if absent."""
        import numpy as np
        for attempt in range(3):
            if not os.path.exists(path):
                return [], None
            try:
                with np.load(path, allow_pickle=False) as z:  # closes the file (Windows replace)
                    if str(z["model"]) != self.embedder.model_name:
                        return [], None
                    return list(z["keys"]), np.array(z["vectors"])
            except Exception:
                time.sleep(0.2)  # caught mid-replace; try again
        return [], None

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
        keys, mat = self._load_emb_cache(path)
        lookup = {k: i for i, k in enumerate(keys)}
        hashes = [hashlib.sha1(t.encode("utf-8", "replace")).hexdigest() for t in texts]
        miss = list({hashes[i]: i for i, h in enumerate(hashes) if h not in lookup}.values())
        self.last_embed_stats = {"total": len(texts), "embedded": len(miss), "cached": len(texts) - len(miss)}
        if miss:
            new = self.embedder.get_embeddings([texts[i] for i in miss])
            new_keys = [hashes[i] for i in miss]
            # Several processes (two agents, parallel benchmarks) share this
            # file: re-read it under a lock and merge, so nobody's vectors are
            # dropped, then swap the file in atomically.
            with _FileLock(path + ".lock"):
                keys, mat = self._load_emb_cache(path)
                lookup = {k: i for i, k in enumerate(keys)}
                add = [j for j, k in enumerate(new_keys) if k not in lookup]
                if add:
                    rows = new[add]
                    mat = rows if mat is None else np.vstack([mat, rows])
                    for j in add:
                        lookup[new_keys[j]] = len(keys)
                        keys.append(new_keys[j])
                    tmp = path + f".{os.getpid()}.tmp.npz"
                    np.savez(tmp, model=np.array(self.embedder.model_name), keys=np.array(keys), vectors=mat)
                    _replace(tmp, path)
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

    def retrieve(self, query, top_k=6, dense_w=0.6, lex_w=0.4, expand=True, graph_mode="corroborate",
                 pool=100, gamma=0.1):
        """Hybrid semantic + lexical retrieval, expanded through the graph.

        dense_w / lex_w weight the two retrievers (set one to 0 for an
        ablation); expand=False skips the dependency expansion.
        graph_mode="corroborate" (default): a retrieved candidate that calls
        or is called by k of the top_k seeds has its score multiplied by
        (1 + gamma * k); graph-only neighbours are listed after every
        retrieved candidate. "blend" (the original Eq. 3): neighbours inherit
        0.9 / 0.6 of a seed's score and compete with direct hits; "append":
        blend scores, but graph-only neighbours go after the direct hits.
        Returns ranked [(node_id, meta)], meta has semantic_similarity,
        lexical_score, dependency_score, score, source, reasons.
        """
        # Each retriever contributes a deep candidate list. With a shallow one
        # (it used to be 3 * top_k = 18) a symbol ranked 19th by one retriever
        # scores 0 there and loses the fusion it should have won: pool 18 ->
        # 100 raised File R@10 67.9 -> 75.8 and MRR 0.246 -> 0.307 on the
        # 120-task benchmark at no measurable latency cost.
        pool = max(top_k * 3, pool)
        dense = {r["id"]: r["similarity"] for r in self.embedder.search(query, pool)} if dense_w > 0 else {}
        lex = dict(self.bm25.search(query, pool)) if lex_w > 0 else {}

        cands = {}
        for nid in sorted(set(dense) | set(lex)):
            ds, ls = dense.get(nid, 0.0), lex.get(nid, 0.0)
            reasons = []
            if ds > 0:
                reasons.append(f"semantic match {ds:.2f}")
            if ls > 0:
                reasons.append(f"identifier match {ls:.2f}")
            cands[nid] = {"semantic_similarity": round(ds, 4), "lexical_score": round(ls, 4),
                          "dependency_score": 0.0, "hybrid": dense_w * ds + lex_w * ls,
                          "source": "retrieval", "reasons": reasons}

        seeds = sorted(cands.items(), key=lambda kv: (-kv[1]["hybrid"], kv[0]))[:top_k] if expand else []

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

        if graph_mode == "corroborate":
            # Graph as evidence, not as a score source: letting neighbours
            # inherit a seed's score pushed callers above the true targets
            # (MRR 0.307 -> 0.282); corroboration raised it to 0.338 and Func
            # R@10 43.4 -> 45.5 without lowering file recall.
            adj = {}
            for seed_id, _ in seeds:
                for nb in set(self.graph.callers(seed_id)) | set(self.graph.callees(seed_id)):
                    if nb != seed_id and nb in self.snippet_store:
                        adj[nb] = adj.get(nb, 0) + 1
            for nid, m in cands.items():
                if m["hybrid"] > 0:
                    k = adj.get(nid, 0)
                    m["dependency_score"] = round(gamma * k, 4)
                    m["score"] = round(m["hybrid"] * (1 + gamma * k), 4)
                    m["hybrid"] = round(m["hybrid"], 4)
                else:  # graph-only: ordered among themselves by what they inherited
                    m["score"] = round(0.3 * m["dependency_score"], 4)
                    m["dependency_score"] = round(m["dependency_score"], 4)
            ranked = sorted(cands.items(), key=lambda kv: (kv[1]["hybrid"] <= 0, -kv[1]["score"], kv[0]))
            return ranked

        for nid, m in cands.items():
            m["score"] = round(0.7 * m["hybrid"] + 0.3 * m["dependency_score"], 4)
            m["dependency_score"] = round(m["dependency_score"], 4)
            m["hybrid"] = round(m["hybrid"], 4)
        if graph_mode == "append":
            ranked = sorted(cands.items(), key=lambda kv: (kv[1]["hybrid"] <= 0, -kv[1]["score"], kv[0]))
        else:
            # Ties (scores are rounded) break by id so runs are reproducible.
            ranked = sorted(cands.items(), key=lambda kv: (-kv[1]["score"], kv[0]))
        return ranked

    # ---------------------------------------------------------------- planning
    def _node_info(self, node_id):
        d = self.graph.get_node_data(node_id)
        return {"file": self._rel(d.get("file", node_id)), "abs_file": d.get("file", node_id),
                "symbol": d.get("qualname", ""), "type": d.get("type", "").replace("_definition", ""),
                "lines": f"{d.get('start_line', '?')}-{d.get('end_line', '?')}",
                "signature": d.get("signature", ""), "lang": d.get("lang", "")}

    def _is_test(self, node_id):
        rel = "/" + self._rel(node_id.split("::")[0]).replace(os.sep, "/").lower()
        name = rel.rsplit("/", 1)[-1]
        return "/tests/" in rel or "/test/" in rel or name.startswith("test_") or name == "conftest.py" or \
            name.endswith(("_test.py", "_spec.js", ".test.js", ".test.ts"))

    def _pack_ranked(self, query, ranked, budget, n_items=20, floor=10):
        """Adaptive compression of the retrieved candidates (see compression.py):
        [(node_id, meta, level, rendered)] for the items kept, in rank order."""
        direct = [(n, m) for n, m in ranked if m["hybrid"] > 0][:n_items]
        rendered = []
        for nid, m in direct:
            info = self._node_info(nid)
            code = self.snippet_store.get(nid, "")
            fence = self._fence(nid)
            head = f"### {info['file']} :: {info['symbol']}  (lines {info['lines']}, score {m['score']})"
            sig = info["signature"] or code.split("\n")[0]
            rendered.append([f"- {info['file']} :: {info['symbol']} lines {info['lines']} - `{sig}`",
                             f"{head}\n```{fence}\n{skeleton(code, query)}\n```",
                             f"{head}\n```{fence}\n{code}\n```"])
        items = [{"score": m["score"], "renders": r} for (_, m), r in zip(direct, rendered)]
        levels, _ = pack(items, budget, min_level={i: 1 for i in range(min(floor, len(items)))})
        return [(nid, m, lv, rendered[i][lv - 1])
                for i, ((nid, m), lv) in enumerate(zip(direct, levels)) if lv > 0]

    def plan_change(self, task, top_k=6, max_targets=3, token_budget=2500,
                    dense_w=0.6, lex_w=0.4, expand=True, graph_mode="corroborate"):
        """Turn a task description into a concrete change plan for an agent.

        Precision first: at most `max_targets` edit targets and never a test
        file as one (a long target list that included tests made agents widen
        the change and cost more). The brief is fitted to `token_budget` by
        the adaptive packer: each candidate gets full code, a query-focused
        skeleton or a signature line according to how likely it is to matter
        and how many tokens it costs."""
        ranked = self.retrieve(task, top_k=top_k, dense_w=dense_w, lex_w=lex_w, expand=expand,
                               graph_mode=graph_mode)
        if not ranked:
            return {"task": task, "edit_targets": [], "impacted": [], "related": [],
                    "files_to_edit": [], "files_to_read": [], "agent_brief": "No relevant code found.",
                    "token_stats": {}}

        # Confidence gate. The top fused score predicts whether the plan's
        # targets are right (AUC 0.73 on the 120 dev tasks; 51% of plans
        # above 0.6 hit a gold function in the top 3 vs 14% below; held-out 72% vs 17%). An agent
        # handed a confident-looking wrong plan stops exploring and edits the
        # wrong place, so a weak plan is shrunk to a short list of leads.
        confidence = round(max((m["score"] for _, m in ranked if m["hybrid"] > 0), default=0.0), 4)
        confident = confidence >= CONFIDENT_SCORE
        if not confident:
            token_budget = min(token_budget, LEADS_BUDGET)
            max_targets = min(max_targets, 2)

        # The packer gets most of the budget; the rest covers the impacted / files sections.
        packed = self._pack_ranked(task, ranked, max(300, int(token_budget * 0.85)))

        # Edit targets = strongest direct matches outside tests, skipping a
        # class when one of its own methods already made the cut.
        targets, chosen = [], set()
        for nid, m, lv, txt in packed:
            if len(targets) >= max_targets:
                break
            info = self._node_info(nid)
            if self._is_test(nid) or (info["type"] == "class" and any(c.startswith(nid + ".") for c in chosen)):
                continue
            targets.append({**info, "node_id": nid, "score": m["score"], "why": "; ".join(m["reasons"]),
                            "level": LEVELS[lv], "code": self.snippet_store.get(nid, "") if lv == 3 else "",
                            "rendered": txt})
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

        # Related = the other packed candidates, at the level the packer chose
        related = []
        for nid, m, lv, txt in packed:
            if nid in seen:
                continue
            seen.add(nid)
            related.append({**self._node_info(nid), "node_id": nid, "score": m["score"],
                            "why": "; ".join(m["reasons"]), "level": LEVELS[lv], "rendered": txt})

        files_to_edit = [self._rel(f) for f in target_files]
        files_to_read = []
        for x in impacted + related:
            if x["file"] not in files_to_edit and x["file"] not in files_to_read:
                files_to_read.append(x["file"])

        brief = self._brief(task, targets, impacted, related, files_to_edit, files_to_read, confident=confident)
        stats = self._token_stats([t["abs_file"] for t in targets] +
                                  [x["abs_file"] for x in impacted + related], brief)
        return {"task": task, "edit_targets": targets, "impacted": impacted, "related": related,
                "files_to_edit": files_to_edit, "files_to_read": files_to_read,
                "confidence": confidence, "confident": confident,
                "preamble": self.injection_preamble({"confident": confident}),
                "agent_brief": brief, "token_stats": stats}

    @staticmethod
    def injection_preamble(plan):
        """How to introduce a plan when it is put into an agent's prompt
        (Claude Code hook, benchmarks): directive when confident, a hint otherwise."""
        if plan.get("confident"):
            return ("A repository index produced the change plan below for this task (high confidence). It lists "
                    "the files and functions to edit with their code and line numbers, the callers that may be "
                    "affected, and related signatures. Start from the listed edit targets and edit them directly; "
                    "read other files only if the targets do not fit the task.")
        return ("A repository index found the leads below for this task, but with LOW confidence: they may be "
                "unrelated. Use them only as starting points and explore the repository as you normally would.")

    def _brief(self, task, targets, impacted, related, files_to_edit, files_to_read, max_impacted=12,
               confident=True):
        """Compact markdown an agent can consume directly."""
        if confident:
            out = [f"# Change plan for: {task}", "", "## Files to edit"]
            out += [f"- {f}" for f in files_to_edit] or ["- (none found)"]
            out += ["", "## Edit targets"]
        else:
            out = [f"# Leads for: {task} (low confidence - verify before editing)", "",
                   "## Possibly relevant files"]
            out += [f"- {f}" for f in files_to_edit] or ["- (none found)"]
            out += ["", "## Candidate symbols"]
            max_impacted = min(max_impacted, 5)
        for t in targets:
            out.append(t["rendered"] if t["level"] != "signature" else
                       f"### {t['file']} :: {t['symbol']}  (lines {t['lines']}, score {t['score']}) - open these lines")
            out.append(f"why: {t['why']}")
        if impacted:
            out.append("## Impacted - check these after editing (callers / importers)")
            for x in impacted[:max_impacted]:
                loc = f" lines {x['lines']}" if x["lines"] else ""
                sig = f" - `{x['signature']}`" if x["signature"] else ""
                out.append(f"- {x['file']} :: {x['symbol'] or '(module)'}{loc} - {x['relation']}{sig}")
            if len(impacted) > max_impacted:
                out.append(f"- ... and {len(impacted) - max_impacted} more")
        coded = [x for x in related if x["level"] in ("full", "skeleton")]
        if coded:
            out.append("")
            out.append("## Related code")
            out += [x["rendered"] for x in coded]
        sigs = [x for x in related if x["level"] == "signature"]
        if sigs:
            out.append("")
            out.append("## Related context (signatures only)")
            out += [x["rendered"] for x in sigs]
        if files_to_read:
            out.append("")
            out.append("## Files you may need to read: " + ", ".join(files_to_read))
        return "\n".join(out)

    # ----------------------------------------------------------- Q&A context
    def compress_context(self, ranked, budget=1500, query=""):
        """Adaptive compression for Q&A: fit the ranked snippets into `budget`
        tokens, each as full code, a query-focused skeleton or a signature."""
        return "\n\n".join(txt for _, _, _, txt in self._pack_ranked(query, ranked, budget))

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
