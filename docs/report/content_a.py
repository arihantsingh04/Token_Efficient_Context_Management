"""Report content, part A: abstract, front-matter data and Chapters 1-3.

Markup inside paragraph text: **bold**, *italic*, `code`, citations [@key] or [@k1,@k2],
cross references {fig:label} / {tab:label}.
"""

TITLE = "Token-Efficient Repository Chat using Dependency-Aware Context Selection"
STUDENTS = [("Aayush Verma", "2300320130003"), ("Amit Kumar Yadav", "2300320130037"),
            ("Andliv Shukla", "2300320130044"), ("Arihant Singh", "2300320130063")]
GUIDE = "Mr. Deepak Aneja"
GUIDE_DESIG = "Sr. Assistant Professor, Department of Data Science"
HOD = "Mr. Prabhat Singh"
SESSION = "2026-27"

ABSTRACT = (
    "AI coding agents such as Claude Code and Cursor spend most of their effort finding the right code "
    "rather than writing it. Pasting whole files into the prompt wastes the context window, and ordinary "
    "text retrieval cuts functions in half and cannot see which function calls which. This project builds "
    "a repository chat system and context middleware that selects context from the dependency structure of "
    "the code. A repository is parsed with tree-sitter into a graph of functions, classes, imports and calls; "
    "a hybrid search combining UniXcoder embeddings with BM25 over split identifiers finds the symbols a "
    "plain-English task needs; and an adaptive compressor packs them into a token budget, showing each "
    "symbol as full code, a skeleton or a signature line. A confidence score decides whether the result "
    "reaches the agent as a directive change plan or as unverified leads. The system is built with Python, "
    "FastAPI, React, FAISS, NetworkX and the Model Context Protocol. We evaluated it on 180 tasks mined from "
    "the commit history of six open-source Python projects, 60 of them held out from all tuning. The change "
    "plan is 97.9% smaller than the files it draws from. At a 2,000-token budget the compressor shows 15.0 "
    "percentage points more of the needed code than plain truncation, and with the plan in its prompt Claude "
    "Code needed 25-27% fewer turns and 34-43% fewer file reads on two models. The results show that precise, "
    "well-labelled context reduces agent work, although it did not reliably reduce cost."
)
KEYWORDS = ["Coding Agents", "Context Compression", "Dependency Graph", "Hybrid Retrieval",
            "Model Context Protocol"]

ABBREVIATIONS = [
    ("AI", "Artificial Intelligence"), ("API", "Application Programming Interface"),
    ("AST", "Abstract Syntax Tree"), ("AUC", "Area Under the ROC Curve"),
    ("BM25", "Best Matching 25 (lexical ranking function)"), ("CI", "Confidence Interval"),
    ("CPU", "Central Processing Unit"), ("DFD", "Data Flow Diagram"),
    ("FAISS", "Facebook AI Similarity Search"), ("GPU", "Graphics Processing Unit"),
    ("IDE", "Integrated Development Environment"), ("IEEE", "Institute of Electrical and Electronics Engineers"),
    ("LLM", "Large Language Model"), ("LORO", "Leave-One-Repository-Out"),
    ("MCP", "Model Context Protocol"), ("MRR", "Mean Reciprocal Rank"),
    ("RAG", "Retrieval-Augmented Generation"), ("REST", "Representational State Transfer"),
    ("R@k", "Recall at rank k"), ("UI", "User Interface"), ("UML", "Unified Modeling Language"),
]

CH1 = [
    ("h1", "CHAPTER 1: INTRODUCTION"),
    ("h2", "1.1 Problem Introduction"),
    ("p", "Code models such as Codex [@chen2021codex] and Code Llama [@roziere2023codellama], both built on the "
          "transformer architecture [@vaswani2017attention], now sit inside everyday developer tools. Claude Code, "
          "Cursor and Antigravity can fix a bug or add a feature across several files. Yet every one of these "
          "models starts each request with no memory of the project. Whatever the model is meant to know about "
          "the code has to be placed in its context window, and that space is limited and paid for by the token."),
    ("p", "There are two common ways of filling it, and both are poor fits for source code. The first is to paste "
          "whole files. On flask, one of the repositories we studied, the whole repository is about 135,000 "
          "tokens, and even the files touched by a single small change average about 64,000. Liu et al. "
          "[@liu2024lost] also showed that models make worse use of information placed in the middle of a long "
          "prompt, which is exactly where a crucial validation check tends to end up. The second way is "
          "retrieval-augmented generation (RAG) [@lewis2020rag], which splits documents into fixed-size chunks "
          "and fetches the most similar ones. A chunk boundary can cut a function in half, and a text retriever "
          "has no idea that `main.py` imports `engine.py` or that changing one function breaks its callers."),
    ("p", "Agents that run tools, such as Claude Code, take a third route: they search with `grep`, read line "
          "ranges and repeat until they are confident. This works, but in our own measurements the same agent made "
          "between two and eleven search and read calls per task depending on the change, and each call adds "
          "turns, latency and tokens. The question this project asks is whether a small, structured description of the right "
          "code, prepared before the agent starts, can replace most of that searching."),
    ("h2", "1.2 Problem Statement"),
    ("p", "Given a source repository and a change request written in plain English, select the functions and "
          "classes that must be edited, the callers that may break, and the related code worth knowing, and "
          "deliver them to a coding agent within a fixed token budget. The selection must respect the structure "
          "of the program, must say how confident it is, and must be measured against real changes so that its "
          "benefit to an actual agent can be shown rather than assumed."),
    ("h2", "1.3 Motivation"),
    ("p", "The idea came from watching coding agents work on our own projects. For a two-line fix the agent "
          "would often read four or five files in full, re-read one of them after an edit, and spend most of the "
          "session's tokens before touching the line that mattered. Developers already keep a mental map of who "
          "calls what; an agent rebuilds that map from nothing on every prompt. A tool that hands the agent the "
          "map, and the exact functions it needs, should save work for everyone who uses these assistants."),
    ("p", "A second motivation was honesty about results. Many tools in this space report a single impressive "
          "token-saving figure measured on their own code. We wanted numbers that a reviewer could check: tasks "
          "with a known correct answer, a real tokenizer, repositories held out from tuning, and agent runs that "
          "report failures as well as successes."),
    ("h2", "1.4 Objectives of the Project"),
    ("ol", ["**Intelligent repository representation:** parse a repository into a dependency graph of files, "
            "functions, classes, imports and calls instead of treating it as flat text.",
            "**AI-based context retrieval:** combine semantic embeddings with lexical identifier matching so that a "
            "plain-English task finds the code that actually matters.",
            "**Repository chat system prototype:** deliver a working system with a FastAPI backend, a React "
            "interface, a Model Context Protocol server and a Claude Code hook.",
            "**Adaptive context compression:** fit the selected context into a token budget, deciding for each "
            "symbol how much code to show from how likely it is to matter and how much it costs.",
            "**Performance evaluation and comparative analysis:** measure retrieval, compression and agent "
            "behaviour against baselines on held-out repositories, with paired statistics.",
            "**Framework optimisation and scalability:** remove bottlenecks found by profiling and measure "
            "behaviour from small repositories up to about 45,000 symbols."]),
    ("h2", "1.5 Scope of the Project"),
    ("p", "The system indexes local Git repositories. Its parser handles sixteen languages (Python, JavaScript, "
          "TypeScript, Java, C, C++, C#, Go, Rust, Ruby, PHP, Kotlin, Swift, Dart, HTML and CSS), but every "
          "benchmark number in this report comes from Python projects. It produces change plans and question "
          "answers for one repository at a time and runs fully on a laptop CPU; only the optional chat answers "
          "call an external language model."),
    ("p", "The project does not train any model, does not edit code by itself (the coding agent does that), and "
          "does not model dynamic behaviour such as reflection, monkey-patching or class inheritance. Correctness "
          "of agent edits is judged by whether the agent changed the same function as the original developer; "
          "the agents were not allowed to run tests."),
    ("h2", "1.6 Organization of the Report"),
    ("p", "Chapter 2 reviews related work on retrieval for code, repository graphs, context compression and "
          "context for agents, and identifies the gap this project fills. Chapter 3 lists the software, hardware, "
          "functional and non-functional requirements and the feasibility of the project. Chapter 4 presents the "
          "system design through data flow, UML and architecture diagrams. Chapter 5 explains the methodology, "
          "algorithms and module-wise implementation, together with testing. Chapter 6 reports the experimental "
          "results and compares them with existing work, and Chapter 7 concludes with limitations and future "
          "scope."),
]

CH2 = [
    ("h1", "CHAPTER 2: LITERATURE REVIEW"),
    ("h2", "2.1 Related Previous Work"),
    ("p", "**Retrieval-augmented generation for code.** Lewis et al. [@lewis2020rag] introduced retrieval-augmented "
          "generation, in which a dense retriever such as DPR [@karpukhin2020dpr] fetches passages that ground "
          "the model's answer. Parvez et al. [@parvez2021redcoder] carried the same recipe over to code "
          "generation and summarisation with REDCODER, retrieving similar functions from a large corpus. These "
          "methods treat code as text: they retrieve functions in isolation and do not follow the links between "
          "them inside one repository."),
    ("p", "**Repository-level context.** RepoCoder by Zhang et al. [@zhang2023repocoder] retrieves code from the "
          "current repository iteratively, feeding each generated draft back as the next query, and improves "
          "line and function completion. Shrivastava et al. [@shrivastava2023rlpg] learn which repository "
          "sources (imports, sibling files, parent classes) make the best prompt for completion. Both target "
          "completion of the line being typed, not the question of which existing functions a change request "
          "should touch. Aider builds a repository map from tree-sitter tags and ranks it with PageRank to fit a "
          "token budget [@aider2024]; the map lists definitions but not callers, so it offers no impact analysis."),
    ("p", "**Graphs for software engineering agents.** RepoGraph by Ouyang et al. [@ouyang2025repograph] builds a "
          "line-level graph of a repository and plugs it into agent frameworks evaluated on SWE-bench. Its "
          "ablation found that one hop of graph context helps while two hops push resolution below the "
          "baseline, a warning that more graph context is not always better. SWE-bench itself, by Jimenez et "
          "al. [@jimenez2024swebench], turned 2,294 real GitHub issues from twelve Python repositories into a "
          "benchmark and reported a BM25 file-retrieval baseline. Agentless by Xia et al. [@xia2024agentless] "
          "showed that a fixed pipeline of hierarchical localisation (file, then class or function, then lines) "
          "followed by repair is competitive with complex agent loops, which places localisation at the centre "
          "of the problem. CodeRAG-Bench by Wang et al. [@wang2024coderag] evaluates retrievers for code "
          "generation and finds that retrieval quality limits the final result."),
    ("p", "**Benchmarks that need cross-file context.** Two benchmarks made the case that single-file context is "
          "not enough. RepoBench by Liu et al. [@liu2024repobench] splits repository-level completion into a "
          "retrieval task, a completion task and a combined pipeline, and shows that choosing the right "
          "cross-file snippets matters as much as the generator. CrossCodeEval by Ding et al. "
          "[@ding2023crosscodeeval] builds examples in four languages that can only be solved with definitions "
          "from other files, and reports large gains when those files are retrieved correctly. Both measure "
          "completion of a missing line rather than planning an edit, but both confirm that the hard part is "
          "finding the right code in the rest of the repository."),
    ("p", "**Agents that search the repository themselves.** SWE-agent by Yang et al. [@yang2024sweagent] gives a "
          "language model a small set of commands for opening, searching and editing files, and shows that the "
          "design of this interface changes the success rate on SWE-bench considerably. AutoCodeRover by Zhang "
          "et al. [@zhang2024autocoderover] goes further and lets the agent query the program structure directly, "
          "with search calls for classes and methods instead of plain text search. Both systems spend many model "
          "turns on navigation; the share of an agent's budget that goes to locating code is the cost this "
          "project tries to cut."),
    ("p", "**Code representation and lexical retrieval.** CodeBERT [@feng2020codebert] and UniXcoder "
          "[@guo2022unixcoder] embed natural language and code into one vector space; UniXcoder adds a contrastive "
          "objective and syntax-tree information in pre-training. Newer retrievers are derived from code "
          "generation models: Kryvosheieva et al. [@kryvosheieva2025jina] build jina-code-embeddings from "
          "Qwen2.5-Coder with last-token pooling and instruction prefixes. Lexical ranking remains a strong "
          "partner: BM25 [@robertson2009bm25] over identifiers is still a standard baseline, and Gandhi et al. "
          "[@gandhi2025repo] show that searching earlier commit messages helps repository-level code search. "
          "The CodeSearchNet challenge by Husain et al. [@husain2019codesearchnet] showed early that natural "
          "language queries and code identifiers share little vocabulary, which is why identifier splitting and "
          "a learned encoder are both needed."),
    ("p", "**Compressing code context.** LongCodeZip by Shi et al. [@shi2025longcodezip] ranks function-level "
          "chunks by conditional perplexity under a small language model and then fills a budget with a "
          "knapsack over finer blocks, reporting up to 5.6 times compression without loss in task performance. "
          "Its quality depends on a scoring model that must run on every query. For natural-language prompts, "
          "LLMLingua by Jiang et al. [@jiang2023llmlingua] drops low-information tokens using a small model's "
          "perplexity and keeps a budget per prompt section. Token-level deletion of this kind is risky for "
          "source code, where removing one token can change the meaning of a line; our packer therefore removes "
          "whole bodies and keeps signatures intact."),
    ("p", "**Context for coding agents.** Recent studies examined repository context files written for agents. "
          "Gloaguen et al. [@gloaguen2026agentsmd] found that such files often lower task success and raise "
          "cost by more than 20%, because agents follow instructions that are not needed for the task. Lulla et "
          "al. [@lulla2026agentsmd] found lower runtime and fewer output tokens when the files are concise and "
          "written by the developers themselves. Anthropic's engineering guidance [@anthropic2025context] "
          "recommends a hybrid: some context placed up front and the rest fetched just in time through tools. "
          "These findings shaped how our system hands its plan to an agent."),
    ("h2", "2.2 Comparative Analysis of Existing Work"),
    ("p", "{tab:lit} summarises the most relevant studies, the technique each one uses, its data or domain, and "
          "the limitation that matters for our problem."),
    ("table", "Comparison of Existing Work", ["S.No", "Author & Year", "Method / Technique", "Dataset / Domain",
                                              "Limitation"],
     [["1", "Lewis et al., 2020", "Dense retrieval + generator (RAG)", "Open-domain question answering",
       "Fixed-size text chunks; no program structure"],
      ["2", "Parvez et al., 2021", "Retrieve similar functions, then generate", "Code generation and summarisation",
       "Function-level only; ignores repository links"],
      ["3", "Zhang et al., 2023", "Iterative retrieval and generation (RepoCoder)", "Repository-level completion",
       "Targets completion; no impact analysis"],
      ["4", "Shrivastava et al., 2023", "Learned repository prompt proposals", "Code completion (Java)",
       "Needs training; single-line completion"],
      ["5", "Jimenez et al., 2024", "Benchmark of real GitHub issues, BM25 baseline", "12 Python repositories",
       "An evaluation, not a context tool"],
      ["6", "Xia et al., 2024", "Hierarchical localisation, then repair", "SWE-bench Lite issues",
       "Several LLM calls per issue"],
      ["7", "Ouyang et al., 2025", "Line-level repository graph for agents", "SWE-bench Lite",
       "Two-hop context hurt; relies on an LLM agent"],
      ["8", "Shi et al., 2025", "Perplexity ranking + knapsack (LongCodeZip)", "Completion, summarisation, QA",
       "Needs a scoring language model per query"],
      ["9", "Gloaguen et al., 2026", "Evaluation of agent context files", "Coding-agent benchmarks",
       "Shows harm of unneeded context; no remedy"],
      ["10", "Kryvosheieva et al., 2025", "Code embeddings from code LLMs", "Code retrieval benchmarks",
       "0.5B parameters; slow to index on CPU"],
      ["11", "Liu et al., 2024", "Cross-file retrieval and completion (RepoBench)", "Python and Java repositories",
       "Line completion only"],
      ["12", "Ding et al., 2023", "Cross-file completion benchmark (CrossCodeEval)", "Four languages",
       "Measures completion, not edit planning"],
      ["13", "Yang et al., 2024", "Agent-computer interface (SWE-agent)", "SWE-bench",
       "Many turns spent on navigation"],
      ["14", "Jiang et al., 2023", "Perplexity-based prompt compression (LLMLingua)", "Natural-language prompts",
       "Token deletion unsafe for code"]],
     [0.45, 1.25, 1.55, 1.3, 1.5], "lit"),
    ("h2", "2.3 Research Gap"),
    ("p", "Three gaps stand out. First, retrieval methods for code either ignore the dependency graph or use it to "
          "add more context, and the RepoGraph result shows that adding graph context indiscriminately can hurt. "
          "No reviewed tool uses the call graph as evidence that reorders what text retrieval already found. "
          "Second, compression methods either use a fixed rule or need a language model to score every chunk; "
          "a budgeted compressor that works from retrieval ranks alone, in milliseconds, is missing. Third, "
          "almost no work measures what context does to a real coding agent's behaviour, and the studies that "
          "do show that confident but unnecessary context can make agents worse. A context tool should therefore "
          "say how much its output can be trusted."),
    ("p", "This project addresses all three: graph corroboration in place of score inheritance, a knapsack "
          "packer driven by a measured rank prior, and a confidence gate that decides whether a plan is "
          "presented as a directive or as unverified leads, all evaluated on held-out repositories and with "
          "real agent runs."),
    ("h2", "2.4 Summary"),
    ("p", "Existing work establishes that retrieval quality limits code generation, that repository structure "
          "carries useful signal, and that compression and agent context can help or harm depending on how "
          "they are done. What is missing is a lightweight middleware that combines these ideas, works on a "
          "laptop CPU, and is evaluated end to end. The next chapter turns this into concrete requirements."),
]

CH3 = [
    ("h1", "CHAPTER 3: REQUIREMENT ANALYSIS"),
    ("h2", "3.1 Software Requirements"),
    ("table", "Software Requirements", ["Category", "Details"],
     [["Operating System", "Windows 10/11 (development and tests); Linux and macOS supported by the Python code"],
      ["Programming Language(s)", "Python 3.13 (backend, benchmark), JavaScript with React 19 (frontend)"],
      ["Frameworks / Libraries", "FastAPI 0.141, Uvicorn, PyTorch 2.13 (CPU), Transformers 5.14, FAISS-CPU 1.14, "
                                 "NetworkX 3.6, tree-sitter 0.26 with tree-sitter-language-pack, MCP SDK 2.0, "
                                 "tiktoken, NumPy, SciPy, Matplotlib"],
      ["Database", "No database server; on-disk JSON and NumPy caches (index cache, content-hash embedding cache)"],
      ["IDE / Tools", "Visual Studio Code, Git, Node.js and npm, Claude Code CLI (agent study), Playwright "
                      "(screenshots)"]],
     [1.7, 4.1], "sw"),
    ("h2", "3.2 Hardware Requirements"),
    ("table", "Hardware Requirements", ["Component", "Specification"],
     [["Processor", "Intel Core i5-12500H (12th generation) or any recent 64-bit x86 CPU"],
      ["RAM", "16 GB (8 GB is enough for one repository; running several indexers in parallel needs more)"],
      ["Storage", "About 1 GB for the embedding model and caches, plus the repositories being indexed"],
      ["GPU (if any)", "Not required; all results were produced on the CPU (an RTX 3050 was present but unused)"]],
     [1.7, 4.1], "hw"),
    ("h2", "3.3 Functional Requirements"),
    ("ul", ["**FR1:** Index a repository: parse source files, build the dependency graph and the search indexes, "
            "and reuse cached work for unchanged files.",
            "**FR2:** Given a change request, return a change plan listing files to edit, target functions with "
            "line ranges and code, impacted callers and related signatures.",
            "**FR3:** Fit the plan or answer context into a configurable token budget.",
            "**FR4:** Report a confidence score and present low-confidence plans as leads only.",
            "**FR5:** Answer free-text questions about the repository using compressed context and a language model.",
            "**FR6:** Expose the same functions to coding agents through an MCP server and a Claude Code hook.",
            "**FR7:** Export a persistent repository map (report, graph JSON and an interactive HTML view).",
            "**FR8:** Provide symbol lookup, file outlines and callers/callees of any function."]),
    ("h2", "3.4 Non-Functional Requirements"),
    ("p", "**Performance:** a plan must be produced in well under a second once the repository is indexed "
          "(measured: 30-100 ms), and re-indexing after a commit should take seconds, not minutes. "
          "**Scalability:** query latency and memory must stay usable for repositories of tens of thousands of "
          "symbols. **Reliability:** several indexers running at once must not corrupt shared caches, and results "
          "must be reproducible run to run. **Privacy:** source code stays on the developer's machine except for "
          "the compressed context sent to the language model in chat mode. **Usability:** a developer should get a "
          "plan from a single command, a browser form or automatically inside Claude Code. **Portability:** no "
          "native build toolchain or GPU should be required."),
    ("h2", "3.5 Feasibility Study"),
    ("ul", ["**Technical feasibility:** every component uses mature open-source libraries (tree-sitter, FAISS, "
            "NetworkX, FastAPI). Pre-trained embedding models are used as they are, so no training "
            "infrastructure is needed, and the whole pipeline runs on a student laptop.",
            "**Economic feasibility:** the software is free and open source. The only paid component was the "
            "agent study: about $14.69 for the first Claude Opus 5 study and about $4.80 for the 272 runs of the "
            "second study (256 study runs and a 16-run pilot), which is small for a research evaluation.",
            "**Operational feasibility:** the system fits into tools developers already use. Claude Code picks up "
            "the plan automatically through a hook, MCP-capable editors call it as a tool, and others can paste "
            "the brief from the web interface."]),
    ("h2", "3.6 Stakeholders"),
    ("p", "The primary users are software developers who work with AI coding assistants and want them to spend "
          "fewer tokens and less time searching. Coding agents themselves are the direct consumers of the change "
          "plan. Teams that pay for agent usage benefit from lower token use. Researchers and students studying "
          "context selection can reuse the benchmark, the task sets and the scripts. Finally, the project guide "
          "and the department are stakeholders as evaluators of the work."),
]
