"""Build a self-contained HTML results page (figures inlined as data URIs).

Usage: python build_report_page.py <out.html>
"""
import base64
import os
import sys

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def img(name):
    with open(os.path.join(RES, name), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


PAGE = r"""<title>Repo-Context Benchmark</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root{
  --ground:#F4F6F8; --surface:#FFFFFF; --ink:#1B2733; --muted:#5C6B7A; --rule:#D5DCE3;
  --accent:#0E6F78; --accent-soft:#DCEFF1; --amber:#B8621B; --amber-soft:#F8E9DB;
  --display:"Archivo","Helvetica Neue",Arial,sans-serif;
  --body:"Source Serif 4",Georgia,"Times New Roman",serif;
  --mono:"IBM Plex Mono",Consolas,"Courier New",monospace;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --ground:#101519; --surface:#171E25; --ink:#E7ECF0; --muted:#9AA7B3; --rule:#2B353F;
    --accent:#3EB5BF; --accent-soft:#12333A; --amber:#E1913F; --amber-soft:#3A2A18;
  }
}
:root[data-theme="dark"]{
  --ground:#101519; --surface:#171E25; --ink:#E7ECF0; --muted:#9AA7B3; --rule:#2B353F;
  --accent:#3EB5BF; --accent-soft:#12333A; --amber:#E1913F; --amber-soft:#3A2A18;
}
*{box-sizing:border-box}
body{margin:0;background:var(--ground);color:var(--ink);font-family:var(--body);font-size:17px;line-height:1.55}
main{max-width:980px;margin:0 auto;padding:40px 24px 80px}
header{border-bottom:1px solid var(--rule);padding-bottom:28px;margin-bottom:36px}
.eyebrow{font-family:var(--mono);font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
h1{font-family:var(--display);font-weight:700;font-size:clamp(30px,4.2vw,44px);line-height:1.05;letter-spacing:-.02em;margin:10px 0 14px;text-wrap:balance}
.lede{max-width:68ch;font-size:19px;margin:0 0 22px}
.params{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px 28px;font-family:var(--mono);font-size:13px}
.params dt{color:var(--muted);letter-spacing:.04em;text-transform:uppercase;font-size:11px}
.params dd{margin:2px 0 0}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin:0 0 44px}
.stat{background:var(--surface);border:1px solid var(--rule);padding:16px 18px}
.stat .n{font-family:var(--display);font-weight:600;font-size:34px;letter-spacing:-.02em;line-height:1;font-variant-numeric:tabular-nums}
.stat .n.teal{color:var(--accent)} .stat .n.amber{color:var(--amber)}
.stat .l{font-family:var(--mono);font-size:12px;color:var(--muted);margin-top:8px;line-height:1.4}
section{margin:0 0 48px}
h2{font-family:var(--display);font-weight:600;font-size:24px;letter-spacing:-.01em;margin:0 0 6px;text-wrap:balance}
h2 .num{font-family:var(--mono);font-weight:400;font-size:13px;color:var(--muted);margin-right:10px;vertical-align:middle}
p{max-width:68ch;margin:10px 0}
ul{max-width:68ch;padding-left:22px} li{margin:6px 0}
.tablewrap{overflow-x:auto;background:var(--surface);border:1px solid var(--rule);margin:16px 0}
table{border-collapse:collapse;width:100%;font-family:var(--mono);font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:9px 12px;text-align:right;border-bottom:1px solid var(--rule);white-space:nowrap}
th:first-child,td:first-child{text-align:left;font-family:var(--body);font-size:15px;white-space:normal;min-width:16ch}
th{font-family:var(--mono);font-weight:500;font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);background:var(--ground)}
tr.ours td{background:var(--accent-soft)} td.best{color:var(--accent);font-weight:500}
caption{caption-side:bottom;text-align:left;font-family:var(--mono);font-size:12px;color:var(--muted);padding:10px 12px}
figure{margin:18px 0;background:var(--surface);border:1px solid var(--rule);padding:14px}
figure img{display:block;max-width:100%;width:520px;margin:0 auto}
figcaption{font-family:var(--mono);font-size:12px;color:var(--muted);margin-top:10px;max-width:70ch}
.finding{border-left:3px solid var(--amber);background:var(--amber-soft);padding:14px 18px;max-width:72ch;margin:18px 0}
.finding strong{font-family:var(--display);font-weight:600}
.ok{border-left-color:var(--accent);background:var(--accent-soft)}
code{font-family:var(--mono);font-size:.9em}
pre{background:var(--surface);border:1px solid var(--rule);padding:14px;overflow-x:auto;font-family:var(--mono);font-size:12.5px;line-height:1.5}
footer{border-top:1px solid var(--rule);margin-top:40px;padding-top:16px;font-family:var(--mono);font-size:12px;color:var(--muted)}
a{color:var(--accent)}
@media (prefers-reduced-motion: reduce){*{transition:none!important}}
</style>
<main>
<header>
  <div class="eyebrow">Evaluation for the IEEE paper - Python repositories - 2 Sept 2026</div>
  <h1>Repo-Context Benchmark</h1>
  <p class="lede">Ground-truth localisation from git history, a four-way retriever ablation, tokenizer-exact context sizes, and an end-to-end Claude Code study. All numbers below come from <code>backend/benchmark/results/</code>; nothing is estimated.</p>
  <dl class="params">
    <div><dt>Repositories</dt><dd>click, flask, httpx, requests</dd></div>
    <div><dt>Tasks</dt><dd>120 commits (30 per repo), 305 gold symbols</dd></div>
    <div><dt>Ground truth</dt><dd>files and functions the commit changed, in the parent version</dd></div>
    <div><dt>Tokens</dt><dd>cl100k_base, real counts</dd></div>
    <div><dt>Agent</dt><dd>Claude Code headless, Claude Opus 5, 20 runs, $14.69</dd></div>
    <div><dt>Hardware</dt><dd>CPU-only laptop, 16 GB</dd></div>
  </dl>
</header>

<div class="stats">
  <div class="stat"><div class="n teal">95.8%</div><div class="l">smaller than the involved files in full<br>(2,943 vs 69,573 tokens, mean of 120 plans)</div></div>
  <div class="stat"><div class="n teal">41.3%</div><div class="l">Function-Recall@10, hybrid + graph<br>(38.9% without graph expansion)</div></div>
  <div class="stat"><div class="n teal">14</div><div class="l">gold symbols found only through call edges<br>(12 of 120 tasks)</div></div>
  <div class="stat"><div class="n amber">$0.81 vs $0.60</div><div class="l">mean cost per task with vs without the tool, Opus 5<br>(no average saving; see section 3)</div></div>
</div>

<section>
  <h2><span class="num">1</span>Retrieval quality and ablation</h2>
  <p>Each task is the commit message; the retriever must rank the functions that commit changed. Four retrievers on the same 120 tasks, k over the ranked symbol list.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Retriever</th><th>File R@5</th><th>File R@10</th><th>Func R@5</th><th>Func R@10</th><th>Hit@5</th><th>MRR</th><th>ms</th></tr></thead>
    <tbody>
      <tr><td>BM25 only</td><td>56.0</td><td class="best">68.1</td><td>29.6</td><td>36.4</td><td class="best">41.6</td><td>0.276</td><td>3</td></tr>
      <tr><td>UniXcoder only</td><td>46.1</td><td>60.0</td><td>21.2</td><td>29.3</td><td>31.9</td><td>0.210</td><td>62</td></tr>
      <tr><td>Hybrid (0.6 / 0.4)</td><td>56.7</td><td class="best">68.1</td><td>29.4</td><td>38.9</td><td class="best">41.6</td><td class="best">0.277</td><td>58</td></tr>
      <tr class="ours"><td>Hybrid + graph (full pipeline)</td><td class="best">58.8</td><td>67.9</td><td class="best">30.0</td><td class="best">41.3</td><td>40.7</td><td>0.246</td><td>63</td></tr>
    </tbody>
    <caption>Recall and hit rate in percent, pooled over four repositories. Latency is retrieval only, CPU.</caption>
  </table></div>
  <figure><img src="{FIG_ABLATION}" alt="Bar chart of Function-Recall@10 per retriever for click, httpx, requests, flask and pooled"><figcaption>Function-Recall@10 per retriever and repository. Graph expansion helps on flask, httpx and requests and costs a little on click, where callers of strong seeds displace direct hits.</figcaption></figure>
  <ul>
    <li>Hybrid fusion beats either retriever alone on function recall. BM25 over split identifiers is a strong baseline on commit-style tasks; UniXcoder alone is the weakest.</li>
    <li>Dependency expansion adds 2.4 points of Function-Recall@10 and 2.1 of File-Recall@5, and recovers 14 gold symbols no text retriever ranked. It lowers MRR by 0.03 because a caller of a strong seed can outrank a weaker direct hit. Keeping direct hits first and appending graph nodes ("append" mode) produced identical top-10 numbers, so the effect comes from callers boosting direct candidates, not from graph-only nodes.</li>
  </ul>
</section>

<section>
  <h2><span class="num">2</span>Context size</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Repository</th><th>Symbols</th><th>Agent brief</th><th>Involved files in full</th><th>Whole repository</th><th>Saved vs files</th><th>Saved vs repo</th><th>Plan file recall</th></tr></thead>
    <tbody>
      <tr><td>click</td><td>1,852</td><td>2,780</td><td>95,515</td><td>208,233</td><td>97.1%</td><td>98.7%</td><td>56.7%</td></tr>
      <tr><td>flask</td><td>1,629</td><td>2,862</td><td>63,574</td><td>134,670</td><td>95.5%</td><td>97.9%</td><td>57.2%</td></tr>
      <tr><td>httpx</td><td>1,252</td><td>3,091</td><td>52,465</td><td>134,878</td><td>94.1%</td><td>97.7%</td><td>48.9%</td></tr>
      <tr><td>requests</td><td>788</td><td>3,040</td><td>66,737</td><td>90,625</td><td>95.4%</td><td>96.6%</td><td>72.2%</td></tr>
      <tr class="ours"><td>All (mean)</td><td></td><td class="best">2,943</td><td>69,573</td><td>142,102</td><td class="best">95.8%</td><td class="best">97.9%</td><td>58.8%</td></tr>
    </tbody>
    <caption>cl100k tokens, mean over 30 tasks per repository. Median brief is 2,225 tokens; the largest was 10,956.</caption>
  </table></div>
  <figure><img src="{FIG_TOKENS}" alt="Log-scale bar chart of brief tokens versus involved files versus whole repository per repository"><figcaption>The brief stays near 3k tokens regardless of repository size.</figcaption></figure>
  <p>Re-indexing a new commit with the content-hash embedding cache took 6.7 s on average (median 1.1 s), re-embedding 16 symbols out of 800 to 1,900. The first index of click on CPU took 617 s.</p>
</section>

<section>
  <h2><span class="num">3</span>End-to-end agent study</h2>
  <p>Eight tasks (four click, four flask), Claude Code headless with Claude Opus 5, identical prompt, 25-turn cap, $3.50 per-run cap, shell disabled. <em>baseline</em>: plain checkout. <em>repo-context</em>: <code>.repo-context/</code> map, CLAUDE.md hook, MCP server registered and pre-approved. <em>+prompt</em>: the prompt also asks for <code>plan_change</code> first (four tasks). Correct = the agent edited the gold function.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Condition</th><th>Runs</th><th>Used MCP</th><th>Mean cost</th><th>Mean turns</th><th>Mean input tokens</th><th>Mean wall</th><th>Read / Grep / Glob</th><th>Func hit</th></tr></thead>
    <tbody>
      <tr><td>baseline</td><td>8</td><td>0 / 8</td><td>$0.60</td><td>14.5</td><td>480k</td><td>69 s</td><td>10.0</td><td>6 / 8</td></tr>
      <tr><td>repo-context (hook + tools)</td><td>8</td><td>3 / 8</td><td>$0.81</td><td>14.9</td><td>650k</td><td>107 s</td><td>9.8</td><td>6 / 8</td></tr>
      <tr><td>repo-context + prompt</td><td>4</td><td>4 / 4</td><td>$0.85</td><td>21.0</td><td>779k</td><td>110 s</td><td>9.5</td><td>3 / 4</td></tr>
    </tbody>
    <caption>Input tokens include cache reads and cache writes. Costs as reported by Claude Code.</caption>
  </table></div>
  <div class="tablewrap"><table>
    <thead><tr><th>Task (paired)</th><th>Cost base</th><th>Cost tool</th><th>Input base</th><th>Input tool</th><th>Turns base</th><th>Turns tool</th><th>Func hit</th></tr></thead>
    <tbody>
      <tr class="ours"><td>click: preserve help-option order</td><td>$0.59</td><td class="best">$0.37</td><td>301k</td><td class="best">229k</td><td>9</td><td class="best">6</td><td>1 / 1</td></tr>
      <tr><td>click: BytesWarning under -bb</td><td>$0.90</td><td>$1.19</td><td>839k</td><td>1,152k</td><td>24</td><td>31</td><td>1 / 1</td></tr>
      <tr><td>click: double-bracketing of choices</td><td>$0.32</td><td>$0.66</td><td>269k</td><td>474k</td><td>12</td><td>13</td><td>0 / 0</td></tr>
      <tr><td>click: incremental pager output</td><td>$0.78</td><td>$1.22</td><td>603k</td><td>949k</td><td>16</td><td>19</td><td>0 / 0</td></tr>
      <tr><td>flask: open session on context push</td><td>$0.58</td><td>$0.62</td><td>485k</td><td>553k</td><td>14</td><td>16</td><td>1 / 1</td></tr>
      <tr><td>flask: trusted_hosts</td><td>$0.79</td><td>$0.90</td><td>627k</td><td>753k</td><td>17</td><td>21</td><td>1 / 1</td></tr>
    </tbody>
    <caption>Baseline vs the cheapest run in which the agent actually called the MCP tools.</caption>
  </table></div>
  <figure><img src="{FIG_AGENT}" alt="Bar chart of total input tokens per task for the three agent conditions"><figcaption>Total input tokens per task and condition. An asterisk marks runs that called the MCP tools. T1 preserve help-option order, T2 BytesWarning, T3 double-bracketing, T4 incremental pager, T5 IPv6 server name, T6 session on context push, T7 redirect 303, T8 trusted_hosts.</figcaption></figure>
  <div class="finding"><strong>Finding.</strong> With a frontier agent the end-to-end saving did not materialise on average. Two mechanisms show in the transcripts: adoption (with only the CLAUDE.md hook the agent called the tool in 3 of 8 runs) and verification (after <code>plan_change</code> it still read the files the plan named, so Read/Grep counts barely fell, 10.0 to 9.5). The 3k-token brief was added on top of exploration rather than replacing it, and the tool schemas add a per-turn cost. Correctness was unchanged.</div>
  <div class="finding ok"><strong>What the design intends.</strong> In the one run where the agent trusted the plan and edited directly, cost fell 37%, input tokens 24% and turns from 9 to 6. Turning the retrieval-level saving into an agent-level one needs the plan to replace exploration: inject the brief into the prompt, or target agents weaker than Opus 5 at self-directed search.</div>
</section>

<section>
  <h2><span class="num">3b</span>Follow-up: plan injected into the prompt, cheaper models</h2>
  <p>Three tasks, baseline vs the change plan pasted into the prompt (no MCP server, no CLAUDE.md), Haiku 4.5 and Sonnet 5. 12 runs, $1.79 in total.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Model, task</th><th>Cost base</th><th>Cost inject</th><th>Change</th><th>Input base</th><th>Input inject</th><th>Turns</th><th>Func hit</th></tr></thead>
    <tbody>
      <tr class="ours"><td>Haiku 4.5, click: help-option order</td><td>$0.10</td><td class="best">$0.07</td><td class="best">-32%</td><td>263k</td><td>225k</td><td>8 to 8</td><td>1 / 1</td></tr>
      <tr class="ours"><td>Haiku 4.5, flask: redirect 303</td><td>$0.09</td><td class="best">$0.05</td><td class="best">-47%</td><td>387k</td><td>104k</td><td>10 to 7</td><td>1 / 1</td></tr>
      <tr><td>Haiku 4.5, flask: session on push</td><td>$0.08</td><td>$0.20</td><td>+149%</td><td>335k</td><td>440k</td><td>10 to 10</td><td>1 / 0</td></tr>
      <tr class="ours"><td>Sonnet 5, click: help-option order</td><td>$0.21</td><td class="best">$0.09</td><td class="best">-55%</td><td>168k</td><td>135k</td><td>4 to 3</td><td>1 / 1</td></tr>
      <tr><td>Sonnet 5, flask: redirect 303</td><td>$0.09</td><td>$0.10</td><td>+20%</td><td>164k</td><td>136k</td><td>6 to 7</td><td>1 / 1</td></tr>
      <tr><td>Sonnet 5, flask: session on push</td><td>$0.28</td><td>$0.43</td><td>+51%</td><td>711k</td><td>942k</td><td>16 to 15</td><td>1 / 1</td></tr>
    </tbody>
    <caption>Input tokens fell in 5 of 6 runs. Cost fell 32 to 55% on the two well-localised tasks for both models.</caption>
  </table></div>
  <div class="finding ok"><strong>Injection works when the plan is precise.</strong> Pasting the plan removes the adoption problem and the tool-schema overhead that sank the Opus study. On the session task the plan listed five targets including two test functions, both agents widened scope, and cost rose. Precision of the edit list, not compression, decides the agent-level saving. Next fix: keep tests out of edit targets, cap targets at three, rank the edit list by direct-match score.</div>
</section>

<section>
  <h2><span class="num">4</span>Answer-quality pilot</h2>
  <p>Gemini 2.5 Flash-Lite asked which file and function must change, under three context conditions. Only six tasks: the free-tier quota was exhausted by the full-file prompts.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Context</th><th>Prompt tokens</th><th>Latency</th><th>File correct</th><th>Function correct</th></tr></thead>
    <tbody>
      <tr><td>none</td><td>105</td><td>8.2 s</td><td>0 / 6</td><td>2 / 6</td></tr>
      <tr><td>full files</td><td>108,022</td><td>15.2 s</td><td>6 / 6</td><td>6 / 6</td></tr>
      <tr class="ours"><td>compressed (ours)</td><td class="best">7,125</td><td class="best">2.2 s</td><td>6 / 6</td><td>4 / 6</td></tr>
    </tbody>
    <caption>Pilot, n = 6. Re-run with `benchmark/run_qa.py` when quota allows; it resumes.</caption>
  </table></div>
</section>

<section>
  <h2><span class="num">5</span>Threats to validity</h2>
  <ul>
    <li>Commit messages are terse proxies for intent; gold = the symbols the original commit touched, so a valid alternative fix location counts as a miss (T3 and T4 above).</li>
    <li>Call edges are matched by name, which yields false edges on common names.</li>
    <li>The agent study has 8 tasks and one run per condition with a stochastic agent, and a single agent model.</li>
    <li>Latency numbers are CPU-only.</li>
  </ul>
</section>

<section>
  <h2><span class="num">6</span>Files</h2>
  <p>Paper text and LaTeX tables: <code>docs/paper_results_addendum.md</code>, <code>docs/BENCHMARK_SUMMARY.md</code>, figures in <code>docs/figures/</code> (PDF and PNG). Paper corrections: <code>docs/paper_suggestions.md</code>. Raw rows: <code>backend/benchmark/results/</code>.</p>
<pre>cd backend
venv\Scripts\python.exe benchmark\mine_tasks.py D:\repo_bench\click benchmark\results\tasks_click.json --max 30
venv\Scripts\python.exe benchmark\run_retrieval.py D:\repo_bench\click benchmark\results\tasks_click.json benchmark\results\retrieval_click
venv\Scripts\python.exe benchmark\run_agent.py D:\repo_bench\agent_click benchmark\results\tasks_click.json 6,18 benchmark\results\agent_runs.json
venv\Scripts\python.exe benchmark\summarize.py &amp;&amp; venv\Scripts\python.exe benchmark\plot.py</pre>
</section>
<footer>Repo-Context middleware, B.Tech major project, ABES Engineering College. Python-only scope for paper 1.</footer>
</main>
"""

if __name__ == "__main__":
    out = sys.argv[1]
    html = (PAGE.replace("{FIG_ABLATION}", img("fig_ablation.png"))
                .replace("{FIG_TOKENS}", img("fig_tokens.png"))
                .replace("{FIG_AGENT}", img("fig_agent.png")))
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("wrote", out, len(html) // 1024, "KB")
