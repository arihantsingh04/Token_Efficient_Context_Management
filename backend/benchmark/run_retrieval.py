"""Retrieval benchmark with ground truth (see mine_tasks.py) and ablations.

For every task: check out the parent commit, (re)index it - the content-hash
embedding cache makes this cheap - and run four retrievers on the task text:

  bm25         lexical only                (dense_w=0,   lex_w=1,   expand=False)
  dense        embedding model only        (dense_w=1,   lex_w=0,   expand=False)
  hybrid       fused, no graph             (dense_w=0.6, lex_w=0.4, expand=False)
  hybrid+graph full pipeline: 100-candidate pool + graph corroboration (default)
  hybrid+graph-blend   same pool, original blended graph scoring (ablation)
  v1           the first published configuration (pool 18, blended graph)

Metrics per task and variant (k = 5 and 10 over the ranked symbol list):
  func_recall@k   gold functions found / gold functions
  file_recall@k   gold files found / gold files
  hit@k           1 if any gold function is in the top k
  mrr             1 / rank of the first gold function (0 if none in top 10)
  latency_ms      retrieval time
For the full pipeline we also generate the change plan and measure real
(cl100k) token counts: brief vs. full text of the involved files vs. the whole
repo, plus plan-level recall (edit targets + impacted vs. gold).

Usage: python run_retrieval.py <repo_path> <tasks.json> <out_prefix>
"""
import csv
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tiktoken  # noqa: E402
from engine import RepoEngine  # noqa: E402

ENC = tiktoken.get_encoding("cl100k_base")
# name -> RepoEngine.retrieve keyword arguments. "v1" is the configuration
# published first (18-candidate pool, graph neighbours blended into the score);
# "hybrid+graph" is the current default pipeline (100-candidate pool, graph
# corroboration) and is the one the change plan is built from.
VARIANTS = {"bm25": dict(dense_w=0.0, lex_w=1.0, expand=False),
            "dense": dict(dense_w=1.0, lex_w=0.0, expand=False),
            "hybrid": dict(expand=False),
            "hybrid+graph": dict(expand=True),
            "hybrid+graph-blend": dict(expand=True, graph_mode="blend"),
            "v1": dict(expand=True, graph_mode="blend", pool=18)}
KS = (5, 10)


def ntok(text):
    return len(ENC.encode(text, disallowed_special=()))


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)


def label(engine, nid):
    return engine._label(nid).replace(os.sep, "/")


def metrics(engine, ranked, gold_files, gold_funcs):
    labels = [label(engine, n) for n, _ in ranked[:10]]
    files = [l.split("::")[0] for l in labels]
    out = {}
    for k in KS:
        lk, fk = labels[:k], files[:k]
        out[f"func_recall@{k}"] = (sum(1 for g in gold_funcs if g in lk) / len(gold_funcs)) if gold_funcs else None
        out[f"file_recall@{k}"] = sum(1 for g in gold_files if g in fk) / len(gold_files)
        out[f"hit@{k}"] = int(any(g in lk for g in gold_funcs)) if gold_funcs else None
    rank = next((i + 1 for i, l in enumerate(labels) if l in gold_funcs), None)
    out["mrr"] = (1.0 / rank if rank else 0.0) if gold_funcs else None
    return out


def run(repo, tasks_path, out_prefix):
    tasks = json.load(open(tasks_path, encoding="utf-8"))
    engine = RepoEngine()
    rows = []
    t_start = time.time()
    for i, t in enumerate(tasks):
        try:
            git(repo, "checkout", "-q", "-f", t["parent"])
        except subprocess.CalledProcessError:
            print(f"[{i + 1}/{len(tasks)}] skip: parent {t['parent'][:10]} not in clone", flush=True)
            continue
        t0 = time.time()
        info = engine.index(repo, force=True)
        idx_s = time.time() - t0
        emb = getattr(engine, "last_embed_stats", {})
        base = {"repo": t["repo"], "sha": t["sha"][:10], "task": t["task"].split("\n")[0][:80],
                "n_gold_files": len(t["files"]), "n_gold_funcs": len(t["functions"]),
                "index_s": round(idx_s, 1), "embedded": emb.get("embedded"), "symbols": info["snippets_indexed"]}
        found = {}
        for name, kw in VARIANTS.items():
            t0 = time.time()
            ranked = engine.retrieve(t["task"], top_k=6, **kw)
            ms = (time.time() - t0) * 1000
            m = metrics(engine, ranked, t["files"], t["functions"])
            found[name] = {label(engine, n) for n, _ in ranked[:10]}
            row = {**base, "variant": name, "latency_ms": round(ms, 1), **m}
            if name == "hybrid+graph":
                plan = engine.plan_change(t["task"], top_k=6)
                brief = plan["agent_brief"]
                involved = {x["abs_file"] for x in plan["edit_targets"] + plan["impacted"] + plan["related"]}
                full_files = sum(ntok(open(f, encoding="utf-8", errors="replace").read()) for f in involved)
                repo_tokens = sum(ntok(open(f, encoding="utf-8", errors="replace").read())
                                  for f in engine.file_sizes)
                plan_funcs = {x["file"].replace(os.sep, "/") + "::" + x["symbol"]
                              for x in plan["edit_targets"] + plan["impacted"] if x["symbol"]}
                plan_files = {f.replace(os.sep, "/") for f in plan["files_to_edit"]}
                gf = t["functions"]
                row.update({
                    "brief_tokens": ntok(brief), "full_files_tokens": full_files, "repo_tokens": repo_tokens,
                    "plan_file_recall": sum(1 for g in t["files"] if g in plan_files) / len(t["files"]),
                    "plan_func_recall": (sum(1 for g in gf if g in plan_funcs) / len(gf)) if gf else None,
                    # gold functions whose code (full or skeleton) is in the brief
                    "plan_code_recall": (sum(1 for g in gf if g in {
                        x["file"].replace(os.sep, "/") + "::" + x["symbol"] for x in plan["edit_targets"] + plan["related"]
                        if x.get("level") in ("full", "skeleton")}) / len(gf)) if gf else None,
                    "graph_only_gold": sum(1 for g in gf if g in found["hybrid+graph"] and g not in found["hybrid"]),
                })
            rows.append(row)
        done = i + 1
        write_rows(rows, out_prefix)
        el = time.time() - t_start
        print(f"[{done}/{len(tasks)}] {base['task'][:50]:<50} idx {idx_s:4.1f}s (emb {emb.get('embedded')}) "
              f"| full fr@5={rows[-1]['file_recall@5']:.2f} | eta {el / done * (len(tasks) - done) / 60:.1f} min",
              flush=True)
    write_rows(rows, out_prefix)
    print("wrote", out_prefix + "_rows.csv")


def write_rows(rows, out_prefix):
    with open(out_prefix + "_rows.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}, key=lambda k: (k not in ("repo", "sha", "task", "variant"), k)))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3])
