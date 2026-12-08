import React, { useEffect, useState } from 'react';

// "Context X-ray": an animated, at-a-glance view of what the middleware did for one task.
//   1. the pipeline stages light up in order, ending with the real latency;
//   2. a token meter collapses the whole repository down to the brief the agent receives;
//   3. a "blast radius" graph shows the code to edit and the code that may break.

const STAGES = ['Parse code', 'Dependency graph', 'Hybrid search', 'Graph check', 'Pack to budget', 'Confidence gate'];
const PRICE_PER_M = 3; // USD per million input tokens, a typical mid-size model price (assumption shown in the UI)

function useCountUp(target, run, ms = 1100) {
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!run || !target) return undefined;
    let raf;
    const t0 = performance.now();
    const tick = (t) => {
      const k = Math.min(1, (t - t0) / ms);
      setV(Math.round(target * (1 - Math.pow(1 - k, 3))));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, run, ms]);
  return v;
}

const fmt = (n) => (n || 0).toLocaleString('en-US');
const base = (f) => (f || '').split(/[\\/]/).pop();
const short = (s, n = 16) => (s && s.length > n ? s.slice(0, n - 1) + '…' : s || '');

function Meter({ repo, files, brief, run, leads }) {
  const repoV = useCountUp(repo, run);
  const filesV = useCountUp(files, run);
  const briefV = useCountUp(brief, run);
  const pct = (x) => `${Math.max(0.6, (100 * x) / Math.max(repo, 1))}%`;
  const fewer = brief ? Math.round(files / brief) : 0;
  const saved = ((files - brief) * PRICE_PER_M) / 1e6;
  return (
    <div className="xr-meter">
      <div className="xr-bar-row">
        <span className="xr-bar-label">Whole repository</span>
        <div className="xr-bar-track"><div className="xr-bar repo" style={{ width: run ? '100%' : '0%' }} /></div>
        <span className="xr-num">{fmt(repoV)}</span>
      </div>
      <div className="xr-bar-row">
        <span className="xr-bar-label">Files an agent would open</span>
        <div className="xr-bar-track"><div className="xr-bar files" style={{ width: run ? pct(files) : '0%' }} /></div>
        <span className="xr-num">{fmt(filesV)}</span>
      </div>
      <div className="xr-bar-row">
        <span className="xr-bar-label"><b>Our brief</b></span>
        <div className="xr-bar-track"><div className="xr-bar brief" style={{ width: run ? pct(brief) : '0%' }} /></div>
        <span className="xr-num"><b>{fmt(briefV)}</b></span>
      </div>
      <div className="xr-headline">
        <div><span className="xr-big">{fewer}×</span> fewer tokens than reading the files</div>
        <div className="xr-sub">
          ≈ ${saved.toFixed(3)} saved per request at ${PRICE_PER_M} per million input tokens
          {' '}(${(saved * 1000).toFixed(0)} per 1,000 requests)
        </div>
        {leads && <div className="xr-sub warn">Low confidence: the agent is told to verify, so it will still explore and the real saving is smaller.</div>}
      </div>
    </div>
  );
}

function BlastRadius({ plan }) {
  const W = 560, H = 270, cx = W / 2, cy = H / 2;
  const targets = plan.edit_targets.slice(0, 3);
  const impacted = plan.impacted.slice(0, 10);
  const tPos = targets.map((t, i) => ({
    ...t, x: cx + (i - (targets.length - 1) / 2) * 120, y: cy,
  }));
  const iPos = impacted.map((x, i) => {
    const a = (2 * Math.PI * i) / Math.max(impacted.length, 1) - Math.PI / 2;
    return { ...x, x: cx + 230 * Math.cos(a), y: cy + 108 * Math.sin(a) };
  });
  const parentOf = (x) => {
    const m = /^calls (.+)$/.exec(x.relation || '');
    const hit = m && tPos.find((t) => t.symbol === m[1]);
    if (hit) return hit;
    const f = /^imports (.+)$/.exec(x.relation || '');
    return (f && tPos.find((t) => t.file === f[1])) || tPos[0];
  };
  const leads = plan.confident === false;
  return (
    <div className="xr-blast">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Blast radius of the change">
        {iPos.map((x, i) => {
          const p = parentOf(x);
          return p ? (
            <line key={`e${i}`} x1={x.x} y1={x.y} x2={p.x} y2={p.y}
              className="xr-edge" style={{ animationDelay: `${0.9 + i * 0.08}s` }} />
          ) : null;
        })}
        {iPos.map((x, i) => (
          <g key={`i${i}`} className="xr-node-in" style={{ animationDelay: `${0.8 + i * 0.08}s` }}>
            <title>{`${x.file}${x.symbol ? ' :: ' + x.symbol : ''} (${x.relation})`}</title>
            <circle cx={x.x} cy={x.y} r="7" className="xr-node impacted" />
            <text x={x.x} y={x.y + 20} className="xr-label">{short(x.symbol || base(x.file))}</text>
          </g>
        ))}
        {tPos.map((t, i) => (
          <g key={`t${i}`} className="xr-node-in" style={{ animationDelay: `${0.5 + i * 0.1}s` }}>
            <title>{`${t.file} :: ${t.symbol} (lines ${t.lines})`}</title>
            <circle cx={t.x} cy={t.y} r="22" className={`xr-halo ${leads ? 'lead' : ''}`} />
            <circle cx={t.x} cy={t.y} r="12" className={`xr-node target ${leads ? 'lead' : ''}`} />
            <text x={t.x} y={i % 2 ? t.y - 30 : t.y + 36} className="xr-label strong">{short(t.symbol.split(".").pop(), 22)}</text>
          </g>
        ))}
      </svg>
      <div className="xr-legend">
        <span><i className={`dot dot-edit ${leads ? 'lead' : ''}`} /> {leads ? 'candidate (low confidence)' : 'edit here'}</span>
        <span><i className="dot dot-break" /> may break: {plan.impacted.length} caller{plan.impacted.length === 1 ? '' : 's'} / importer{plan.impacted.length === 1 ? '' : 's'}</span>
        {plan.impacted.length === 0 && <span className="muted">no callers found: the change looks self-contained</span>}
      </div>
    </div>
  );
}

export default function XRay({ plan }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setStep((s) => (s < STAGES.length ? s + 1 : s)), 170);
    return () => clearInterval(id);
  }, []);
  const done = step >= STAGES.length;
  const s = plan.token_stats || {};
  return (
    <div className="xray">
      <div className="xr-title">Context X-ray</div>
      <div className="xr-pipeline">
        {STAGES.map((name, i) => (
          <div key={name} className={`xr-stage ${i < step ? 'on' : ''}`}>
            <span className="xr-tick">{i < step ? '✓' : i + 1}</span>{name}
          </div>
        ))}
        <div className={`xr-time ${done ? 'on' : ''}`}>{plan.elapsed_ms !== undefined ? `${fmt(plan.elapsed_ms)} ms` : ''}</div>
      </div>
      <div className={`xr-gate ${done ? 'on' : ''} ${plan.confident ? 'ok' : 'low'}`}>
        {plan.confident
          ? `Confidence ${Number(plan.confidence).toFixed(2)}: sent as a direct plan ("edit these")`
          : `Confidence ${Number(plan.confidence).toFixed(2)}: sent as leads only ("verify first"), so a wrong guess cannot mislead the agent`}
      </div>
      {s.context_tokens ? <Meter repo={plan.repo_tokens || s.full_files_tokens} files={s.full_files_tokens}
        brief={s.context_tokens} run={done} leads={plan.confident === false} /> : null}
      {done && plan.edit_targets.length > 0 && <BlastRadius plan={plan} />}
    </div>
  );
}
