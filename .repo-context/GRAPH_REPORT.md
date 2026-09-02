# Repository map: Context_Aware_Repo_Chat
_Generated 2026-09-02 23:51 by repo-context. 29 files, 201 symbols, 623 edges._

Read this instead of exploring. For a task, call the `repo-context` MCP tool `plan_change(task)`; for one symbol use `get_symbol(name)`.

## Clusters (files that import / call each other)
### Cluster 1 (10 files)
- `backend\engine.py` (26 symbols): RepoEngine.index, RepoEngine._label, RepoEngine._rel, RepoEngine.retrieve, RepoEngine.plan_change, RepoEngine._node_info  → imports backend\parser.py, backend\graph.py, backend\embeddings.py, backend\lexical.py
- `backend\graph.py` (26 symbols): DependencyGraph.get_node_data, DependencyGraph._edges, DependencyGraph.callers, DependencyGraph.imports, DependencyGraph.imported_by, DependencyGraph.contains  → imports backend\languages.py
- `backend\lexical.py` (8 symbols): BM25Index.add, BM25Index.search, BM25Index.reset, tokenize, BM25Index, BM25Index.to_dict
- `backend\embeddings.py` (10 symbols): EmbeddingEngine.load, EmbeddingEngine.get_embeddings, EmbeddingEngine.search, EmbeddingEngine.reset, EmbeddingEngine, EmbeddingEngine.add_batch_to_index
- `backend\export.py` (8 symbols): export_graph, _file_graph, analyse, write_graph_json, write_report, write_html  → imports backend\graph_html.py
- `backend\main.py` (18 symbols): _require_index, call_llm, load_env, ParseRequest, ExportRequest, QueryRequest  → imports backend\engine.py, backend\export.py
- `backend\mcp_server.py` (10 symbols): _ensure_indexed, _fmt_index, index_repository, plan_change, search_code, get_symbol  → imports backend\engine.py, backend\export.py
- `backend\benchmark\run_qa.py` (3 symbols): ask, correct, main  → imports backend\engine.py, backend\main.py
- `backend\evaluate.py` (1 symbols): evaluate  → imports backend\engine.py
- `backend\graph_html.py` (3 symbols): [L1-60], [L61-120], [L121-173]

### Cluster 2 (6 files)
- `frontend\src\index.js` (1 symbols): [L1-18]  → imports frontend\src\index.css, frontend\src\App.css, frontend\src\reportWebVitals.js
- `frontend\src\App.css` (4 symbols): [L1-60], [L61-120], [L121-180], [L181-235]
- `frontend\src\App.test.js` (1 symbols): [L1-9]  → imports frontend\src\App.css
- `frontend\src\reportWebVitals.js` (1 symbols): reportWebVitals
- `frontend\src\index.css` (1 symbols): [L1-14]
- `frontend\src\App.js` (7 symbols): PlanView, PlanView.copyBrief, App, App.handleBuildIndex, App.handleReindex, App.handleBuildGraph  → imports frontend\src\App.css

### Cluster 3 (4 files)
- `backend\benchmark\run_agent.py` (5 symbols): git, run_claude, prepare, score, main  → imports backend\benchmark\mine_tasks.py, backend\engine.py, backend\export.py, backend\parser.py
- `backend\benchmark\run_retrieval.py` (6 symbols): run, label, ntok, git, metrics, write_rows  → imports backend\engine.py
- `backend\benchmark\mine_tasks.py` (4 symbols): git, gold_symbols, hunks, mine  → imports backend\parser.py
- `backend\benchmark\demo_inject.py` (3 symbols): arg, git, main  → imports backend\benchmark\run_agent.py, backend\engine.py

### Cluster 4 (4 files)
- `backend\benchmark\build_report_page.py` (1 symbols): img
- `docs\benchmark_report.html` (4 symbols): [L1-60], [L61-120], [L121-180], [L181-202]
- `frontend\public\index.html` (1 symbols): [L1-44]
- `frontend\src\setupTests.js` (1 symbols): [L1-6]

### Cluster 5 (3 files)
- `backend\parser.py` (15 symbols): RepositoryParser, RepositoryParser.extract_imports, RepositoryParser.read_file, RepositoryParser.extract_functions_and_classes, RepositoryParser.extract_functions_and_classes.traverse, RepositoryParser.extract_imports.traverse  → imports backend\languages.py
- `backend\languages.py` (17 symbols): extract_imports, family, leaf_name, def_name, qualified_prefix, callee_name
- `backend\test_languages.py` (3 symbols): build_fixture, main.abs_, main  → imports backend\parser.py, backend\graph.py, backend\languages.py

### Cluster 6 (2 files)
- `backend\benchmark\summarize.py` (8 symbols): mean, fnum, md_table, tex_table, retrieval, agent
- `backend\benchmark\plot.py` (5 symbols): mean, load_rows, fig_ablation, fig_tokens, fig_agent

### Cluster 7 (1 files)
- `backend\benchmark\build_report_page.py` (1 symbols): img

### Cluster 8 (1 files)
- `docs\benchmark_report.html` (4 symbols): [L1-60], [L61-120], [L121-180], [L181-202]

### Cluster 9 (1 files)
- `frontend\public\index.html` (1 symbols): [L1-44]

### Cluster 10 (1 files)
- `frontend\src\setupTests.js` (1 symbols): [L1-6]

## Hub symbols (most called - changing these has wide impact)
- `backend\lexical.py::BM25Index.add` L41-49 - 12 callers - `def add(self, doc_id, text)`
- `backend\engine.py::RepoEngine.index` L102-158 - 10 callers - `def index(self, repo_path, force=False)`
- `backend\engine.py::RepoEngine._label` L214-218 - 10 callers - `def _label(self, node_id)`
- `backend\main.py::_require_index` L62-64 - 9 callers - `def _require_index()`
- `backend\embeddings.py::EmbeddingEngine.load` L78-84 - 9 callers - `def load(self, path, meta)`
- `backend\engine.py::RepoEngine.retrieve` L220-279 - 8 callers - `def retrieve(self, query, top_k=6, dense_w=0.6, lex_w=0.4, expand=True, graph_mode="blend")`
- `backend\engine.py::RepoEngine._rel` L208-212 - 8 callers - `def _rel(self, file_path)`
- `backend\mcp_server.py::_ensure_indexed` L40-47 - 7 callers - `def _ensure_indexed(repo_path=None)`
- `backend\graph.py::DependencyGraph.get_node_data` L209-212 - 7 callers - `def get_node_data(self, node_id)`
- `backend\lexical.py::BM25Index.search` L51-73 - 6 callers - `def search(self, query, top_k=10)`
- `backend\graph.py::DependencyGraph.imports` L197-198 - 6 callers - `def imports(self, file_id)`
- `backend\graph.py::DependencyGraph.callers` L192-195 - 6 callers - `def callers(self, node_id)`
- `backend\graph.py::DependencyGraph._edges` L181-186 - 6 callers - `def _edges(self, node_id, direction, rel_type)`
- `backend\engine.py::RepoEngine.plan_change` L289-359 - 6 callers - `def plan_change(self, task, top_k=6, max_targets=5, max_code_chars=4000, dense_w=0.6, lex_w=0.4, expand=True, graph_mode="blend")`
- `backend\embeddings.py::EmbeddingEngine.search` L59-70 - 6 callers - `def search(self, query, top_k=5)`

## Most imported files
- `backend\engine.py` - imported by 7 files
- `backend\parser.py` - imported by 4 files
- `frontend\src\App.css` - imported by 3 files
- `backend\languages.py` - imported by 3 files
- `backend\export.py` - imported by 3 files
- `backend\graph.py` - imported by 2 files
- `frontend\src\reportWebVitals.js` - imported by 1 files
- `frontend\src\index.css` - imported by 1 files
- `backend\main.py` - imported by 1 files
- `backend\lexical.py` - imported by 1 files

## Likely entry points (uncalled top-level functions in un-imported files)
- `backend\evaluate.py::evaluate` - `def evaluate(repo_path, questions)`
- `backend\mcp_server.py::index_repository` - `def index_repository(repo_path: str, force: bool = False) -> str`
- `backend\mcp_server.py::plan_change` - `def plan_change(task: str, repo_path: str = "", top_k: int = 6) -> str`
- `backend\mcp_server.py::search_code` - `def search_code(query: str, repo_path: str = "", top_k: int = 6) -> str`
- `backend\mcp_server.py::get_symbol` - `def get_symbol(name: str, repo_path: str = "") -> str`
- `backend\mcp_server.py::find_references` - `def find_references(name: str, repo_path: str = "") -> str`
- `backend\mcp_server.py::file_outline` - `def file_outline(file: str, repo_path: str = "") -> str`
- `backend\mcp_server.py::repo_summary` - `def repo_summary(repo_path: str = "") -> str`
- `backend\mcp_server.py::build_graph` - `def build_graph(repo_path: str, write_claude_md: bool = True) -> str`
- `backend\test_languages.py::main` - `def main()`
- `backend\benchmark\build_report_page.py::img` - `def img(name)`
- `backend\benchmark\demo_inject.py::main` - `def main()`
- `backend\benchmark\plot.py::load_rows` - `def load_rows()`
- `backend\benchmark\plot.py::fig_ablation` - `def fig_ablation(rows)`
- `backend\benchmark\plot.py::fig_tokens` - `def fig_tokens(rows)`
- `backend\benchmark\plot.py::fig_agent` - `def fig_agent()`
- `backend\benchmark\run_qa.py::main` - `def main()`
- `backend\benchmark\summarize.py::retrieval` - `def retrieval()`
- `backend\benchmark\summarize.py::agent` - `def agent()`
- `backend\benchmark\summarize.py::qa` - `def qa()`
