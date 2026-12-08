"""Offline scoring of retrieval variants on dump_candidates.py output.

Fixed variants are scored directly; tunable ones (graph corroboration gamma, history prior
lambda) are tuned leave-one-repo-out: the value is picked on the other repositories and
scored on the held-out one. Paired bootstrap CIs and Wilcoxon tests against the published v1.

Usage: python offline_eval.py "<glob under results/v2/cands>"   e.g. "unixcoder_*.json"
"""
import glob, json, os, sys
import numpy as np

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "v2", "cands")
PAT = sys.argv[1] if len(sys.argv) > 1 else "unixcoder_*.json"
TASKS = [t for f in sorted(glob.glob(os.path.join(S, PAT))) for t in json.load(open(f, encoding="utf-8"))]
KEYS = ["file_R@5", "file_R@10", "func_R@5", "func_R@10", "hit@10", "MRR"]


def metrics(labels, t):
    labels = labels[:10]
    files = [l.split("::")[0] for l in labels]
    gf, gs = t["files"], t["functions"]
    out = {}
    for k in (5, 10):
        out[f"func_R@{k}"] = sum(g in labels[:k] for g in gs) / len(gs) if gs else None
        out[f"file_R@{k}"] = sum(g in files[:k] for g in gf) / len(gf)
        out[f"hit@{k}"] = int(any(g in labels[:k] for g in gs)) if gs else None
    r = next((i + 1 for i, l in enumerate(labels) if l in gs), None)
    out["MRR"] = (1 / r if r else 0.0) if gs else None
    return out


def rank(sc):
    return [n for n, _ in sorted(sc.items(), key=lambda kv: (-kv[1], kv[0]))]


def hybrid(t, pool=100, lexkey="lex", dw=0.6, lw=0.4):
    d = dict(t["dense"][:pool]); l = dict(t[lexkey][:pool])
    return {n: dw * d.get(n, 0) + lw * l.get(n, 0) for n in set(d) | set(l)}


def graph_inherit(t, h, seeds_k=6):
    """The published graph stage: neighbours inherit 0.9/0.6 of a seed, 0.7/0.3 blend."""
    dep = {}
    for s in rank(h)[:seeds_k]:
        nb = t["nb"].get(s, {"callers": [], "callees": []})
        for rel, w in (("callers", 0.9), ("callees", 0.6)):
            for n in nb[rel]:
                dep[n] = max(dep.get(n, 0), h[s] * w)
    return {n: 0.7 * h.get(n, 0) + 0.3 * dep.get(n, 0) for n in set(h) | set(dep)}


def graph_corroborate(t, h, gamma=0.1, seeds_k=6):
    """Graph as corroboration: a retrieved candidate adjacent to strong seeds gets a
    multiplicative boost; nothing is scored from the graph alone, seeds keep their order
    relative to non-adjacent candidates."""
    seeds = rank(h)[:seeds_k]
    adj = {}
    for s in seeds:
        nb = t["nb"].get(s, {"callers": [], "callees": []})
        for n in set(nb["callers"]) | set(nb["callees"]):
            if n != s:
                adj[n] = adj.get(n, 0) + 1
    return {n: v * (1 + gamma * adj.get(n, 0)) for n, v in h.items()}


def history_prior(t, h, lam=0.2):
    """Files touched by past commits whose messages resemble the task get a boost."""
    hist = t["hist"]
    mx = max(hist.values()) if hist else 0
    if mx <= 0:
        return dict(h)
    top = max(h.values()) if h else 1
    return {n: v + lam * top * hist.get(n.split("::")[0], 0) / mx for n, v in h.items()}


def evaluate(fn, tasks):
    return [metrics(fn(t), t) for t in tasks]


def mean(rows, k):
    xs = [r[k] for r in rows if r[k] is not None]
    return float(np.mean(xs)) if xs else float("nan")


def objective(rows):  # what tuning maximises: average of the headline metrics
    return mean(rows, "file_R@10") + mean(rows, "func_R@10") + mean(rows, "MRR")


def loro(make, grid, tasks):
    """Leave-one-repo-out: pick the grid value on 3 repos, score the 4th. Returns rows in task order + picks."""
    repos = sorted({t["repo"] for t in tasks})
    rows, picks = [None] * len(tasks), {}
    for r in repos:
        train = [t for t in tasks if t["repo"] != r]
        best = max(grid, key=lambda g: objective(evaluate(make(g), train)))
        picks[r] = best
        for i, t in enumerate(tasks):
            if t["repo"] == r:
                rows[i] = metrics(make(best)(t), t)
    return rows, picks


def paired(a, b, key, n_boot=10000):
    d = np.array([y[key] - x[key] for x, y in zip(a, b) if x[key] is not None])
    boots = np.random.default_rng(0).choice(d, (n_boot, len(d))).mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    from scipy.stats import wilcoxon
    p = wilcoxon(d[d != 0]).pvalue if (d != 0).sum() > 0 else 1.0
    return d.mean(), lo, hi, int((d > 0).sum()), int((d < 0).sum()), p


def table(res):
    print(f"| Variant | {' | '.join(KEYS)} |\n|---|{'---|' * len(KEYS)}")
    for v, rows in res.items():
        print(f"| {v} | " + " | ".join(f"{mean(rows, k):.3f}" if k == "MRR" else f"{100 * mean(rows, k):.1f}"
                                      for k in KEYS) + " |")


FIXED = {
    "v1 published (pool 18 + graph inherit)": lambda t: rank(graph_inherit(t, hybrid(t, 18))),
    "pool 100": lambda t: rank(hybrid(t)),
    "pool 100 + graph inherit": lambda t: rank(graph_inherit(t, hybrid(t))),
    "pool 100, whole-identifier BM25": lambda t: rank(hybrid(t, lexkey="lex2")),
}
TUNED = {
    "pool 100 + graph corroborate": (lambda g: lambda t: rank(graph_corroborate(t, hybrid(t), g)),
                                     [0.02, 0.05, 0.1, 0.2, 0.3]),
    "pool 100 + history prior": (lambda l: lambda t: rank(history_prior(t, hybrid(t), l)),
                                 [0.05, 0.1, 0.2, 0.3, 0.5]),
    "pool 100 + history + corroborate": (lambda p: lambda t: rank(graph_corroborate(t, history_prior(t, hybrid(t), p[0]), p[1])),
                                         [(l, g) for l in (0.1, 0.2, 0.3, 0.5) for g in (0.02, 0.05, 0.1, 0.2)]),
}

if __name__ == "__main__":
    print(len(TASKS), "tasks;", sorted({t["repo"] for t in TASKS}))
    res = {v: evaluate(f, TASKS) for v, f in FIXED.items()}
    for v, (make, grid) in TUNED.items():
        rows, picks = loro(make, grid, TASKS)
        res[v + " (LORO)"] = rows
        print(f"{v}: picks per held-out repo {picks}")
    table(res)
    base = "v1 published (pool 18 + graph inherit)"
    for cand in list(res)[1:]:
        print(f"\n{cand}  vs  {base}")
        for k in ("file_R@5", "file_R@10", "func_R@10", "hit@10", "MRR"):
            m, lo, hi, w, l, p = paired(res[base], res[cand], k)
            print(f"  {k:10s} {m:+.3f} [{lo:+.3f},{hi:+.3f}] W/L {w}/{l} p={p:.4f}")
