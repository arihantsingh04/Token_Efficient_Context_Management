import React, { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import './App.css';
import XRay from './XRay';

// Served by the backend at /app (one-click demo) or by `npm start` on port 3000 during development.
const API_BASE = window.location.port === '3000' ? 'http://127.0.0.1:8000' : window.location.origin;

function PlanView({ plan }) {
  const [copied, setCopied] = useState(false);
  const copyBrief = () => {
    navigator.clipboard?.writeText(plan.agent_brief);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <div className="plan">
      <div className="plan-row">
        <strong>Files to edit:</strong>{' '}
        {plan.files_to_edit.length ? plan.files_to_edit.map(f => <code key={f} className="chip edit">{f}</code>) : '(none found)'}
      </div>
      {plan.files_to_read.length > 0 && (
        <div className="plan-row">
          <strong>May need to read:</strong>{' '}
          {plan.files_to_read.map(f => <code key={f} className="chip">{f}</code>)}
        </div>
      )}
      {plan.confidence !== undefined && (
        <div className="plan-row">
          <strong>Confidence:</strong>{' '}
          <code className={`chip ${plan.confident ? 'edit' : ''}`}>
            {plan.confident ? 'high' : 'low - leads only, verify before editing'} ({plan.confidence})
          </code>
        </div>
      )}
      <div className="plan-section">
        <strong>{plan.confident === false ? 'Candidate symbols' : 'Edit targets'}</strong>
        {plan.edit_targets.map(t => (
          <details key={t.node_id} className="target">
            <summary>
              <code>{t.file}</code> :: <b>{t.symbol}</b> <span className="muted">lines {t.lines} · score {t.score}{t.level && ` · ${t.level}`}</span>
              <div className="muted why">{t.why}</div>
            </summary>
            <pre>{t.level === 'signature' ? `open lines ${t.lines} (left out to fit the token budget)` : (t.rendered || t.code)}</pre>
          </details>
        ))}
      </div>
      {plan.impacted.length > 0 && (
        <div className="plan-section">
          <strong>Impacted (check after editing)</strong>
          <ul>
            {plan.impacted.map(x => (
              <li key={x.node_id}><code>{x.file}</code>{x.symbol && <> :: {x.symbol}</>}{x.lines && <span className="muted"> lines {x.lines}</span>} — {x.relation}</li>
            ))}
          </ul>
        </div>
      )}
      {plan.related.length > 0 && (
        <details className="plan-section">
          <summary><strong>Related context</strong></summary>
          <ul>
            {plan.related.map(x => (
              <li key={x.node_id}><code>{x.file}</code> :: {x.symbol} <span className="muted">lines {x.lines}{x.level && x.level !== 'signature' && ` · ${x.level} code in brief`}</span> — <code>{x.signature}</code></li>
            ))}
          </ul>
        </details>
      )}
      <button className="copy-btn" onClick={copyBrief}>{copied ? 'Copied!' : 'Copy agent brief (paste into Claude Code / Cursor)'}</button>
    </div>
  );
}

function App() {
  const [repoPath, setRepoPath] = useState('');
  const [isBuilding, setIsBuilding] = useState(false);
  const [isReady, setIsReady] = useState(false);
  const [mode, setMode] = useState('plan');   // 'plan' | 'chat'
  const [messages, setMessages] = useState([]);
  const [query, setQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') ||
    (window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('theme', theme);
  }, [theme]);
  const toggleTheme = () => setTheme(t => (t === 'dark' ? 'light' : 'dark'));
  const [demoRepos, setDemoRepos] = useState([]);
  const [activeDemo, setActiveDemo] = useState(null);

  useEffect(() => {
    axios.get(`${API_BASE}/demo_repos`).then(r => setDemoRepos(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleBuildIndex = async (pathArg) => {
    const path = typeof pathArg === 'string' ? pathArg : repoPath;
    if (!path) return;
    setIsBuilding(true);
    try {
      const res = await axios.post(`${API_BASE}/build_index`, { repo_path: path });
      const g = res.data.graph || {};
      setMessages([{
        role: 'assistant',
        content: `${res.data.from_cache ? 'Index loaded from cache' : 'Repository indexed'} in ${res.data.seconds}s: ` +
                 `${res.data.files_parsed} files, ${res.data.snippets_indexed} functions/classes, ` +
                 `dependency graph with ${g.nodes} nodes and ${g.edges} edges.`
      }]);
      setIsReady(true);
    } catch (error) {
      const detail = error.response?.data?.detail || 'Make sure the backend is running and the path is correct.';
      setMessages([{ role: 'assistant', content: 'Could not index the repository: ' + detail }]);
    }
    setIsBuilding(false);
  };

  const handleReindex = () => { setIsReady(false); setMessages([]); setActiveDemo(null); };

  const startDemo = (demo) => {
    setRepoPath(demo.path);
    setActiveDemo(demo);
    setMode('plan');
    handleBuildIndex(demo.path);
  };

  const handleBuildGraph = async () => {
    setIsLoading(true);
    try {
      const res = await axios.post(`${API_BASE}/export_graph`, { write_claude_md: true });
      const r = res.data;
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Graph map written to ${r.out_dir}: GRAPH_REPORT.md is ${r.report_tokens} tokens for ${r.files} files / ${r.symbols} symbols in ${r.clusters} clusters (whole repo ≈ ${r.repo_tokens} tokens). CLAUDE.md updated so coding agents read the map first.`,
        graphLink: `${API_BASE}/graph_html`,
        stats: `Agent orientation cost: ${r.report_tokens} tokens instead of ${r.repo_tokens} — ${Math.round(100 * (1 - r.report_tokens / r.repo_tokens))}% saved`
      }]);
    } catch (error) {
      const detail = error.response?.data?.detail || 'Error exporting graph.';
      setMessages(prev => [...prev, { role: 'assistant', content: String(detail) }]);
    }
    setIsLoading(false);
  };

  const handleSendMessage = async (e, text) => {
    e?.preventDefault();
    const q = (text ?? query).trim();
    if (!q || !isReady) return;

    const userMessage = { role: 'user', content: q };
    setMessages(prev => [...prev, userMessage]);
    setQuery('');
    setIsLoading(true);

    try {
      if (mode === 'plan') {
        const res = await axios.post(`${API_BASE}/plan`, { query: userMessage.content, top_k: 6 });
        const s = res.data.token_stats || {};
        setMessages(prev => [...prev, {
          role: 'assistant',
          plan: res.data,
          stats: s.context_tokens
            ? `Agent brief: ${s.context_tokens} tokens vs ${s.full_files_tokens} tokens if the agent read the involved files — ${s.token_reduction_percent}% saved`
            : null
        }]);
      } else {
        const res = await axios.post(`${API_BASE}/chat`, { query: userMessage.content, top_k: 6 });
        const stats = res.data.token_stats;
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: res.data.answer,
          context: res.data.context,
          stats: stats && stats.context_tokens
            ? `Context sent to LLM: ${stats.context_tokens} tokens vs ${stats.full_files_tokens} tokens for full files — ${stats.token_reduction_percent}% reduction`
            : null
        }]);
      }
    } catch (error) {
      const detail = error.response?.data?.detail || 'Error retrieving answer from backend.';
      setMessages(prev => [...prev, { role: 'assistant', content: String(detail) }]);
    }
    setIsLoading(false);
  };

  return (
    <div className="App">
      <header className="topbar">
        <div>
          <h1>Repo Context Middleware</h1>
          <p>Describe a change. Get the exact functions to edit and the code that might break.</p>
        </div>
        <button className="theme-toggle" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>
          {theme === 'dark' ? 'Light theme' : 'Dark theme'}
        </button>
      </header>

      <div className="setup-panel">
        <input
          type="text"
          placeholder="Absolute path to a Python repository..."
          value={repoPath}
          onChange={(e) => setRepoPath(e.target.value)}
          disabled={isBuilding || isReady}
        />
        {isReady && <button onClick={handleBuildGraph} disabled={isLoading} title="graphify-style: write .repo-context/ map + CLAUDE.md hook">Build graph</button>}
        {isReady
          ? <button onClick={handleReindex}>Change repo</button>
          : <button onClick={() => handleBuildIndex()} disabled={isBuilding || !repoPath}>{isBuilding ? 'Indexing...' : 'Build Index'}</button>}
      </div>

      <div className="mode-toggle">
        <button className={mode === 'plan' ? 'active' : ''} onClick={() => setMode('plan')}>Plan a change</button>
        <button className={mode === 'chat' ? 'active' : ''} onClick={() => setMode('chat')}>Ask a question</button>
      </div>

      {!isReady && demoRepos.length > 0 && (
        <div className="demo-strip">
          <span className="demo-label">{isBuilding ? 'Indexing the demo repository…' : 'One-click demo:'}</span>
          {demoRepos.map(d => (
            <button key={d.name} className="demo-chip" disabled={isBuilding} onClick={() => startDemo(d)} title={d.about}>
              {d.name}<span className="demo-about">{d.about}</span>
            </button>
          ))}
        </div>
      )}
      {isReady && activeDemo && mode === 'plan' && (
        <div className="demo-strip">
          <span className="demo-label">Try a task:</span>
          {activeDemo.tasks.map(t => (
            <button key={t} className="demo-chip task" disabled={isLoading} onClick={() => handleSendMessage(null, t)}>{t}</button>
          ))}
        </div>
      )}

      <div className="chat-container">
        <div className="messages">
          {messages.map((msg, idx) => (
            <div key={idx} className={`message ${msg.role}`}>
              {msg.content && <div className="message-text">{msg.content}</div>}
              {msg.plan && <XRay plan={msg.plan} />}
              {msg.plan && <PlanView plan={msg.plan} />}
              {msg.graphLink && <a className="graph-link" href={msg.graphLink} target="_blank" rel="noreferrer">Open interactive graph ↗</a>}
              {msg.stats && <div className="stats-badge">{msg.stats}</div>}
              {msg.context && (
                <details className="context-box">
                  <summary>Retrieved context (compressed)</summary>
                  <pre>{msg.context}</pre>
                </details>
              )}
            </div>
          ))}
          {isLoading && <div className="message assistant">{mode === 'plan' ? 'Analysing graph & building change plan...' : 'Searching repository & generating answer...'}</div>}
          <div ref={messagesEndRef} />
        </div>

        <form className="input-area" onSubmit={handleSendMessage}>
          <input
            type="text"
            placeholder={mode === 'plan' ? 'Describe the change, e.g. "add a force flag to the index endpoint"' : 'Ask a question about the repository...'}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={!isReady || isLoading}
          />
          <button type="submit" disabled={!isReady || isLoading || !query.trim()}>
            {mode === 'plan' ? 'Plan' : 'Send'}
          </button>
        </form>
      </div>
    </div>
  );
}

export default App;
