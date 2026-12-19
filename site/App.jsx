import { useState, useRef } from 'react';
import './App.css';

const examples = [
  {
    label: 'Typosquatting + slopsquatting',
    command: 'pip install reqeusts langchain fake-ai-helper-999',
    reply: [
      ['BLOCK', 'reqeusts', 'not found, did you mean requests?'],
      ['ALLOW', 'langchain', ''],
      ['BLOCK', 'fake-ai-helper-999', 'not found'],
    ],
    safe: 'pip install requests langchain',
  },
  {
    label: 'Known vulnerability',
    command: 'pip install requests==2.31.0',
    reply: [['REVIEW', 'requests==2.31.0', 'GHSA-9hjg-9r4m-mvj7 affects 2.31.0, fixed in 2.33.0']],
    safe: 'pip install "requests>=2.33.0"',
  },
  {
    label: 'npm lookalike',
    command: 'npm install expresss lodash',
    reply: [
      ['BLOCK', 'expresss', 'resembles express'],
      ['ALLOW', 'lodash', ''],
    ],
    safe: 'npm install express lodash',
  },
];

function Shield() {
  return <svg className="shield" viewBox="0 0 48 56" aria-hidden="true"><path d="M24 3 43 10v16c0 12-7.8 22.4-19 27C12.8 48.4 5 38 5 26V10L24 3Z" fill="none" stroke="currentColor" strokeWidth="3"/><path d="m15 28 6 6 12-14" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round"/></svg>;
}

export default function App() {
  const [active, setActive] = useState(0);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const item = examples[active];
  const [inFrame] = useState(() => { try { return window.self !== window.top; } catch (e) { return true; } });
  const [popupBlocked, setPopupBlocked] = useState(false);
  const codeRef = useRef(null);
  const ASI_URL = 'https://asi1.ai/ai/agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e';
  const PAGE_URL = 'https://tomiguts.github.io/Bouncer/';
  const legacyCopy = (text) => {
    try {
      const ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
      document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, text.length);
      const ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  };
  const copyInput = async () => {
    setCopyError(false);
    let ok = false;
    try { await navigator.clipboard.writeText(item.command); ok = true; } catch (e) { ok = legacyCopy(item.command); }
    if (ok) { setCopied(true); setTimeout(() => setCopied(false), 1800); return; }
    setCopied(false); setCopyError(true);
    try { const r = document.createRange(); r.selectNodeContents(codeRef.current); const s = window.getSelection(); s.removeAllRanges(); s.addRange(r); } catch (e) {}
  };
  const openAsi = (e) => {
    if (!inFrame) return;
    e.preventDefault();
    const w = window.open(ASI_URL, '_blank');
    if (!w) setPopupBlocked(true);
  };
  const [q, setQ] = useState('pip install reqeusts langchain fake-ai-helper-999');
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState(false);
  const STOP = new Set(['please', 'check', 'it', 'and', 'is', 'safe', 'thanks', 'por', 'favor', 'revisa', 'this', 'that']);
  const parseNames = (text) => {
    const t = text.replace(/[`"']/g, ' ');
    const eco = /\b(npm|yarn|pnpm)\b/i.test(t) ? 'npm' : 'pypi';
    const m = t.match(/\b(?:pip3?|poetry\s+add|uv\s+add|npm\s+(?:i|install|add)|yarn\s+add|pnpm\s+(?:add|i|install))\b([\s\S]*)/i);
    const out = [];
    for (const w of (m ? m[1] : t).split(/[\s,;]+/)) {
      if (!w || w.startsWith('-') || w.toLowerCase() === 'install') continue;
      if (STOP.has(w.toLowerCase())) break;
      const name = w.replace(/(==|>=|<=|~=|!=|<|>).*$/, '').match(/^(@?[A-Za-z0-9][A-Za-z0-9._\/-]*)/);
      if (name && !out.includes(name[1])) out.push(name[1]);
      if (out.length >= 8) break;
    }
    return { eco, names: out };
  };
  const lookup = async (eco, name) => {
    try {
      const url = eco === 'npm' ? 'https://registry.npmjs.org/' + name.replace('/', '%2f') + '/latest' : 'https://pypi.org/pypi/' + encodeURIComponent(name) + '/json';
      const res = await fetch(url);
      if (res.status === 404) return { name, eco, state: 'missing' };
      if (!res.ok) return { name, eco, state: 'unknown' };
      const data = await res.json();
      const version = eco === 'npm' ? data.version : data.info.version;
      if (eco === 'npm' && /-security$/.test(String(version))) return { name, eco, state: 'removed', version };
      if (eco === 'npm' && String(version) === '0.0.0') return { name, eco, state: 'squat', version };
      return { name, eco, state: 'found', version };
    } catch (e) { return { name, eco, state: 'unknown' }; }
  };
  const runCheck = async () => {
    const { eco, names } = parseNames(q);
    if (!names.length) { setRows([]); return; }
    setBusy(true);
    setRows(await Promise.all(names.map((n) => lookup(eco, n))));
    setBusy(false);
  };

  return <div className="site-shell">
    <header className="nav container">
      <a className="brand" href="#top" aria-label="Bouncer home"><span className="brand-mark"><Shield /></span><span>Bouncer</span></a>
      <a className="nav-link" href="#how-it-works">How it works <span aria-hidden="true">↗</span></a>
    </header>

    <main id="top">
      <section className="hero container">
        <div className="eyebrow"><span className="pulse" /> AI package safety agent</div>
        <h1>Is it safe<br /><em>to install?</em></h1>
        <p className="hero-copy">Bouncer checks packages before they touch your codebase, so AI suggestions don’t become security incidents.</p>
        <a className="primary-button" href={ASI_URL} target="_blank" rel="noreferrer" onClick={openAsi}>Try Bouncer on ASI:One <span aria-hidden="true">↗</span></a>
        {popupBlocked && <p className="frame-note">This embedded preview blocks ASI:One. <a href={PAGE_URL} target="_blank" rel="noreferrer">Open this page in a new tab</a> and press the button there, or copy the address:<code>{ASI_URL}</code></p>}
        <div className="hero-note"><span>↳</span> Works with pip &amp; npm</div>
      </section>

      <section className="try-section container" id="try">
        <div className="try-box">
          <p className="kicker">Try it here, no sign-in</p>
          <h2 className="try-title">Does the package your AI suggested even exist?</h2>
          <div className="try-row"><input className="try-input" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') runCheck(); }} aria-label="Install command" spellCheck="false" /><button className="try-button" onClick={runCheck} disabled={busy}>{busy ? 'Checking…' : 'Check names'}</button></div>
          {rows && rows.length === 0 && <p className="try-note">Paste an install command like <code>pip install requests</code> or <code>npm install express</code>.</p>}
          {rows && rows.length > 0 && <div className="reply-list try-results">{rows.map((r) => <div className="reply-line" key={r.name}><span className={`badge ${r.state === 'found' ? 'allow' : (r.state === 'missing' || r.state === 'removed') ? 'block' : 'review'}`}>{r.state === 'found' ? 'EXISTS' : r.state === 'missing' ? 'NOT FOUND' : r.state === 'removed' ? 'REMOVED' : r.state === 'squat' ? 'SUSPICIOUS' : 'UNKNOWN'}</span><strong>{r.name}</strong><span>{r.state === 'found' ? 'on ' + (r.eco === 'npm' ? 'npm' : 'PyPI') + ', latest ' + r.version : r.state === 'missing' ? 'not on ' + (r.eco === 'npm' ? 'npm' : 'PyPI') + ': a name an AI made up, or a typo' : r.state === 'removed' ? 'npm took this package down as malicious (placeholder ' + r.version + '). Do not install.' : r.state === 'squat' ? 'exists only as an empty 0.0.0 release: likely a squatted lookalike name. Check the spelling.' : 'registry did not answer, try again'}</span></div>)}</div>}
          <p className="try-note">Name check only. Lookalike typosquats, known CVEs for your exact version and the safe install command come from the full agent: <a href={ASI_URL} target="_blank" rel="noreferrer" onClick={openAsi}>run the full check on ASI:One ↗</a> (needs a free ASI:One account).</p>
        </div>
      </section>

      <section className="demo-section container" id="demo">
        <div className="section-intro"><span className="section-index">01</span><div><p className="kicker">See it in action</p><h2>Catch the package<br />before it catches you.</h2></div></div>
        <div className="demo-window">
          <div className="window-bar"><div className="dots"><i /><i /><i /></div><span>bouncer / recorded-reply</span><span className="window-status">● RECORDED REPLY</span></div>
          <div className="tabs" role="tablist" aria-label="Recorded package checks">{examples.map((example, i) => <button key={example.label} className={active === i ? 'tab active' : 'tab'} onClick={() => { setActive(i); setCopied(false); setCopyError(false); }} role="tab" aria-selected={active === i}>{String(i + 1).padStart(2, '0')} <span>{example.label}</span></button>)}</div>
          <div className="terminal-body">
            <div className="command-row"><span className="prompt">$</span><code ref={codeRef}>{item.command}</code><button className="copy-button" onClick={copyInput} aria-live="polite">{copied ? 'Copied ✓' : copyError ? 'Selected: press Ctrl+C' : 'Copy input'}</button></div>
            <div className="reply-label">Recorded reply</div>
            <div className="reply-list">{item.reply.map(([status, pkg, detail]) => <div className="reply-line" key={pkg}><span className={`badge ${status.toLowerCase()}`}>{status}</span><strong>{pkg}</strong>{detail && <span className="detail">— {detail}</span>}</div>)}</div>
            <div className="safe-command"><span className="safe-label">SAFE COMMAND</span><code>{item.safe}</code></div>
          </div>
        </div>
      </section>

      <section className="how-section container" id="how-it-works">
        <div className="section-intro"><span className="section-index">02</span><div><p className="kicker">How it works</p><h2>A second opinion<br />for your terminal.</h2></div></div>
        <div className="checks-grid">
          {[['01', 'Existence check', 'Is the package real? Bouncer checks PyPI and npm so phantom packages never make it into your project.'], ['02', 'Lookalike scan', 'Compare against the top 5,000 packages to spot typosquats and suspiciously similar names.'], ['03', 'Advisory check', 'Scan OSV.dev for vulnerabilities affecting the exact version you are about to install.'], ['04', 'Behavior signals', 'Flag install scripts and very new packages that deserve a closer look.']].map(([number, title, text]) => <article className="check-card" key={number}><span className="card-number">{number}</span><h3>{title}</h3><p>{text}</p><span className="card-arrow">↗</span></article>)}
        </div>
      </section>
    </main>

    <footer className="footer container"><div className="footer-brand"><span className="brand-mark"><Shield /></span><div><strong>Bouncer</strong><small>Package safety, before install.</small></div></div><div className="footer-right"><span>Built for Merry Shipmas ✦</span><a href="https://github.com/Tomiguts/Bouncer" target="_blank" rel="noreferrer">GitHub ↗</a></div></footer>
  </div>;
}
