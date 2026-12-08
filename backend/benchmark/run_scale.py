"""Scalability benchmark: indexing cost, incremental update, memory and query
latency as the repository grows.

For each repository (fresh cache dir, so the first index is truly cold):
  cold_s         parse + graph + embed every symbol
  warm_s         force re-index with the embedding cache warm (parse + graph + BM25)
  load_s         index() when nothing changed (on-disk cache load, an agent restart)
  incr_s         re-index after editing one file (only its symbols re-embedded)
  peak_mb        peak working set of the process
  bm25_ms        median BM25 query, inverted index (this version)
  bm25_scan_ms   median BM25 query, the previous full-scan scorer
  dense_ms       median FAISS query (incl. embedding the query)
  plan_ms        median end-to-end plan_change
Queries are the mined task titles where available, else symbol names.

Usage: python run_scale.py <out.json> <repo_path> [<repo_path> ...] [--synthetic-embeddings]
"""
import json
import os
import shutil
import statistics
import sys
import tempfile
import time

CACHE = tempfile.mkdtemp(prefix="repo_chat_scale_")
os.environ["REPO_CHAT_CACHE"] = CACHE
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import RepoEngine  # noqa: E402
from lexical import tokenize   # noqa: E402
import math                    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def peak_mb():
    """Peak working set (Windows) / max RSS (POSIX) in MB."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 2 ** 20
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def scan_search(idx, query, top_k):
    """The pre-inverted-index BM25 scorer (every document scored)."""
    q = tokenize(query)
    n = len(idx.doc_ids)
    scores = []
    for i, tf in enumerate(idx.doc_tfs):
        s = 0.0
        for t in q:
            if t in tf:
                idf = math.log(1 + (n - idx.df[t] + 0.5) / (idx.df[t] + 0.5))
                s += idf * tf[t] * (idx.k1 + 1) / (tf[t] + idx.k1 * (1 - idx.b + idx.b * idx.doc_lens[i] / max(idx.avg_len, 1)))
        if s > 0:
            scores.append((idx.doc_ids[i], s))
    scores.sort(key=lambda x: -x[1])
    return scores[:top_k]


def med_ms(fn, queries):
    ts = []
    for q in queries:
        t0 = time.perf_counter()
        fn(q)
        ts.append((time.perf_counter() - t0) * 1000)
    return round(statistics.median(ts), 2)


def queries_for(repo, eng):
    name = os.path.basename(repo.rstrip("/\\"))
    p = os.path.join(HERE, "results", f"tasks_{name}.json")
    if os.path.exists(p):
        return [t["task"].split("\n")[0] for t in json.load(open(p, encoding="utf-8"))][:20]
    names = sorted(eng.snippet_store)[:: max(1, len(eng.snippet_store) // 20)][:20]
    return [n.split("::")[-1].replace(".", " ").replace("_", " ") for n in names]


def bench(repo):
    eng = RepoEngine()
    t0 = time.time(); info = eng.index(repo, force=True); cold = time.time() - t0
    t0 = time.time(); eng.index(repo, force=True); warm = time.time() - t0
    t0 = time.time(); eng.index(repo); load = time.time() - t0
    # incremental: append a function to one mid-sized source file, re-index, restore
    files = sorted(eng.file_sizes, key=lambda f: eng.file_sizes[f])
    target = files[len(files) // 2]
    original = open(target, "rb").read()
    try:
        with open(target, "ab") as f:
            f.write(b"\n\ndef _scale_probe_fn(x):\n    return x + 1\n")
        t0 = time.time(); eng.index(repo); incr = time.time() - t0
        incr_embedded = eng.last_embed_stats.get("embedded")
    finally:
        open(target, "wb").write(original)
    eng.index(repo)
    qs = queries_for(repo, eng)
    eng.retrieve(qs[0])  # warm-up
    row = {"repo": os.path.basename(repo.rstrip("/\\")), "files": len(eng.file_sizes),
           "symbols": len(eng.snippet_store), "loc_chars": sum(eng.file_sizes.values()),
           "cold_s": round(cold, 1), "warm_s": round(warm, 1), "load_s": round(load, 2),
           "incr_s": round(incr, 2), "incr_embedded": incr_embedded,
           "bm25_ms": med_ms(lambda q: eng.bm25.search(q, 100), qs),
           "bm25_scan_ms": med_ms(lambda q: scan_search(eng.bm25, q, 100), qs),
           "dense_ms": med_ms(lambda q: eng.embedder.search(q, 100), qs),
           "plan_ms": med_ms(lambda q: eng.plan_change(q), qs),
           "peak_mb": round(peak_mb())}
    print(json.dumps(row), flush=True)
    return row


def use_synthetic_embeddings():
    """Replace the embedding model with deterministic random unit vectors (same dimension).

    For repositories too large to embed on a CPU within the benchmark budget: parsing, graph,
    BM25, FAISS search over the full index and plan_change are measured for real; only the
    model forward pass is skipped. The row is marked and its embedding time is estimated
    from the measured per-symbol cost of the real rows."""
    import hashlib
    import numpy as np
    from embeddings import EmbeddingEngine

    def fake(self, texts, batch_size=16, prefix=None):
        out = np.empty((len(texts), self.dimension), "float32")
        for i, t in enumerate(texts):
            seed = int(hashlib.sha1(t.encode("utf-8", "replace")).hexdigest()[:8], 16)
            v = np.random.default_rng(seed).standard_normal(self.dimension).astype("float32")
            out[i] = v / np.linalg.norm(v)
        return out
    EmbeddingEngine.get_embeddings = fake


if __name__ == "__main__":
    # Run one repo per process for a meaningful peak_mb; rows are appended to out.
    synthetic = "--synthetic-embeddings" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--synthetic-embeddings"]
    if synthetic:
        use_synthetic_embeddings()
    out, repos = args[0], args[1:]
    rows = json.load(open(out)) if os.path.exists(out) else []
    rows = [r for r in rows if r["repo"] not in {os.path.basename(p.rstrip("/\\")) for p in repos}]
    try:
        for r in repos:
            row = bench(r)
            if synthetic:
                real = [x for x in rows if not x.get("synthetic_embeddings")]
                per_sym = (sum(x["cold_s"] for x in real) / sum(x["symbols"] for x in real)) if real else None
                row.update({"synthetic_embeddings": True, "parse_index_s": row["cold_s"],
                            "embed_s_est": round(per_sym * row["symbols"], 0) if per_sym else None})
                if per_sym:
                    row["cold_s"] = round(row["parse_index_s"] + row["embed_s_est"], 1)
            rows.append(row)
            json.dump(rows, open(out, "w"), indent=1)
    finally:
        shutil.rmtree(CACHE, ignore_errors=True)
