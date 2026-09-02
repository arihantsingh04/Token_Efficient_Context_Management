"""Paper figures from benchmark/results/*.csv|json (PDF + PNG, IEEE column width).

fig_ablation.pdf   Function-Recall@10 per retriever, one group per repository
fig_tokens.pdf     brief vs. involved-files vs. whole-repo tokens (log scale)
fig_agent.pdf      total input tokens per task, baseline vs. repo-context
"""
import csv
import glob
import json
import os
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
VARIANTS = ["bm25", "dense", "hybrid", "hybrid+graph"]
LABELS = {"bm25": "BM25", "dense": "UniXcoder", "hybrid": "Hybrid", "hybrid+graph": "Hybrid + graph (blend)", "hybrid+graph-append": "Hybrid + graph (append)"}
GREYS = ["#d9d9d9", "#b0b0b0", "#808080", "#4a4a4a", "#111111"]
plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})


def mean(xs):
    xs = [float(x) for x in xs if x not in (None, "", "None")]
    return st.mean(xs) if xs else 0.0


def load_rows():
    rows = []
    for p in glob.glob(os.path.join(RES, "retrieval_*_rows.csv")):
        rows += list(csv.DictReader(open(p, encoding="utf-8")))
    return rows


def fig_ablation(rows):
    repos = sorted({r["repo"] for r in rows}) + ["all"]
    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    w = 0.16
    for i, v in enumerate(VARIANTS):
        ys = [mean(r["func_recall@10"] for r in rows if r["variant"] == v and (repo == "all" or r["repo"] == repo)) * 100
              for repo in repos]
        ax.bar([x + (i - 2) * w for x in range(len(repos))], ys, w, label=LABELS[v], color=GREYS[i])
    ax.set_xticks(range(len(repos)))
    ax.set_xticklabels(repos)
    ax.set_ylabel("Function-Recall@10 (%)")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, ncol=2, fontsize=7, loc="upper left")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(RES, f"fig_ablation.{ext}"), dpi=300)


def fig_tokens(rows):
    g = [r for r in rows if r["variant"] == "hybrid+graph"]
    repos = sorted({r["repo"] for r in g})
    fig, ax = plt.subplots(figsize=(3.5, 2.0))
    w = 0.25
    for i, (key, lab) in enumerate([("brief_tokens", "Agent brief (ours)"), ("full_files_tokens", "Involved files in full"),
                                    ("repo_tokens", "Whole repository")]):
        ys = [mean(r[key] for r in g if r["repo"] == repo) for repo in repos]
        ax.bar([x + (i - 1) * w for x in range(len(repos))], ys, w, label=lab, color=GREYS[3 - i])
    ax.set_yscale("log")
    ax.set_xticks(range(len(repos)))
    ax.set_xticklabels(repos)
    ax.set_ylabel("Tokens (cl100k, log)")
    ax.legend(frameon=False, fontsize=7, loc="upper left", ncol=1)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(RES, f"fig_tokens.{ext}"), dpi=300)


def fig_agent():
    p = os.path.join(RES, "agent_runs.json")
    if not os.path.exists(p):
        return
    runs = [r for r in json.load(open(p, encoding="utf-8")) if not r.get("error")]
    keys = sorted({(r["repo"], r["task_idx"], r["task"]) for r in runs}, key=lambda k: (k[0], k[1]))
    conds = [c for c in ("baseline", "repo-context", "repo-context+prompt") if any(r["condition"] == c for r in runs)]
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    w = 0.8 / len(conds)
    for i, cond in enumerate(conds):
        ys = []
        for repo, idx, _ in keys:
            rr = [r for r in runs if r["repo"] == repo and r["task_idx"] == idx and r["condition"] == cond]
            ys.append(mean((r.get("input_tokens") or 0) + (r.get("cache_read") or 0) + (r.get("cache_creation") or 0)
                           for r in rr) / 1000 if rr else 0)
        xs = [x + (i - (len(conds) - 1) / 2) * w for x in range(len(keys))]
        ax.bar(xs, ys, w, label=cond, color=GREYS[min(1 + i * 2, len(GREYS) - 1)])
        for j, (x, (repo, idx, _)) in enumerate(zip(xs, keys)):
            rr = [r for r in runs if r["repo"] == repo and r["task_idx"] == idx and r["condition"] == cond]
            if rr and any(k.startswith("mcp:") for k in rr[0].get("tools", {})):
                ax.text(x, ys[j] + 20, "*", ha="center", va="bottom", fontsize=7)
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([f"T{i + 1}" for i in range(len(keys))])
    ax.set_ylabel("Total input tokens (k)")
    ax.legend(frameon=False, fontsize=6.5, loc="upper left")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(RES, f"fig_agent.{ext}"), dpi=300)
    with open(os.path.join(RES, "fig_agent_tasks.txt"), "w", encoding="utf-8") as f:
        for i, (repo, idx, task) in enumerate(keys):
            f.write(f"T{i + 1}: {repo} - {task}\n")


if __name__ == "__main__":
    rows = load_rows()
    if rows:
        fig_ablation(rows)
        fig_tokens(rows)
    fig_agent()
    print("figures written to", RES)
