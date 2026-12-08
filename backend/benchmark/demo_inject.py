"""Live demo: the same task, run by Claude Code twice on a throwaway copy of a repo.

  baseline   the agent gets only the task
  with plan  the agent gets the task plus the change plan from plan_change,
             pasted into the prompt (no MCP server, nothing to install)

Prints cost, tokens, turns, tool calls and the files each run edited, side by
side. Runs on a temporary `git worktree`, so the real checkout is never touched.

Usage:
  python demo_inject.py <repo_path> "<task>" [--model claude-haiku-5-5] [--budget 0.6]
Requires: the repo is a git checkout with a clean HEAD to copy; Claude Code logged in.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)
sys.path.insert(0, HERE)


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def git(repo, *a):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    repo, task = os.path.abspath(sys.argv[1]), sys.argv[2]
    os.environ["AGENT_MODEL"] = arg("--model", "claude-haiku-5-5")
    os.environ["MAX_BUDGET_USD"] = arg("--budget", "0.6")
    os.environ["MAX_TURNS"] = arg("--turns", "20")
    from run_agent import run_claude, PROMPT, PROMPT_GATED, MODEL  # noqa: E402
    from engine import RepoEngine  # noqa: E402

    if git(repo, "rev-parse", "--is-inside-work-tree").returncode != 0:
        sys.exit(f"{repo} is not a git repository (the demo copies HEAD into a temporary worktree)")
    wt = os.path.join(tempfile.gettempdir(), "repo-context-demo")
    git(repo, "worktree", "remove", "--force", wt)
    r = git(repo, "worktree", "add", "--detach", wt, "HEAD")
    if r.returncode != 0:
        sys.exit("git worktree add failed: " + r.stderr)
    print(f"working copy: {wt}\nmodel: {MODEL}\n")

    try:
        print("indexing ...", end=" ", flush=True)
        t0 = time.time()
        eng = RepoEngine()
        info = eng.index(wt, force=True)
        print(f"{info['snippets_indexed']} symbols, {time.time() - t0:.1f}s "
              f"({getattr(eng, 'last_embed_stats', {}).get('embedded', '?')} newly embedded)")
        plan = eng.plan_change(task, top_k=6)
        brief = plan["agent_brief"]
        st = plan["token_stats"]
        print(f"plan: {len(plan['edit_targets'])} edit targets in {plan['files_to_edit']}, "
              f"{st['context_tokens']} tokens vs {st['full_files_tokens']} for the files in full\n")

        runs = {}
        for cond, prompt in (("baseline", PROMPT.format(task=task)),
                             ("with plan", PROMPT_GATED.format(task=task, brief=brief, preamble=plan["preamble"]))):
            git(wt, "checkout", "-q", "--", ".")
            git(wt, "clean", "-fdq")
            print(f"=== {cond} ...", flush=True)
            r = run_claude(wt, prompt, ours=False)
            r["edited"] = [l for l in git(wt, "diff", "--name-only").stdout.splitlines() if l.strip()]
            r["diffstat"] = git(wt, "diff", "--stat").stdout.strip().splitlines()[-1:] or [""]
            runs[cond] = r
            print(f"    ${r.get('cost_usd', 0) or 0:.2f}, {r.get('num_turns')} turns, {r.get('wall_s')}s, "
                  f"edited {r['edited']}" + (f"\n    ERROR {r['error'][:200]}" if r.get("error") else ""))

        b, w = runs["baseline"], runs["with plan"]
        tin = lambda r: (r.get("input_tokens") or 0) + (r.get("cache_read") or 0) + (r.get("cache_creation") or 0)
        rg = lambda r: sum(v for k, v in r.get("tools", {}).items() if k in ("Read", "Grep", "Glob"))
        rows = [("cost (USD)", f"{b.get('cost_usd', 0) or 0:.3f}", f"{w.get('cost_usd', 0) or 0:.3f}"),
                ("input tokens (incl. cache)", f"{tin(b):,}", f"{tin(w):,}"),
                ("output tokens", f"{b.get('output_tokens')}", f"{w.get('output_tokens')}"),
                ("turns", f"{b.get('num_turns')}", f"{w.get('num_turns')}"),
                ("Read/Grep/Glob calls", f"{rg(b)}", f"{rg(w)}"),
                ("wall time (s)", f"{b.get('wall_s')}", f"{w.get('wall_s')}")]
        print(f"\n{'':<28}{'baseline':<34}{'with plan':<34}")
        print("-" * 96)
        for k, x, y in rows:
            print(f"{k:<28}{x:<34}{y:<34}")
        print(f"{'files edited (baseline)':<28}{', '.join(b['edited']) or '-'}")
        print(f"{'files edited (with plan)':<28}{', '.join(w['edited']) or '-'}")
        same = set(b["edited"]) == set(w["edited"])
        print(f"{'same files?':<28}{'yes' if same else 'no'}")
        cb, cw = b.get("cost_usd") or 0, w.get("cost_usd") or 0
        if cb and cw:
            print(f"\ncost change with plan: {100 * (cw / cb - 1):+.0f}%   input-token change: {100 * (tin(w) / max(tin(b), 1) - 1):+.0f}%")
        # the paper's own run of this task, if we have one, so live and published numbers sit side by side
        ref = os.path.join(HERE, "results", "agent_runs_small.json")
        if os.path.exists(ref):
            runs_ref = json.load(open(ref, encoding="utf-8"))
            same = [r for r in runs_ref if r.get("model") == MODEL and r.get("task", "").lower() == task.strip().lower()]
            rb = next((r for r in same if r["condition"] == "baseline"), None)
            rw = next((r for r in same if r["condition"] == "inject"), None)
            if rb and rw:
                print(f"paper (same task, same model): baseline ${rb['cost_usd']:.3f} / with plan ${rw['cost_usd']:.3f} "
                      f"({100 * (rw['cost_usd'] / rb['cost_usd'] - 1):+.0f}%), input {tin(rb):,} / {tin(rw):,}, "
                      f"turns {rb['num_turns']} / {rw['num_turns']}")
                print("cost and turn direction should agree; exact tokens vary run to run because the agent is not deterministic.")
        out = os.path.join(HERE, "results", "demo_last.json")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"repo": repo, "task": task, "model": MODEL, "plan_files": plan["files_to_edit"],
                       "plan_tokens": st, "runs": runs}, f, indent=1)
        print(f"\nsaved {out}")
    finally:
        git(repo, "worktree", "remove", "--force", wt)


if __name__ == "__main__":
    main()
