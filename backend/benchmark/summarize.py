"""Aggregate benchmark outputs into Markdown + LaTeX tables for the paper.

Reads benchmark/results/retrieval_*_rows.csv, agent_runs.json, qa_*.json
and writes benchmark/results/SUMMARY.md (tables in both formats).
"""
import csv
import glob
import json
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
VARIANTS = ["bm25", "dense", "hybrid", "hybrid+graph"]


def fnum(x, d=1):
    return "-" if x is None else f"{x:.{d}f}"


def mean(xs):
    xs = [float(x) for x in xs if x not in (None, "", "None")]
    return st.mean(xs) if xs else None


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def tex_table(header, rows, caption, label):
    cols = "l" + "r" * (len(header) - 1)
    body = " \\\\\n".join(" & ".join(str(c) for c in r) for r in rows)
    return (f"\\begin{{table}}[t]\n\\caption{{{caption}}}\n\\label{{{label}}}\n\\centering\n"
            f"\\begin{{tabular}}{{{cols}}}\n\\hline\n" + " & ".join(header) + " \\\\\n\\hline\n"
            + body + " \\\\\n\\hline\n\\end{tabular}\n\\end{table}")


def retrieval():
    rows = []
    for p in glob.glob(os.path.join(RES, "retrieval_*_rows.csv")):
        rows += list(csv.DictReader(open(p, encoding="utf-8")))
    if not rows:
        return "", ""
    repos = sorted({r["repo"] for r in rows})
    n_tasks = len({(r["repo"], r["sha"]) for r in rows})
    md, tex = [f"### Retrieval localisation ({n_tasks} tasks from {', '.join(repos)})\n"], []

    # Ablation table (all repos pooled)
    header = ["Retriever", "File R@5", "File R@10", "Func R@5", "Func R@10", "Hit@5", "MRR", "ms"]
    tab = []
    for v in VARIANTS:
        vr = [r for r in rows if r["variant"] == v]
        tab.append([v, fnum(mean(r["file_recall@5"] for r in vr) * 100), fnum(mean(r["file_recall@10"] for r in vr) * 100),
                    fnum(mean(r["func_recall@5"] for r in vr) * 100), fnum(mean(r["func_recall@10"] for r in vr) * 100),
                    fnum(mean(r["hit@5"] for r in vr) * 100), fnum(mean(r["mrr"] for r in vr), 3),
                    fnum(mean(r["latency_ms"] for r in vr), 0)])
    md += ["**Ablation (pooled). Recall and Hit in %.**\n", md_table(header, tab), ""]
    tex.append(tex_table(header, tab, "Retrieval ablation on %d commit-derived tasks (recall and hit rate in \\%%)." % n_tasks,
                         "tab:ablation"))

    # Per-repo, full pipeline vs hybrid
    header = ["Repo", "Tasks", "Symbols", "File R@10 hybrid", "File R@10 +graph", "Func R@10 hybrid", "Func R@10 +graph", "MRR +graph"]
    tab = []
    for repo in repos:
        rr = [r for r in rows if r["repo"] == repo]
        h = [r for r in rr if r["variant"] == "hybrid"]
        g = [r for r in rr if r["variant"] == "hybrid+graph"]
        tab.append([repo, len(g), fnum(mean(r["symbols"] for r in g), 0),
                    fnum(mean(r["file_recall@10"] for r in h) * 100), fnum(mean(r["file_recall@10"] for r in g) * 100),
                    fnum(mean(r["func_recall@10"] for r in h) * 100), fnum(mean(r["func_recall@10"] for r in g) * 100),
                    fnum(mean(r["mrr"] for r in g), 3)])
    md += ["**Per repository (hybrid vs. hybrid+graph).**\n", md_table(header, tab), ""]
    tex.append(tex_table(header, tab, "Per-repository localisation, hybrid retrieval with and without graph expansion.", "tab:perrepo"))

    # Token table (full pipeline rows)
    g = [r for r in rows if r["variant"] == "hybrid+graph"]
    header = ["Repo", "Brief tokens", "Involved files tokens", "Whole repo tokens", "Saved vs files", "Saved vs repo", "Plan file recall", "Graph-only gold"]
    tab = []
    for repo in repos + ["all"]:
        rr = g if repo == "all" else [r for r in g if r["repo"] == repo]
        b, f, w = mean(r["brief_tokens"] for r in rr), mean(r["full_files_tokens"] for r in rr), mean(r["repo_tokens"] for r in rr)
        tab.append([repo, fnum(b, 0), fnum(f, 0), fnum(w, 0), fnum(100 * (1 - b / f)) + "%", fnum(100 * (1 - b / w)) + "%",
                    fnum(mean(r["plan_file_recall"] for r in rr) * 100) + "%",
                    fnum(sum(float(r["graph_only_gold"] or 0) for r in rr), 0)])
    md += ["**Change-plan size (real cl100k tokens) and plan-level recall.**\n", md_table(header, tab), ""]
    tex.append(tex_table(header, tab, "Agent brief size vs. full files (cl100k tokens).", "tab:tokens"))
    idx = [float(r["index_s"]) for r in g]
    emb = [float(r["embedded"] or 0) for r in g]
    md.append(f"Re-index per commit: mean {st.mean(idx):.1f} s (median {st.median(idx):.1f} s), "
              f"mean {st.mean(emb):.0f} symbols re-embedded thanks to the content-hash cache.\n")
    return "\n".join(md), "\n\n".join(tex)


def agent():
    p = os.path.join(RES, "agent_runs.json")
    if not os.path.exists(p):
        return "", ""
    runs = json.load(open(p, encoding="utf-8"))
    if not runs:
        return "", ""
    md = [f"### Agent experiment (Claude Code, model {runs[0].get('model')}, {len(runs)} runs)\n"]
    header = ["Task", "Condition", "Cost $", "Turns", "Input tok", "Cache read", "Cache new", "Out tok", "Wall s", "Read/Grep/Glob", "MCP calls", "File hit", "Func hit"]
    tab = []
    for r in runs:
        t = r.get("tools", {})
        rg = sum(v for k, v in t.items() if k in ("Read", "Grep", "Glob"))
        mc = sum(v for k, v in t.items() if k.startswith("mcp:"))
        tab.append([f"{r['repo']}: {r['task'][:38]}", r["condition"], fnum(r.get("cost_usd"), 2), r.get("num_turns"),
                    r.get("input_tokens"), r.get("cache_read"), r.get("cache_creation"), r.get("output_tokens"),
                    fnum(r.get("wall_s"), 0), rg, mc, r.get("gold_file_hit"), r.get("gold_func_hit")])
    md += [md_table(header, tab), ""]
    header = ["Condition", "Runs", "Used MCP", "Mean cost $", "Mean turns", "Mean total input tok", "Mean out tok", "Mean wall s", "Mean Read/Grep/Glob", "File hit", "Func hit"]
    tab = []
    for cond in ("baseline", "repo-context", "repo-context+prompt"):
        rr = [r for r in runs if r["condition"] == cond and not r.get("error")]
        if not rr:
            continue
        tot_in = [(r.get("input_tokens") or 0) + (r.get("cache_read") or 0) + (r.get("cache_creation") or 0) for r in rr]
        rg = [sum(v for k, v in r.get("tools", {}).items() if k in ("Read", "Grep", "Glob")) for r in rr]
        used = sum(1 for r in rr if any(k.startswith("mcp:") for k in r.get("tools", {})))
        tab.append([cond, len(rr), f"{used}/{len(rr)}", fnum(mean(r.get("cost_usd") for r in rr), 2), fnum(mean(r.get("num_turns") for r in rr)),
                    fnum(mean(tot_in), 0), fnum(mean(r.get("output_tokens") for r in rr), 0), fnum(mean(r.get("wall_s") for r in rr), 0),
                    fnum(mean(rg)), f"{sum(r['gold_file_hit'] for r in rr)}/{len(rr)}", f"{sum(r['gold_func_hit'] for r in rr)}/{len(rr)}"])
    md += ["**Means per condition.**\n", md_table(header, tab), ""]
    tex = tex_table(header, tab, "Claude Code (Opus 5) with and without repo-context, same tasks, prompt, turn and budget caps.", "tab:agent")
    # paired view: baseline vs. the run in which the agent actually used the MCP tools
    tin = lambda r: (r.get("input_tokens") or 0) + (r.get("cache_read") or 0) + (r.get("cache_creation") or 0)
    pairs = []
    for key in sorted({(r["repo"], r["task_idx"]) for r in runs}):
        base = next((r for r in runs if (r["repo"], r["task_idx"]) == key and r["condition"] == "baseline"), None)
        used = [r for r in runs if (r["repo"], r["task_idx"]) == key and r["condition"] != "baseline"
                and any(k.startswith("mcp:") for k in r.get("tools", {}))]
        if base and used:
            u = min(used, key=lambda r: r.get("cost_usd") or 9)
            pairs.append([f"{key[0]}: {base['task'][:34]}", u["condition"], fnum(base.get("cost_usd"), 2),
                          fnum(u.get("cost_usd"), 2), tin(base), tin(u), base.get("num_turns"), u.get("num_turns"),
                          f"{base['gold_func_hit']}/{u['gold_func_hit']}"])
    if pairs:
        header2 = ["Task", "Tool run", "Cost base", "Cost tool", "Input base", "Input tool", "Turns base",
                   "Turns tool", "Func hit base/tool"]
        md += ["**Paired: baseline vs. the cheapest run that actually called the MCP tools.**\n",
               md_table(header2, pairs), ""]
        tex += "\n\n" + tex_table(header2, pairs, "Paired comparison per task: baseline vs. a run that used plan\\_change.",
                                  "tab:agentpairs")
    return "\n".join(md), tex


def qa():
    rows = []
    for p in glob.glob(os.path.join(RES, "qa_*.json")):
        rows += json.load(open(p, encoding="utf-8"))
    if not rows:
        return "", ""
    n = len({r["sha"] for r in rows})
    md = [f"### Answer quality with {os.environ.get('LLM_MODEL', 'Gemini 2.5 Flash-Lite')} ({n} questions)\n"]
    header = ["Context", "Prompt tokens", "Latency s", "File correct", "Function correct"]
    tab = []
    for cond in ("none", "full-files", "compressed"):
        rr = [r for r in rows if r["condition"] == cond]
        if not rr:
            continue
        fc = [r["func_correct"] for r in rr if r["func_correct"] is not None]
        tab.append([cond, fnum(mean(r["prompt_tokens"] for r in rr), 0), fnum(mean(r["latency_s"] for r in rr), 2),
                    fnum(mean(r["file_correct"] for r in rr) * 100) + "%", fnum(mean(fc) * 100) + "%" if fc else "-"])
    md += [md_table(header, tab), ""]
    return "\n".join(md), tex_table(header, tab, "Localisation answers by an LLM under three context conditions.", "tab:qa")


def main():
    parts, tex = [], []
    for fn in (retrieval, agent, qa):
        m, t = fn()
        if m:
            parts.append(m)
        if t:
            tex.append(t)
    out = "# Benchmark summary\n\n" + "\n\n".join(parts) + "\n\n## LaTeX\n\n```latex\n" + "\n\n".join(tex) + "\n```\n"
    with open(os.path.join(RES, "SUMMARY.md"), "w", encoding="utf-8") as f:
        f.write(out)
    print(out)


if __name__ == "__main__":
    main()
