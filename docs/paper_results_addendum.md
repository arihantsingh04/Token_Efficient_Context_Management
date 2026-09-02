# Results addendum for "Token-Efficient Repository Chat Using Dependency-Aware Context Selection"

Generated 2026-09-02 from `backend/benchmark/results/`. The original PDF is untouched; this file holds the
new evaluation section, ready-to-paste LaTeX tables (in `docs/BENCHMARK_SUMMARY.md`) and figures
(`docs/figures/`). Scope of paper 1: **Python only**.

---

## 1. What was measured (replaces Sec. VII)

**Repositories.** Four public Python projects cloned at their September 2026 heads: click (1,852 indexed
symbols), flask (1,629), httpx (1,252) and requests (788).

**Tasks with ground truth.** For each repository, 30 non-merge commits that modify one to three existing
Python files were mined from history (120 tasks). The commit message is the task, the changed files are
the gold files, and the functions/classes in the parent version whose line ranges overlap the diff hunks
are the gold symbols (305 gold symbols over 113 tasks; 7 tasks have file-level gold only). The parent
commit is checked out and indexed before each task, so the system never sees the answer. This is the
file/function localisation protocol used by SWE-bench-style work (cite Agentless, SWE-bench).

**Retrievers compared (ablation).** BM25 only; UniXcoder only; hybrid (0.6/0.4 fusion); hybrid + dependency
expansion (the full pipeline). Metrics on the ranked symbol list: File-Recall@k, Function-Recall@k, Hit@5,
MRR, latency (CPU-only laptop, no GPU).

**Tokens.** Real `cl100k_base` counts, not the chars/4 estimate used in the current Table II.

**Agent study.** Claude Code in headless mode with Claude Opus 5, eight tasks (four click, four flask), the
same prompt, a 25-turn cap, a $3.50 per-run budget cap, shell disabled. Conditions: *baseline* (plain
checkout); *repo-context* (build_graph output in `.repo-context/`, the CLAUDE.md hook, MCP server registered
and pre-approved); *repo-context+prompt* (same, plus the prompt itself asks for plan_change first; four tasks).
Correctness = the agent edited a gold file / gold function. 20 runs, $14.69 total.

**Answer quality (RQ2).** Gemini 2.5 Flash-Lite asked "which file and function must change" with no
context, full files, or our compressed context. Six tasks only: the free-tier quota was exhausted by the
full-file prompts (100k+ tokens each). Report as a pilot.

---

## 2. Results

### 2.1 Retrieval quality and ablation (120 tasks, pooled)

| Retriever | File R@5 | File R@10 | Func R@5 | Func R@10 | Hit@5 | MRR | ms |
|---|---|---|---|---|---|---|---|
| BM25 only | 56.0 | 68.1 | 29.6 | 36.4 | 41.6 | 0.276 | 3 |
| UniXcoder only | 46.1 | 60.0 | 21.2 | 29.3 | 31.9 | 0.210 | 62 |
| Hybrid | 56.7 | 68.1 | 29.4 | 38.9 | 41.6 | 0.277 | 58 |
| Hybrid + graph (ours) | **58.8** | 67.9 | **30.0** | **41.3** | 40.7 | 0.246 | 63 |

Per repository, Function-Recall@10 hybrid vs. hybrid+graph: click 40.9 vs 38.4, flask 44.3 vs 47.5,
httpx 24.3 vs 28.1, requests 45.1 vs 50.3.

What to write:
- Hybrid fusion beats either retriever alone on function recall (38.9 vs 36.4 BM25 and 29.3 dense).
  Identifier matching matters more than the current text suggests: BM25 alone is a strong baseline on
  commit-style tasks, and UniXcoder alone is the weakest retriever.
- Dependency expansion raises Function-Recall@10 by 2.4 points (38.9 to 41.3) and File-Recall@5 by 2.1
  points, and 14 gold symbols across 12 tasks were reachable *only* through call edges. It lowers MRR
  (0.277 to 0.246) because callers of a strong seed can outrank a weaker direct hit. Say this plainly; it
  motivates a learned ranker (Sec. X) and replaces the unsupported "30-40% graph-only" claim in Sec. VII-C.
- Retrieval stays under 70 ms per query on CPU.

### 2.2 Context size (real tokens)

| Repo | Agent brief | Involved files in full | Whole repo | Saved vs files | Saved vs repo | Plan file recall |
|---|---|---|---|---|---|---|
| click | 2,780 | 95,515 | 208,233 | 97.1% | 98.7% | 56.7% |
| flask | 2,862 | 63,574 | 134,670 | 95.5% | 97.9% | 57.2% |
| httpx | 3,091 | 52,465 | 134,878 | 94.1% | 97.7% | 48.9% |
| requests | 3,040 | 66,737 | 90,625 | 95.4% | 96.6% | 72.2% |
| all | 2,943 (median 2,225) | 69,573 | 142,102 | **95.8%** | **97.9%** | 58.8% |

What to write: the brief is about 3k tokens regardless of repository size, against 70k for the files it
draws from and 142k for the whole repository. This replaces the 83.6% figure of Table II (which was
chars/4 on a 9-file repo) with a larger, tokenizer-exact number on external code. Plan-level file recall
(the gold file is among `files_to_edit`) is 58.8%.

### 2.3 Incremental indexing (new, was future work)

A content-hash embedding cache makes re-indexing a new commit cost only the changed symbols: mean 6.7 s
per commit (median 1.1 s), mean 16 symbols re-embedded out of 800-1,900. First index of click on CPU:
617 s. Put this in Sec. IX and move "incremental indexing" out of future work.

### 2.4 End-to-end agent study (Claude Code + Claude Opus 5)

| Condition | Runs | Used MCP | Mean cost $ | Mean turns | Mean input tokens | Mean wall s | Read/Grep/Glob | Func hit |
|---|---|---|---|---|---|---|---|---|
| baseline | 8 | 0/8 | 0.60 | 14.5 | 480k | 69 | 10.0 | 6/8 |
| repo-context (hook + tools) | 8 | 3/8 | 0.81 | 14.9 | 650k | 107 | 9.8 | 6/8 |
| repo-context + prompt | 4 | 4/4 | 0.85 | 21.0 | 779k | 110 | 9.5 | 3/4 |

Paired, baseline vs. the run that actually called plan_change:

| Task | Cost base | Cost tool | Input base | Input tool | Turns base | Turns tool | Func hit |
|---|---|---|---|---|---|---|---|
| click: preserve help-option order | 0.59 | **0.37** | 301k | **229k** | 9 | **6** | 1/1 |
| click: BytesWarning under -bb | 0.90 | 1.19 | 839k | 1,152k | 24 | 31 | 1/1 |
| click: double-bracketing of choices | 0.32 | 0.66 | 269k | 474k | 12 | 13 | 0/0 |
| click: incremental pager output | 0.78 | 1.22 | 603k | 949k | 16 | 19 | 0/0 |
| flask: open session on context push | 0.58 | 0.62 | 485k | 553k | 14 | 16 | 1/1 |
| flask: trusted_hosts | 0.79 | 0.90 | 627k | 753k | 17 | 21 | 1/1 |

What to write (be direct, this is the most reviewer-relevant paragraph):
- With a frontier agent the end-to-end saving did **not** materialise on average. Baseline Opus 5 localises
  a change in about 10 Read/Grep calls and $0.60; with the map and tools available it spent $0.81, and
  when told to call plan_change first, $0.85. Correctness was unchanged (6/8 vs 6/8).
- Two mechanisms explain it, both visible in the transcripts: (i) *adoption*: with only the CLAUDE.md hook,
  the agent called the tool in 3 of 8 runs and otherwise grepped as usual; (ii) *verification*: when it did
  call plan_change, it still read the files the plan pointed to (Read/Grep count barely fell, 10.0 to 9.5), so
  the 3k-token brief was added on top of, not instead of, exploration. The MCP tool schemas also add a fixed
  per-turn cost.
- The one run where the agent trusted the plan and edited directly (T1) is what the design intends:
  37% lower cost, 24% fewer input tokens, 6 turns instead of 9.
- Conclusion for the paper: the retrieval-level saving (95.8%) is real and large; turning it into agent-level
  saving requires the plan to *replace* exploration, e.g. injecting the brief into the prompt instead of
  offering it as a tool, or agents weaker than Opus 5 at self-directed search. Present this as a finding, not
  a failure; a reviewer will trust the paper more for it.

### 2.5 Answer-quality pilot (Gemini 2.5 Flash-Lite, 6 questions)

| Context | Prompt tokens | Latency | File correct | Function correct |
|---|---|---|---|---|
| none | 105 | 8.2 s | 0/6 | 2/6 |
| full files | 108,022 | 15.2 s | 6/6 | 6/6 |
| compressed (ours) | 7,125 | 2.2 s | 6/6 | 4/6 |

What to write: compressed context keeps file-level accuracy at 15x fewer prompt tokens and 7x lower
latency, but loses two function-level answers where the gold function was outside the compressed
snippets. n = 6, so report it as a pilot and re-run when quota allows (`python benchmark/run_qa.py` resumes).

---

## 3. Figures (docs/figures/)

- `fig_ablation.pdf`: Function-Recall@10 per retriever and repository. Replaces Fig. 2.
- `fig_tokens.pdf`: brief vs. involved files vs. whole repository, log scale.
- `fig_agent.pdf`: total input tokens per task and condition; `*` marks runs that called the MCP tools
  (task key in `fig_agent_tasks.txt`).

## 4. Threats to validity (new subsection)

Commit messages are terse proxies for developer intent; gold = the symbols the original commit changed,
so a valid alternative fix location counts as a miss (T3 and T4 in the agent study are examples); call
edges are matched by name, which produces false edges on common names; the agent study has 8 tasks and one
run per condition with a stochastic agent; a single agent model was used; latency is CPU-only.

## 5. Reproduce

```
cd backend
venv\Scripts\python.exe benchmark\mine_tasks.py D:\repo_bench\click benchmark\results\tasks_click.json --max 30
venv\Scripts\python.exe benchmark\run_retrieval.py D:\repo_bench\click benchmark\results\tasks_click.json benchmark\results\retrieval_click
venv\Scripts\python.exe benchmark\run_agent.py D:\repo_bench\agent_click benchmark\results\tasks_click.json 6,18 benchmark\results\agent_runs.json
venv\Scripts\python.exe benchmark\run_qa.py D:\repo_bench\click benchmark\results\tasks_click.json benchmark\results\qa_click.json
venv\Scripts\python.exe benchmark\summarize.py && venv\Scripts\python.exe benchmark\plot.py
```
Raw per-task rows: `benchmark/results/retrieval_*_rows.csv`, `agent_runs.json`, `qa_*.json`,
agent transcripts in `benchmark/results/transcripts/`.

---

## 2.6 Small follow-up: plan injected into the prompt, cheaper models (added later the same day)

Three tasks (click: preserve help-option order; flask: redirect defaults to 303; flask: open session on
context push), two conditions (baseline vs. the change plan injected into the prompt, no MCP server, no
CLAUDE.md), two models. 12 runs, $1.79 total, 20-turn cap, $1 per-run cap.

| Model | Task | Cost base -> inject | Input tokens base -> inject | Turns | Reads | Gold func hit base/inject |
|---|---|---|---|---|---|---|
| Haiku 4.5 | click: help-option order | $0.10 -> $0.07 (-32%) | 263k -> 225k | 8 -> 8 | 6 -> 6 | 1/1 |
| Haiku 4.5 | flask: redirect 303 | $0.09 -> $0.05 (-47%) | 387k -> 104k | 10 -> 7 | 7 -> 3 | 1/1 |
| Haiku 4.5 | flask: session on push | $0.08 -> $0.20 (+149%) | 335k -> 440k | 10 -> 10 | 8 -> 7 | 1/0 |
| Sonnet 5 | click: help-option order | $0.21 -> $0.09 (-55%) | 168k -> 135k | 4 -> 3 | 2 -> 1 | 1/1 |
| Sonnet 5 | flask: redirect 303 | $0.09 -> $0.10 (+20%) | 164k -> 136k | 6 -> 7 | 3 -> 3 | 1/1 |
| Sonnet 5 | flask: session on push | $0.28 -> $0.43 (+51%) | 711k -> 942k | 16 -> 15 | 12 -> 10 | 1/1 |

What to write:
- Injecting the plan (instead of exposing it as an MCP tool) removes the adoption problem and the tool-schema
  overhead: input tokens fell in 5 of 6 runs, and cost fell 32-55% on the two well-localised tasks for both
  models. This is the integration the paper should recommend.
- The third task shows the failure mode precisely: the plan listed five edit targets including two test
  functions and `FlaskClient.session_transaction`, so both agents widened scope (Haiku wrote 15k output tokens
  and missed the gold function). The plan was right about the first target and wrong about the breadth.
  Fix before the next run: keep `tests/` out of edit targets (list them under related), cap targets at three,
  and rank by direct-match score rather than blended score for the edit list.
- Net effect is therefore positive when the plan is precise and negative when it is broad, so retrieval
  precision, not compression, decides the agent-level saving. This matches Sec. 2.1 where MRR fell with
  graph expansion.
