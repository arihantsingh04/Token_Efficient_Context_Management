# Token Efficient Context Management

**Dependency-aware context selection for token-efficient coding agents.** Companion code for the paper *Token-Efficient Repository Chat Using Dependency-Aware Context Selection*. Index a repository once, then turn a plain-English task into a *change plan*: the exact files, functions and line ranges to edit, the callers that will break, and the related signatures, in about 3,000 tokens instead of the 70,000 an agent would read otherwise.

Built for Claude Code, Cursor, Windsurf and any other MCP-compatible agent. Also usable as a plain Python library, an HTTP API, or a React UI.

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

Evaluated on 120 tasks mined from the commit history of click, flask, httpx and requests, where the commit itself is the answer key. Full tables, figures and method in [docs/paper_results_addendum.md](docs/paper_results_addendum.md) and [docs/benchmark_report.html](docs/benchmark_report.html).

| What | Result |
|---|---|
| Brief size vs. the files it draws from | 2,943 vs 69,573 tokens (95.8% smaller, real tokenizer) |
| Function-Recall@10, hybrid + graph | 41.3% (38.9% without graph expansion, 29.3% embeddings alone) |
| Gold functions reachable only through call edges | 14 across 12 tasks |
| Same task, Claude Code + Haiku 4.5, plan pasted into the prompt | cost −32% to −47%, same fix ([details](docs/paper_results_addendum.md#26-small-follow-up-plan-injected-into-the-prompt-cheaper-models)) |
| Re-index after a commit (content-hash embedding cache) | median 1.1 s |

One honest caveat, also in the docs: offered as an MCP *tool* to a frontier agent (Opus 5), the plan did not reduce cost on average, because the agent mostly kept searching on its own. Pasting the plan into the prompt is what worked, and that is the integration this README recommends first.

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

Put the brief at the top of the prompt, then the task. A working prompt template is `PROMPT_INJECT` in [backend/benchmark/run_agent.py](backend/benchmark/run_agent.py). To see the effect on a real agent run, the demo script does the comparison for you on a throwaway copy of your repository:

```powershell
venv\Scripts\python.exe benchmark\demo_inject.py D:\projects\my-repo "describe the change" --model claude-haiku-4-5-20251001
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
| [backend/embeddings.py](backend/embeddings.py) | UniXcoder embeddings, FAISS cosine index |
| [backend/lexical.py](backend/lexical.py) | BM25 over identifiers split on camelCase and snake_case |
| [backend/engine.py](backend/engine.py) | `RepoEngine`: index with cache, `retrieve`, `plan_change`, `get_symbol`, `find_references`, `file_outline` |
| [backend/export.py](backend/export.py), [graph_html.py](backend/graph_html.py) | Persistent map and the interactive graph |
| [backend/mcp_server.py](backend/mcp_server.py) | MCP tools |
| [backend/main.py](backend/main.py) | FastAPI |
| [backend/benchmark/](backend/benchmark/) | Task mining, retrieval ablation, agent studies, figures |

Retrieval: direct score `0.6 * cosine + 0.4 * BM25`; the top-k seeds pass `0.9x` of their score to callers and `0.6x` to callees; final rank is `0.7 * direct + 0.3 * inherited`. Edit targets are the strongest direct matches (max five, full code), impacted symbols are their callers and importers (call sites), the rest are signatures only.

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
- The plan lists too many targets on broad tasks (tests, helpers); a broad plan makes an agent do more work, not less. Pick one-function tasks or trim `edit_targets` before injecting.
- Ranking weights are hand-set. A learned ranker over the 120 labelled tasks is the next step.
- First index of a 2k-symbol repository takes about ten minutes on a CPU. Every re-index afterwards takes seconds.

## Paper

"Token-Efficient Repository Chat Using Dependency-Aware Context Selection", B.Tech major project, ABES Engineering College. LaTeX source in [docs/paper/paper.tex](docs/paper/paper.tex); evaluation write-up in [docs/paper_results_addendum.md](docs/paper_results_addendum.md).

## License

Choose a license before publishing (MIT is the usual choice for tools like this) and add it as `LICENSE` in the repository root.
