"""Paired analysis of agent runs: baseline vs a plan condition, per task (mean over repeats).

Reports per-condition means and, per task, the paired difference with a bootstrap
CI and a Wilcoxon signed-rank test, for cost, total input tokens (fresh + cache
read + cache write), turns, Read/Grep/Glob calls, wall time, and correctness
(gold source file / gold function edited).

Usage: python agent_stats.py <runs.json> [<runs.json> ...] [--cond gated] [--model claude-haiku-5-5]
"""
import json
import sys

import numpy as np


def total_in(r):
    return (r.get("input_tokens") or 0) + (r.get("cache_read") or 0) + (r.get("cache_creation") or 0)


METRICS = {
    "cost_usd": lambda r: r.get("cost_usd") or 0.0,
    "input_tokens_total": total_in,
    "turns": lambda r: r.get("num_turns") or 0,
    "read_grep_glob": lambda r: sum(r.get("tools", {}).get(t, 0) for t in ("Read", "Grep", "Glob")),
    "wall_s": lambda r: r.get("wall_s") or 0.0,
    "gold_file_hit": lambda r: r.get("gold_file_hit") or 0,
    "gold_func_hit": lambda r: r.get("gold_func_hit") or 0,
}


def paired(d, n_boot=10000):
    d = np.asarray(d, float)
    boots = np.random.default_rng(0).choice(d, (n_boot, len(d))).mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    from scipy.stats import wilcoxon
    nz = d[d != 0]
    p = wilcoxon(nz).pvalue if len(nz) > 0 else 1.0
    return d.mean(), lo, hi, int((d < 0).sum()), int((d > 0).sum()), p


def analyse(runs, cond, model, base="baseline", label=""):
    runs = [r for r in runs if r.get("model") == model and not r.get("error")]
    by = {}
    for r in runs:
        by.setdefault((r["repo"], r["task_idx"]), {}).setdefault(r["condition"], []).append(r)
    pairs = {k: v for k, v in by.items() if base in v and cond in v}
    if not pairs:
        print("no paired tasks")
        return
    n_runs = {c: sum(len(v[c]) for v in pairs.values()) for c in (base, cond)}
    print(f"\n## {label}{model}: {base} vs {cond} - {len(pairs)} tasks, runs {n_runs}, "
          f"spent ${sum(METRICS['cost_usd'](r) for v in pairs.values() for c in (base, cond) for r in v[c]):.3f}")
    print(f"| Metric | {base} mean | {cond} mean | change | paired diff [95% CI] | tasks lower/higher | Wilcoxon p |")
    print("|---|---|---|---|---|---|---|")
    for name, f in METRICS.items():
        b = np.array([np.mean([f(r) for r in v[base]]) for v in pairs.values()])
        c = np.array([np.mean([f(r) for r in v[cond]]) for v in pairs.values()])
        m, lo, hi, lower, higher, p = paired(c - b)
        rel = f"{100 * (c.mean() / b.mean() - 1):+.0f}%" if b.mean() else "-"
        fmt = (lambda x: f"{x:.4f}") if name == "cost_usd" else (lambda x: f"{x:.2f}")
        print(f"| {name} | {fmt(b.mean())} | {fmt(c.mean())} | {rel} | {fmt(m)} [{fmt(lo)}, {fmt(hi)}] | "
              f"{lower}/{higher} | {p:.4f} |")
    return pairs


if __name__ == "__main__":
    args = sys.argv[1:]
    cond = args[args.index("--cond") + 1] if "--cond" in args else "gated"
    model = args[args.index("--model") + 1] if "--model" in args else "claude-haiku-5-5"
    files = [a for a in args if a.endswith(".json")]
    runs = [r for f in files for r in json.load(open(f, encoding="utf-8"))]
    pairs = analyse(runs, cond, model)
    if pairs and "--by-repo" in args:
        for repo in sorted({k[0] for k in pairs}):
            analyse([r for r in runs if r["repo"] == repo], cond, model, label=f"{repo}: ")
