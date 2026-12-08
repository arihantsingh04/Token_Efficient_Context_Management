# v2 results: adaptive compression, gated plan injection, held-out evaluation

Generated 2026-10-27 from `backend/benchmark/results/v2/`. This addendum follows
[paper_results_addendum.md](paper_results_addendum.md) (v1, September 2026), which is left as it was.
Scope is still Python.

**Summary of findings**

| Question | Answer | Evidence |
|---|---|---|
| Does the adaptive compression keep more of the needed code in the same tokens? | **Yes, on development and held-out repos** | +15.0 pts gold symbols shown at 2,000 tokens on held-out, better on 16 tasks and worse on 0, p = 0.0004 (§3) |
| Does putting the plan into the agent's prompt reduce the agent's work? | **Yes, for two model tiers** | turns −25% / −27%, file reads −34% / −43%, input tokens −17% / −17%, all p ≤ 0.004 (§4) |
| Does it reduce dollar cost? | **Small or none** | Haiku 5.5 −10% (bootstrap CI excludes 0, Wilcoxon p = 0.09); Sonnet 5.5 +5% (n.s.) (§4) |
| Is correctness kept? | **No significant change, a downward trend on Sonnet** | gold function edited 89→85% (Haiku), 97→88% (Sonnet), both n.s.; several misses are valid alternative fixes (§4.3) |
| Do the retrieval changes help? | **Ranking changes: development repos only. Stronger embedder: better on held-out on every metric** | v2 ranking MRR 0.246→0.338 (p = 0.0001) dev but 0.427→0.435 (n.s.) held-out; with jina-code-0.5b held-out MRR 0.478, Func R@10 49.3 vs 42.7 (CI excludes 0, Wilcoxon p = 0.07) (§2) |
| Engineering fixes | **Yes, verified by tests** | BM25 inverted index (identical results), concurrent embedding cache no longer loses data (400/400 vectors kept vs 40/400), import resolution 39× faster (identical edges) (§5) |
| Does it scale? | **Queries and restarts yes; first indexing is CPU-bound** | 770 → 45,073 symbols: `plan_change` 31 → 98 ms, cache load ≤ 3.8 s, peak 1.5 GB; first index ~4 min per 1k symbols on CPU (§6) |

Every number below comes from a script in `backend/benchmark/`; §7 lists the commands.

---

## 1. Method changes since v1

**Protocol.** The 120 development tasks from v1 are unchanged (click, flask, httpx, requests). We
added **60 held-out tasks** mined the same way from **werkzeug** and **starlette**: 30 tasks each,
58 with function-level gold. They were mined before any v2 setting was chosen and scored once, after all
parameters were frozen. Every parameter that was tuned was chosen leave-one-repo-out (LORO) on the
development repos: picked on three repositories and scored on the fourth.

**Retrieval (engine.py `retrieve`).**
1. *Candidate pool 18 → 100.* Each retriever (dense, BM25) returns 100 candidates instead of `3·top_k`.
   With the shallow pool, a symbol ranked 19th by one retriever got a score of 0 from it in fusion.
2. *Graph corroboration (new default `graph_mode="corroborate"`, γ = 0.1).* A retrieved candidate that
   calls or is called by k of the top-6 seeds has its score multiplied by (1 + γk). Graph-only neighbours
   are listed after every retrieved candidate. This replaces v1's rule, in which neighbours inherited
   0.9× / 0.6× of a seed's score and competed with direct hits. That rule was the cause of v1's MRR drop.
   It follows RepoGraph's finding that 1-hop context helps while broader graph context hurts (Ouyang et
   al., 2024, arXiv:2410.14684).

**Adaptive compression (new `compression.py`).** Each candidate can be shown at four levels: omitted,
signature line, query-focused skeleton (header, docstring line and the lines sharing an identifier with
the task), or full code.
- *Value* of a level = relevance × utility (0, 0.3, 0.4, 1.0).
- *Relevance* is a rank prior, measured on the dev tasks: the share of gold symbols at rank r falls as
  r^−0.8.
- *Cost* is the real cl100k token count of each rendering.
- *Solver:* a greedy multiple-choice knapsack applies the best value-per-token upgrade until the budget
  is spent. The top 10 always get at least a signature line.
- *Tuning:* all parameters were tuned LORO (the same values won in every fold) and frozen in
  `results/v2/compression_params.json`. A score-confidence term was tried and did not help, so it is off.
- The approach follows knapsack-style code context selection (LongCodeZip, arXiv:2510.00446) and
  Agentless-style skeletons (arXiv:2407.01489). It uses no LLM.

**Plan (engine.py `plan_change`).** Precision first:
- at most 3 edit targets, and never a test file as one;
- the whole brief is fitted to a 2,500-token budget by the packer;
- a **confidence gate** decides how the plan is presented. The top fused score predicts whether a gold
  function is in the plan's top 3 (AUC 0.73 on the dev tasks). Above 0.6, 51% of plans are right; below,
  14%. On the held-out repos, which played no part in choosing it, the split is 72% vs 17% (AUC 0.78). A low-confidence plan becomes a ~600-token list of "leads" with non-directive wording
  (`RepoEngine.injection_preamble`). The Claude Code hook (`integrations/claude-code/hooks/plan_hook.py`)
  and the benchmark use the same wording.

---

## 2. Retrieval

Fig. `figures/fig_v2_retrieval.png`. Engine-level runs (`run_retrieval.py`), UniXcoder + BM25.

| Split | System | File R@5 | File R@10 | Func R@5 | Func R@10 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| Dev (120) | v1 | 58.8 | 67.9 | 30.0 | 41.3 | 54.0 | 0.246 |
| Dev (120) | **v2** | **67.8** | **75.6** | **36.9** | **45.5** | **60.2** | **0.338** |
| Held-out (60) | v1 | 68.9 | 75.8 | 38.1 | 46.9 | 63.8 | 0.427 |
| Held-out (60) | v2 | 67.2 | 76.4 | 36.4 | 42.7 | 63.8 | 0.435 |

Paired v2 − v1, bootstrap 95% CI, tasks better/worse, Wilcoxon p:

| Metric | Development | Held-out |
|---|---|---|
| File R@5 | +9.0 [+4.2, +14.3], 20/5, p = 0.001 | −1.7 [−8.6, +4.7], 6/6, p = 0.78 |
| File R@10 | +7.6 [+2.1, +13.5], 22/10, p = 0.011 | +0.6 [−6.1, +6.9], 8/7, p = 0.62 |
| Func R@5 | +6.8 [+2.2, +12.0], 16/6, p = 0.010 | −1.8 [−7.2, +2.6], 5/6, p = 0.69 |
| Func R@10 | +4.2 [−1.1, +9.9], 18/10, p = 0.20 | −4.3 [−10.2, +0.8], 4/9, p = 0.17 |
| MRR | **+0.092 [+0.048, +0.139], 39/13, p = 0.0001** | +0.008 [−0.059, +0.071], 12/7, p = 0.66 |

**Reading.** On the development repos every metric improves and four are significant. On the held-out
repos nothing changes significantly. The pool size was chosen while looking at development data, so the
development gain is partly fitted to those four repositories. The held-out repos also start much higher
(v1 MRR 0.43 vs 0.25), which leaves less room. We therefore claim **no general retrieval improvement**
for v2. What does hold on both splits is the graph diagnosis: blended inheritance lowers MRR relative to
the same pool without it (dev 0.307 → 0.282, held-out 0.433 → 0.375), and corroboration does not.

Also tried and rejected on the development set, all LORO-tuned:
- commit-history file prior (BM25 over earlier commit messages, after Gandhi et al., 2025,
  arXiv:2502.07067): Func R@10 +0.7, MRR ±0;
- whole-identifier BM25 tokens: MRR −0.011;
- reciprocal rank fusion: no gain once the pool is deep.

**Stronger embedding model (the change that does transfer).** We swapped UniXcoder for
`jinaai/jina-code-embeddings-0.5b`. It is a Qwen2.5-Coder-0.5B retriever with last-token pooling and
instruction prefixes, and runs as a standard `transformers` architecture with no remote code. Every
other v2 setting was kept frozen (fusion 0.6/0.4, γ = 0.1). Held-out, 60 tasks:

| System | File R@5 | File R@10 | Func R@5 | Func R@10 | Hit@10 | MRR |
|---|---|---|---|---|---|---|
| v1, UniXcoder | 68.9 | 75.8 | 38.1 | 46.9 | 63.8 | 0.427 |
| v2, UniXcoder | 67.2 | 76.4 | 36.4 | 42.7 | 63.8 | 0.435 |
| **v2, jina-code-0.5b** | **73.6** | **80.3** | **40.0** | **49.3** | **67.2** | **0.478** |
| dense only, UniXcoder | 50.6 | 68.1 | 27.5 | 36.1 | 55.2 | 0.338 |
| dense only, jina-code-0.5b | 62.8 | 75.0 | 32.8 | 47.3 | 69.0 | 0.444 |

**Paired comparisons:**
- *v2-jina vs v2-UniXcoder:* every metric improves. Func R@10 +6.6 pts (bootstrap CI [+0.2, +13.7],
  12/6 tasks, Wilcoxon p = 0.07); MRR +0.044 (p = 0.35); File R@5 +6.4 (p = 0.11).
- *v2-jina vs v1:* every metric improves; MRR +0.051 (p = 0.20).
- *Dense alone:* jina beats UniXcoder on Func R@10 by +11.2 pts (22 tasks better, 8 worse, p = 0.05).

On the two development repos it was run on (httpx and flask, 60 tasks), the gain is at the function
level: Func R@10 44.1 → 49.6 and MRR 0.379 → 0.391. File R@10 drops there (75.8 → 71.7).

**Reading.** This is the only v2 retrieval change that improves the held-out repos on every metric.
Individual metrics are not significant at n = 60, so we report it as a consistent direction, not a
proven gain.

**Costs.** First indexing is about 5× slower on CPU: 181 vs 37 ms per snippet, and about 35–60 min for
a 1.5k–2.5k-symbol repository vs a few minutes. The model licence is CC-BY-NC-4.0. The confidence gate
was calibrated on UniXcoder scores.

**Decision.** UniXcoder stays the default. jina is the accuracy option (`EMBED_MODEL=jinaai/jina-code-embeddings-0.5b`).
Not run: jina on click and requests (about 1.5 h of CPU). That leaves a LORO fusion weight for jina
untuned.

---

## 3. Adaptive context compression

Fig. `figures/fig_v2_compression.png`; `run_compression.py`.

**Setup.**
- *Inputs:* the 20 best candidates of each task, rendered three ways and counted with cl100k.
- *Metrics:* **gold shown** is the share of gold functions present at any level; **gold in full** is the
  share present as full code; **file coverage** is the share of gold files mentioned.
- *Baselines:*
  - **fixed** (v1's rule): top-n in full plus signatures for the rest of the top 10, n = 0..6;
  - **truncate**: full code in rank order until the budget is full (classic top-k RAG).

**Adaptive vs truncate, same budget, paired per task:**

| Split | Budget | Gold shown | Gold in full | File coverage |
|---|---|---|---|---|
| Dev (120) | 1,500 | **+16.1 pts**, 27/0, p < 0.0001 | −0.3, n.s. | **+16.0**, 26/0, p < 0.0001 |
| Dev (120) | 2,000 | **+16.6 pts**, 31/0, p < 0.0001 | +2.9, n.s. | **+12.4**, 23/0, p < 0.0001 |
| Dev (120) | 3,000 | **+11.9 pts**, 18/0, p = 0.0001 | +2.3, n.s. | **+6.0**, 10/0, p = 0.002 |
| Held-out (60) | 1,500 | **+11.7 pts**, 14/0, p = 0.0009 | −5.0, n.s. | **+6.1**, 7/0, p = 0.016 |
| Held-out (60) | 2,000 | **+15.0 pts**, 16/0, p = 0.0004 | −0.3, n.s. | **+5.6**, 6/0, p = 0.031 |
| Held-out (60) | 3,000 | **+9.3 pts**, 10/0, p = 0.002 | +3.2, n.s. | +3.9, 4/0, p = 0.13 |

**What this shows.**
- *Breadth at no cost in full code.* At the budgets the plan uses (1.5k–3k tokens), the packer shows
  the agent many more of the symbols it will need. It loses breadth on **no task** at any budget, and
  full-code coverage is statistically unchanged.
- *Versus v1's fixed rule.* The packer matches the fixed rule's breadth: at the fixed rule's own spend
  of ~1,000 tokens, gold shown is +3.3 (dev) and +2.3 (held-out), with 0 tasks worse. It also gives
  something the fixed rule cannot: the packed code stays within its budget. (A whole plan adds caller and
  file lists on top: 43% of plans passed the 2,500-token target, by at most 30%, largest 3,254 tokens.)
  The fixed rule's spend is set by snippet sizes
  (v1 briefs averaged 2,943 tokens; v2 briefs 2,385 on dev and 2,057 on held-out).
- *Limitation.* At very small budgets (≤ 1,000 tokens), truncation puts more gold functions in full
  code (held-out −7.2 pts at ~850 tokens, p = 0.04). The packer spends those tokens on breadth.

**Plan level** (`run_retrieval.py`, dev): the v2 brief is 19% smaller than v1's (2,385 vs 2,943 tokens)
and covers more gold functions (43.6% vs 38.8%, edit targets plus impacted callers). On held-out, the
briefs are 2,057 tokens vs 96,622 for the files they draw from (97.9% fewer).

---

## 4. Agent study: plan injected into the prompt

Fig. `figures/fig_v2_agent.png`; `run_agent.py` (condition `gated`), `agent_stats.py`.

**Setup.**
- *Harness:* Claude Code, headless; shell, web and sub-agents disabled; 25-turn cap.
- *Tasks:* 32 tasks. These are the 8 from the v1 Opus study, 8 more from click/flask chosen by seed, and
  16 from the **held-out** werkzeug/starlette chosen by seed (`results/v2/agent_tasks.json`).
- *Conditions:* **baseline** (plain checkout, task only) vs **gated** (the v2 plan with the gated
  preamble, placed above the task).
- *Models:* Claude Haiku 5.5 with 3 runs per task and condition (192 runs, $1.02). Claude Sonnet 5.5
  with 1 run each (64 runs, $3.70).
- *Statistics:* paired per task, using the mean over repeats.

| Metric | Haiku 5.5 change | p | Sonnet 5.5 change | p |
|---|---|---|---|---|
| turns | **−25%** [−33, −15] | 0.0003 | **−27%** | < 0.0001 |
| Read / Grep / Glob calls | **−34%** [−46, −21] | 0.0003 | **−43%** | 0.0001 |
| input tokens (incl. cache) | **−17%** [−25, −8] | 0.0002 | **−17%** | 0.0003 |
| wall time | **−16%** [−23, −9] | 0.0003 | **−23%** | 0.004 |
| cost (USD) | −10% [−17, −2] | 0.09 | +5% | 0.17 |
| gold file edited | 92 → 91% | 1.0 | 100 → 94% | 0.50 |
| gold function edited | 89 → 85% | 0.59 | 97 → 88% | 0.38 |

### 4.1 Why v1's agent result was negative, and what changed
v1 exposed the plan as an MCP **tool**. Opus 5 called it in only 3 of 8 runs and kept reading files, so
cost rose. Two changes reverse this:
1. *Injection instead of a tool.* The plan is placed in the prompt (the hook or the paste-in
   integration). This matches Anthropic's guidance to put some context up front
   (anthropic.com/engineering/effective-context-engineering-for-ai-agents).
2. *Precision and gating.* A 16-task pilot used the v2 plan with v1's directive wording ("Trust it"). It
   cut tokens by 30% but **lost 9 points of gold-function hits**: when the plan was wrong, the agent
   stopped exploring. This mirrors the finding that unnecessary context files raise agent cost and lower
   success (Gloaguen et al., 2026, arXiv:2602.11988). We did not run gated and ungated wording side by side on all tasks, so we cannot claim the gate itself
   restores correctness, and it does not remove the harm: on held-out werkzeug task 6 a confident plan misled
   Haiku in 3 of 3 runs while the baseline was right in 3 of 3. With Haiku, gated plans marked confident led to a gold hit in 88% of runs, and low-confidence
   ones in 79%.

### 4.2 Why the dollar cost barely moves
The brief is new prompt text. It is billed at the cache-write rate on the first turn and at the
cache-read rate after that. The work it saves is mostly cache reads, which are already cheap. Fewer
turns and reads (the agent's actual work and latency) fall a lot; dollars fall a little (Haiku) or not
at all (Sonnet). An earlier pilot with Haiku 4.5 and Sonnet 5 (v1 addendum §2.6) showed larger cost cuts
on precise tasks. Across 32 tasks, the honest summary is **less work and lower latency at about the same
price**.

### 4.3 Correctness
Correctness here is a localisation proxy: did the agent edit the gold function? Tests are not run,
because the shell is disabled. Of Sonnet's 4 gated misses:
- 3 are plausible alternative fixes: a `Choice.get_metavar` fix that Haiku's baseline also made; a
  `FormData.__eq__` in the gold file instead of `ImmutableMultiDict.__eq__`; a disconnect fix in the
  stream class instead of the request handler.
- 1 was a low-confidence plan.

The decline is not significant at n = 32, but a test-based check is the right next step before claiming
that correctness is preserved.

---

## 5. Engineering fixes (framework optimisation)

| Fix | Before | After | Check |
|---|---|---|---|
| BM25 search | scans every document per query | inverted index: only documents sharing a query term | `test_engine.py`: identical results to the full scan on 200 queries × 3,000 documents |
| BM25 `add` | recomputed the mean length over all documents per insert (quadratic indexing) | running total, O(1) | same test |
| Shared embedding cache (`~/.repo_chat/emb/*.npz`) | whole-file rewrite; concurrent indexers overwrote each other | lock file, re-read and merge under the lock, atomic replace | `test_engine.py`: 4 concurrent writers keep **400/400** vectors; the old code kept **40/400** |
| Ranking ties | set iteration order (non-reproducible) | ties broken by node id | runs are bit-reproducible |
| Import resolution (`graph.py`) | suffix lookups scanned every file for every import (186M `str.endswith` calls on django) | segment-suffix index built once | identical resolution of all 29,483 django imports; 14.5 s → 0.37 s (39×); `test_languages.py` passes |
| Embedding models | UniXcoder only | adds jina-code-embeddings-0.5b (Qwen2 architecture, no `trust_remote_code`) | §2 |

---

## 6. Scalability

Fig. `figures/fig_v2_scale.png`; `run_scale.py`. CPU-only laptop (16 GB RAM), UniXcoder. Each
repository was measured in its own process, starting from an empty cache.
- *django:* its first index would embed 45k symbols, about 3.2 h of CPU. So that row uses synthetic
  vectors of the same dimension. Parsing, graph, BM25, FAISS search over the full index and
  `plan_change` are real; the embedding time is estimated from the measured per-symbol cost of the
  other repos (0.24 s per symbol) and marked as estimated.
- *Dense ms for django* excludes the query's model forward pass, which is about 15–20 ms elsewhere.

| Repo | Files | Symbols | First index | Cache load | Re-index after a 1-file edit | BM25 ms (inverted / scan) | `plan_change` ms | Peak MB |
|---|---|---|---|---|---|---|---|---|
| requests | 40 | 770 | 188 s | 0.34 s | 1.0 s | 0.7 / 1.1 | 31 | 1,184 |
| httpx | 61 | 1,243 | 295 s | 0.17 s | 0.7 s | 0.9 / 1.4 | 33 | 1,220 |
| flask | 104 | 1,602 | 364 s | 0.12 s | 1.0 s | 1.2 / 1.5 | 30 | 1,184 |
| click | 63 | 1,803 | 471 s | 0.12 s | 1.1 s | 1.3 / 2.2 | 39 | 1,199 |
| starlette | 88 | 2,030 | 493 s | 0.38 s | 1.3 s | 1.1 / 1.7 | 35 | 1,219 |
| werkzeug | 192 | 2,587 | 748 s | 0.22 s | 2.1 s | 1.0 / 2.4 | 39 | 1,194 |
| **django** | 3,399 | **45,073** | ~3.2 h (est.; 28 s without embedding) | 3.8 s | **27.9 s** (43.7 s before the import fix) | 55 / 74 | **98** | 1,471 |

**Reading.**
- *What scales well.* Queries do: from 770 to 45k symbols (58×), `plan_change` goes from 31 to 98 ms
  and peak memory from 1.2 to 1.5 GB. An agent restart (cache load) stays under 4 s.
- *What doesn't.* The first index is dominated by CPU embedding and grows linearly: about 4 min per
  1,000 symbols with UniXcoder, about 5× that with jina. A GPU or a smaller model is needed for large
  first indexes.
- *Incremental re-index.* On the benchmark repos it is about 1–2 s. On django it is 28 s, because every
  file is still re-parsed even though only 1 symbol is re-embedded. A per-file parse cache is the next
  optimisation.
- *BM25.* The inverted index is 1.3–2.4× faster than the full scan, but only 1.35× on django. Its cost
  there is dominated by common identifier tokens with long posting lists.

---

## 7. Reproduce

```powershell
cd backend
# held-out tasks
venv\Scripts\python.exe benchmark\mine_tasks.py D:\repo_bench\werkzeug benchmark\results\tasks_werkzeug.json --max 30
# engine-level retrieval (writes v1 and v2 rows side by side)
venv\Scripts\python.exe benchmark\run_retrieval.py D:\repo_bench\wt_flask benchmark\results\tasks_flask.json benchmark\results\v2\unixcoder\retrieval_flask
# offline candidate dumps, then ablations / compression
venv\Scripts\python.exe benchmark\dump_candidates.py D:\repo_bench\flask benchmark\results\tasks_flask.json benchmark\results\v2\cands\unixcoder_flask.json
venv\Scripts\python.exe benchmark\offline_eval.py "unixcoder_*.json"
venv\Scripts\python.exe benchmark\run_compression.py "unixcoder_*.json" --freeze benchmark\results\v2\compression_params.json
venv\Scripts\python.exe benchmark\run_compression.py "heldout_unixcoder_*.json" --params benchmark\results\v2\compression_params.json
# agent study (spends API credit; Haiku 5.5 is about $0.005 per run)
$env:AGENT_MODEL="claude-haiku-5-5"; $env:CONDITIONS="baseline,gated"; $env:REPEATS="3"
venv\Scripts\python.exe benchmark\run_agent.py D:\repo_bench\agent_flask benchmark\results\tasks_flask.json 2,9,11 benchmark\results\v2\agent_flask_haiku55.json
venv\Scripts\python.exe benchmark\agent_stats.py benchmark\results\v2\agent_*_haiku55.json --cond gated --by-repo
# scalability, figures
venv\Scripts\python.exe benchmark\run_scale.py benchmark\results\v2\scale.json D:\repo_bench\django
venv\Scripts\python.exe benchmark\plot_v2.py
```
Run one agent process per machine when memory is tight. Three concurrent indexers next to a 0.5B
embedding model crashed with native allocation failures on a 16 GB laptop.
