# Live demo runbook

Goal of the demo, in one line: *show that a coding agent given our change plan edits the right function
with fewer reads and lower cost than the same agent left to search on its own.*

Total time: about 12 minutes if the index is pre-warmed. Do the prep the day before.

## 0. Prep (do this before the audience arrives)

1. Backend installed and the model downloaded once:
   ```powershell
   cd D:\Context_Aware_Repo_Chat\backend
   venv\Scripts\python.exe -c "from engine import RepoEngine; RepoEngine()"
   ```
2. Pick the demo repository. A 1k to 3k symbol Python project works best (flask, click, or their own).
   Clone it and **index it once** so the embedding cache is warm; the first index of a 2k-symbol repo on CPU
   takes ten minutes, the second takes seconds:
   ```powershell
   venv\Scripts\python.exe -c "from engine import RepoEngine; print(RepoEngine().index(r'D:\repo_bench\flask'))"
   ```
   The embedding cache is shared across paths, so the temporary copy the demo makes later is instant.
3. Register the MCP server with Claude Code once (any directory):
   ```powershell
   claude mcp add repo-context -- D:\Context_Aware_Repo_Chat\backend\venv\Scripts\python.exe D:\Context_Aware_Repo_Chat\backend\mcp_server.py
   ```
4. Pick **two tasks** from the repo's git log that touch one function each and whose message reads like a
   request. Good: "redirect defaults to 303", "preserve declaration order of help option names". Bad: anything
   that touches tests or three files. Rehearse both; keep the one that behaves.
5. Check Claude Code is logged in and that `claude -p "say ok" --model claude-haiku-4-5-20251001` returns.

## 1. The problem (1 minute, talk only)

Agents start from nothing on every prompt. Reading a repository in full costs more tokens than the window
holds; keyword search misses the links between files. Show `docs/figures/fig_tokens.png`: one bar is the
whole repo at 140k tokens, one is the files a task touches at 70k, one is our brief at 3k.

## 2. Build the map (2 minutes)

In a Claude Code session opened inside the demo repo:

```
/repo-context
```
or, if the skill is not installed, type: *build the repo graph with the repo-context tool*.

What to point at:
- `.repo-context/GRAPH_REPORT.md` opened in the editor: clusters, hub symbols, entry points, about 1.5k tokens.
- `CLAUDE.md` got a marked section that tells any future session to read the report and call `plan_change`.
- Open `.repo-context/graph.html` in a browser. It is static, so nothing shakes. Show:
  - the cluster regions (files that import or call each other),
  - type a function name in the search box and press Enter: the map jumps to it,
  - click it: the panel lists callers and callees; click a caller to jump again,
  - tick "files only" for the import-level view, untick "calls between files" to declutter.

## 3. Plan a change (2 minutes)

In the same Claude Code session:

```
Use plan_change for: "<your task>"  (repo_path = this directory) and show me the brief.
```

What to point at in the reply: the *Files to edit* list, the edit target with its line range and code, the
*Impacted* list (callers that break), and the last line: `N tokens vs M if you read the involved files in
full`. Then ask `find_references` on the target function to show impact analysis on its own.

The React UI does the same with a copy button if you prefer a window to a terminal:
```powershell
cd backend && venv\Scripts\python.exe main.py
cd frontend && npm start
```

## 4. The result that matters (5 minutes)

Run the same task twice through Claude Code on a throwaway copy of the repo, once with only the task and
once with the plan pasted into the prompt, and print the comparison:

```powershell
cd D:\Context_Aware_Repo_Chat\backend
venv\Scripts\python.exe benchmark\demo_inject.py D:\repo_bench\flask "redirect defaults to 303" --model claude-haiku-4-5-20251001
```

It takes about a minute per run with Haiku and costs a few cents. Output looks like:

```
                            baseline                          with plan
------------------------------------------------------------------------------------------------
cost (USD)                  0.091                             0.049
input tokens (incl. cache)  387,000                           104,000
turns                       10                                7
Read/Grep/Glob calls        7                                 3
files edited                helpers.py, sansio/app.py         helpers.py, sansio/app.py, tests/test_helpers.py
cost change with plan: -47%   input-token change: -73%
```

Say what the numbers mean: same fix, fewer reads, less than half the cost. Then show the paper's table
(`docs/benchmark_report.html`, section 3b) so they see it was not a lucky run: cost fell 32 to 55% on the
precise tasks for both Haiku and Sonnet.

If they ask about the Opus study, answer straight: a frontier agent offered the plan as a *tool* mostly
ignored it and re-read files anyway, which is why the product now injects the plan instead. That is a
finding, and it is in the paper.

## 5. Questions you will get

- **"Why not just let the agent grep?"** It does, and it costs ten reads and re-reads the context on every
  turn. The plan replaces most of those reads. Show the Read/Grep column.
- **"What if the plan is wrong?"** Then the agent falls back to searching; the plan is 3k tokens, so a miss
  is cheap. Plan-level file recall is 79% on 120 real commits; a miss costs one extra search.
- **"Does it work on my language?"** Paper 1 is Python. The parser already handles 16 languages
  (`backend/languages.py`, `backend/test_languages.py`), which is paper 2.
- **"How long does indexing take?"** Ten minutes for 2k symbols on a CPU the first time, one second after a
  commit thanks to the content-hash cache. Never index live on stage.

## 6. Things that go wrong

- Task too broad -> the plan lists tests and helpers, the agent widens scope, cost goes up. Pick a one-function task.
- Forgot to pre-index -> ten-minute silence. Run step 0.2.
- MCP tool "needs permission" in headless runs -> the demo script does not use MCP, so this only affects
  step 3, where the interactive session will ask you to approve once.
- Repo has uncommitted changes -> the demo copies HEAD, so commit or stash first.
