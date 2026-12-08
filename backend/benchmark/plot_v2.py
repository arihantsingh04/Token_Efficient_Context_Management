"""Figures for the v2 results (docs/figures/fig_v2_*.png|pdf).

  fig_v2_retrieval    v1 vs v2 retrieval, development (120 tasks) and held-out (60 tasks)
  fig_v2_compression  share of gold symbols reaching the agent vs. tokens, per strategy
  fig_v2_agent        Claude Code with the gated plan injected vs. baseline (paired change, 95% CI)
  fig_v2_scale        indexing time and query latency vs. repository size

Palette: validated categorical slots (blue = this work, orange = baseline, aqua = alternative);
every series is direct-labelled because aqua sits below 3:1 contrast on white.
"""
import csv
import glob
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results", "v2")
FIG = os.path.join(os.path.dirname(os.path.dirname(HERE)), "docs", "figures")
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight"})


def save(fig, name):
    os.makedirs(FIG, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG, f"{name}.{ext}"))
    plt.close(fig)
    print("wrote", name)


def rows(pattern):
    out = []
    for p in glob.glob(os.path.join(RES, pattern)):
        out += list(csv.DictReader(open(p, encoding="utf-8")))
    return out


def mean(xs):
    xs = [float(x) for x in xs if x not in ("", None)]
    return sum(xs) / len(xs) if xs else float("nan")


def bar_end(ax, x, h, w, color):
    """Bar with a rounded data end anchored to the baseline (4px-ish radius in data terms)."""
    ax.bar(x, h, w, color=color, edgecolor="white", linewidth=1.5)


def fig_retrieval():
    sets = [("Development (120 tasks, 4 repos)", rows("unixcoder/retrieval_*_rows.csv")),
            ("Held-out (60 tasks, werkzeug + starlette)", rows("unixcoder/heldout_retrieval_*_rows.csv"))]
    metrics = [("file_recall@10", "File R@10", 100), ("func_recall@10", "Func R@10", 100), ("mrr", "MRR x100", 100)]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
    for ax, (title, rr) in zip(axes, sets):
        x = np.arange(len(metrics))
        for j, (variant, label, color) in enumerate((("v1", "v1 (published)", ORANGE),
                                                      ("hybrid+graph", "v2", BLUE))):
            vals = [mean(r[m] for r in rr if r["variant"] == variant) * s for m, _, s in metrics]
            xs = x + (j - 0.5) * 0.36
            bar_end(ax, xs, vals, 0.34, color)
            for xi, v in zip(xs, vals):
                ax.text(xi, v + 1.2, f"{v:.1f}", ha="center", va="bottom", fontsize=7.5, color=INK)
        ax.set_xticks(x, [m[1] for m in metrics])
        ax.set_title(title, fontsize=9, color=INK, loc="left")
        ax.set_ylim(0, 95)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("score (%)")
    axes[0].legend(handles=[plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=BLUE)],
                   labels=["v1 (published)", "v2"], loc="upper right", fontsize=8)
    save(fig, "fig_v2_retrieval")


def fig_compression():
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 4.8), sharex=True)
    for col, (split, title) in enumerate((("dev", "Development (120 tasks)"), ("heldout", "Held-out (60 tasks)"))):
        data = json.load(open(os.path.join(RES, f"compression_{split}.json")))
        for row, (key, ylab) in enumerate((("gold_any", "gold symbols shown (%)"),
                                           ("gold_full", "gold symbols in full code (%)"))):
            ax = axes[row, col]
            for prefix, label, color, marker in (("adaptive @", "adaptive (this work)", BLUE, "o"),
                                                 ("truncate @", "top-k full code", AQUA, "s")):
                pts = sorted((v["mean"]["tokens"], 100 * v["mean"][key]) for k, v in data.items()
                             if k.startswith(prefix) and "matched" not in k)
                xs, ys = zip(*pts)
                ax.plot(xs, ys, color=color, lw=2, marker=marker, ms=4.5, mec="white", mew=1, label=label)
            fx = sorted((v["mean"]["tokens"], 100 * v["mean"][key]) for k, v in data.items() if k.startswith("fixed"))
            xs, ys = zip(*fx)
            ax.plot(xs, ys, color=ORANGE, lw=0, marker="D", ms=4.5, mec="white", mew=1,
                    label="fixed: top-n full + 10 signatures (v1 rule, n = 0..6)")
            if row == 0:
                ax.set_title(title, fontsize=9, color=INK, loc="left")
            if col == 0:
                ax.set_ylabel(ylab)
            ax.set_ylim(0, 70)
            ax.set_xlim(0, 4200)
    for ax in axes[1]:
        ax.set_xlabel("tokens in the context (cl100k)")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, fontsize=7.5, bbox_to_anchor=(0.5, 1.04))
    save(fig, "fig_v2_compression")


def fig_agent():
    sys.path.insert(0, HERE)
    from agent_stats import METRICS
    show = [("turns", "turns"), ("read_grep_glob", "Read / Grep / Glob calls"),
            ("input_tokens_total", "input tokens (incl. cache)"), ("wall_s", "wall time"), ("cost_usd", "cost (USD)")]
    models = [("claude-haiku-5-5", "haiku55", "Haiku 5.5 (32 tasks x 3 runs)", BLUE, -0.17),
              ("claude-sonnet-5-5", "sonnet55", "Sonnet 5.5 (32 tasks x 1 run)", AQUA, 0.17)]
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    rng = np.random.default_rng(0)
    for model, tag, label, color, dy in models:
        runs = [r for p in glob.glob(os.path.join(RES, f"agent_*_{tag}.json")) for r in json.load(open(p, encoding="utf-8"))
                if r.get("model") == model and not r.get("error")]
        by = {}
        for r in runs:
            by.setdefault((r["repo"], r["task_idx"]), {}).setdefault(r["condition"], []).append(r)
        pairs = [v for v in by.values() if "baseline" in v and "gated" in v]
        for i, (key, _) in enumerate(show):
            f = METRICS[key]
            b = np.array([np.mean([f(r) for r in v["baseline"]]) for v in pairs])
            c = np.array([np.mean([f(r) for r in v["gated"]]) for v in pairs])
            idx = rng.integers(0, len(b), (10000, len(b)))
            lo, hi = np.percentile(100 * (c[idx].mean(1) / b[idx].mean(1) - 1), [2.5, 97.5])
            m = 100 * (c.mean() / b.mean() - 1)
            y = len(show) - 1 - i + dy
            ax.plot([lo, hi], [y, y], color=color, lw=2, solid_capstyle="round")
            ax.plot([m], [y], "o", color=color, ms=6.5, mec="white", mew=1.5, label=label if i == 0 else None)
            ax.text(max(hi, m) + 2, y, f"{m:+.0f}%", va="center", fontsize=7.5, color=INK)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(range(len(show)), [s[1] for s in show][::-1])
    ax.set_xlabel("change with the confidence-gated plan vs. baseline (%, paired per task, 95% CI)")
    ax.set_xlim(-70, 45)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5)
    save(fig, "fig_v2_agent")


def fig_scale():
    p = os.path.join(RES, "scale.json")
    if not os.path.exists(p):
        print("skip fig_v2_scale (no scale.json)")
        return
    rs = sorted(json.load(open(p)), key=lambda r: r["symbols"])
    x = [r["symbols"] for r in rs]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))

    def series(ax, key, label, color):
        ys = [max(r[key], 0.01) for r in rs]
        ax.plot(x, ys, color=color, lw=2, marker="o", ms=4.5, mec="white", mew=1, label=label)
        for xi, yi, r in zip(x, ys, rs):  # estimated points (synthetic-embedding rows) drawn hollow
            if r.get("synthetic_embeddings") and key == "cold_s":
                ax.plot([xi], [yi], "o", ms=6, mfc="white", mec=color, mew=1.5)

    ax = axes[0]
    for key, label, color in (("cold_s", "first index (embeds every symbol)", ORANGE),
                              ("incr_s", "re-index after editing one file", AQUA), ("load_s", "cache load", BLUE)):
        series(ax, key, label, color)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("symbols in repository"); ax.set_ylabel("seconds")
    ax.set_title("Indexing (hollow = estimated)", fontsize=9, color=INK, loc="left")
    for r in (rs[0], rs[-1]):
        ax.annotate(r["repo"].replace("wt_", ""), (r["symbols"], r["cold_s"]), xytext=(0, 7),
                    textcoords="offset points", fontsize=7, color=INK2, ha="center")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.08), fontsize=7, ncol=1)
    ax = axes[1]
    for key, label, color in (("plan_ms", "plan_change end to end", AQUA), ("bm25_scan_ms", "BM25, full scan (v1)", ORANGE),
                              ("bm25_ms", "BM25, inverted index", BLUE)):
        series(ax, key, label, color)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("symbols in repository"); ax.set_ylabel("median ms per query")
    ax.set_title("Query latency", fontsize=9, color=INK, loc="left")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.08), fontsize=7, ncol=1)
    fig.tight_layout()
    save(fig, "fig_v2_scale")


if __name__ == "__main__":
    which = sys.argv[1:] or ["retrieval", "compression", "agent", "scale"]
    for w in which:
        globals()[f"fig_{w}"]()
