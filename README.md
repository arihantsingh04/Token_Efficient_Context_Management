# Token Efficient Context Management

**Dependency-aware context selection for token-efficient coding agents.** Companion code for the paper *Token-Efficient Repository Chat Using Dependency-Aware Context Selection*. Index a repository once, then turn a plain-English task into a *change plan*: the exact files, functions and line ranges to edit, the callers that will break, and the related signatures, in about 2,000-2,500 tokens instead of the 70,000-100,000 an agent would read otherwise.

Built for Claude Code, Cursor, Windsurf and any other MCP-compatible agent. Also usable as a plain Python library, an HTTP API, or a React UI.

> **Just want to see it?** On Windows, double-click [`START_DEMO.bat`](START_DEMO.bat). It installs what it needs the first time, starts the app and opens it in your browser, with one-click demo repositories and sample tasks. Each plan comes with an animated **Context X-ray**: the pipeline stages, a token meter from whole repository down to the brief, and a "blast radius" graph of the code to edit and the callers that may break. A step-by-step guide with no code is in [HOW_TO_DEMO.md](HOW_TO_DEMO.md).

```
"redirect defaults to 303"
        │
        ▼
hybrid retrieval        UniXcoder embeddings + BM25 over split identifiers
        ▼
dependency expansion    tree-sitter AST → NetworkX graph (contains / imports / calls)
        ▼
change plan             files_to_edit:  src/flask/helpers.py, src/flask/sansio/app.py
                        edit_targets:   helpers.py::redirect L237-270 (full code)
                        impacted:       app.py::Flask.redirect calls redirect
                        related:        signatures only
        ▼
agent brief             ~2.3k tokens vs ~97k for the files in full
```

## Measured results

Evaluated on tasks mined from commit history, where each commit is the answer key for its own message: 120 development tasks (click, flask, httpx, requests) and 60 **held-out** tasks (werkzeug, starlette) scored once, after every setting was frozen. Full method, tables and figures: [docs/v2_results.md](docs/v2_results.md) (current) and [docs/paper_results_addendum.md](docs/paper_results_addendum.md) (v1).

| What | Result |
|---|---|
| Claude Code with the plan in the prompt vs. without (32 tasks, 16 of them held-out) | turns −25% (Haiku 5.5) / −27% (Sonnet 5.5), file reads −34% / −43%, input tokens −17% / −17%, wall time −16% / −23%; all p ≤ 0.004 |
| Same, dollar cost and correctness | cost −10% (Haiku) / +5% (Sonnet, n.s.); gold function edited 89→85% / 97→88% (n.s.) |
| Adaptive compression vs. top-k full code, same 2,000-token budget, held-out | +15.0 pts of the needed symbols shown (better on 16 tasks, worse on 0, p = 0.0004), same full-code coverage |
| Brief size vs. the files it draws from (held-out) | 2,057 vs 96,622 tokens (97.9% smaller, cl100k) |
| Retrieval, v2 vs v1 | MRR 0.246→0.338 on development (p = 0.0001), **no significant change on held-out** (0.427→0.435) with UniXcoder; with the optional jina-code-0.5b embedder held-out MRR 0.478 and Func-R@10 49.3% (vs 42.7%), better on all six metrics but not individually significant |
| Re-index after a commit (content-hash embedding cache) | median about 1 s |

Two honest caveats. First, offered as an MCP *tool*, the plan did not reduce cost (v1 study: Opus 5 called the tool in 3 of 8 runs). Putting it in the prompt is what works, and that is the integration recommended first. Second, a confidently presented *wrong* plan makes agents stop exploring, so the plan carries a confidence score and low-confidence plans are injected only as unverified leads.

## Install

Python 3.10+, about 2 GB of disk for the embedding model and Torch, no GPU needed.

```powershell
git clone https://github.com/arihantsingh04/Token_Efficient_Context_Management.git depcontext
cd depcontext/backend
python -m venv venv
venv\Scripts\activate            # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # only needed for the /chat endpoint
```

The first run downloads `microsoft/unixcoder-base` (about 500 MB) once. Indexes are cached in `~/.repo_chat/`; embeddings are cached by content hash and shared across paths, so clones and worktrees of an indexed repository index in seconds.

## Three ways to use it

### 1. Paste the plan into your prompt (recommended, works with any agent)

```python
from engine import RepoEngine

engine = RepoEngine()
engine.index("D:/projects/my-repo")           # seconds after the first time
plan = engine.plan_change("add a force flag to the index endpoint")

print(plan["files_to_edit"])                  # ['backend/main.py', 'backend/engine.py']
print(plan["agent_brief"])                    # paste this above your task
print(plan["token_stats"])                    # {'context_tokens': 2404, 'full_files_tokens': 17916, ...}
```

Put the brief at the top of the prompt, then the task. Start the prompt with `plan["preamble"]` (directive when the plan is confident, "unverified leads" otherwise), then `plan["agent_brief"]`, then the task; this is the `gated` condition in [backend/benchmark/run_agent.py](backend/benchmark/run_agent.py). To see the effect on a real agent run, the demo script does the comparison for you on a throwaway copy of your repository:

```powershell
venv\Scripts\python.exe benchmark\demo_inject.py D:\projects\my-repo "describe the change" --model claude-haiku-5-5
```

It prints cost, tokens, turns, read calls and edited files for the same task with and without the plan. A run with Haiku costs a few cents.

### 2. As an MCP server inside your agent

Register once:

```powershell
claude mcp add repo-context -- <abs>\backend\venv\Scripts\python.exe <abs>\backend\mcp_server.py
```

Cursor, Windsurf, Antigravity and Claude Desktop take the equivalent JSON:

```json
{ "mcpServers": { "repo-context": {
    "command": "<abs>/backend/venv/Scripts/python.exe",
    "args": ["<abs>/backend/mcp_server.py"] } } }
```

Then, inside any repository, ask the agent to *build the repo graph* (or run `/repo-context` if you installed the skill from [integrations/](integrations/)). That writes `.repo-context/` and adds a marked section to `CLAUDE.md` telling future sessions to read the map and call `plan_change` before exploring. Tools exposed:

| Tool | Use |
|---|---|
| `plan_change(task, repo_path)` | Task → files/symbols to edit with code and lines, impacted callers, related signatures |
| `search_code(query, repo_path)` | "Where is X / how does Y work", compressed context |
| `get_symbol(name)` | Full source of one function or class |
| `find_references(name)` | Callers, callees, importing files |
| `file_outline(file)` | Signatures and line ranges of a file |
| `repo_summary()` | File map with symbol counts and imports |
| `build_graph(repo_path)` | Persistent map + `CLAUDE.md` hook |
| `index_repository(repo_path, force)` | Explicit re-index (the others index on demand) |

Headless note: `claude -p` denies MCP calls unless you pass `--allowedTools "mcp__repo-context__*"`. Interactive sessions ask once. Full setup for each agent is in [integrations/README.md](integrations/README.md).

### 3. HTTP API and UI

```powershell
cd backend && venv\Scripts\python.exe main.py        # http://127.0.0.1:8000
cd frontend && npm install && npm start               # http://localhost:3000
```

```
POST /build_index {"repo_path": "D:/projects/my-repo"}
POST /plan        {"query": "add pagination to the users endpoint"}   → JSON plan + agent_brief
POST /retrieve    {"query": "..."}                                    → ranked symbols with scores
POST /chat        {"query": "where is auth validated?"}               → LLM answer over compressed context
GET  /symbol?name=  /references?name=  /outline?file=  /summary
```

The UI has a *Plan a change* mode with a *Copy agent brief* button and a *Build graph* button.

## The persistent map

`build_graph` (MCP), `POST /export_graph`, or the UI button write `<repo>/.repo-context/`:

- `GRAPH_REPORT.md`: clusters of files that import or call each other, hub symbols, most imported files, entry points. One to three thousand tokens; an agent reads this instead of listing directories.
- `graph.html`: a self-contained interactive map. Files are cards grouped by cluster, symbols are rows inside them, import and call edges are drawn between them. Search jumps to a symbol; clicking one shows its signature, docstring, callers and callees. The layout is computed once, so nothing moves unless you pan or zoom.
- `graph.json`: nodes and edges for your own tooling.

## How it works

| Module | What it does |
|---|---|
| [backend/parser.py](backend/parser.py), [languages.py](backend/languages.py) | tree-sitter parsing: functions, classes, docstrings, imports, calls, line ranges |
| [backend/graph.py](backend/graph.py) | NetworkX graph with `contains`, `imports`, `calls` edges; import resolution to files inside the repo |
| [backend/embeddings.py](backend/embeddings.py) | UniXcoder embeddings (default) or `jinaai/jina-code-embeddings-0.5b` via `EMBED_MODEL`, FAISS cosine index |
| [backend/lexical.py](backend/lexical.py) | BM25 over identifiers split on camelCase and snake_case, inverted index |
| [backend/compression.py](backend/compression.py) | Adaptive token-budgeted compression: full code / skeleton / signature per symbol, chosen by a knapsack |
| [backend/engine.py](backend/engine.py) | `RepoEngine`: index with cache, `retrieve`, `plan_change`, `get_symbol`, `find_references`, `file_outline` |
| [backend/export.py](backend/export.py), [graph_html.py](backend/graph_html.py) | Persistent map and the interactive graph |
| [backend/mcp_server.py](backend/mcp_server.py) | MCP tools |
| [backend/main.py](backend/main.py) | FastAPI |
| [backend/benchmark/](backend/benchmark/) | Task mining, retrieval ablation, agent studies, figures |

Retrieval: each retriever returns 100 candidates; direct score `0.6 * cosine + 0.4 * BM25`; a candidate that calls or is called by k of the top-6 seeds is boosted by `(1 + 0.1 k)` (graph as corroboration; the v1 rule, where neighbours inherited part of a seed's score, is `graph_mode="blend"`).

Plan: at most three edit targets, never a test file. The brief is fitted to `token_budget` (default 2,500): each candidate is shown as full code, a query-focused skeleton or a signature line, chosen by value per token, where value is a measured rank prior (the chance that rank r is needed falls like r^-0.8). Impacted symbols are the targets' callers and importers. `plan["confidence"]` is the top fused score; below 0.6 (`REPO_CHAT_CONFIDENT`) the plan becomes a short list of leads with non-directive wording (`plan["preamble"]`), because a wrong plan presented as certain makes agents stop exploring.

## Languages

The evaluation and the paper cover Python. The parser also handles JavaScript/JSX, TypeScript/TSX, Java, C, C++, C#, Go, Rust, Ruby, PHP, Kotlin, Swift, Dart, HTML and CSS through one rule set per language in [backend/languages.py](backend/languages.py); [backend/test_languages.py](backend/test_languages.py) checks definitions, import edges and call edges for all of them. Treat non-Python support as beta: it is tested on fixtures, not yet benchmarked.

## Reproduce the benchmark

```powershell
cd backend
venv\Scripts\python.exe benchmark\mine_tasks.py D:\repo_bench\click benchmark\results\tasks_click.json --max 30
venv\Scripts\python.exe benchmark\run_retrieval.py D:\repo_bench\click benchmark\results\tasks_click.json benchmark\results\retrieval_click
venv\Scripts\python.exe benchmark\run_agent.py D:\repo_bench\agent_click benchmark\results\tasks_click.json 6,18 benchmark\results\agent_runs.json
venv\Scripts\python.exe benchmark\summarize.py && venv\Scripts\python.exe benchmark\plot.py
```

Agent runs spend real API credit; `run_agent.py` reads `MAX_BUDGET_USD`, `TOTAL_BUDGET_USD`, `MAX_TURNS`, `AGENT_MODEL` and `CONDITIONS` from the environment. Per-task result rows are committed under [backend/benchmark/results/](backend/benchmark/results/).

## Limitations

- Call edges are matched by name, so common names produce some false edges. Inheritance is not modelled.
- The v2 retrieval changes improved the development repos but not the held-out ones; ranking is still the bottleneck (Function-Recall@10 about 43-47%).
- The confidence threshold is calibrated on commit-title tasks with UniXcoder; vague prompts can still score as confident, and another embedding model needs its own threshold.
- Agent correctness is measured as "edited the gold function", not by running tests.
- First index of a 2k-symbol repository takes minutes on a CPU (UniXcoder); every re-index afterwards takes seconds.

## License

This project is licensed under the MIT License.
