"""Panel demo: a judge picks a real commit, the agent fixes it twice, the commit itself is the answer key.

  python demo_panel.py --list                     the 32 study tasks and how they went in the study
  python demo_panel.py werkzeug 20 --plan-only    free: show the plan and whether it found the answer
  python demo_panel.py werkzeug 20                run Claude Code twice: task only, then gated plan + task

The repo is reset to the commit just before the real fix, so the fix does not exist yet. The gold
answer (what the real commit changed) is only printed at the end. One run per condition is a single
sample and agents are not deterministic, so the study's average for the same task is printed beside it.
Needs the clones D:/repo_bench/agent_<repo> (AGENT_ROOT overrides). Claude Haiku 5.5 costs about
$0.01 for the two runs.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
RES = os.path.join(HERE, "results")
ROOT = os.environ.get("AGENT_ROOT", "D:/repo_bench")


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def study_runs(model):
    tag = model.replace("claude-", "").replace("-5-5", "55")
    return [r for p in glob.glob(os.path.join(RES, "v2", f"agent_*_{tag}.json"))
            for r in json.load(open(p, encoding="utf-8")) if r.get("model") == model and not r.get("error")]


def reads(r):
    return sum(r.get("tools", {}).get(t, 0) for t in ("Read", "Grep", "Glob"))


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def list_tasks(model):
    by = {}
    for r in study_runs(model):
        by.setdefault((r["repo"], r["task_idx"]), {}).setdefault(r["condition"], []).append(r)
    print(f"Study tasks ({model}, means): turns and reads baseline -> plan, gold function hit baseline -> plan\n")
    for (repo, i), v in sorted(by.items()):
        b, g = v.get("baseline", []), v.get("gated", [])
        if b and g:
            print(f"{repo:10s}{i:3d}  turns {mean([x['num_turns'] for x in b]):4.1f} -> {mean([x['num_turns'] for x in g]):4.1f}  "
                  f"reads {mean([reads(x) for x in b]):4.1f} -> {mean([reads(x) for x in g]):4.1f}  "
                  f"hit {sum(x['gold_func_hit'] for x in b)}/{len(b)} -> {sum(x['gold_func_hit'] for x in g)}/{len(g)}  "
                  f"{'confident' if g[0].get('plan_confident') else 'low-conf '}  {g[0]['task'][:48]}")


def main():
    model = arg("--model", "claude-haiku-5-5")
    if "--list" in sys.argv:
        list_tasks(model)
        return
    pos = [a for a in sys.argv[1:] if not a.startswith("--") and a != model]
    if len(pos) < 2:
        print(__doc__)
        return
    repo, idx = pos[0], int(pos[1])
    os.environ["AGENT_MODEL"] = model
    os.environ["MAX_BUDGET_USD"] = arg("--budget", "1.0")
    from run_agent import PROMPT, PROMPT_GATED, git, prepare, run_claude, score  # noqa: E402
    from compression import count_tokens  # noqa: E402

    clone = f"{ROOT}/agent_{repo}"
    task = json.load(open(os.path.join(RES, f"tasks_{repo}.json"), encoding="utf-8"))[idx]
    print(f"TASK ({repo}, a real commit): {task['task'].splitlines()[0]}")
    print(f"Repo reset to {task['parent'][:10]}, the commit just before the fix.\n")

    try:
        plan = prepare(clone, task, False, True)
        print(plan["brief"][:1800] + ("\n...(brief continues)" if len(plan["brief"]) > 1800 else ""))
        full = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(clone)
                   if ".git" not in dp for f in fs if f.endswith(".py")) // 4
        print(f"\nPLAN: {count_tokens(plan['brief']):,} tokens (repo .py files: about {full:,}); "
              f"confidence {plan['confidence']} -> {'directive plan' if plan['confident'] else 'LOW: unverified leads only'}")
        if "--plan-only" in sys.argv:
            hits = [g for g in task["functions"] if g.split("::")[-1].split(".")[-1] in plan["brief"]]
            print(f"\nANSWER KEY (what the real commit changed): {task['functions'] or task['files']}")
            print(f"Named in the plan: {hits or 'none'}")
            return

        runs = {}
        for name, prompt in (("task only", PROMPT.format(task=task["task"])),
                             ("with plan", PROMPT_GATED.format(task=task["task"], brief=plan["brief"],
                                                               preamble=plan["preamble"]))):
            prepare(clone, task, False, False)
            print(f"\n=== Claude Code: {name} ...", flush=True)
            r = run_claude(clone, prompt, False)
            if r.get("error"):
                print("ERROR", r["error"][:400])
                return
            r.update(score(clone, task))
            r["diff"] = git(clone, "diff", "--", *[f for f in r["edited_files"] if f.endswith(".py")])
            runs[name] = r
            print(f"    {r['num_turns']} turns, {reads(r)} reads/searches, {r['wall_s']} s, ${r['cost_usd']:.4f}, "
                  f"edited {r['edited_files']}")

        b, w = runs["task only"], runs["with plan"]
        print(f"\n{'':24}{'task only':>12}{'with plan':>12}")
        for label, f in (("turns", lambda r: r["num_turns"]), ("reads/searches", reads),
                         ("wall time (s)", lambda r: r["wall_s"]), ("cost (USD)", lambda r: round(r["cost_usd"], 4)),
                         ("edited gold function", lambda r: "yes" if r["gold_func_hit"] else "no")):
            print(f"{label:24}{f(b)!s:>12}{f(w)!s:>12}")
        print(f"\nANSWER KEY (what the real commit changed): {task['functions'] or task['files']}")

        same = [r for r in study_runs(model) if r["repo"] == repo and r["task_idx"] == idx]
        sb, sg = [r for r in same if r["condition"] == "baseline"], [r for r in same if r["condition"] == "gated"]
        if sb and sg:
            print(f"Study average for this task ({len(sb)} runs each): turns {mean([x['num_turns'] for x in sb]):.1f} -> "
                  f"{mean([x['num_turns'] for x in sg]):.1f}, reads {mean([reads(x) for x in sb]):.1f} -> "
                  f"{mean([reads(x) for x in sg]):.1f}, gold hit {sum(x['gold_func_hit'] for x in sb)}/{len(sb)} -> "
                  f"{sum(x['gold_func_hit'] for x in sg)}/{len(sg)}")
        print("All 32 tasks, paired: turns -25%, reads -34%, input tokens -17% (p<=0.0003); correctness 89->85% (n.s.).")
        if "--diff" in sys.argv:
            print("\n--- edit made with the plan ---\n" + w["diff"][:3000])
    finally:
        git(clone, "checkout", "-q", "-f", task["parent"])
        git(clone, "clean", "-fdxq")


if __name__ == "__main__":
    main()
