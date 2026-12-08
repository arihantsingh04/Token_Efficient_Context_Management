"""Compression benchmark: what fraction of the gold code reaches the agent at a given token budget.

Strategies compared at the same token spend:
  fixed-n     current rule family: top-n in full, the rest of the top 10 as signatures
  truncate    full code in rank order until the budget is full (classic top-k RAG)
  adaptive    multiple-choice knapsack (compression.pack), parameters tuned leave-one-repo-out
Metrics per task: gold_full (gold functions shown in full), gold_any (shown at any level),
file_cov (gold files mentioned), tokens (cl100k).
Usage: python run_compression.py "<glob under results/v2/cands>" [--freeze params.json] [--params params.json]
  no --params: leave-one-repo-out tuning on the given tasks (development)
  --params:    score frozen parameters (held-out evaluation)
"""
import glob, itertools, json, os, sys
import numpy as np

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "v2", "cands")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compression import pack, skeleton, count_tokens  # noqa: E402
import offline_eval as eval2  # noqa: E402

N_ITEMS = 20
BUDGETS = (500, 1000, 1500, 2000, 3000, 4000, 6000)
GRID = [dict(alpha=a, beta=b, utility=(0, us, uk, 1.0), floor=fl)
        for a, b, us, uk, fl in itertools.product((0.5, 0.8, 1.2), (0.0, 1.0, 2.0), (0.1, 0.2, 0.3),
                                                  (0.4, 0.6), (0, 10))]


def renders(t, label):
    s = t["snip"].get(label, {"sig": "", "lines": "?", "code": ""})
    f, _, q = label.partition("::")
    head = f"### {f} :: {q} (lines {s['lines']})"
    sig = f"- {f} :: {q} lines {s['lines']} - `{s['sig'] or s['code'].split(chr(10))[0]}`"
    return [sig, head + "\n```\n" + skeleton(s["code"], t["task"]) + "\n```",
            head + "\n```\n" + s["code"] + "\n```"]


def prepare(tasks, rank_fn):
    out = []
    for t in tasks:
        R = rank_fn(t)[:N_ITEMS]
        rend = [renders(t, l) for l, _ in R]
        out.append({"t": t, "labels": [l for l, _ in R], "items": [{"score": s, "renders": r} for (l, s), r in zip(R, rend)],
                    "cost": [[0] + [count_tokens(x) for x in r] for r in rend]})
    return out


def coverage(p, lv):
    t, lvd = p["t"], dict(zip(p["labels"], lv))
    gs, gf = t["functions"], t["files"]
    shown = {l.split("::")[0] for l, x in lvd.items() if x > 0}
    o = {"file_cov": sum(g in shown for g in gf) / len(gf),
         "tokens": sum(p["cost"][i][x] for i, x in enumerate(lv))}
    for k, m in (("gold_full", 3), ("gold_code", 2), ("gold_any", 1)):
        o[k] = sum(lvd.get(g, 0) >= m for g in gs) / len(gs) if gs else None
    return o


def fixed(p, n_full, n_total=10):
    k = len(p["labels"])
    return [3 if i < n_full else 1 if i < n_total else 0 for i in range(k)]


def truncate(p, budget):
    lv, used = [0] * len(p["labels"]), 0
    for i in range(len(lv)):
        if used + p["cost"][i][3] > budget:
            break
        lv[i], used = 3, used + p["cost"][i][3]
    return lv


def adaptive(p, budget, prm):
    prm = dict(prm)
    floor = prm.pop("floor", 0)  # top-`floor` items get at least a signature line
    return pack(p["items"], budget, costs=p["cost"], min_level={i: 1 for i in range(min(floor, len(p["items"])))},
                **prm)[0]


def mean(rows, k):
    xs = [r[k] for r in rows if r[k] is not None]
    return float(np.mean(xs))


_TABLE = {}


def _per_task(P):
    """objective terms per (config, task), computed once and reused by every split"""
    key = id(P)
    if key not in _TABLE:
        tab = np.zeros((len(GRID), len(P), 2))  # gold_full, gold_any summed over tuning budgets
        for g, prm in enumerate(GRID):
            for j, p in enumerate(P):
                if not p["t"]["functions"]:
                    tab[g, j] = np.nan
                    continue
                for b in (1000, 2000, 4000):
                    c = coverage(p, adaptive(p, b, prm))
                    tab[g, j] += (c["gold_full"], c["gold_any"])
        _TABLE[key] = tab
    return _TABLE[key]


def tune(P, mask):
    """best grid config on the tasks selected by mask (mean gold_full + gold_any over budgets)"""
    tab = _per_task(P)[:, mask]
    return GRID[int(np.argmax(np.nanmean(tab.sum(axis=2), axis=1)))]


def paired(a, b, key):
    d = np.array([y[key] - x[key] for x, y in zip(a, b) if x[key] is not None])
    boots = np.random.default_rng(0).choice(d, (10000, len(d))).mean(axis=1)
    from scipy.stats import wilcoxon
    p = wilcoxon(d[d != 0]).pvalue if (d != 0).any() else 1.0
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return f"{key:9s} {d.mean():+.3f} [{lo:+.3f},{hi:+.3f}] W/L {(d > 0).sum()}/{(d < 0).sum()} p={p:.4f}"


def run(P, params_for):
    """params_for(task) -> adaptive params (LORO picks or frozen)."""
    rows = {}
    rec = lambda name, row: rows.setdefault(name, []).append(row)
    for p in P:
        prm = params_for(p["t"])
        for n in range(0, 7):
            rec(f"fixed top-{n} full + sigs to 10", coverage(p, fixed(p, n)))
        matched = coverage(p, fixed(p, 3))["tokens"]
        for b in BUDGETS:
            rec(f"adaptive @{b}", coverage(p, adaptive(p, b, prm)))
            rec(f"truncate @{b}", coverage(p, truncate(p, b)))
        rec("adaptive @matched", coverage(p, adaptive(p, matched, prm)))
        rec("truncate @matched", coverage(p, truncate(p, matched)))
    return rows


def report(rows):
    keys = ["tokens", "file_cov", "gold_any", "gold_code", "gold_full"]
    print(f"| Strategy | {' | '.join(keys)} |\n|---|{'---|' * len(keys)}")
    for name, rs in rows.items():
        print(f"| {name} | " + " | ".join(f"{mean(rs, k):.0f}" if k == "tokens" else f"{100 * mean(rs, k):.1f}"
                                        for k in keys) + " |")
    for a, b in (("fixed top-3 full + sigs to 10", "adaptive @matched"), ("truncate @matched", "adaptive @matched")):
        print(f"\n{b}  vs  {a}")
        for k in ("gold_full", "gold_code", "gold_any", "file_cov"):
            print("  " + paired(rows[a], rows[b], k))


if __name__ == "__main__":
    pat = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "unixcoder_*.json"
    tasks = [t for f in sorted(glob.glob(os.path.join(S, pat))) for t in json.load(open(f, encoding="utf-8"))]
    rank_fn = lambda t: sorted(eval2.hybrid(t).items(), key=lambda kv: (-kv[1], kv[0]))
    P = prepare(tasks, rank_fn)
    print(len(P), "tasks")
    if "--params" in sys.argv:  # frozen parameters (held-out evaluation)
        prm = json.load(open(sys.argv[sys.argv.index("--params") + 1]))
        prm["utility"] = tuple(prm["utility"])
        rows = run(P, lambda t: prm)
    else:
        repos = sorted({p["t"]["repo"] for p in P})
        picks = {r: tune(P, np.array([p["t"]["repo"] != r for p in P])) for r in repos}
        print("LORO picks:", picks)
        rows = run(P, lambda t: picks[t["repo"]])
        if "--freeze" in sys.argv:
            final = tune(P, np.ones(len(P), bool))
            json.dump(final, open(sys.argv[sys.argv.index("--freeze") + 1], "w"))
            print("frozen (tuned on all dev tasks):", final)
    report(rows)
    if "--save" in sys.argv:  # per-strategy means (for plot_v2.py) + per-task rows
        out = sys.argv[sys.argv.index("--save") + 1]
        json.dump({name: {"mean": {k: mean(rs, k) for k in ("tokens", "file_cov", "gold_any", "gold_code", "gold_full")},
                          "rows": rs} for name, rs in rows.items()}, open(out, "w"), indent=0)
        print("saved", out)
