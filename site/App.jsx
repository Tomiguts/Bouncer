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


const POPULAR = {
  pypi: ['requests','numpy','pandas','flask','django','fastapi','uvicorn','pydantic','sqlalchemy','scipy','matplotlib','seaborn','scikit-learn','tensorflow','torch','torchvision','keras','transformers','langchain','openai','anthropic','boto3','botocore','urllib3','certifi','charset-normalizer','idna','six','python-dateutil','pytz','pyyaml','setuptools','wheel','pip','attrs','click','jinja2','markupsafe','werkzeug','itsdangerous','packaging','pyparsing','cryptography','cffi','pycparser','typing-extensions','protobuf','grpcio','pillow','opencv-python','beautifulsoup4','lxml','selenium','scrapy','httpx','aiohttp','websockets','celery','redis','pymongo','psycopg2','psycopg2-binary','mysqlclient','pytest','tox','black','flake8','pylint','mypy','isort','coverage','rich','tqdm','colorama','termcolor','python-dotenv','toml','tomli','jsonschema','marshmallow','gunicorn','paramiko','fabric','docker','kubernetes','pyjwt','bcrypt','passlib','stripe','twilio','sendgrid','nltk','spacy','gensim','xgboost','lightgbm','catboost','statsmodels','sympy','networkx','plotly','dash','streamlit','gradio','jupyter','notebook','ipython','numba','pyarrow','polars','dask','openpyxl','xlrd','pyinstaller','tiktoken','huggingface-hub','datasets','accelerate','sentencepiece','llama-index','chromadb','pinecone-client','faiss-cpu','selenium','playwright','pytest-cov','loguru','orjson','ujson','simplejson','regex','chardet','pyserial','discord.py','tweepy','python-telegram-bot','httpie','boto','pyspark','pytorch-lightning','langgraph','langchain-core','langchain-openai','groq','mistralai','cohere','google-generativeai','google-cloud-storage','azure-storage-blob','sentry-sdk','pydantic-settings','starlette','sanic','tornado','bottle','pyramid','waitress','alembic','peewee','tortoise-orm','motor','asyncpg','aiofiles','anyio','trio','pexpect','sh','invoke','typer','fire','argparse','docopt','schedule','apscheduler','arrow','pendulum','humanize','faker','hypothesis','responses','vcrpy','moto','freezegun','mock','nose','pytest-asyncio','pytest-mock','ruff','pre-commit','bandit','safety','pipenv','poetry','uv','virtualenv','conda','cython','pybind11','numexpr','tables','h5py','netcdf4','xarray','shapely','geopandas','folium','pyproj','opencv-contrib-python','scikit-image','imageio','moviepy','pydub','librosa','soundfile','pygame','kivy','pyqt5','pyside6','tkinter','wxpython'],
  npm: ['react','react-dom','next','vue','angular','svelte','express','koa','fastify','hono','lodash','underscore','axios','node-fetch','got','request','moment','dayjs','date-fns','uuid','chalk','commander','yargs','inquirer','debug','dotenv','cross-env','nodemon','typescript','ts-node','webpack','vite','rollup','esbuild','parcel','babel-core','eslint','prettier','jest','mocha','chai','vitest','cypress','playwright','puppeteer','socket.io','ws','mongoose','mongodb','mysql','mysql2','pg','sequelize','prisma','redis','ioredis','jsonwebtoken','bcrypt','bcryptjs','passport','cors','helmet','morgan','body-parser','multer','cookie-parser','express-session','tailwindcss','postcss','autoprefixer','sass','styled-components','redux','react-redux','zustand','mobx','rxjs','graphql','apollo-server','zod','yup','joi','ajv','classnames','clsx','framer-motion','three','d3','chart.js','jquery','bootstrap','semver','glob','rimraf','mkdirp','fs-extra','minimist','async','bluebird','colors','left-pad','event-stream','ua-parser-js','openai','@anthropic-ai/sdk','discord.js','electron','react-router','react-router-dom','nuxt','gatsby','husky','lint-staged','concurrently','pm2','sharp','jimp','cheerio','marked','highlight.js','qs','form-data','node-cron','winston','pino','http-proxy','vuex','pinia','preact','solid-js','@nestjs/core','nestjs','react-native','expo','ramda','immer','swr','@tanstack/react-query','react-query','nanoid','ms','serve','send','mime','path-to-regexp','superagent','supertest','sinon','nyc','c8','tsx','tsup','turbo','nx','lerna','yarn','npm','pnpm','zx','execa','ora','boxen','figlet','prompts','enquirer','meow','cac','kleur','picocolors','nodemailer','handlebars','ejs','pug','mustache','luxon','numeral','big.js','decimal.js','bignumber.js','validator','sanitize-html','dompurify','xss','csurf','express-rate-limit','compression','serve-static','http-errors','cookie','jsdom','happy-dom','msw','nock','faker','@faker-js/faker','lodash-es','core-js','regenerator-runtime','tslib','@types/node','@types/react','vue-router','vuetify','quasar','antd','@mui/material','@chakra-ui/react','react-hook-form','formik','react-icons','lucide-react','recharts','echarts','leaflet','mapbox-gl','socket.io-client','firebase','@supabase/supabase-js','aws-sdk','@aws-sdk/client-s3','stripe','twilio','openai','langchain']
};
const editDistance = (a, b) => {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
  }
  return d[a.length][b.length];
};
const nearestPopular = (eco, name, exists = false) => {
  const n = name.toLowerCase();
  const list = POPULAR[eco];
  if (list.includes(n)) return null;
  const squash = (s) => s.replace(/[-_.]/g, '');
  if (eco === 'pypi' && list.some((p) => squash(p) === squash(n))) return null;
  let best = null, bestD = 99;
  for (const p of list) {
    if (squash(p) === squash(n)) return p;
    const d = editDistance(n, p);
    const limit = (exists || n.length <= 5) ? 1 : 2;
    if (d <= limit && d < bestD) { best = p; bestD = d; }
  }
  return best;
};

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
  const [cmdCopied, setCmdCopied] = useState(false);
  const safeCommand = (list) => {
    if (!list || !list.length) return '';
    const keep = [];
    for (const r of list) {
      if (r.state === 'found') keep.push(r.name);
      else if (r.state === 'oldpin' || r.state === 'badpin') keep.push(r.name);
      else if ((r.state === 'missing' || r.state === 'lookalike' || r.state === 'removed' || r.state === 'squat') && r.suggest) keep.push(r.suggest);
      else if (r.state === 'unknown') keep.push(r.name);
    }
    const uniq = [...new Set(keep)];
    if (!uniq.length) return '';
    return (list[0].eco === 'npm' ? 'npm install ' : 'pip install ') + uniq.join(' ');
  };
  const copyCmd = async (text) => {
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { ok = legacyCopy(text); }
    setCmdCopied(ok ? 'ok' : 'select');
    setTimeout(() => setCmdCopied(false), 2200);
  };
  const STOP = new Set(['please', 'check', 'it', 'and', 'is', 'safe', 'thanks', 'por', 'favor', 'revisa', 'this', 'that']);
  const parseNames = (text) => {
    const t = text.replace(/[`"']/g, ' ');
    const eco = /\b(npm|yarn|pnpm)\b/i.test(t) ? 'npm' : 'pypi';
    const m = t.match(/\b(?:pip3?|poetry\s+add|uv\s+add|npm\s+(?:i|install|add)|yarn\s+add|pnpm\s+(?:add|i|install))\b([\s\S]*)/i);
    const out = [];
    const pins = {};
    for (const w of (m ? m[1] : t).split(/[\s,;]+/)) {
      if (!w || w.startsWith('-') || w.toLowerCase() === 'install') continue;
      if (STOP.has(w.toLowerCase())) break;
      const name = w.replace(/(==|>=|<=|~=|!=|<|>).*$/, '').match(/^(@?[A-Za-z0-9][A-Za-z0-9._\/-]*)/);
      if (name && !out.includes(name[1])) {
        out.push(name[1]);
        const pin = eco === 'npm' ? w.match(/^@?[^@]+@(\d[\w.+-]*)$/) : w.match(/==([\w.+!-]+)/);
        if (pin) pins[name[1]] = pin[1];
      }
      if (out.length >= 8) break;
    }
    return { eco, names: out, pins };
  };
  const lookup = async (eco, name, pin) => {
    try {
      const url = eco === 'npm' ? 'https://registry.npmjs.org/' + name.replace('/', '%2f') + '/latest' : 'https://pypi.org/pypi/' + encodeURIComponent(name) + '/json';
      const res = await fetch(url);
      if (res.status === 404) return { name, eco, state: 'missing', suggest: nearestPopular(eco, name) };
      if (!res.ok) return { name, eco, state: 'unknown' };
      const data = await res.json();
      const version = eco === 'npm' ? data.version : data.info.version;
      if (eco === 'npm' && /-security$/.test(String(version))) return { name, eco, state: 'removed', version, suggest: nearestPopular(eco, name) };
      if (eco === 'npm' && String(version) === '0.0.0') return { name, eco, state: 'squat', version, suggest: nearestPopular(eco, name) };
      const suggest = nearestPopular(eco, name, true);
      if (suggest) return { name, eco, state: 'lookalike', version, suggest };
      if (pin && pin !== String(version)) {
        let pinYear = null, pinExists = true;
        try {
          if (eco === 'pypi') {
            const pr = await fetch('https://pypi.org/pypi/' + encodeURIComponent(name) + '/' + encodeURIComponent(pin) + '/json');
            if (pr.status === 404) pinExists = false;
            else if (pr.ok) { const pd = await pr.json(); const up = (pd.urls && pd.urls[0] && pd.urls[0].upload_time) || null; if (up) pinYear = new Date(up).getFullYear(); }
          }
        } catch (e) {}
        if (!pinExists) return { name, eco, state: 'badpin', version, pin };
        const major = (v) => parseInt(String(v).split('.')[0], 10);
        const age = pinYear ? new Date().getFullYear() - pinYear : null;
        if ((age !== null && age >= 2) || major(pin) < major(version)) return { name, eco, state: 'oldpin', version, pin, pinYear };
      }
      return { name, eco, state: 'found', version };
    } catch (e) { return { name, eco, state: 'unknown' }; }
  };
  const runCheck = async () => {
    const { eco, names, pins } = parseNames(q);
    if (!names.length) { setRows([]); return; }
    setBusy(true);
    setCmdCopied(false);
    setRows(await Promise.all(names.map((n) => lookup(eco, n, pins[n]))));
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
          {rows && rows.length > 0 && <div className="reply-list try-results">{rows.map((r) => <div className="reply-line" key={r.name}><span className={`badge ${r.state === 'found' ? 'allow' : (r.state === 'missing' || r.state === 'removed' || r.state === 'badpin') ? 'block' : 'review'}`}>{r.state === 'found' ? 'EXISTS' : r.state === 'missing' ? 'NOT FOUND' : r.state === 'removed' ? 'REMOVED' : r.state === 'squat' ? 'SUSPICIOUS' : r.state === 'lookalike' ? 'LOOKALIKE' : r.state === 'oldpin' ? 'OLD PIN' : r.state === 'badpin' ? 'NO SUCH VERSION' : 'UNKNOWN'}</span><strong>{r.name}</strong><span>{r.state === 'found' ? 'on ' + (r.eco === 'npm' ? 'npm' : 'PyPI') + ', latest ' + r.version : r.state === 'missing' ? 'not on ' + (r.eco === 'npm' ? 'npm' : 'PyPI') + (r.suggest ? '. Did you mean ' + r.suggest + '?' : ': a name an AI made up, or a typo') : r.state === 'lookalike' ? 'exists, but looks like the popular ' + r.suggest + '. Did you mean ' + r.suggest + '?' : r.state === 'oldpin' ? 'you pinned ' + r.pin + (r.pinYear ? ' (from ' + r.pinYear + ')' : '') + ', latest is ' + r.version + '. Old pins often carry known CVEs: check the exact version on the full agent' : r.state === 'badpin' ? 'version ' + r.pin + ' does not exist on ' + (r.eco === 'npm' ? 'npm' : 'PyPI') + ' (latest ' + r.version + ')' : r.state === 'removed' ? 'npm took this package down as malicious (placeholder ' + r.version + '). Do not install.' + (r.suggest ? ' Did you mean ' + r.suggest + '?' : '') : r.state === 'squat' ? 'exists only as an empty 0.0.0 release: likely a squatted lookalike name.' + (r.suggest ? ' Did you mean ' + r.suggest + '?' : ' Check the spelling.') : 'registry did not answer, try again'}</span></div>)}</div>}
          {rows && rows.length > 0 && safeCommand(rows) && <div className="try-cmd"><span className="try-cmd-label">Suggested command</span><code>{safeCommand(rows)}</code><button className="try-cmd-copy" onClick={() => copyCmd(safeCommand(rows))}>{cmdCopied === 'ok' ? 'Copied' : cmdCopied === 'select' ? 'Press Ctrl+C' : 'Copy'}</button></div>}
          <p className="try-note">Quick check: existence, spelling hints and old pins. Known CVEs for your exact version, install scripts and the full ALLOW / REVIEW / BLOCK verdict come from the full agent: <a href={ASI_URL} target="_blank" rel="noreferrer" onClick={openAsi}>run the full check on ASI:One ↗</a> (needs a free ASI:One account).</p>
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
