import { useState } from 'react';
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
  const copyInput = async () => {
    setCopyError(false);
    try { await navigator.clipboard.writeText(item.command); setCopied(true); setTimeout(() => setCopied(false), 1800); } catch { setCopied(false); setCopyError(true); }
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
        <a className="primary-button" href="https://asi1.ai/ai/agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e" target="_blank" rel="noreferrer">Try Bouncer on ASI:One <span aria-hidden="true">↗</span></a>
        <div className="hero-note"><span>↳</span> Works with pip &amp; npm</div>
      </section>

      <section className="demo-section container" id="demo">
        <div className="section-intro"><span className="section-index">01</span><div><p className="kicker">See it in action</p><h2>Catch the package<br />before it catches you.</h2></div></div>
        <div className="demo-window">
          <div className="window-bar"><div className="dots"><i /><i /><i /></div><span>bouncer / recorded-reply</span><span className="window-status">● RECORDED REPLY</span></div>
          <div className="tabs" role="tablist" aria-label="Recorded package checks">{examples.map((example, i) => <button key={example.label} className={active === i ? 'tab active' : 'tab'} onClick={() => { setActive(i); setCopied(false); setCopyError(false); }} role="tab" aria-selected={active === i}>{String(i + 1).padStart(2, '0')} <span>{example.label}</span></button>)}</div>
          <div className="terminal-body">
            <div className="command-row"><span className="prompt">$</span><code>{item.command}</code><button className="copy-button" onClick={copyInput} aria-live="polite">{copied ? 'Copied ✓' : copyError ? 'Copy failed' : 'Copy input'}</button></div>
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
