# Live demo runbook (judge panel)

**The claim to demonstrate, in one line:** given our plan in its prompt, a coding agent does the same job with
about a quarter fewer turns and a third fewer file reads. It does not get reliably cheaper, and it sometimes
goes to the wrong place faster.

**Why a judge can trust it:** the judge picks the task, the task is a real commit, the repo is reset to just
before that commit, and the real commit is the answer key.

Total: about 10 minutes. Commands assume PowerShell in `D:\Context_Aware_Repo_Chat\backend`.

In every new PowerShell window, first run `$env:HF_HOME = "D:\hf_cache"`. The UniXcoder model is cached
there (the C: cache was cleared), and without this the first query downloads about 480 MB again.

## 0. Prep (the day before)

Run each of these and check the output. All of them were rehearsed on this machine.

```powershell
$env:HF_HUB_OFFLINE = "1"                        # model is cached; do not depend on venue Wi-Fi for it
venv\Scripts\python.exe test_engine.py           # expect 4 "ok" lines (can take a few minutes; time it now)
venv\Scripts\python.exe test_languages.py        # expect "OK: ... verified for all languages"
venv\Scripts\python.exe benchmark\demo_panel.py werkzeug 20 --plan-only   # warms the index
claude -p "say ok" --model claude-haiku-5-5      # Claude Code logged in
```

- Have open in tabs: `docs/figures/fig_v2_compression.png`, `fig_v2_agent.png`, `fig_v2_scale.png`, the paper PDF.
- Keep `docs/demo_rehearsal.txt` ready. It is the recorded output of the live demo, for use if the internet
  fails. Say that it is a recording.
- Close heavy apps. Three or more indexers next to each other crashed this 16 GB laptop.
- **Never index a new repo live.** A first index takes minutes on CPU.

## 1. The problem (1 min, talk)

Agents start every prompt from nothing, so they spend most of their tokens finding code. Our earlier version
turned a task into a compact plan, but: compression had no budget, it was only tested on repos we built it on,
and an agent given the plan as a tool ignored it.

## 2. A judge picks a task (1 min)

```powershell
venv\Scripts\python.exe benchmark\demo_panel.py --list
```
Shows all 32 study tasks with how each went, including the bad ones. Ask a judge for a repo and a number.
Tasks from werkzeug or starlette are best, because those repos were never used for tuning.

## 3. The plan, free and instant (2 min)

```powershell
venv\Scripts\python.exe benchmark\demo_panel.py werkzeug 20 --plan-only
```
Point at: the files and functions to edit with line numbers, callers that may break, the token count against
the repo size, the confidence value, and at the end the answer key next to what the plan named.

## 4. The agent, live (3 min, about 1 cent)

```powershell
venv\Scripts\python.exe benchmark\demo_panel.py werkzeug 20 --diff
```
Runs Claude Code twice, about a minute each. Rehearsal result:

| | task only | with plan |
|---|---|---|
| turns | 18 | 13 |
| reads/searches | 9 | 6 |
| wall time | 55.7 s | 40.8 s |
| cost | $0.0186 | $0.0108 |
| edited gold function | yes | yes |

**Say this every time:** one run is one sample, and agents are not deterministic. The script prints the study
average for this task and the paired result over all 32 tasks. Those are the numbers to rely on.

## 5. Show the failure yourself (1 min, about 1 cent)

```powershell
venv\Scripts\python.exe benchmark\demo_panel.py werkzeug 6
```
In rehearsal the plan run was faster and **edited the wrong file**, while the baseline got it right (study: 3 of
3 vs 0 of 3). Showing this before anyone asks is the strongest moment of the demo: it is why the plan carries a
confidence score, and why that score is not a full fix.

## 6. The product and the engineering (2 min)

```powershell
venv\Scripts\python.exe test_engine.py
```
Each `ok` line is a claim from the paper: BM25 identical after the speedup, 400 of 400 vectors kept under 4
concurrent writers (the old code kept 40), import index identical to a full scan, packer never over budget.

UI, in two terminals:
```powershell
venv\Scripts\python.exe main.py
cd ..\frontend; npm start
```
Build Index on `D:\repo_bench\wt_flask` (cached, under a second), switch to plan mode, type
`redirect defaults to 303`, and show the confidence badge and the targets.

## 7. Questions you will get

| Question | Honest answer |
|---|---|
| Is it effective? | At reducing agent work, yes: significant on two models and on held-out repos. At compressing context, yes. At saving money, not reliably. |
| What was your "sure-shot" improvement? | Raising the candidate pool from 18 to 100. It was significant on our 4 development repos and **did not hold** on held-out repos (MRR 0.427 to 0.433, n.s.). That taught us to hold repos out. |
| Why are costs flat if tokens fall 17%? | Most input tokens are cheap cache reads. The plan is new text billed at the cache-write rate. |
| Does fewer reads mean less careful? | Possibly. Correctness dipped (89 to 85%, 97 to 88%), not significantly, and n = 32 cannot rule out a real small loss. |
| How do you define correct? | The diff touched a function the real commit changed. Tests were not run, so valid alternative fixes count as misses and wrong fixes in the right function count as hits. |
| Did you run Opus 5.5 or the frontier model on this? | No. The tool study was Opus 5 with the old plan; the prompt study was Haiku and Sonnet 5.5 with the new plan. They are not a controlled comparison. |
| Is the 3.2 hours for django measured? | Estimated from per-symbol cost on the other repos. Django's other numbers are measured, using placeholder vectors. |
| Does the plan stay under budget? | The packed code does. Caller and file lists come on top: 43% of plans passed 2,500 tokens, largest 3,254. |
| Did you cherry-pick the demo task? | Werkzeug 20 is one of the strongest, so let them choose instead. `--list` shows every task. |

## 8. Things that go wrong

- No internet or Claude down: use `--plan-only` (works offline), `test_engine.py`, and `docs/demo_rehearsal.txt`.
- A live run goes the other way: that happens. Point at the study average the script prints and move on.
- Hugging Face error on start: set `$env:HF_HUB_OFFLINE = "1"`.
