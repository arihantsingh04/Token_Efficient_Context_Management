# Project goals: status and evidence (7th and 8th semester)

Status as of 2026-10-27. Each goal links to the code that implements it and the measurement that shows it
works. Detailed numbers are in [v2_results.md](v2_results.md) (current) and
[paper_results_addendum.md](paper_results_addendum.md) (v1).

| Semester | Goal | Status | Evidence |
|---|---|---|---|
| 7th | Intelligent Repository Representation | **Met** | §1 |
| 7th | AI-Based Context Retrieval | **Met** (with an honest limit) | §2 |
| 7th | Repository Chat System Prototype | **Met** | §3 |
| 8th | Adaptive Context Compression | **Met** | §4 |
| 8th | Performance Evaluation and Comparative Analysis | **Met** | §5 |
| 8th | Framework Optimization and Scalability | **Met** | §6 |

---

## 1. Intelligent Repository Representation (7th)

- **What it is.** Tree-sitter parses each file into functions and classes, with qualified names,
  signatures, docstrings, line ranges, imports and call sites. This is done by one rule set per language
  for 16 languages ([backend/parser.py](../backend/parser.py), [backend/languages.py](../backend/languages.py)).
  The results go into a NetworkX dependency graph with `contains`, `imports` and `calls` edges, and
  imports are resolved to files inside the repo ([backend/graph.py](../backend/graph.py)).
- **Persistent map.** For a repository, the system exports `GRAPH_REPORT.md` (clusters, hub symbols),
  `graph.json` and an interactive `graph.html` ([backend/export.py](../backend/export.py)).
- **Evidence.** [backend/test_languages.py](../backend/test_languages.py) verifies definitions, import
  edges and call edges for all 16 languages. It passes: 35 files, 92 nodes, 102 edges. On the benchmark,
  gold functions that only the call graph could surface were found in 12 tasks (v1).

## 2. AI-Based Context Retrieval (7th)

- **What it is.** Hybrid retrieval combines a code-embedding model (UniXcoder by default, or
  jina-code-embeddings-0.5b) with BM25 over split identifiers. The graph is used as corroboration, and
  `plan_change` turns a task into files and functions to edit, impacted callers and related code
  ([backend/engine.py](../backend/engine.py)).
- **Evidence.** On 120 development tasks with ground truth from commit history:
  - File Recall@10: 67.9% (v1) → 75.6% (v2)
  - MRR: 0.246 → 0.338 (p = 0.0001)
  - each retriever alone is weaker: embeddings Func R@10 29.3%, BM25 36.4%, hybrid 43.4%
- **Honest limit.** On 60 held-out tasks (werkzeug, starlette), the v2 ranking changes did not improve on
  v1 (MRR 0.427 → 0.435, n.s.). The v2 ranking gain is specific to the development repos.
- **The change that does transfer: a stronger code embedder.** Switching to jina-code-embeddings-0.5b,
  with nothing re-tuned, makes held-out retrieval better on all six metrics: File R@10 80.3%, Func R@10
  49.3% vs 42.7%, MRR 0.478 vs 0.435. The Func R@10 bootstrap CI excludes 0, though the per-metric tests
  are not significant at n = 60. It is available via `EMBED_MODEL`. The cost is about 5× slower first
  indexing on CPU. See [v2_results.md §2](v2_results.md).

## 3. Repository Chat System Prototype (7th)

- **What it is.** Three interfaces:
  - a FastAPI backend with `/build_index`, `/plan`, `/retrieve`, `/chat` (an LLM answer grounded in the
    compressed context), `/symbol`, `/references`, `/outline` and `/graph_html`
    ([backend/main.py](../backend/main.py));
  - a React UI with chat, plan view, confidence badge and graph ([frontend/src/App.js](../frontend/src/App.js));
  - an MCP server with 8 tools for coding agents ([backend/mcp_server.py](../backend/mcp_server.py)),
    plus a Claude Code hook that injects the plan automatically
    ([integrations/claude-code/hooks/plan_hook.py](../integrations/claude-code/hooks/plan_hook.py)).
- **Evidence.**
  - An end-to-end API check on flask (cache load 0.18 s) returned a plan of 2,394 tokens instead of
    88,897 (97.3% fewer), with the correct target first.
  - The React build compiles with zero warnings.
  - The hook was run against the live backend and injected the gated plan.

## 4. Adaptive Context Compression (8th)

- **What it is.** [backend/compression.py](../backend/compression.py) adapts context to a token budget.
  Each candidate symbol is shown as full code, a query-focused skeleton, a signature line, or not at all.
  The choice is a knapsack over value per token, where value is a measured prior on how likely each rank
  is to be needed and cost is the real token count. The top candidates always keep a pointer. It is used
  by `plan_change(token_budget=...)` and by Q&A (`compress_context(budget=...)`).
- **Evidence** ([v2_results.md §3](v2_results.md)). At the same 2,000-token budget, against
  "full code until the budget is full":
  - **held-out:** **+15.0 points** of the needed symbols reach the model (better on 16 tasks, worse on
    0, p = 0.0004), with the same full-code coverage;
  - **development:** **+16.6 points** (31 better / 0 worse).
- **Adaptivity.** The packed code always fits its budget (tested); caller and file lists come on top, so 43%
  of whole plans pass the 2,500-token target, by at most 30%. v2 briefs average 2,385 tokens (dev) and 2,057
  (held-out), against 2,943 for the fixed v1 rule.
- **Tuning.** Parameters were tuned leave-one-repo-out and frozen before the held-out repos were scored.

## 5. Performance Evaluation and Comparative Analysis (8th)

- **Benchmark.** 180 tasks mined from 6 repositories, where each commit is the answer key for its own
  message. 120 are development tasks and 60 are held-out tasks, scored once with frozen settings.
- **Comparisons.**
  - BM25 vs embeddings vs hybrid vs hybrid + graph (two graph modes), v1 vs v2;
  - two embedding models;
  - three compression strategies at seven budgets;
  - agent baseline vs plan as a tool vs plan in the prompt (directive vs confidence-gated), on three
    models (Opus 5 in v1; Haiku 5.5 and Sonnet 5.5 in v2).
- **Statistics.** Paired bootstrap 95% CIs and Wilcoxon signed-rank tests. Negative and null results are
  reported, not dropped.
- **Headline agent result** (32 tasks, half of them held-out). Plan in the prompt vs baseline:

  | Metric | Haiku 5.5 | Sonnet 5.5 |
  |---|---|---|
  | turns | −25% | −27% |
  | file reads | −34% | −43% |
  | input tokens | −17% | −17% |
  | wall time | −16% | −23% |

  All of these have p ≤ 0.004. Cost changes little (−10% / +5%), and correctness shows no significant
  change.

## 6. Framework Optimization and Scalability (8th)

- **Optimisations.**
  - an inverted-index BM25, with results identical to the full scan (tested);
  - O(1) BM25 inserts (previously quadratic);
  - a content-hash embedding cache shared across clones and worktrees;
  - incremental re-indexing (about 1 s per commit on the benchmark repos);
  - a cross-process lock and atomic merge for the shared cache (the old code lost 360 of 400 vectors
    under 4 concurrent writers; the new code keeps all 400, tested);
  - deterministic ranking;
  - a segment-suffix index for import resolution: identical edges on all 29,483 django imports, 14.5 s
    → 0.37 s (39×), and 36% faster re-indexing of django (43.7 → 27.9 s).
- **Scalability** ([v2_results.md §6](v2_results.md), `figures/fig_v2_scale.png`). Measured on 7
  repositories from 770 to **45,073 symbols** (django):
  - `plan_change` latency goes from 31 to 98 ms;
  - restarting from the cache takes ≤ 3.8 s;
  - peak memory goes from 1.2 to 1.5 GB;
  - re-indexing after a one-file edit takes 1–2 s on the benchmark repos and 28 s on django.
- **Honest limit.** The first index is bound by CPU embedding: about 4 min per 1,000 symbols with
  UniXcoder, so django's first index is estimated at about 3.2 h. That measurement used synthetic vectors
  and is marked as estimated. The next steps are a GPU or a smaller model, plus a per-file parse cache.
