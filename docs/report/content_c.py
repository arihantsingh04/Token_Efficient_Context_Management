"""Report content, part C: Chapters 6 and 7, references, research paper details and appendices."""

CH6 = [
    ("h1", "CHAPTER 6: RESULTS AND DISCUSSION"),
    ("h2", "6.1 Experimental Setup"),
    ("p", "All experiments follow the procedure in {fig:bench}. We mined commits that change one to three existing "
          "Python files, skipping commits about versions, documentation or formatting. The commit message became "
          "the task and the functions overlapping the diff became the answer key. Before each task the "
          "repository was checked out at the parent commit and indexed, so the system never saw the fix. This is "
          "the localisation protocol used by SWE-bench-style work [@jimenez2024swebench, @xia2024agentless]."),
    ("fig", "assets/benchmark_flow.png", "Evaluation Procedure", 5.0, "bench"),
    ("p", "The 120 development tasks (click, flask, httpx, requests) were used for building and tuning. The 60 "
          "held-out tasks (werkzeug, starlette) were mined before any new setting was chosen and scored only "
          "once, after everything had been frozen. Tuned values were picked leave-one-repository-out: chosen on "
          "three development repositories and checked on the fourth. Every comparison is paired by task, with a "
          "10,000-sample bootstrap confidence interval and a Wilcoxon signed-rank test. Metrics are File-Recall@k "
          "and Function-Recall@k (share of correct files or functions in the top k), Hit@10, mean reciprocal "
          "rank (MRR) of the first correct function, and token counts from the cl100k tokenizer [@tiktoken]. All "
          "runs used the laptop CPU of {tab:hw}. In the agent study Claude Code ran headless with the shell, web "
          "access and sub-agents disabled and a 25-turn cap, on 32 tasks of which 16 came from held-out "
          "repositories."),
    ("h2", "6.2 Output Screenshots"),
    ("p", "{fig:uichat}(a) shows the question mode. Asked where the session cookie is signed, the system sent "
          "1,513 tokens of compressed context instead of the 84,479 tokens of the files involved, and the model "
          "named the right file, method and line. {fig:uichat}(b) shows the other side of the confidence gate. "
          "For a vaguely worded task the top score was only 0.50, so the plan is labelled low confidence and "
          "reduced to candidate symbols that the agent should verify before editing."),
    ("fig", "assets/ui_pair.png", "Question Answering over Compressed Context (a) and a Low-Confidence Plan "
            "Presented as Leads Only (b)", 5.8, "uichat"),
    ("p", "{fig:graph} is the interactive dependency graph exported for flask (104 files, 1,602 symbols). "
          "Searching for `redirect` jumps to the function and lists its 16 callers and 2 callees, which is the "
          "impact analysis a developer needs before changing a signature."),
    ("fig", "assets/graph_html.png", "Interactive Dependency Graph with the Callers of a Function", 4.0, "graph"),
    ("p", "{fig:demo} is a live run of the agent demonstration on a held-out task. With the plan in its prompt, "
          "Claude Code finished in 13 turns instead of 18 and with 6 reads instead of 9, and both runs edited "
          "the correct function."),
    ("fig", "assets/console_demo.png", "Live Agent Comparison on a Held-Out Task", 4.6, "demo"),
    ("h2", "6.3 Performance Evaluation"),
    ("p", "**Retrieval ablation.** {tab:perf} compares the retrievers of the first version on the 120 "
          "development tasks. Fusing the two signals beats either alone at function level, and the embedding "
          "model alone is the weakest of the four, because commit messages often name identifiers that BM25 "
          "matches exactly. The graph step added recall but lowered MRR, which the second version fixed."),
    ("table", "Performance Results of the Retrievers (Development Set, Recall and Hit in %)",
     ["Model / Method", "File R@10", "Func R@5", "Func R@10", "Hit@5", "MRR"],
     [["BM25 only", "68.1", "29.6", "36.4", "41.6", "0.276"],
      ["UniXcoder only", "60.0", "21.2", "29.3", "31.9", "0.210"],
      ["Hybrid (BM25 + UniXcoder)", "68.1", "29.4", "38.9", "41.6", "0.277"],
      ["Hybrid + graph (version 1)", "67.9", "30.0", "41.3", "40.7", "0.246"]],
     [2.1, 0.75, 0.75, 0.75, 0.7, 0.7], "perf"),
    ("p", "**Development versus held-out.** {tab:v2} is the most important table in this report. The second "
          "version improves every development metric (MRR 0.246 to 0.338, p = 0.0001), but the same change "
          "makes no significant difference on the held-out repositories (MRR 0.427 to 0.435, p = 0.66). The "
          "development gain was largely fitted to those four repositories. Replacing UniXcoder with the stronger "
          "jina embedder, with nothing re-tuned, is the best system on all six held-out metrics; the "
          "Function-R@10 gain of 6.6 points has a bootstrap interval of 0.2 to 13.7 points but a Wilcoxon p of "
          "0.07, so we report it as a consistent direction rather than a proven gain."),
    ("table", "Localisation on Development and Held-Out Tasks (Recall and Hit in %)",
     ["Set", "System", "File R@5", "File R@10", "Func R@10", "Hit@10", "MRR"],
     [["Development", "Version 1", "58.8", "67.9", "41.3", "54.0", "0.246"],
      ["Development", "Version 2", "67.8", "75.6", "45.5", "60.2", "0.338"],
      ["Held-out", "Version 1", "68.9", "75.8", "46.9", "63.8", "0.427"],
      ["Held-out", "Version 2", "67.2", "76.4", "42.7", "63.8", "0.435"],
      ["Held-out", "Version 2 + jina", "73.6", "80.3", "49.3", "67.2", "0.478"]],
     [1.05, 1.35, 0.7, 0.7, 0.7, 0.65, 0.65], "v2"),
    ("p", "**Context size.** The change plan is small whatever the repository size. On the development "
          "repositories the first version's plan averaged 2,943 tokens against 69,573 for the files it drew "
          "from and 142,102 for the whole repository (95.8% and 97.9% smaller). The second version's plan is "
          "19% smaller again (2,385 tokens) and contains more of the correct functions (43.6% against 38.8%). "
          "On the held-out repositories it averages 2,057 tokens against 96,622, a 97.9% reduction."),
    ("p", "**Adaptive compression.** {fig:comp} and {tab:comp} compare the packer with plain truncation (full "
          "code in rank order until the budget runs out) at equal token spend. At the budgets a plan uses, the "
          "packer shows the model far more of the code it needs, never less on any task, while full-code "
          "coverage stays statistically the same. Truncation needs about 3,500 tokens to show what the packer "
          "shows at 1,900."),
    ("fig", "../figures/fig_v2_compression.png", "Share of Needed Symbols Shown versus Context Size", 4.8, "comp"),
    ("table", "Adaptive Packer versus Truncation at the Same Budget (Percentage Points)",
     ["Set", "Budget (tokens)", "Gold symbols shown", "Gold in full code", "Tasks better / worse", "p-value"],
     [["Development", "2,000", "+16.6", "+2.9 (n.s.)", "31 / 0", "< 0.0001"],
      ["Held-out", "1,500", "+11.7", "-5.0 (n.s.)", "14 / 0", "0.0009"],
      ["Held-out", "2,000", "+15.0", "-0.3 (n.s.)", "16 / 0", "0.0004"],
      ["Held-out", "3,000", "+9.3", "+3.2 (n.s.)", "10 / 0", "0.002"]],
     [1.0, 0.95, 1.05, 1.05, 1.0, 0.75], "comp"),
    ("p", "**Effect on coding agents.** The first study offered the plan to Claude Opus 5 as an MCP tool: the "
          "agent called it in only 3 of 8 runs and cost rose from $0.60 to $0.81 per run. In the second study the "
          "plan was placed in the prompt with the confidence gate. {tab:agent} and {fig:agent} show the paired "
          "results over 32 tasks. Both models needed about a quarter fewer turns and a third or more fewer reads "
          "and searches, and finished 16-23% faster, including on the held-out repositories. Dollar cost barely "
          "moved, because the reads that the plan replaces are mostly cheap cached tokens while the plan itself "
          "is new text. Correctness changed by an amount the study cannot separate from noise."),
    ("table", "Gated Plan in the Prompt versus Baseline (32 Tasks, Paired)",
     ["Metric", "Haiku 5.5 change", "p-value", "Sonnet 5.5 change", "p-value"],
     [["Turns", "-25%", "0.0003", "-27%", "< 0.0001"],
      ["Read / Grep / Glob calls", "-34%", "0.0003", "-43%", "0.0001"],
      ["Input tokens (incl. cache)", "-17%", "0.0002", "-17%", "0.0003"],
      ["Wall time", "-16%", "0.0003", "-23%", "0.004"],
      ["Cost (USD)", "-10%", "0.09", "+5%", "0.17"],
      ["Correct function edited", "89% to 85%", "0.59", "97% to 88%", "0.38"]],
     [2.0, 1.05, 0.8, 1.15, 0.8], "agent"),
    ("fig", "../figures/fig_v2_agent.png", "Change in Agent Work with the Gated Plan (95% Confidence Intervals)",
     4.4, "agent"),
    ("p", "**Answer quality in chat mode.** In a six-question pilot with Gemini 2.5 Flash-Lite, compressed context "
          "found the right file every time with 15 times fewer prompt tokens (7,125 against 108,022) and a "
          "seventh of the latency (2.2 s against 15.2 s), but named the right function in 4 of 6 cases against "
          "6 of 6 with full files. The free-tier quota ran out after six questions, so this remains a pilot."),
    ("p", "**Scalability.** {tab:scale} measures seven repositories, each in a fresh process with an empty cache. "
          "Django's first-index time is estimated from the per-symbol cost of the others because embedding 45,000 "
          "symbols on a CPU takes hours; its other numbers are measured. From 770 to 45,073 symbols the plan "
          "time grows only from 31 to 98 ms and memory from 1.2 to 1.5 GB, and an agent restart that loads the "
          "cache stays under 4 seconds. The first index is the expensive step, at about four minutes per "
          "thousand symbols."),
    ("table", "Scalability on a Laptop CPU (UniXcoder)",
     ["Repository", "Symbols", "First index", "Cache load", "Re-index after 1-file edit", "Plan (ms)",
      "Peak RAM (MB)"],
     [["requests", "770", "188 s", "0.34 s", "1.0 s", "31", "1,184"],
      ["httpx", "1,243", "295 s", "0.17 s", "0.7 s", "33", "1,220"],
      ["flask", "1,602", "364 s", "0.12 s", "1.0 s", "30", "1,184"],
      ["click", "1,803", "471 s", "0.12 s", "1.1 s", "39", "1,199"],
      ["starlette", "2,030", "493 s", "0.38 s", "1.3 s", "35", "1,219"],
      ["werkzeug", "2,587", "748 s", "0.22 s", "2.1 s", "39", "1,194"],
      ["django", "45,073", "about 3.2 h*", "3.8 s", "27.9 s", "98", "1,471"]],
     [1.0, 0.75, 0.9, 0.8, 1.15, 0.65, 0.85], "scale"),
    ("p", "*Estimated; parsing and indexing without the embedding step took 28 s. The import-resolver fix cut "
          "django's re-index from 43.7 s to 27.9 s."),
    ("h2", "6.4 Comparison with Existing Work"),
    ("p", "{tab:cmp} places the system next to the approaches reviewed in Chapter 2. Features of the other "
          "approaches are taken from their published descriptions; we did not re-measure them. LongCodeZip "
          "[@shi2025longcodezip] is the closest compressor, but it scores chunks with a language model on every "
          "query, while ours needs only retrieval ranks and a tokenizer. Aider's repository map [@aider2024] fits a "
          "budget but lists no callers. RepoGraph [@ouyang2025repograph] and Agentless [@xia2024agentless] work "
          "inside agent pipelines that call an LLM at each stage. None of them tells the agent how far to trust "
          "the context, which the agent study showed to matter."),
    ("table", "Comparison with Existing Approaches",
     ["Feature", "Text RAG", "Aider map", "LongCodeZip", "RepoGraph", "This work"],
     [["Uses program structure", "No", "Yes", "Partly", "Yes", "Yes"],
      ["Impact analysis (callers)", "No", "No", "No", "Yes", "Yes"],
      ["Enforces a token budget", "Yes", "Yes", "Yes", "No", "Yes"],
      ["Several detail levels per symbol", "No", "No", "Yes", "No", "Yes"],
      ["Needs no LLM call to select", "Yes", "Yes", "No", "No", "Yes"],
      ["Confidence-aware hand-off", "No", "No", "No", "No", "Yes"],
      ["Held-out and agent evaluation", "-", "-", "-", "Yes", "Yes"]],
     [2.0, 0.75, 0.8, 0.9, 0.85, 0.75], "cmp"),
    ("h2", "6.5 Discussion"),
    ("p", "Three results hold up on data that played no part in building the system: the adaptive compressor "
          "shows the model much more of the code it needs within the same budget, the gated plan cuts the work "
          "an agent does by a quarter to a third, and the confidence score separates good plans from bad ones "
          "(72% of confident held-out plans were right against 17% of the rest). The engineering fixes are "
          "confirmed by tests."),
    ("p", "Two results are negative and we report them as such. Ranking changes that improved the development "
          "repositories did not transfer, which is why the held-out split exists. Fewer tokens did not become "
          "lower cost, because prompt caching already makes repeated reading cheap. One failure is worth "
          "naming: on the held-out task \"clean up on client disconnect\" a confident plan led Haiku to the wrong "
          "file in all three runs while the baseline found the right one each time, so the gate reduces harm but "
          "does not remove it. Finally, our correctness measure counts valid alternative fixes as misses, and a "
          "test-based check would make the agent results firmer."),
]

CH7 = [
    ("h1", "CHAPTER 7: CONCLUSION AND FUTURE SCOPE"),
    ("h2", "7.1 Conclusion"),
    ("p", "The project set six objectives and met each of them. Repositories are represented as dependency "
          "graphs built with tree-sitter for sixteen languages. Hybrid retrieval with graph corroboration finds "
          "three in four of the files a change touches. The prototype works through a web interface, a REST API, "
          "an MCP server and an automatic Claude Code hook. The adaptive compressor fits context into a budget "
          "and shows 15 percentage points more of the needed code than truncation on held-out repositories. The "
          "evaluation covers 180 commit-derived tasks, 60 of them held out, and 256 agent runs on two models, "
          "where the plan cut turns by about a quarter and reads by about a third. Profiling-driven fixes made "
          "the framework safe under concurrency and usable at 45,000 symbols."),
    ("p", "The broader lesson is that a context tool for agents should be judged on code it was not tuned on "
          "and on what the agent actually does. Precise, clearly labelled context reduced agent work; more "
          "context, or context presented with false confidence, did not."),
    ("h2", "7.2 Limitations"),
    ("p", "Ranking is still the bottleneck: Function-Recall@10 is between 43% and 49%. The confidence threshold "
          "was calibrated on commit messages with UniXcoder, so vague prompts can still score as confident and "
          "another embedding model needs its own threshold. Agent correctness was judged by the edited function, "
          "not by running tests. Call edges are matched by name and dynamic behaviour is invisible to static "
          "analysis. The first index of a large repository is slow on a CPU, and all benchmarks cover Python "
          "only."),
    ("h2", "7.3 Future Scope"),
    ("ul", ["Train a small reranker on the labelled tasks and tune a fusion weight for the jina embedder.",
            "Add a per-file parse cache so large repositories re-index in a few seconds.",
            "Measure agent correctness by running each repository's test suite after the edit.",
            "Run the same benchmark on JavaScript, Java and Go repositories using the existing parsers.",
            "Calibrate the confidence gate per embedding model and per kind of prompt.",
            "Use a GPU or a smaller distilled embedder to cut first-index time on large codebases."]),
]

REFERENCES = {
    "chen2021codex": "M. Chen, J. Tworek, H. Jun, Q. Yuan, H. P. de Oliveira Pinto, J. Kaplan, et al., \"Evaluating large language models trained on code,\" arXiv preprint arXiv:2107.03374, 2021.",
    "roziere2023codellama": "B. Rozière, J. Gehring, F. Gloeckle, S. Sootla, I. Gat, X. E. Tan, et al., \"Code Llama: Open foundation models for code,\" arXiv preprint arXiv:2308.12950, 2023.",
    "vaswani2017attention": "A. Vaswani, N. Shazeer, N. Parmar, J. Uszkoreit, L. Jones, A. N. Gomez, Ł. Kaiser, and I. Polosukhin, \"Attention is all you need,\" in Proc. NeurIPS, 2017, pp. 5998-6008.",
    "liu2024lost": "N. F. Liu, K. Lin, J. Hewitt, A. Paranjape, M. Bevilacqua, F. Petroni, and P. Liang, \"Lost in the middle: How language models use long contexts,\" Trans. Assoc. Comput. Linguist., vol. 12, pp. 157-173, 2024.",
    "lewis2020rag": "P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, et al., \"Retrieval-augmented generation for knowledge-intensive NLP tasks,\" in Proc. NeurIPS, 2020, pp. 9459-9474.",
    "karpukhin2020dpr": "V. Karpukhin, B. Oğuz, S. Min, P. Lewis, L. Wu, S. Edunov, D. Chen, and W. Yih, \"Dense passage retrieval for open-domain question answering,\" in Proc. EMNLP, 2020, pp. 6769-6781.",
    "parvez2021redcoder": "M. R. Parvez, W. Ahmad, S. Chakraborty, B. Ray, and K. Chang, \"Retrieval augmented code generation and summarization,\" in Findings of EMNLP, 2021, pp. 2719-2734.",
    "zhang2023repocoder": "F. Zhang, B. Chen, Y. Zhang, J. Liu, D. Zan, Y. Mao, J. Lou, and W. Chen, \"RepoCoder: Repository-level code completion through iterative retrieval and generation,\" in Proc. EMNLP, 2023, pp. 2471-2484.",
    "shrivastava2023rlpg": "D. Shrivastava, H. Larochelle, and D. Tarlow, \"Repository-level prompt generation for large language models of code,\" in Proc. ICML, 2023, pp. 31693-31715.",
    "aider2024": "P. Gauthier, \"Repository map,\" Aider documentation. [Online]. Available: https://aider.chat/docs/repomap.html (accessed Nov. 20, 2026).",
    "ouyang2025repograph": "S. Ouyang, W. Yu, K. Ma, Z. Xiao, Z. Zhang, M. Jia, J. Han, H. Zhang, and D. Yu, \"RepoGraph: Enhancing AI software engineering with repository-level code graph,\" in Proc. ICLR, 2025.",
    "jimenez2024swebench": "C. E. Jimenez, J. Yang, A. Wettig, S. Yao, K. Pei, O. Press, and K. Narasimhan, \"SWE-bench: Can language models resolve real-world GitHub issues?\" in Proc. ICLR, 2024.",
    "xia2024agentless": "C. S. Xia, Y. Deng, S. Dunn, and L. Zhang, \"Agentless: Demystifying LLM-based software engineering agents,\" arXiv preprint arXiv:2407.01489, 2024.",
    "wang2024coderag": "Z. Z. Wang, A. Asai, X. V. Yu, F. F. Xu, Y. Xie, G. Neubig, and D. Fried, \"CodeRAG-Bench: Can retrieval augment code generation?\" arXiv preprint arXiv:2406.14497, 2024.",
    "liu2024repobench": "T. Liu, C. Xu, and J. McAuley, \"RepoBench: Benchmarking repository-level code auto-completion systems,\" in Proc. ICLR, 2024.",
    "ding2023crosscodeeval": "Y. Ding, Z. Wang, W. U. Ahmad, H. Ding, M. Tan, N. Jain, et al., \"CrossCodeEval: A diverse and multilingual benchmark for cross-file code completion,\" in Proc. NeurIPS Datasets and Benchmarks Track, 2023.",
    "yang2024sweagent": "J. Yang, C. E. Jimenez, A. Wettig, K. Lieret, S. Yao, K. Narasimhan, and O. Press, \"SWE-agent: Agent-computer interfaces enable automated software engineering,\" in Proc. NeurIPS, 2024.",
    "zhang2024autocoderover": "Y. Zhang, H. Ruan, Z. Fan, and A. Roychoudhury, \"AutoCodeRover: Autonomous program improvement,\" in Proc. ACM SIGSOFT ISSTA, 2024, pp. 1592-1604.",
    "husain2019codesearchnet": "H. Husain, H.-H. Wu, T. Gazit, M. Allamanis, and M. Brockschmidt, \"CodeSearchNet challenge: Evaluating the state of semantic code search,\" arXiv preprint arXiv:1909.09436, 2019.",
    "jiang2023llmlingua": "H. Jiang, Q. Wu, C.-Y. Lin, Y. Yang, and L. Qiu, \"LLMLingua: Compressing prompts for accelerated inference of large language models,\" in Proc. EMNLP, 2023, pp. 13358-13376.",
    "feng2020codebert": "Z. Feng, D. Guo, D. Tang, N. Duan, X. Feng, M. Gong, et al., \"CodeBERT: A pre-trained model for programming and natural languages,\" in Findings of EMNLP, 2020, pp. 1536-1547.",
    "guo2022unixcoder": "D. Guo, S. Lu, N. Duan, Y. Wang, M. Zhou, and J. Yin, \"UniXcoder: Unified cross-modal pre-training for code representation,\" in Proc. ACL, 2022, pp. 7212-7225.",
    "kryvosheieva2025jina": "D. Kryvosheieva, S. Sturua, M. Günther, and H. Xiao, \"Efficient code embeddings from code generation models,\" in NeurIPS Workshop on Deep Learning for Code, 2025, arXiv:2508.21290.",
    "robertson2009bm25": "S. Robertson and H. Zaragoza, \"The probabilistic relevance framework: BM25 and beyond,\" Found. Trends Inf. Retr., vol. 3, no. 4, pp. 333-389, 2009.",
    "gandhi2025repo": "S. Gandhi, L. Gao, and J. Callan, \"Repository-level code search with neural retrieval methods,\" arXiv preprint arXiv:2502.07067, 2025.",
    "shi2025longcodezip": "Y. Shi, Y. Qian, H. Zhang, B. Shen, and X. Gu, \"LongCodeZip: Compress long context for code language models,\" in Proc. IEEE/ACM ASE, 2025, arXiv:2510.00446.",
    "gloaguen2026agentsmd": "T. Gloaguen, N. Mündler-Sasahara, M. N. Müller, V. Raychev, and M. Vechev, \"Evaluating AGENTS.md: Are repository-level context files helpful for coding agents?\" arXiv preprint arXiv:2602.11988, 2026.",
    "lulla2026agentsmd": "J. L. Lulla, S. Mohsenimofidi, M. Galster, J. M. Zhang, S. Baltes, and C. Treude, \"On the impact of AGENTS.md files on the efficiency of AI coding agents,\" arXiv preprint arXiv:2601.20404, 2026.",
    "anthropic2025context": "Anthropic, \"Effective context engineering for AI agents,\" Anthropic Engineering. [Online]. Available: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents (accessed Nov. 20, 2026).",
    "johnson2021faiss": "J. Johnson, M. Douze, and H. Jégou, \"Billion-scale similarity search with GPUs,\" IEEE Trans. Big Data, vol. 7, no. 3, pp. 535-547, 2021.",
    "treesitter": "M. Brunsfeld et al., \"Tree-sitter: An incremental parsing system for programming tools,\" GitHub repository. [Online]. Available: https://github.com/tree-sitter/tree-sitter (accessed Nov. 20, 2026).",
    "hagberg2008networkx": "A. A. Hagberg, D. A. Schult, and P. J. Swart, \"Exploring network structure, dynamics, and function using NetworkX,\" in Proc. SciPy, 2008, pp. 11-15.",
    "ramirez2023fastapi": "S. Ramírez, \"FastAPI: Modern, fast web framework for building APIs with Python,\" Official documentation. [Online]. Available: https://fastapi.tiangolo.com (accessed Nov. 20, 2026).",
    "anthropic2024mcp": "Anthropic, \"Model Context Protocol specification,\" Technical documentation. [Online]. Available: https://modelcontextprotocol.io (accessed Nov. 20, 2026).",
    "tiktoken": "OpenAI, \"tiktoken: A fast BPE tokeniser for use with OpenAI's models,\" GitHub repository. [Online]. Available: https://github.com/openai/tiktoken (accessed Nov. 20, 2026).",
    "anthropic2026models": "Anthropic, \"Claude models overview,\" Technical documentation. [Online]. Available: https://docs.anthropic.com (accessed Nov. 20, 2026).",
}

PAPER_TITLE = "Enhancing Coding Agent Performance and Cost Efficiency Using Dependency Awareness"
PAPER_ROWS = [
    ("Paper Title", PAPER_TITLE),
    ("Authors", "Aayush Verma, Amit Kumar Yadav, Andliv Shukla, Arihant Singh, Deepak Aneja"),
    ("Conference / Journal Name Paper Submitted", "[Conference Name]"),
    ("Conference", "[Conference details: venue and dates]"),
    ("Scopus Indexed (Yes)", "[Yes / No]"),
    ("Date of Submission", "[DD/MM/YYYY]"),
    ("Paper ID", "[Paper ID]"),
    ("Acceptance Status", "Accepted (acceptance e-mail received)"),
    ("Registration Status (Completed / Pending)", "Pending"),
    ("Registration ID / Receipt No.", "Not yet issued (registration pending)"),
    ("Acceptance Status (Accepted / Under Review / Communicated)", "Accepted"),
    ("Presentation Date", "[DD/MM/YYYY]"),
    ("Publication Date", "[DD/MM/YYYY]"),
]
PAPER_SECTIONS = [
    ("A: Research Paper 1", "[Attach a copy]"),
    ("B: Plagiarism Report of Research Paper 1 (Similarity and AI)", "[Attach a copy]"),
    ("C: Communication mail of submission/acceptance.", "[Attach proof]"),
    ("D: Research Paper 1 submitted in Scopus Indexed Conference.", "[Attach proof]"),
    ("E: Research Paper 1 Presentation certificate proof.", "[Attach proof]"),
]

GANTT_HEAD = ["Activity", "Week 1-2", "Week 3-4", "Week 5-6", "Week 7-8", "Week 9-10", "Week 11-12"]
GANTT = [
    ("Requirement gathering", [1, 0, 0, 0, 0, 0]),
    ("Literature review", [1, 1, 0, 0, 0, 0]),
    ("Design", [0, 1, 1, 0, 0, 0]),
    ("Implementation", [0, 0, 1, 1, 1, 0]),
    ("Testing", [0, 0, 0, 1, 1, 1]),
    ("Report & paper writing", [0, 0, 0, 0, 1, 1]),
]

APPENDIX = [
    ("h1", "APPENDIX"),
    ("h2", "Appendix A: Gantt Chart"),
    ("gantt",),
    ("note", "(Shaded cells mark the weeks in which each activity was carried out.)"),
    ("h2", "Appendix B: Source Code"),
    ("p", "The complete source code, the mined task sets, every per-task result and the scripts that regenerate "
          "the tables in Chapter 6 are in the project repository: "
          "https://github.com/arihantsingh04/Token_Efficient_Context_Management. {tab:files} lists the main files."),
    ("table", "Main Source Files", ["File", "Lines", "Responsibility"],
     [["backend/engine.py", "619", "Indexing, retrieval, change plan, confidence gate"],
      ["backend/graph.py", "313", "Dependency graph and import resolution"],
      ["backend/languages.py, parser.py", "624", "Tree-sitter rules for 16 languages"],
      ["backend/compression.py", "133", "Adaptive knapsack packer and skeletons"],
      ["backend/lexical.py, embeddings.py", "205", "BM25 inverted index; embedding models and FAISS"],
      ["backend/main.py, mcp_server.py", "437", "REST API and MCP tool server"],
      ["integrations/claude-code/hooks/plan_hook.py", "89", "Automatic plan injection for Claude Code"],
      ["frontend/src/App.js", "227", "React web interface"],
      ["backend/benchmark/ (15 scripts)", "-", "Task mining, retrieval, compression, agent and scale studies"]],
     [2.6, 0.55, 2.65], "files"),
    ("h2", "Appendix C: User Manual"),
    ("ol", ["Install the backend once: create a Python virtual environment in `backend` and install "
            "`requirements.txt`. The first run downloads the embedding model (about 500 MB).",
            "Start the backend with `python main.py`; it listens on http://127.0.0.1:8000.",
            "Start the interface with `npm start` in `frontend` and open it in a browser.",
            "Type the absolute path of a repository and click Build Index ({fig:manual1}). The first index takes a "
            "few minutes on a CPU; later loads take under a second ({fig:manual2}).",
            "Choose Plan a change, describe the task and press Plan. Copy the agent brief into any coding agent, "
            "or let the Claude Code hook inject it automatically.",
            "Choose Ask a question to get an answer grounded in compressed context, or click Build graph to export "
            "the interactive dependency map."]),
    ("fig", "assets/ui_start.png", "Start Screen with a Repository Path Entered", 5.2, "manual1"),
    ("fig", "assets/ui_indexed.png", "Repository Indexed and Ready for Planning", 5.2, "manual2"),
    ("h2", "Appendix D: Plagiarism of Project Report"),
    ("p", "[Attach the plagiarism report of this project report here.]"),
]
