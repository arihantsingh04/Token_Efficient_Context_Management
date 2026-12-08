"""Report content, part B: Chapters 4 and 5."""

CH4 = [
    ("h1", "CHAPTER 4: SYSTEM DESIGN"),
    ("p", "The system has two halves that meet at the index. Indexing reads a repository once and stores what "
          "it learns; the query path answers each task from that store in about a tenth of a second. This "
          "chapter describes the design through data flow diagrams, UML diagrams, the data the system keeps, "
          "its workflow and its layered architecture."),
    ("h2", "4.1 Data Flow Diagram (DFD)"),
    ("p", "{fig:dfd0} is the context-level diagram. The system talks to four outside parties: the developer, who "
          "points it at a repository and asks for plans or answers; the coding agent, which receives plans "
          "through a hook or calls the system as a tool; the source repository, which supplies files and Git "
          "history; and the language model provider, which is used only to phrase chat answers."),
    ("fig", "assets/dfd_level0.png", "Data Flow Diagram, Level 0 (Context Diagram)", 5.0, "dfd0"),
    ("p", "{fig:dfd1} opens the system into five processes. Process 1 parses files and builds the dependency "
          "graph (store D1). Process 2 embeds every symbol and builds the BM25 index, keeping vectors in the "
          "content-hash cache (D2). Process 3 runs hybrid retrieval and uses the graph to reorder candidates. "
          "Process 4 packs the ranked symbols into the token budget and attaches a confidence score, and "
          "process 5 serves the result through the REST API, the MCP server and the Claude Code hook. The index "
          "cache (D3) lets an agent restart load a repository in under a second."),
    ("fig", "assets/dfd_level1.png", "Data Flow Diagram, Level 1", 5.0, "dfd1"),
    ("h2", "4.2 UML / ER Diagrams"),
    ("p", "The use case diagram in {fig:usecase} shows the two kinds of users. A developer indexes repositories, "
          "plans changes, asks questions and explores the graph in the browser. A coding agent plans changes, "
          "looks up symbols and references through the MCP tools, and receives an injected plan when the hook is "
          "installed."),
    ("fig", "assets/usecase.png", "Use Case Diagram", 4.0, "usecase"),
    ("p", "{fig:seq} follows one request through the system when the Claude Code hook is active. The hook sends "
          "the developer's prompt to the backend, the engine retrieves and ranks candidates, the packer fits them "
          "into the budget and returns a confidence score, and the hook places the resulting preamble and brief "
          "in front of the prompt before the agent starts."),
    ("fig", "assets/sequence.png", "Sequence Diagram for Automatic Plan Injection", 5.0, "seq"),
    ("p", "{fig:class} shows the main classes. `RepoEngine` owns one instance each of the dependency graph, the "
          "embedding engine and the BM25 index, uses the parser while indexing and the compression module while "
          "planning, and the graph relies on an import resolver to turn import statements into file links."),
    ("fig", "assets/class_diagram.png", "Class Diagram of the Core Engine", 4.6, "class"),
    ("h2", "4.3 Dataset / Database Design"),
    ("p", "The system keeps no database server. Its state is a graph and two caches on disk, and its evaluation "
          "uses task sets mined from Git history. {tab:schema} lists the graph schema."),
    ("table", "Dependency Graph Schema", ["Element", "Kind", "Stored attributes"],
     [["file", "node", "path, language, size"],
      ["function / method / class", "node", "qualified name, signature, docstring, start and end line, source"],
      ["contains", "edge", "file to top-level symbol; class to method"],
      ["imports", "edge", "file to file, resolved inside the repository"],
      ["calls", "edge", "symbol to symbol, matched by name with same-file and imported-file preference"]],
     [1.7, 0.8, 3.3], "schema"),
    ("p", "Every symbol's embedding is cached under the SHA-1 hash of the text that was embedded, so a commit "
          "re-embeds only the symbols whose text changed. The evaluation data are commit-derived tasks: the "
          "commit message is the task and the functions the commit changed are the answer key. {tab:data} "
          "lists the repositories used."),
    ("table", "Benchmark Repositories and Task Sets", ["Repository", "Symbols", "Tasks", "Role"],
     [["click", "1,803", "30", "development"], ["flask", "1,602", "30", "development"],
      ["httpx", "1,243", "30", "development"], ["requests", "770", "30", "development"],
      ["werkzeug", "2,587", "30", "held-out (never used for tuning)"],
      ["starlette", "2,030", "30", "held-out (never used for tuning)"],
      ["django", "45,073", "-", "scalability measurements only"]],
     [1.3, 1.0, 0.8, 2.7], "data"),
    ("h2", "4.4 Workflow / Pipeline"),
    ("p", "{fig:workflow} shows the complete pipeline. The upper row runs once per repository: tree-sitter parses "
          "each file, the graph builder links symbols, and the indexer creates embeddings and the BM25 index. The "
          "lower row runs for every task: hybrid retrieval returns up to a hundred candidates from each "
          "retriever, the graph reorders them, the knapsack packer chooses how much of each to show, and the "
          "confidence gate decides how the result is presented to the agent."),
    ("fig", "assets/workflow.png", "End-to-End Workflow of Indexing and Query Processing", 5.4, "workflow"),
    ("h2", "4.5 System Architecture"),
    ("p", "{fig:arch} arranges the system in four layers. The **interface layer** offers four entry points: a React "
          "web interface for people, a FastAPI REST service, an MCP server with eight tools for agents, and a "
          "Claude Code hook that injects plans automatically. All four call the **core engine**, `RepoEngine`, "
          "which exposes indexing, retrieval, planning, compression and symbol lookup. The engine is built from "
          "five **components**: the multi-language parser, the dependency graph with its import resolver, the "
          "embedding engine over a FAISS index, the BM25 index and the compression module. The **storage layer** "
          "holds the index cache, the shared embedding cache, the exported repository map and the connection "
          "to the language model used for chat answers."),
    ("fig", "assets/architecture.png", "Layered System Architecture", 5.2, "arch"),
]

CH5 = [
    ("h1", "CHAPTER 5: METHODOLOGY AND IMPLEMENTATION"),
    ("h2", "5.1 Proposed Method"),
    ("p", "The work was carried out in two rounds. The first round built the system and measured it honestly; "
          "the second round attacked what the first round got wrong. The steps were:"),
    ("ol", ["Parse the repository with tree-sitter and build a graph of files, symbols, imports and calls.",
            "Embed every symbol and index its identifiers, so that both meaning and exact names can be searched.",
            "For a task, fuse the two searches, then use the call graph to reorder the candidates.",
            "Pack the ranked symbols into a token budget and attach a confidence score.",
            "Serve the result to people and agents, and build a benchmark from Git history to measure it.",
            "Hold out two repositories, run real coding agents with and without the plan, and profile the "
            "framework at scale."]),
    ("h2", "5.2 Algorithms / Models Used"),
    ("p", "**Lexical retrieval.** Identifiers are split on camelCase and snake_case, so `buildIndex` and "
          "`build_index` both become the tokens build and index. Each symbol's path, name, signature, docstring, "
          "called names and first 2,000 characters are indexed with BM25 [@robertson2009bm25]:"),
    ("eq", "BM25(q, d) = Σ_{t∈q} IDF(t) · f(t,d)(k₁+1) / ( f(t,d) + k₁(1 − b + b·|d|/avgdl) ),  k₁ = 1.5, b = 0.75",
     "5.1", '\\mathrm{BM25}(q,d)=\\sum_{t\\in q}\\mathrm{IDF}(t)\\,\\frac{f(t,d)\\,(k_1+1)}{f(t,d)+k_1\\left(1-b+b\\,\\frac{|d|}{\\mathrm{avgdl}}\\right)},\\quad k_1=1.5,\\ b=0.75'),
    ("p", "**Semantic retrieval.** UniXcoder [@guo2022unixcoder] embeds the path, qualified name, docstring and "
          "code of each symbol. Vectors are normalised and searched with an exact inner-product FAISS index "
          "[@johnson2021faiss]. We first tried CodeBERT [@feng2020codebert], but without a contrastive objective "
          "it returned nearly the same neighbours for every query, so it was dropped. As an option the engine "
          "also loads jina-code-embeddings-0.5b [@kryvosheieva2025jina]."),
    ("p", "**Fusion and graph corroboration.** Each retriever returns up to 100 candidates, and their scores are "
          "fused as in Eq. 5.2, where the BM25 score is divided by the best BM25 score for the query so that both terms lie between 0 and 1. A candidate *d* that calls or is called by *k*(d) of the top six candidates is "
          "then boosted as in Eq. 5.3. Symbols reached only through the graph are listed after every retrieved "
          "candidate. The first version let neighbours inherit 0.9 or 0.6 of a seed's score, which pushed "
          "callers above the true targets; corroboration uses the graph as evidence instead."),
    ("eq", "S(q, d) = 0.6 · cos(e_q, e_d) + 0.4 · BM25ˆ(q, d)", "5.2", 'S(q,d)=0.6\\,\\cos(\\mathbf{e}_q,\\mathbf{e}_d)+0.4\\,\\widehat{\\mathrm{BM25}}(q,d)'),
    ("eq", "S′(d) = S(q, d) · (1 + γ·k(d)),  γ = 0.1", "5.3", "S'(d)=S(q,d)\\,\\bigl(1+\\gamma\\,k(d)\\bigr),\\quad \\gamma=0.1"),
    ("p", "**Adaptive packing.** Each of the 20 best candidates can be shown at one of four levels: omitted, a "
          "signature line, a skeleton (header, docstring line and the lines that mention the task's words) or "
          "full code. With *c*ᵢ(l) the real token count of rendering level *l* and *u*(l) its utility, the packer "
          "solves the multiple-choice knapsack of Eq. 5.4."),
    ("eq", "maximise Σᵢ wᵢ · u(lᵢ)   subject to   Σᵢ cᵢ(lᵢ) ≤ B,   wᵢ = rank(i)^(−0.8)", "5.4", '\\max\\sum_i w_i\\,u(l_i)\\quad\\text{s.t.}\\quad\\sum_i c_i(l_i)\\le B,\\qquad w_i=\\mathrm{rank}(i)^{-0.8}'),
    ("p", "The weight comes from data rather than from the raw score: across the development tasks, the share "
          "of correct symbols at rank *r* falls from 0.24 at rank 1 roughly as *r*^−0.8. The utilities "
          "(0, 0.3, 0.4, 1) were chosen by leave-one-repository-out tuning, and the top ten candidates always "
          "keep at least a signature line because pointers are cheap. A greedy loop then repeatedly applies the "
          "upgrade with the best value per token until nothing more fits."),
    ("p", "**Confidence gate.** The top fused score predicts whether the plan's first three targets contain a "
          "correct function, with an area under the ROC curve of 0.73 on development tasks and 0.78 on held-out "
          "tasks. Plans scoring at least 0.6 are sent as a directive; weaker plans are cut to about 600 tokens "
          "and introduced as leads with low confidence."),
    ("h2", "5.3 Tools and Technologies"),
    ("table", "Tools and Technologies Used", ["Tool / Library", "Purpose in the project"],
     [["Python 3.13", "Backend engine, benchmark and evaluation scripts"],
      ["tree-sitter [@treesitter]", "Error-tolerant parsing of 16 languages into syntax trees"],
      ["NetworkX [@hagberg2008networkx]", "Directed dependency graph and caller/callee queries"],
      ["PyTorch + Transformers", "Running the UniXcoder and jina embedding models on the CPU"],
      ["FAISS [@johnson2021faiss]", "Exact cosine search over symbol embeddings"],
      ["FastAPI [@ramirez2023fastapi] + Uvicorn", "REST API used by the web interface and the hook"],
      ["React 19", "Web interface for planning, chat and graph exploration"],
      ["MCP SDK [@anthropic2024mcp]", "Tool server so that coding agents can call the engine"],
      ["tiktoken [@tiktoken]", "Exact cl100k token counts for budgets and results"],
      ["Claude Code (Haiku 5.5, Sonnet 5.5) [@anthropic2026models]", "Coding agent in the end-to-end study"],
      ["Gemini 2.5 Flash-Lite", "Language model that phrases answers in chat mode"]],
     [2.3, 3.5], "tools"),
    ("h2", "5.4 Module-wise Implementation"),
    ("h3", "5.4.1 Module 1: Parsing and Dependency Graph"),
    ("p", "`parser.py` and `languages.py` keep one rule set per language that names which syntax nodes are "
          "definitions, calls and imports. For every file the parser records each function and class with its "
          "qualified name (for example `RepoEngine.index`), signature, docstring, line range and the names it "
          "calls. `graph.py` turns these into nodes and edges. Import statements are resolved to files inside "
          "the repository; external packages are dropped. Call edges are matched by name, preferring targets in "
          "the same file or in imported files. Profiling on django showed that the original import resolver "
          "scanned every file for every import, so we replaced the scan with an index of path suffixes built "
          "once, which resolves all 29,483 django imports identically in 0.37 s instead of 14.5 s."),
    ("h3", "5.4.2 Module 2: Indexing and Hybrid Retrieval"),
    ("p", "`engine.py` coordinates indexing. Unchanged repositories load from the index cache, and changed ones "
          "re-embed only symbols whose text hash is new. The BM25 index in `lexical.py` now keeps an inverted "
          "list per token, so a query visits only documents that share a word with it. The excerpt below is the "
          "graph corroboration step of `retrieve()`."),
    ("code", "adj = {}\n"
             "for seed_id, _ in seeds:          # top-6 fused candidates\n"
             "    nbs = set(self.graph.callers(seed_id))\n"
             "    nbs |= set(self.graph.callees(seed_id))\n"
             "    for nb in nbs:\n"
             "        if nb != seed_id and nb in self.snippet_store:\n"
             "            adj[nb] = adj.get(nb, 0) + 1\n"
             "for nid, m in cands.items():\n"
             "    if m[\"hybrid\"] > 0:           # only retrieved ones boosted\n"
             "        k = adj.get(nid, 0)\n"
             "        m[\"score\"] = round(m[\"hybrid\"] * (1 + gamma * k), 4)"),
    ("h3", "5.4.3 Module 3: Adaptive Context Compression"),
    ("p", "`compression.py` implements the packer. Each candidate arrives with three renderings and their token "
          "counts; the loop keeps choosing the upgrade with the highest value per token that still fits."),
    ("code", "while True:\n"
             "    best, best_ratio = None, 0.0\n"
             "    for i in range(len(items)):\n"
             "        cur = level[i]\n"
             "        for nxt in range(cur + 1, 4):  # sig, skeleton, full\n"
             "            d_cost = cost[i][nxt] - cost[i][cur]\n"
             "            if used + d_cost > budget:\n"
             "                continue\n"
             "            gain = utility[nxt] - utility[cur]\n"
             "            ratio = w[i] * gain / max(d_cost, 1)\n"
             "            if ratio > best_ratio:\n"
             "                best, best_ratio = (i, nxt, d_cost), ratio\n"
             "    if best is None:\n"
             "        return level, used\n"
             "    i, nxt, d_cost = best\n"
             "    level[i], used = nxt, used + d_cost"),
    ("h3", "5.4.4 Module 4: Change Plan and Confidence Gate"),
    ("p", "`plan_change()` turns the packed candidates into a plan. It keeps at most three edit targets and never "
          "chooses a test file as one, because a long plan with tests in it made agents widen the change in the "
          "first study. Callers of the targets and files importing them become the impacted list. Before packing, "
          "the gate checks the top score:"),
    ("code", "scores = [m[\"score\"] for _, m in ranked if m[\"hybrid\"] > 0]\n"
             "confidence = round(max(scores, default=0.0), 4)\n"
             "confident = confidence >= CONFIDENT_SCORE     # 0.6\n"
             "if not confident:\n"
             "    token_budget = min(token_budget, LEADS_BUDGET)  # ~600\n"
             "    max_targets = min(max_targets, 2)"),
    ("p", "The plan also carries the sentence used to introduce it, so the web interface, the hook and the "
          "benchmark always present a plan with the same wording. {fig:uiplan} shows a confident plan in the web "
          "interface: files to edit, the confidence badge, the first edit target opened with its code, and the "
          "callers that may break."),
    ("fig", "assets/ui_plan_confident_crop.png", "Change Plan with High Confidence in the Web Interface", 4.2,
     "uiplan"),
    ("h3", "5.4.5 Module 5: Interfaces for People and Agents"),
    ("p", "`main.py` exposes the engine over REST: `/build_index`, `/plan`, `/retrieve`, `/chat`, `/symbol`, "
          "`/references`, `/outline`, `/summary`, `/export_graph` and `/graph_html`. The React interface uses "
          "these endpoints for its plan and question modes. `mcp_server.py` offers eight tools to coding agents, "
          "listed in {tab:mcp}. The Claude Code hook `plan_hook.py` runs before every prompt, asks the backend for "
          "a plan, and injects it with the matching preamble; it stays silent when the backend is not running "
          "and never blocks the prompt."),
    ("table", "MCP Tools Exposed to Coding Agents", ["Tool", "Description"],
     [["plan_change", "Task in, change plan out: files, targets with code and lines, impacted callers"],
      ["search_code", "Hybrid retrieval for a free-text question, compressed context out"],
      ["get_symbol", "Full source of one function or class by name"],
      ["find_references", "Callers, callees and importing files of a symbol"],
      ["file_outline", "Signatures and line ranges of everything in a file"],
      ["repo_summary", "File map with symbol counts and import links"],
      ["build_graph", "Writes the persistent repository map and the CLAUDE.md hook section"],
      ["index_repository", "Explicit (re)index; the other tools index on demand"]],
     [1.6, 4.2], "mcp"),
    ("h2", "5.5 Challenges Faced and Solutions"),
    ("ul", ["**Agents ignored the plan when it was a tool.** In the first study Claude Opus 5 called the tool in "
            "only three of eight runs and spent 35% more. We moved the plan into the prompt through a hook.",
            "**Confident but wrong plans misled agents.** Directive wording made agents stop exploring when the "
            "plan was off target. We added the confidence gate and the leads-only presentation.",
            "**Shared embedding cache lost data.** Two indexers writing the same cache file overwrote each "
            "other; with four writers only 40 of 400 vectors survived. A cross-process lock with a re-read and "
            "atomic replace fixed it.",
            "**Slow indexing on large repositories.** Quadratic import resolution and a full-scan BM25 were "
            "replaced with indexes, as described in Section 5.4.",
            "**Results that did not transfer.** A ranking change that looked strong on our four development "
            "repositories did nothing on held-out repositories. Since then every tuned setting is chosen "
            "leave-one-repository-out and checked once on held-out data.",
            "**Limited machine resources.** The laptop's system drive filled up during the experiments and "
            "deleted the model cache. Model files and temporary files were moved to the second drive."]),
    ("h2", "5.6 Testing"),
    ("p", "Testing was done at three levels. Unit tests in `test_engine.py` compare each optimised component "
          "with a simple reference implementation. An integration test in `test_languages.py` builds a small "
          "repository in sixteen languages and checks definitions, imports and calls. System tests exercised the "
          "API, the web interface and the hook against real repositories, and the benchmark of Chapter 6 served "
          "as validation against real commits."),
    ("h3", "5.6.1 Test Cases"),
    ("table", "Test Cases", ["TC ID", "Description", "Input", "Expected Output", "Actual Output", "Status"],
     [["TC01", "BM25 inverted index", "200 random queries, 3,000 docs", "Same ranking as full scan",
       "Identical", "Pass"],
      ["TC02", "Concurrent cache writes", "4 processes x 100 vectors", "All 400 vectors kept", "400 kept",
       "Pass"],
      ["TC03", "Import suffix index", "137 keys, 29 files", "Same as full scan", "Identical", "Pass"],
      ["TC04", "Packer budget", "300 random cases", "Never over budget", "Never over", "Pass"],
      ["TC05", "Multi-language parsing", "16-language fixture", "Definitions, imports, calls found",
       "92 nodes, 102 edges verified", "Pass"],
      ["TC06", "Index from cache", "POST /build_index (flask)", "Loaded in under 1 s", "0.13 s", "Pass"],
      ["TC07", "Confident plan", "\"redirect defaults to 303\"", "helpers.redirect as first target",
       "First target, confidence 0.71", "Pass"],
      ["TC08", "Low-confidence plan", "Vague task on flask", "Leads-only brief", "Confidence 0.50, leads",
       "Pass"],
      ["TC09", "Claude Code hook", "Prompt JSON with backend running", "Context injected, status shown",
       "802-token leads injected", "Pass"],
      ["TC10", "Chat endpoint", "Question on flask", "Answer naming file and function",
       "Correct; 1,513 vs 84,479 tokens", "Pass"],
      ["TC11", "Frontend build", "npm build, CI mode", "Compiles without warnings", "No warnings", "Pass"]],
     [0.45, 1.05, 1.15, 1.2, 1.25, 0.55], "tests"),
    ("p", "{fig:tests} shows the console output of the automated tests on the final code."),
    ("fig", "assets/console_tests.png", "Output of the Automated Test Suites", 5.8, "tests"),
    ("h3", "5.6.2 Bugs Found and Fixed"),
    ("ul", ["**Cache race:** concurrent indexers dropped 90% of cached vectors; fixed with a lock, re-read and "
            "atomic file replace.",
            "**Quadratic indexing:** BM25 recomputed the mean document length on every insert and the import "
            "resolver scanned all files per import; both replaced with incremental and indexed versions.",
            "**Non-reproducible ranking:** ties were broken by set order, so repeated runs differed slightly; "
            "ties now break by symbol identifier.",
            "**Oversized plans:** plans listed up to five targets including tests; now at most three, never a test.",
            "**Demo copied the fixed code:** the first demo script copied the latest commit, in which the fix "
            "already existed; the panel demo now resets the repository to the commit before the fix."]),
]
