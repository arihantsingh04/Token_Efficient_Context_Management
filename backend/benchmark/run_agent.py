"""End-to-end agent experiment: Claude Code with vs. without repo-context.

For each task (a mined commit) and each condition:
  A  baseline   fresh checkout of the parent commit, no CLAUDE.md, no MCP server
  B  ours       same checkout + build_graph (.repo-context/, CLAUDE.md hook) +
                the repo-context MCP server registered
we run `claude -p <task>` headless with the SAME model, prompt, turn cap and
budget cap, then measure from the stream-json transcript:
  tokens (input, cache read/creation, output), cost, turns, wall time,
  tool calls by name (Read/Grep/Glob vs plan_change/get_symbol...),
and from the resulting git diff:
  edited files, whether a gold file / gold function was edited.

Usage: python run_agent.py <clone_path> <tasks.json> <task_idx,...> <out.json>
Env:   AGENT_MODEL (default claude-opus-5), MAX_BUDGET_USD per run (3.5),
       TOTAL_BUDGET_USD (20), MAX_TURNS (25), CONDITIONS (baseline,repo-context), REPEATS (1)
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)
sys.path.insert(0, HERE)
from mine_tasks import gold_symbols  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-opus-5")
MAX_BUDGET = float(os.environ.get("MAX_BUDGET_USD", "3.5"))
TOTAL_BUDGET = float(os.environ.get("TOTAL_BUDGET_USD", "20"))
MAX_TURNS = os.environ.get("MAX_TURNS", "25")
REPEATS = int(os.environ.get("REPEATS", "1"))  # runs per (task, condition); agents are not deterministic
PY = os.path.join(BACKEND, "venv", "Scripts", "python.exe")
MCP_CFG = os.path.join(HERE, "results", "mcp_repo_context.json")
PROMPT = ("{task}\n\nImplement this change in the repository in the current directory. "
          "Edit the source files directly; do not run shell commands or tests. "
          "Keep the change minimal and stop when it is done.")
PROMPT_TOOL = ("Before reading any file, call the repo-context MCP tool plan_change with this task and "
               "repo_path set to the current directory, then edit the symbols it lists. "
               "Use get_symbol / file_outline instead of reading whole files.\n\n") + PROMPT
PROMPT_INJECT = ("A repository analysis tool produced the change plan below for the task. It lists the files and "
                 "functions to edit with their code and line numbers, the callers that may be affected, and related "
                 "signatures. Trust it: edit the listed symbols directly and only read other files if the plan is "
                 "clearly insufficient.\n\n{brief}\n\n---\n\n") + PROMPT
# v2: confidence-gated plan; {preamble} comes from RepoEngine.injection_preamble
PROMPT_GATED = "{preamble}\n\n{brief}\n\n---\n\n" + PROMPT
# name -> (register MCP server, prompt template, inject plan into prompt)
CONDITIONS = {"baseline": (False, PROMPT, False), "repo-context": (True, PROMPT, False),
              "repo-context+prompt": (True, PROMPT_TOOL, False), "inject": (False, PROMPT_INJECT, True),
              "gated": (False, PROMPT_GATED, True)}


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def prepare(clone, task, ours, inject=False):
    """Reset the clone to the task's parent commit; returns the plan brief when inject is set."""
    git(clone, "checkout", "-q", "-f", task["parent"])
    git(clone, "clean", "-fdxq")
    for p in ("CLAUDE.md",):
        if os.path.exists(os.path.join(clone, p)):
            os.remove(os.path.join(clone, p))
    if inject:
        from engine import RepoEngine
        eng = RepoEngine()
        eng.index(clone, force=True)
        plan = eng.plan_change(task["task"], top_k=6)
        return {"brief": plan["agent_brief"], "preamble": eng.injection_preamble(plan),
                "confident": plan.get("confident"), "confidence": plan.get("confidence")}
    if ours:
        from engine import RepoEngine
        from export import export_graph
        eng = RepoEngine()
        eng.index(clone, force=True)          # warms the on-disk cache the MCP server will load
        export_graph(eng, write_claude_md=True)
        with open(MCP_CFG, "w", encoding="utf-8") as f:
            json.dump({"mcpServers": {"repo-context": {"command": PY,
                                                       "args": [os.path.join(BACKEND, "mcp_server.py")]}}}, f)


def run_claude(clone, prompt, ours):
    cli = os.path.join(os.environ.get("APPDATA", ""), "npm", "node_modules", "@anthropic-ai",
                       "claude-code", "bin", "claude.exe")
    cmd = [cli, "-p", prompt, "--model", MODEL, "--output-format", "stream-json", "--verbose",
           "--max-turns", MAX_TURNS, "--max-budget-usd", str(MAX_BUDGET),
           "--permission-mode", "acceptEdits",
           "--disallowedTools", "Bash", "WebFetch", "WebSearch", "Agent",
           "--strict-mcp-config", "--mcp-config", MCP_CFG if ours else '{"mcpServers":{}}',
           "--setting-sources", "project"]
    if ours:
        # headless runs deny un-approved tool calls, so pre-approve the MCP tools
        cmd += ["--allowedTools"] + [f"mcp__repo-context__{t}" for t in
                                     ("plan_change", "search_code", "get_symbol", "find_references",
                                      "file_outline", "repo_summary", "build_graph", "index_repository")]
    env = {**os.environ, "MCP_TIMEOUT": "180000"}
    t0 = time.time()
    p = subprocess.run(cmd, cwd=clone, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=1500)
    wall = time.time() - t0
    tdir = os.path.join(HERE, "results", "transcripts")
    os.makedirs(tdir, exist_ok=True)
    with open(os.path.join(tdir, f"{int(t0)}_{'ours' if ours else 'base'}.jsonl"), "w", encoding="utf-8") as f:
        f.write(p.stdout)
    tools, result, n_msgs = {}, None, 0
    use_names, errors = {}, []
    for line in p.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant":
            n_msgs += 1
            for blk in ev.get("message", {}).get("content", []):
                if blk.get("type") == "tool_use":
                    name = blk["name"].replace("mcp__repo-context__", "mcp:")
                    tools[name] = tools.get(name, 0) + 1
                    use_names[blk.get("id")] = name
        elif ev.get("type") == "user":
            for blk in ev.get("message", {}).get("content", []) if isinstance(ev.get("message", {}).get("content"), list) else []:
                if blk.get("type") == "tool_result" and blk.get("is_error"):
                    c = blk.get("content")
                    txt = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict))
                    errors.append(f"{use_names.get(blk.get('tool_use_id'), '?')}: {txt[:120]}")
        elif ev.get("type") == "result":
            result = ev
    if result is None:
        return {"error": (p.stderr or p.stdout)[-1500:], "wall_s": wall, "tools": tools}
    denied = sum(1 for e in errors if e.startswith("mcp:"))
    u = result.get("usage", {})
    return {"wall_s": round(wall, 1), "tools": tools, "assistant_msgs": n_msgs,
            "num_turns": result.get("num_turns"), "cost_usd": result.get("total_cost_usd"),
            "input_tokens": u.get("input_tokens"), "cache_read": u.get("cache_read_input_tokens"),
            "cache_creation": u.get("cache_creation_input_tokens"), "output_tokens": u.get("output_tokens"),
            "is_error": result.get("is_error"), "subtype": result.get("subtype"), "mcp_denied": denied, "tool_errors": errors[:10],
            "final_text": (result.get("result") or "")[:600]}


def score(clone, task):
    edited = [f for f in git(clone, "diff", "--name-only").splitlines() if f.strip()]
    hit_funcs = set()
    for f in edited:
        if not f.endswith(".py"):
            continue
        # working-tree diff against the parent commit: old-side hunk ranges
        out = git(clone, "diff", "-U0", "--", f)
        ranges = [(int(m.group(1)), int(m.group(1)) + max(int(m.group(2) or 1), 1) - 1)
                  for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+", out, re.M)]
        if ranges:
            from parser import RepositoryParser
            for q in gold_symbols(RepositoryParser(), clone, task["parent"], f, ranges):
                hit_funcs.add(f"{f}::{q}")
    gold_files = set(task["files"])
    gold_funcs = set(task["functions"])
    src_gold = {f for f in gold_files if not f.startswith("tests/")}
    return {"edited_files": edited,
            "gold_file_hit": int(bool(src_gold & set(edited))),
            "gold_func_hit": int(bool(gold_funcs & hit_funcs)),
            "gold_funcs_edited": sorted(gold_funcs & hit_funcs),
            "extra_files": sorted(set(edited) - gold_files)}


def main():
    clone, tasks_path, idxs, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    tasks = json.load(open(tasks_path, encoding="utf-8"))
    runs = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else []
    spent = sum(r.get("cost_usd") or 0 for r in runs)
    for i in [int(x) for x in idxs.split(",")]:
        task = tasks[i]
        for cond in os.environ.get("CONDITIONS", "baseline,repo-context").split(","):
            ours, prompt, inject = CONDITIONS[cond]
            if sum(1 for r in runs if r["task_idx"] == i and r["condition"] == cond and r["repo"] == task["repo"]
                   and r.get("model") == MODEL) >= REPEATS:
                continue
            if spent >= TOTAL_BUDGET:
                print(f"STOP: total budget {TOTAL_BUDGET} USD reached ({spent:.2f})")
                return
            print(f"\n=== {task['repo']}[{i}] {cond}: {task['task'].splitlines()[0][:70]}", flush=True)
            plan = prepare(clone, task, ours, inject) or {}
            brief = plan.get("brief", "")
            r = run_claude(clone, prompt.format(task=task["task"], brief=brief, preamble=plan.get("preamble", "")),
                           ours)
            r["brief_chars"] = len(brief)
            r["plan_confident"], r["plan_confidence"] = plan.get("confident"), plan.get("confidence")
            r.update(score(clone, task))
            r.update({"repo": task["repo"], "task_idx": i, "condition": cond, "model": MODEL,
                      "task": task["task"].splitlines()[0], "gold_files": task["files"],
                      "gold_functions": task["functions"]})
            runs.append(r)
            spent += r.get("cost_usd") or 0
            with open(out, "w", encoding="utf-8") as f:
                json.dump(runs, f, indent=1)
            print(f"   cost ${r.get('cost_usd', 0) or 0:.2f}  turns {r.get('num_turns')}  wall {r.get('wall_s')}s  "
                  f"in={r.get('input_tokens')} cache_read={r.get('cache_read')} cache_new={r.get('cache_creation')} "
                  f"out={r.get('output_tokens')}\n   tools {r.get('tools')}\n   edited {r.get('edited_files')} "
                  f"file_hit={r.get('gold_file_hit')} func_hit={r.get('gold_func_hit')}"
                  + (f"\n   ERROR {r['error'][:300]}" if r.get("error") else ""), flush=True)
    print(f"\nTotal spent: ${spent:.2f}")


if __name__ == "__main__":
    main()
