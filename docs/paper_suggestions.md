# Suggestions for "Token-Efficient Repository Chat Using Dependency-Aware Context Selection"

Scope note: paper 1 stays **Python only**. Multi-language support (16 languages, `backend/languages.py`)
is implemented but reserved for paper 2, so keep Section X "Python only" as written and, if you like,
change the last sentence to "This is completed in follow-up work".

## A. Statements in the paper that do not match the code (fix before submission)

| Where | Paper says | Code does | Suggested wording |
|---|---|---|---|
| Abstract, Sec. III-B | edges include *class inheritance* | only `contains`, `imports`, `calls` edges exist | drop "class inheritance", or list it under future work |
| Sec. III-B (2) | import edge goes to `engine::RepoEngine` (a symbol) | import edges are **file to file** (`main.py -> engine.py`) | "we draw an edge from `main.py` to `engine.py`" |
| Sec. VII-A | baseline "matches a simple keyword grep" | baseline is the full text of every file that contains a top-k *retrieval* hit | "the complete source of every file that contains a top-k retrieval hit" |
| Sec. IX | "checks file hashes" | cache manifest is mtime + size per file; the **embedding** cache is content-hashed (new, see below) | "compares file modification times and sizes; embeddings are cached by content hash" |
| Sec. III-C | "pure Python bindings, no C++ compilation" | `faiss-cpu` is a prebuilt wheel containing compiled C++ | "the prebuilt `faiss-cpu` wheel, so no local C++ toolchain is needed" |
| Sec. VI | graph.html "powered by D3.js" | self-contained HTML5 canvas, no external library (ref. [22] then unused) | "a self-contained HTML canvas visualisation with no external dependency" |
| Sec. VII, Table II | token counts | Table II numbers came from a chars/4 estimate | replace with real tokenizer counts (cl100k) from the new benchmark |
| Sec. III-E | Eq. (2) is the whole score | final score is `0.7 * hybrid + 0.3 * dependency` where dependency = 0.9 (caller) or 0.6 (callee) x seed score | add Eq. (3): S_final = 0.7 S + 0.3 D, and define D |
| Sec. V | "six tools" | eight tools (also `build_graph`, `index_repository`) | "eight tools" and add the two rows to Table I |
| Table III | token-reduction % for other tools (50/55/60/65 %) | no source, not measured | remove the row or cite a measurement; reviewers will flag unsourced numbers |

## B. Weaknesses in the current evaluation and what the new benchmark fixes

1. **No ground truth.** Table II and Fig. 2 only show that the output is small and that the graph added
   symbols, not that they were the *right* symbols. The new benchmark mines commits from four public
   repositories (click, requests, httpx, flask): the commit message is the task, the functions the commit
   changed (in the parent version) are the gold answer. Report File-Recall@k, Function-Recall@k, Hit@5 and MRR.
2. **Estimated tokens.** Replace chars/4 with real cl100k token counts (Table "tokens").
3. **One baseline.** Add the ablation table: BM25 only, UniXcoder only, hybrid, hybrid + graph. This is also
   the evidence for the claim "code context is a graph problem": show the *gold* functions recovered only
   through graph edges, instead of counting any graph-added symbol.
4. **Self-evaluation on 9 files.** Keep the self-repo numbers as a worked example if you like, but the headline
   numbers should come from the four external repositories (120 tasks).
5. **No agent-level measurement.** The token claim is about agents, so report the Claude Code experiment:
   same tasks, same model (Claude Opus 5), same prompt, with vs. without the MCP server; total input tokens,
   cost, turns, Read/Grep calls, and whether the gold file/function was edited.
6. **Answer quality (RQ2 of your proposal).** Report the Gemini experiment: no context vs. full files vs.
   compressed context, real prompt tokens, and localisation accuracy.

## C. Suggested structural changes

- **Sec. VII Evaluation** -> split into VII-A Setup (repos, task mining protocol, metrics), VII-B Retrieval quality
  and ablation, VII-C Token cost, VII-D End-to-end agent study, VII-E Answer quality, VII-F Threats to validity.
- **Threats to validity** (new, reviewers expect it): name-based call resolution (false edges on common names),
  commit messages as task proxies (sometimes terse), gold = changed functions (a correct fix could touch others),
  small agent sample (4 tasks, 1 run each, stochastic agent), single model, CPU-only latency.
- **Contribution list**: add "content-hash embedding cache giving incremental re-indexing (a re-index after
  a commit embeds only changed symbols)". It was listed as future work in Sec. X and is now implemented and
  measured (mean re-index time per commit in the benchmark).
- **Related work**: add localisation baselines the benchmark protocol follows: Agentless (Xia et al., 2024,
  file/function localisation), SWE-bench Lite BM25 retrieval baseline (already cite [18]), CodeRAG-Bench
  (Wang et al., 2024), and Aider's repo-map (tree-sitter + PageRank) as the closest engineering analogue.
  Cite Sourcegraph Cody context engine blog for the "Partial" cell in Table III, otherwise mark "n/a".
- **Fig. 2**: replace the 4-task bar chart with the ablation bar chart (Function-Recall@10 per retriever, four
  repos) produced from the benchmark CSV.
- **Algorithm 1**: line 3 should call HybridSearch then *expand* (lines 5-13 are the expansion) and the final
  ranking uses Eq. (3); also note the class-vs-method de-duplication rule and the 5-target cap.
- **Sec. III-D**: mention that BM25 scores are min-max normalised per query (the code divides by the top score)
  and that the identifier text indexed includes path, qualified name, signature, docstring and called names.
- **Sec. IX**: "indexing a 2,400-line project takes 3-4 s" is parse time only; embedding 168 symbols on CPU
  takes about 50 s on the first run and 0.2 s afterwards with the content cache. Say so.
- **Language**: a few informal phrases to tidy ("a bunch of", "does something a bit clever", "weird edge cases",
  "alot", "blooming area of intrest", "LARGE LANGUAGE MODELS" in caps).

## D. What to put where (once numbers are in `backend/benchmark/results/SUMMARY.md`)

- Abstract: replace "upto 85% reduction ... against a full-file baseline" with the measured figures: brief size vs.
  involved files and vs. whole repository, plus Function-Recall@10 / MRR from the ablation, plus the agent-level
  token and cost reduction.
- Table II -> the ablation table (`tab:ablation`). Old Table II can stay as "self-repository example" or be dropped.
- New Table: per-repository localisation (`tab:perrepo`), tokens (`tab:tokens`), agent study (`tab:agent`),
  answer quality (`tab:qa`). LaTeX for all of them is generated in SUMMARY.md.
- Conclusion: quote the graph-only-gold count ("N of M gold functions were reachable only through call edges").

## E. What the numbers say (added after the benchmark ran; details in paper_results_addendum.md)

- Replace the abstract's "upto 85% reduction" with: brief of ~3k tokens vs. ~70k for the involved files
  (95.8% smaller) and ~142k for the whole repository, measured with a real tokenizer on 120 tasks from four
  public repositories; Function-Recall@10 41.3% and File-Recall@10 67.9% against commit-derived ground truth.
- Replace Sec. VII-C's "30-40% of returned symbols were graph-only" with the measured statement: dependency
  expansion adds 2.4 points of Function-Recall@10 and recovers 14 gold symbols (12 tasks) that no text
  retriever ranked, at a cost of 0.03 MRR.
- Add the agent study honestly (Sec. 2.4 of the addendum): with Claude Opus 5 the end-to-end cost did not
  drop on average (adoption 3/8, verification reads persist); one trusted-plan run saved 37%. Frame the
  contribution as retrieval-level efficiency plus a diagnosis of what the agent integration still needs.
- The "Python only" limitation stays for paper 1; the multi-language parser is ready for paper 2.
