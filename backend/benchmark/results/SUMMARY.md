# Benchmark summary

### Retrieval localisation (120 tasks from click, flask, httpx, requests)

**Ablation (pooled). Recall and Hit in %.**

| Retriever | File R@5 | File R@10 | Func R@5 | Func R@10 | Hit@5 | MRR | ms |
|---|---|---|---|---|---|---|---|
| bm25 | 56.0 | 68.1 | 29.6 | 36.4 | 41.6 | 0.276 | 3 |
| dense | 46.1 | 60.0 | 21.2 | 29.3 | 31.9 | 0.210 | 62 |
| hybrid | 56.7 | 68.1 | 29.4 | 38.9 | 41.6 | 0.277 | 58 |
| hybrid+graph | 58.8 | 67.9 | 30.0 | 41.3 | 40.7 | 0.246 | 63 |

**Per repository (hybrid vs. hybrid+graph).**

| Repo | Tasks | Symbols | File R@10 hybrid | File R@10 +graph | Func R@10 hybrid | Func R@10 +graph | MRR +graph |
|---|---|---|---|---|---|---|---|
| click | 30 | 1852 | 71.7 | 66.1 | 40.9 | 38.4 | 0.204 |
| flask | 30 | 1629 | 66.1 | 68.3 | 44.3 | 47.5 | 0.317 |
| httpx | 30 | 1252 | 58.9 | 58.9 | 24.3 | 28.1 | 0.233 |
| requests | 30 | 788 | 75.6 | 78.3 | 45.1 | 50.3 | 0.230 |

**Change-plan size (real cl100k tokens) and plan-level recall.**

| Repo | Brief tokens | Involved files tokens | Whole repo tokens | Saved vs files | Saved vs repo | Plan file recall | Graph-only gold |
|---|---|---|---|---|---|---|---|
| click | 2780 | 95515 | 208233 | 97.1% | 98.7% | 56.7% | 5 |
| flask | 2862 | 63574 | 134670 | 95.5% | 97.9% | 57.2% | 2 |
| httpx | 3091 | 52465 | 134878 | 94.1% | 97.7% | 48.9% | 2 |
| requests | 3040 | 66737 | 90625 | 95.4% | 96.6% | 72.2% | 5 |
| all | 2943 | 69573 | 142102 | 95.8% | 97.9% | 58.8% | 14 |

Re-index per commit: mean 6.7 s (median 1.1 s), mean 16 symbols re-embedded thanks to the content-hash cache.


### Agent experiment (Claude Code, model claude-opus-5, 20 runs)

| Task | Condition | Cost $ | Turns | Input tok | Cache read | Cache new | Out tok | Wall s | Read/Grep/Glob | MCP calls | File hit | Func hit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| click: Preserve declaration order of help opt | baseline | 0.59 | 9 | 16 | 260304 | 40633 | 1993 | 34 | 5 | 0 | 1 | 1 |
| click: Support incremental output in the page | baseline | 0.78 | 16 | 26 | 573083 | 29831 | 7592 | 106 | 12 | 0 | 0 | 0 |
| click: Preserve declaration order of help opt | repo-context | 0.37 | 6 | 10 | 205686 | 23417 | 1112 | 31 | 2 | 1 | 1 | 1 |
| click: Support incremental output in the page | repo-context | 1.22 | 19 | 30 | 900484 | 48510 | 11528 | 171 | 12 | 2 | 0 | 0 |
| flask: Fix IPv6 server name parsing | baseline | 0.55 | 13 | 22 | 443421 | 19989 | 5047 | 70 | 9 | 0 | 1 | 1 |
| flask: Fix IPv6 server name parsing | repo-context | 0.82 | 12 | 22 | 566084 | 36132 | 6848 | 115 | 8 | 0 | 1 | 1 |
| flask: redirect defaults to 303 | baseline | 0.29 | 11 | 14 | 242807 | 11132 | 2141 | 32 | 5 | 0 | 1 | 1 |
| flask: redirect defaults to 303 | repo-context | 0.30 | 11 | 14 | 247160 | 12191 | 2263 | 56 | 5 | 0 | 1 | 1 |
| click: Do not trigger a `BytesWarning` under  | baseline | 0.90 | 24 | 34 | 806515 | 32437 | 7007 | 109 | 21 | 0 | 1 | 1 |
| click: Do not trigger a `BytesWarning` under  | repo-context | 1.63 | 29 | 46 | 1482340 | 58463 | 12272 | 194 | 25 | 0 | 1 | 1 |
| click: Do not trigger a `BytesWarning` under  | repo-context+prompt | 1.19 | 31 | 42 | 1112486 | 38977 | 9889 | 153 | 16 | 8 | 1 | 1 |
| click: Fix double-bracketing of choices in sy | baseline | 0.32 | 12 | 14 | 258171 | 11071 | 3043 | 45 | 9 | 0 | 0 | 0 |
| click: Fix double-bracketing of choices in sy | repo-context | 0.66 | 13 | 18 | 440554 | 33851 | 4058 | 78 | 8 | 1 | 0 | 0 |
| click: Fix double-bracketing of choices in sy | repo-context+prompt | 0.68 | 16 | 28 | 630798 | 25854 | 3998 | 76 | 5 | 7 | 0 | 0 |
| flask: add back opening session on context pu | baseline | 0.58 | 14 | 20 | 460512 | 24822 | 4149 | 58 | 8 | 0 | 1 | 1 |
| flask: add back opening session on context pu | repo-context | 0.65 | 12 | 20 | 456802 | 27203 | 5906 | 96 | 7 | 0 | 1 | 1 |
| flask: add back opening session on context pu | repo-context+prompt | 0.62 | 16 | 24 | 530324 | 22861 | 5006 | 84 | 7 | 4 | 1 | 1 |
| flask: configure and check trusted_hosts | baseline | 0.79 | 17 | 26 | 597413 | 29549 | 7681 | 100 | 11 | 0 | 1 | 1 |
| flask: configure and check trusted_hosts | repo-context | 0.85 | 17 | 24 | 630549 | 33395 | 7909 | 117 | 11 | 0 | 1 | 1 |
| flask: configure and check trusted_hosts | repo-context+prompt | 0.90 | 21 | 30 | 721735 | 30886 | 9252 | 125 | 10 | 4 | 1 | 1 |

**Means per condition.**

| Condition | Runs | Used MCP | Mean cost $ | Mean turns | Mean total input tok | Mean out tok | Mean wall s | Mean Read/Grep/Glob | File hit | Func hit |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 8 | 0/8 | 0.60 | 14.5 | 480233 | 4832 | 69 | 10.0 | 6/8 | 6/8 |
| repo-context | 8 | 3/8 | 0.81 | 14.9 | 650376 | 6487 | 107 | 9.8 | 6/8 | 6/8 |
| repo-context+prompt | 4 | 4/4 | 0.85 | 21.0 | 778511 | 7036 | 110 | 9.5 | 3/4 | 3/4 |

**Paired: baseline vs. the cheapest run that actually called the MCP tools.**

| Task | Tool run | Cost base | Cost tool | Input base | Input tool | Turns base | Turns tool | Func hit base/tool |
|---|---|---|---|---|---|---|---|---|
| click: Preserve declaration order of help | repo-context | 0.59 | 0.37 | 300953 | 229113 | 9 | 6 | 1/1 |
| click: Do not trigger a `BytesWarning` un | repo-context+prompt | 0.90 | 1.19 | 838986 | 1151505 | 24 | 31 | 1/1 |
| click: Fix double-bracketing of choices i | repo-context | 0.32 | 0.66 | 269256 | 474423 | 12 | 13 | 0/0 |
| click: Support incremental output in the  | repo-context | 0.78 | 1.22 | 602940 | 949024 | 16 | 19 | 0/0 |
| flask: add back opening session on contex | repo-context+prompt | 0.58 | 0.62 | 485354 | 553209 | 14 | 16 | 1/1 |
| flask: configure and check trusted_hosts | repo-context+prompt | 0.79 | 0.90 | 626988 | 752651 | 17 | 21 | 1/1 |


### Answer quality with Gemini 2.5 Flash-Lite (6 questions)

| Context | Prompt tokens | Latency s | File correct | Function correct |
|---|---|---|---|---|
| none | 105 | 8.17 | 0.0% | 33.3% |
| full-files | 108022 | 15.15 | 100.0% | 100.0% |
| compressed | 7125 | 2.18 | 100.0% | 66.7% |


## LaTeX

```latex
\begin{table}[t]
\caption{Retrieval ablation on 120 commit-derived tasks (recall and hit rate in \%).}
\label{tab:ablation}
\centering
\begin{tabular}{lrrrrrrr}
\hline
Retriever & File R@5 & File R@10 & Func R@5 & Func R@10 & Hit@5 & MRR & ms \\
\hline
bm25 & 56.0 & 68.1 & 29.6 & 36.4 & 41.6 & 0.276 & 3 \\
dense & 46.1 & 60.0 & 21.2 & 29.3 & 31.9 & 0.210 & 62 \\
hybrid & 56.7 & 68.1 & 29.4 & 38.9 & 41.6 & 0.277 & 58 \\
hybrid+graph & 58.8 & 67.9 & 30.0 & 41.3 & 40.7 & 0.246 & 63 \\
\hline
\end{tabular}
\end{table}

\begin{table}[t]
\caption{Per-repository localisation, hybrid retrieval with and without graph expansion.}
\label{tab:perrepo}
\centering
\begin{tabular}{lrrrrrrr}
\hline
Repo & Tasks & Symbols & File R@10 hybrid & File R@10 +graph & Func R@10 hybrid & Func R@10 +graph & MRR +graph \\
\hline
click & 30 & 1852 & 71.7 & 66.1 & 40.9 & 38.4 & 0.204 \\
flask & 30 & 1629 & 66.1 & 68.3 & 44.3 & 47.5 & 0.317 \\
httpx & 30 & 1252 & 58.9 & 58.9 & 24.3 & 28.1 & 0.233 \\
requests & 30 & 788 & 75.6 & 78.3 & 45.1 & 50.3 & 0.230 \\
\hline
\end{tabular}
\end{table}

\begin{table}[t]
\caption{Agent brief size vs. full files (cl100k tokens).}
\label{tab:tokens}
\centering
\begin{tabular}{lrrrrrrr}
\hline
Repo & Brief tokens & Involved files tokens & Whole repo tokens & Saved vs files & Saved vs repo & Plan file recall & Graph-only gold \\
\hline
click & 2780 & 95515 & 208233 & 97.1% & 98.7% & 56.7% & 5 \\
flask & 2862 & 63574 & 134670 & 95.5% & 97.9% & 57.2% & 2 \\
httpx & 3091 & 52465 & 134878 & 94.1% & 97.7% & 48.9% & 2 \\
requests & 3040 & 66737 & 90625 & 95.4% & 96.6% & 72.2% & 5 \\
all & 2943 & 69573 & 142102 & 95.8% & 97.9% & 58.8% & 14 \\
\hline
\end{tabular}
\end{table}

\begin{table}[t]
\caption{Claude Code (Opus 5) with and without repo-context, same tasks, prompt, turn and budget caps.}
\label{tab:agent}
\centering
\begin{tabular}{lrrrrrrrrrr}
\hline
Condition & Runs & Used MCP & Mean cost $ & Mean turns & Mean total input tok & Mean out tok & Mean wall s & Mean Read/Grep/Glob & File hit & Func hit \\
\hline
baseline & 8 & 0/8 & 0.60 & 14.5 & 480233 & 4832 & 69 & 10.0 & 6/8 & 6/8 \\
repo-context & 8 & 3/8 & 0.81 & 14.9 & 650376 & 6487 & 107 & 9.8 & 6/8 & 6/8 \\
repo-context+prompt & 4 & 4/4 & 0.85 & 21.0 & 778511 & 7036 & 110 & 9.5 & 3/4 & 3/4 \\
\hline
\end{tabular}
\end{table}

\begin{table}[t]
\caption{Paired comparison per task: baseline vs. a run that used plan\_change.}
\label{tab:agentpairs}
\centering
\begin{tabular}{lrrrrrrrr}
\hline
Task & Tool run & Cost base & Cost tool & Input base & Input tool & Turns base & Turns tool & Func hit base/tool \\
\hline
click: Preserve declaration order of help & repo-context & 0.59 & 0.37 & 300953 & 229113 & 9 & 6 & 1/1 \\
click: Do not trigger a `BytesWarning` un & repo-context+prompt & 0.90 & 1.19 & 838986 & 1151505 & 24 & 31 & 1/1 \\
click: Fix double-bracketing of choices i & repo-context & 0.32 & 0.66 & 269256 & 474423 & 12 & 13 & 0/0 \\
click: Support incremental output in the  & repo-context & 0.78 & 1.22 & 602940 & 949024 & 16 & 19 & 0/0 \\
flask: add back opening session on contex & repo-context+prompt & 0.58 & 0.62 & 485354 & 553209 & 14 & 16 & 1/1 \\
flask: configure and check trusted_hosts & repo-context+prompt & 0.79 & 0.90 & 626988 & 752651 & 17 & 21 & 1/1 \\
\hline
\end{tabular}
\end{table}

\begin{table}[t]
\caption{Localisation answers by an LLM under three context conditions.}
\label{tab:qa}
\centering
\begin{tabular}{lrrrr}
\hline
Context & Prompt tokens & Latency s & File correct & Function correct \\
\hline
none & 105 & 8.17 & 0.0% & 33.3% \\
full-files & 108022 & 15.15 & 100.0% & 100.0% \\
compressed & 7125 & 2.18 & 100.0% & 66.7% \\
\hline
\end{tabular}
\end{table}
```
