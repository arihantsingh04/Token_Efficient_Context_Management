"""Engine checks: BM25 inverted index, shared embedding cache under concurrency,
and the token-budgeted context packer.

Run:  venv\\Scripts\\python.exe test_engine.py
"""
import math
import multiprocessing as mp
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                      # noqa: E402
from lexical import BM25Index, tokenize  # noqa: E402


def brute_force_bm25(idx, query, top_k):
    """The original full-scan scorer, kept as the reference."""
    q = tokenize(query)
    n = len(idx.doc_ids)
    scores = []
    for i, tf in enumerate(idx.doc_tfs):
        s = 0.0
        for t in q:
            if t not in tf:
                continue
            idf = math.log(1 + (n - idx.df[t] + 0.5) / (idx.df[t] + 0.5))
            denom = tf[t] + idx.k1 * (1 - idx.b + idx.b * idx.doc_lens[i] / max(idx.avg_len, 1))
            s += idf * tf[t] * (idx.k1 + 1) / denom
        if s > 0:
            scores.append((idx.doc_ids[i], s))
    scores.sort(key=lambda x: -x[1])
    top = scores[:top_k]
    return [(d, s / top[0][1]) for d, s in top] if top else []


def test_bm25_matches_full_scan():
    rng = random.Random(0)
    vocab = [f"{a}_{b}" for a in ("get", "set", "build", "parse", "load", "save", "run")
             for b in ("index", "user", "graph", "token", "file", "cache", "session")]
    idx = BM25Index()
    for i in range(3000):
        idx.add(f"doc{i}", " ".join(rng.choice(vocab) for _ in range(rng.randint(1, 40))))
    assert abs(idx.avg_len - sum(idx.doc_lens) / len(idx.doc_lens)) < 1e-9
    for _ in range(200):
        q = " ".join(rng.choice(vocab) for _ in range(rng.randint(1, 6)))
        assert idx.search(q, 50) == brute_force_bm25(idx, q, 50), q
    # survives a save/load round trip, and adding after a search
    idx2 = BM25Index.from_dict(idx.to_dict())
    assert idx2.search("build_index cache", 20) == idx.search("build_index cache", 20)
    idx2.add("new", "build index cache cache")
    assert idx2.search("cache", 5) == brute_force_bm25(idx2, "cache", 5)
    print("ok  bm25 inverted index == full scan (200 queries, 3000 docs)")


def _writer(args):
    cache_root, worker = args
    os.environ["REPO_CHAT_CACHE"] = cache_root
    import engine
    eng = engine.RepoEngine.__new__(engine.RepoEngine)

    class FakeEmbedder:
        model_name = "fake/model"
        dimension = 4

        def get_embeddings(self, texts):
            return np.array([[hash(t) % 97, len(t), 1, 0] for t in texts], dtype="float32")

    import faiss
    eng.embedder = FakeEmbedder()
    eng.embedder.index = faiss.IndexFlatIP(4)
    eng.embedder.id_mapping, eng.embedder.current_id = {}, 0
    for round_ in range(5):
        texts = [f"w{worker}-r{round_}-{i}" for i in range(20)]
        eng._embed_with_cache("x", texts, texts)
    return worker


def test_embedding_cache_concurrent_writers():
    root = tempfile.mkdtemp()
    with mp.Pool(4) as pool:
        pool.map(_writer, [(root, w) for w in range(4)])
    z = np.load(os.path.join(root, "emb", "fake_model.npz"))
    keys = set(z["keys"].tolist())
    assert len(keys) == 4 * 5 * 20, len(keys)  # nobody's vectors were dropped
    assert z["vectors"].shape[0] == len(z["keys"])
    print(f"ok  shared embedding cache keeps all {len(keys)} entries from 4 concurrent writers")


def test_import_suffix_index_matches_scan():
    """The suffix index must find exactly what scanning every file finds, in the same order."""
    from graph import ImportResolver
    rng = random.Random(1)
    dirs = ["src", "src/a", "src/a/b", "lib", "lib/a", "pkg/a/b", "x/y/z"]
    names = ["core", "util", "helper", "__init__", "index", "main", "b", "a"]
    root = tempfile.mkdtemp()
    files = sorted({os.path.join(root, d, rng.choice(names) + ".py") for d in dirs for _ in range(6)})
    r = ImportResolver(files, root)
    keys = {"/".join(k.split("/")[i:]) for k in list(r.by_noext) + list(r.by_rel) for i in range(len(k.split("/")))}
    keys |= {"nope", "a/nope", "b/core"}
    for key in sorted(keys):
        for table, index in ((r.by_noext, r._suf_noext), (r.by_rel, r._suf_rel)):
            scan = [(k, f) for k, f in table.items() if k == key or k.endswith("/" + key)]
            assert index.get(key, []) == scan, key
        dirs_scan = [d for d in r.by_dir if d == key or d.endswith("/" + key)]
        assert [d for d, _ in r._suf_dir.get(key, ())] == dirs_scan, key
    print(f"ok  import suffix index == full scan ({len(keys)} keys over {len(files)} files)")


def test_packer_respects_budget():
    from compression import pack
    rng = random.Random(2)
    for _ in range(300):
        n = rng.randint(1, 20)
        costs = []
        for _ in range(n):
            sig = rng.randint(5, 40)
            skel = sig + rng.randint(0, 200)
            costs.append([0, sig, skel, skel + rng.randint(0, 800)])
        items = [{"score": 1.0 - i * 0.01, "renders": ["s", "k", "f"]} for i in range(n)]
        budget = rng.randint(0, 4000)
        floor = {i: 1 for i in range(min(10, n))}
        levels, used = pack(items, budget, min_level=floor, costs=costs)
        assert used == sum(costs[i][lv] for i, lv in enumerate(levels))
        assert used <= budget, (used, budget)
        if sum(costs[i][1] for i in floor) <= budget:  # pointers are always kept when they fit
            assert all(levels[i] >= 1 for i in floor)
    print("ok  packer never exceeds the budget and keeps the signature floor (300 random cases)")


if __name__ == "__main__":
    test_bm25_matches_full_scan()
    test_embedding_cache_concurrent_writers()
    test_import_suffix_index_matches_scan()
    test_packer_respects_budget()
