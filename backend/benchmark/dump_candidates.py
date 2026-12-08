"""Dump everything needed to score retrieval / graph / history / compression variants offline.

Per task (checked out at its parent commit): dense and BM25 top-100 (plus a whole-identifier
BM25 variant), commit-history file scores from commits *before* the task (no leakage), graph
neighbours of the candidates and their code. offline_eval.py and run_compression.py read it.

Usage: python dump_candidates.py <repo_path> <tasks.json> <out.json>
       (convention: results/v2/cands/<model>_<repo>.json; EMBED_MODEL selects the embedder)"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lexical
from lexical import BM25Index
from engine import RepoEngine

POOL = 100
TEXTS = []
_orig_add = BM25Index.add


def _rec_add(self, doc_id, text):
    TEXTS.append((doc_id, text))
    return _orig_add(self, doc_id, text)


BM25Index.add = _rec_add


def tokenize_whole(text):
    """Whole identifiers + their sub-tokens (sub-tokens alone lose exact-name matches)."""
    toks = []
    for raw in lexical._SPLIT.split(text):
        if not raw:
            continue
        subs = [s.lower() for part in lexical._CAMEL.split(raw) for s in part.split("_") if len(s) > 1]
        toks.extend(subs)
        if len(subs) > 1:
            toks.append(raw.lower())
    return toks


def history(repo, parent, task, files_now, n=5000):
    out = subprocess.run(["git", "-C", repo, "log", "-n", str(n), "--no-merges", "--format=%x1e%s%n%b%x1f",
                          "--name-only", parent], capture_output=True, text=True, encoding="utf-8",
                         errors="replace").stdout
    commits = []
    for chunk in out.split("\x1e")[1:]:
        msg, _, names = chunk.partition("\x1f")
        fs = [f.strip() for f in names.split("\n") if f.strip().endswith(".py") and f.strip() in files_now]
        if fs:
            commits.append((msg, fs))
    idx = BM25Index(k1=0.9, b=0.4)
    for i, (m, _) in enumerate(commits):
        _orig_add(idx, i, m)
    scores = {}
    for ci, s in idx.search(task, 50):
        for f in commits[ci][1]:
            scores[f] = max(scores.get(f, 0), s)
    return scores, len(commits)


def main(repo, tasks_path, out):
    tasks = json.load(open(tasks_path, encoding="utf-8"))
    eng = RepoEngine()
    lab = lambda n: eng._label(n).replace(os.sep, "/")
    res = []
    for i, t in enumerate(tasks):
        try:
            subprocess.run(["git", "-C", repo, "checkout", "-q", "-f", t["parent"]], check=True, capture_output=True)
        except subprocess.CalledProcessError:
            continue
        TEXTS.clear()
        eng.index(repo, force=True)
        q = t["task"]
        dense = [(r["id"], r["similarity"]) for r in eng.embedder.search(q, POOL)]
        lex = eng.bm25.search(q, POOL)
        saved = lexical.tokenize
        lexical.tokenize = tokenize_whole
        alt = BM25Index()
        for d, txt in TEXTS:
            _orig_add(alt, d, txt)
        lex2 = alt.search(q, POOL)
        lexical.tokenize = saved
        ids = {n for n, _ in dense[:50]} | {n for n, _ in lex[:50]} | {n for n, _ in lex2[:50]}
        nb, keep = {}, set(ids)
        for n in ids:
            cl = [c for c in eng.graph.callers(n) if c in eng.snippet_store]
            ce = [c for c in eng.graph.callees(n) if c in eng.snippet_store]
            nb[lab(n)] = {"callers": [lab(c) for c in cl], "callees": [lab(c) for c in ce]}
            keep |= set(cl) | set(ce)
        snip = {}
        for n in keep:
            d = eng.graph.get_node_data(n)
            snip[lab(n)] = {"sig": d.get("signature", ""), "lines": f"{d.get('start_line')}-{d.get('end_line')}",
                            "code": eng.snippet_store.get(n, "")[:12000]}
        files_now = {os.path.relpath(f, repo).replace(os.sep, "/") for f in eng.file_sizes}
        hist, nc = history(repo, t["parent"], q, files_now)
        res.append({"repo": t["repo"], "sha": t["sha"], "task": q, "files": t["files"], "functions": t["functions"],
                    "dense": [(lab(n), s) for n, s in dense], "lex": [(lab(n), s) for n, s in lex],
                    "lex2": [(lab(n), s) for n, s in lex2], "nb": nb, "snip": snip, "hist": hist,
                    "n_commits": nc, "n_symbols": len(eng.snippet_store)})
        print(f"[{i + 1}/{len(tasks)}] commits={nc}", flush=True)
    json.dump(res, open(out, "w", encoding="utf-8"))


if __name__ == "__main__":
    main(*sys.argv[1:4])
