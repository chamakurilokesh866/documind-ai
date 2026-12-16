"""India-first web interface for DocuMind AI (v15 "Bharat").

Served by ``rag/web.py``: ``/`` returns ``INDIA_HTML``, which loads
``/static/india.css`` and ``/static/india.js`` from the same origin
(no inline script; the only third-party code is the lazily loaded OCR
libraries the CSP already allows). The previous single-file UI stays
available at ``/classic`` (``rag/ui.py``).

Security: the script renders every model/document string with
``textContent``/``createTextNode``; ``innerHTML`` is never used.
Links are restricted to http(s) and images to https or data:image URLs.

Sources of truth for editing: the three strings below (no build step).
"""

INDIA_HTML = """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="description" content="DocuMind AI — India-first answers with sources, in English and every Indian language.">
<title>DocuMind AI · Bharat</title>
<link rel="stylesheet" href="/static/india.css">
</head>
<body>
<a class="skip" href="#q">Skip to question box</a>
<div class="app">
  <aside class="rail" id="rail" aria-label="Chats and tools">
    <div class="brand"><svg width="34" height="34" viewBox="0 0 48 48" aria-hidden="true"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff9933"/><stop offset=".5" stop-color="#e2407a"/><stop offset="1" stop-color="#138808"/></linearGradient></defs><circle cx="24" cy="24" r="22" fill="url(#lg)"/><circle cx="24" cy="24" r="14" fill="none" stroke="#fff" stroke-width="2.2"/><g stroke="#fff" stroke-width="1.4" stroke-linecap="round"><path d="M24 10v28M10 24h28M14.1 14.1l19.8 19.8M33.9 14.1L14.1 33.9"/></g><circle cx="24" cy="24" r="4" fill="#fff"/></svg><div><b>DocuMind AI</b><small>India-first · answers with proof</small></div></div>
    <button class="btn primary" id="new-chat" type="button">＋ New chat</button>
    <label class="sr-only" for="chat-search">Search chats</label>
    <input class="rail-search" id="chat-search" type="search" placeholder="Search chats…" autocomplete="off">
    <ul class="chat-list" id="chat-list" aria-label="Saved chats"></ul>
    <nav class="rail-nav" aria-label="Panels">
      <button class="btn small" type="button" data-panel="docs">📄 My docs</button>
      <button class="btn small" type="button" data-panel="tools">🧰 Tools</button>
      <button class="btn small" type="button" data-panel="account">👤 Account</button>
      <button class="btn small" type="button" data-panel="settings">⚙️ Settings</button>
    </nav>
    <div class="rail-foot"><span id="version">DocuMind AI</span><a href="/classic">Classic view</a></div>
  </aside>
  <main class="main" id="main">
    <header class="topbar">
      <button class="icon-btn menu" id="menu-btn" type="button" aria-label="Open chats menu" aria-controls="rail" aria-expanded="false">☰</button>
      <div class="title" id="chat-title">New chat</div>
      <span class="pill" id="ai-pill" role="status" title="Server status"><span class="dot"></span><span class="txt">Checking…</span></span>
      <label class="sr-only" for="reply-lang">Answer language</label>
      <select class="lang-select" id="reply-lang" title="Answer language"></select>
      <button class="icon-btn" id="theme-btn" type="button" aria-label="Switch to dark theme">🌙</button>
    </header>
    <div class="notice" id="notice" hidden></div>
    <div class="scroll" id="scroll">
      <div class="thread" id="thread" aria-live="polite" aria-busy="false">
        <section class="welcome" id="welcome" aria-labelledby="namaste">
          <h1 class="namaste" id="namaste"><span>Namaste</span> 🙏</h1>
          <p>Ask anything — in English or any Indian language. Every answer comes short first, with its sources, a trust check and a read-aloud voice. Upload your own documents to get answers grounded in them.</p>
          <div class="starters" id="starters"></div>
          <div class="lang-ribbon" id="lang-ribbon" role="group" aria-label="Quick answer language"></div>
        </section>
      </div>
    </div>
    <div class="composer-wrap">
      <div class="attach-list" id="attach-list" aria-live="polite"></div>
      <form class="composer" id="composer" autocomplete="off">
        <button class="icon-btn" type="button" id="attach-btn" aria-label="Upload a document (PDF, DOCX, TXT, image)">📎</button>
        <input type="file" id="file-input" hidden accept=".txt,.md,.csv,.json,.jsonl,.pdf,.docx,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff">
        <label class="sr-only" for="q">Your question</label>
        <textarea id="q" rows="1" placeholder="Ask in English, हिन्दी, తెలుగు, தமிழ், ಕನ್ನಡ, മലയാളം, বাংলা…" maxlength="8000"></textarea>
        <button class="icon-btn" type="button" id="stop-btn" aria-label="Stop generating" hidden>■</button>
        <button class="icon-btn send" type="submit" id="send-btn" aria-label="Send question" disabled>➤</button>
      </form>
      <div class="comp-meta">
        <label for="agent">Mode</label>
        <select id="agent">
          <option value="auto">✨ Auto</option>
          <option value="documind-1b">📚 Docs &amp; answers</option>
          <option value="codemind-1b">💻 Code</option>
          <option value="visionmind-1b">🎨 Image</option>
          <option value="researchmind-1b">🔎 Research</option>
        </select>
        <span id="comp-hint">Enter to send · Shift+Enter for a new line</span>
      </div>
    </div>
    <nav class="bottom-nav" aria-label="Main">
      <button type="button" data-nav="chat" aria-current="true"><span aria-hidden="true">💬</span>Chat</button>
      <button type="button" data-panel="docs"><span aria-hidden="true">📄</span>Docs</button>
      <button type="button" data-panel="tools"><span aria-hidden="true">🧰</span>Tools</button>
      <button type="button" data-panel="account"><span aria-hidden="true">👤</span>Me</button>
    </nav>
  </main>
</div>
<div class="scrim" id="scrim" hidden></div>
<section class="sheet side" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sheet-title" hidden>
  <header><h2 id="sheet-title">Panel</h2><button class="icon-btn" type="button" id="sheet-close" aria-label="Close panel">✕</button></header>
  <div class="body" id="sheet-body"></div>
</section>
<div class="toast" id="toast" role="status" hidden></div>
<script src="/static/india.js" defer></script>
</body>
</html>
"""

INDIA_CSS = """
:root{
  --font-ui:"Noto Sans","Noto Sans Devanagari","Noto Sans Telugu","Noto Sans Tamil","Noto Sans Kannada","Noto Sans Malayalam","Noto Sans Bengali","Noto Sans Gujarati","Noto Sans Gurmukhi","Noto Sans Oriya","Noto Sans Arabic",system-ui,-apple-system,"Segoe UI","Nirmala UI",Roboto,sans-serif;
  --font-head:"Noto Serif","Noto Serif Devanagari","Noto Sans",Georgia,"Nirmala UI",serif;
  --font-mono:"Noto Sans Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --saffron:#e8780c;--marigold:#f2a516;--peacock:#0b7f78;--indigo:#283593;--leaf:#2e7d32;--rose:#c2185b;
  --bg:#fbf6ec;--bg2:#f4ecdc;--card:#fffdf8;--ink:#1c1a2e;--ink2:#4a4660;--muted:#6b6680;--line:#e3d8c3;
  --accent:#b35400;--accent-ink:#ffffff;--focus:#283593;--ok:#1b6e33;--warn:#8a5a00;--bad:#b3261e;
  --code-bg:#1d1b2c;--code-ink:#f3efe6;--shadow:0 1px 2px rgba(40,30,10,.06),0 6px 24px rgba(40,30,10,.07);
  --radius:16px;--rail:272px;
  color-scheme:light;
}
:root[data-theme="dark"]{
  --bg:#0e1124;--bg2:#151a33;--card:#181d38;--ink:#f2eee4;--ink2:#cdc7d9;--muted:#a49fb8;--line:#2b3155;
  --accent:#ffa43a;--accent-ink:#1a1306;--focus:#ffcf6b;--ok:#7bd88f;--warn:#ffcf6b;--bad:#ff8a80;
  --code-bg:#0a0c1a;--code-ink:#efeadf;--shadow:0 1px 2px rgba(0,0,0,.3),0 8px 28px rgba(0,0,0,.35);
  color-scheme:dark;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{font-family:var(--font-ui);background:var(--bg);color:var(--ink);font-size:16px;line-height:1.6;
  background-image:radial-gradient(circle at 1px 1px,color-mix(in srgb,var(--accent) 14%,transparent) 1px,transparent 1.6px);
  background-size:22px 22px;-webkit-text-size-adjust:100%}
:lang(ur){font-family:"Noto Nastaliq Urdu","Noto Sans Arabic",var(--font-ui);line-height:2}
button,input,select,textarea{font:inherit;color:inherit}
a{color:var(--peacock)} :root[data-theme="dark"] a{color:#5fd4c6}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px;border-radius:8px}
.sr-only{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.skip{position:absolute;left:8px;top:-60px;background:var(--card);padding:8px 12px;border-radius:8px;z-index:99}
.skip:focus{top:8px}
[hidden]{display:none!important}
.app{display:grid;grid-template-columns:var(--rail) 1fr;height:100dvh}
/* rail */
.rail{background:var(--bg2);border-right:1px solid var(--line);display:flex;flex-direction:column;min-height:0;padding:14px 12px;gap:10px}
.brand{display:flex;align-items:center;gap:10px;padding:4px 6px 8px}
.brand svg{flex:none}
.brand b{font-family:var(--font-head);font-size:1.15rem;letter-spacing:.2px}
.brand small{display:block;color:var(--muted);font-size:.74rem;line-height:1.2}
.btn{border:1px solid var(--line);background:var(--card);border-radius:12px;padding:8px 12px;cursor:pointer;display:inline-flex;align-items:center;gap:6px;min-height:40px}
.btn:hover{border-color:var(--accent)}
.btn.primary{background:var(--accent);color:var(--accent-ink);border-color:transparent;font-weight:600}
.btn.ghost{background:transparent;border-color:transparent}
.btn.small{min-height:32px;padding:4px 10px;font-size:.86rem;border-radius:10px}
.btn[disabled]{opacity:.5;cursor:not-allowed}
.icon-btn{width:40px;height:40px;border-radius:12px;border:1px solid var(--line);background:var(--card);cursor:pointer;display:inline-grid;place-items:center;flex:none}
.rail-search{width:100%;border:1px solid var(--line);border-radius:10px;background:var(--card);padding:8px 10px}
.chat-list{list-style:none;margin:0;padding:0;overflow:auto;flex:1;min-height:0}
.chat-list li{display:flex;align-items:center;border-radius:10px}
.chat-list li button.open{flex:1;text-align:left;background:none;border:0;padding:8px 10px;cursor:pointer;border-radius:10px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.chat-list li[aria-current="true"]{background:color-mix(in srgb,var(--accent) 16%,transparent)}
.chat-list li button.del{background:none;border:0;cursor:pointer;color:var(--muted);padding:6px 8px;border-radius:8px}
.rail-nav{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.rail-nav .btn{justify-content:flex-start}
.rail-foot{font-size:.78rem;color:var(--muted);display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap}
/* main */
.main{display:flex;flex-direction:column;min-width:0;min-height:0}
.topbar{display:flex;align-items:center;gap:8px;padding:10px 16px;border-bottom:1px solid var(--line);background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(6px)}
.topbar .menu{display:none}
.topbar .title{flex:1;min-width:0;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 10px;font-size:.8rem;border:1px solid var(--line);background:var(--card);white-space:nowrap}
.pill .dot{width:8px;height:8px;border-radius:50%;background:var(--muted)}
.pill.ok .dot{background:var(--ok)} .pill.warn .dot{background:var(--warn)} .pill.bad .dot{background:var(--bad)}
.lang-select{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:6px 8px;max-width:150px;min-height:40px}
.notice{display:flex;gap:8px;align-items:flex-start;justify-content:space-between;margin:10px auto 0;max-width:860px;width:calc(100% - 32px);border:1px dashed var(--warn);border-radius:12px;padding:8px 12px;font-size:.88rem;color:var(--ink2);background:color-mix(in srgb,var(--marigold) 9%,transparent)}
.scroll{flex:1;overflow:auto;min-height:0}
.thread{max-width:860px;margin:0 auto;padding:18px 16px 28px;display:flex;flex-direction:column;gap:18px}
/* welcome */
.welcome{padding:28px 4px 8px;text-align:left}
.namaste{font-family:var(--font-head);font-size:clamp(1.7rem,5vw,2.6rem);line-height:1.25;margin:0 0 6px;min-height:1.3em}
.namaste span{background:linear-gradient(90deg,var(--saffron),var(--rose) 50%,var(--peacock));-webkit-background-clip:text;background-clip:text;color:transparent}
.welcome p{color:var(--ink2);margin:0 0 18px;max-width:60ch}
.starters{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.starter{text-align:left;border:1px solid var(--line);background:var(--card);border-radius:14px;padding:12px 14px;cursor:pointer;box-shadow:var(--shadow);min-height:64px}
.starter:hover{border-color:var(--accent);transform:translateY(-1px)}
.starter b{display:block;font-size:.95rem}
.starter small{color:var(--muted)}
.lang-ribbon{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0 0}
.lang-ribbon button{border:1px solid var(--line);background:transparent;border-radius:999px;padding:4px 10px;cursor:pointer;font-size:.88rem}
.lang-ribbon button[aria-pressed="true"]{background:var(--accent);color:var(--accent-ink);border-color:transparent}
/* messages */
.msg-user{align-self:flex-end;max-width:min(85%,640px);background:color-mix(in srgb,var(--indigo) 12%,var(--card));border:1px solid var(--line);border-radius:18px 18px 4px 18px;padding:10px 14px;white-space:pre-wrap;overflow-wrap:anywhere}
:root[data-theme="dark"] .msg-user{background:color-mix(in srgb,#7986cb 22%,var(--card))}
.answer{position:relative;background:var(--card);border:1px solid var(--line);border-radius:4px var(--radius) var(--radius) var(--radius);box-shadow:var(--shadow);padding:14px 16px 10px 20px;overflow-wrap:anywhere}
.answer::before{content:"";position:absolute;left:0;top:10px;bottom:10px;width:5px;border-radius:5px;background:linear-gradient(180deg,var(--saffron),var(--marigold) 45%,var(--leaf))}
.answer.abstained::before{background:repeating-linear-gradient(180deg,var(--muted) 0 6px,transparent 6px 10px)}
.answer.error::before{background:var(--bad)}
.a-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;font-size:.82rem;color:var(--muted)}
.a-head .agent{font-weight:700;color:var(--ink)}
.tag{border-radius:999px;padding:1px 8px;border:1px solid var(--line);font-size:.75rem}
.tag.ai{border-color:var(--peacock);color:var(--peacock)} .tag.src{border-color:var(--saffron);color:var(--accent)}
.short{font-size:1.06rem}
.short p:first-child{margin-top:0}
details.more{margin-top:8px;border-top:1px dashed var(--line);padding-top:6px}
details.more summary{cursor:pointer;color:var(--accent);font-weight:600;font-size:.9rem;list-style:none;display:inline-flex;gap:6px;align-items:center;min-height:32px}
details.more summary::-webkit-details-marker{display:none}
details.more summary::before{content:"\\25B8";transition:transform .15s}
details.more[open] summary::before{transform:rotate(90deg)}
.md p{margin:.5em 0}
.md h1,.md h2,.md h3,.md h4{font-family:var(--font-head);line-height:1.3;margin:.8em 0 .3em}
.md h1{font-size:1.3rem}.md h2{font-size:1.18rem}.md h3,.md h4{font-size:1.05rem}
.md ul,.md ol{padding-left:1.4em;margin:.4em 0}
.md code{font-family:var(--font-mono);background:color-mix(in srgb,var(--ink) 8%,transparent);padding:.05em .35em;border-radius:6px;font-size:.92em}
.md pre{position:relative;background:var(--code-bg);color:var(--code-ink);border-radius:12px;padding:12px 14px;overflow:auto;font-size:.88rem}
.md pre code{background:none;padding:0;color:inherit}
.md pre .copy-code{position:absolute;top:6px;right:6px;font-size:.75rem;border-radius:8px;border:1px solid #444;background:#2a2840;color:#eee;padding:2px 8px;cursor:pointer}
.md blockquote{border-left:3px solid var(--marigold);margin:.5em 0;padding:.1em .8em;color:var(--ink2)}
.md table{border-collapse:collapse;display:block;overflow:auto}
.md td,.md th{border:1px solid var(--line);padding:4px 8px}
.cite{display:inline-grid;place-items:center;min-width:1.45em;height:1.45em;padding:0 .25em;margin:0 1px;border-radius:6px;border:1px solid var(--saffron);background:color-mix(in srgb,var(--marigold) 14%,transparent);color:var(--ink);font-size:.72em;font-weight:700;cursor:pointer;vertical-align:.18em;line-height:1}
.cite:hover{background:var(--marigold);color:#1a1306}
.trust{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px;font-size:.8rem}
.meter{display:inline-flex;align-items:center;gap:6px}
.meter .bar{width:64px;height:7px;border-radius:7px;background:var(--line);overflow:hidden}
.meter .bar i{display:block;height:100%;background:linear-gradient(90deg,var(--saffron),var(--leaf))}
details.trust-more{font-size:.82rem;color:var(--ink2);margin-top:4px}
details.trust-more summary{cursor:pointer;color:var(--muted);min-height:28px}
.checks{list-style:none;padding:0;margin:4px 0;display:grid;gap:2px}
.checks li::before{content:"\\25CF  ";color:var(--muted)}
.checks li.pass::before{color:var(--ok)} .checks li.fail::before{color:var(--bad)} .checks li.warn::before{color:var(--warn)}
.actions{display:flex;flex-wrap:wrap;gap:4px;margin-top:8px;align-items:center}
.act{border:1px solid transparent;background:transparent;border-radius:10px;padding:4px 8px;min-height:34px;cursor:pointer;color:var(--ink2);font-size:.84rem;display:inline-flex;align-items:center;gap:4px}
.act:hover{border-color:var(--line);background:var(--bg2)}
.act[aria-pressed="true"]{color:var(--accent);border-color:var(--accent)}
.act select{border:1px solid var(--line);background:var(--card);border-radius:8px;padding:2px 4px;font-size:.84rem;max-width:140px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chip{border:1px solid var(--line);background:var(--bg);border-radius:999px;padding:5px 12px;cursor:pointer;font-size:.86rem;text-align:left}
.chip:hover{border-color:var(--peacock);color:var(--peacock)}
.india-card{margin-top:10px;border:1px solid color-mix(in srgb,var(--peacock) 45%,var(--line));border-radius:12px;padding:10px 12px;background:color-mix(in srgb,var(--peacock) 7%,transparent);font-size:.88rem}
.india-card b{color:var(--peacock)} :root[data-theme="dark"] .india-card b{color:#5fd4c6}
.india-card ul{margin:4px 0 0;padding-left:1.2em}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:10px}
.gallery figure{margin:0;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--bg2)}
.gallery img{color:transparent;font-size:0;width:100%;aspect-ratio:4/3;object-fit:cover;display:block}
.gallery figcaption{font-size:.72rem;padding:4px 6px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.status{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:.9rem}
.loom{display:inline-flex;gap:4px}
.loom i{width:7px;height:7px;border-radius:50%;background:var(--saffron);animation:loom 1.1s infinite ease-in-out}
.loom i:nth-child(2){background:#fff;border:1px solid var(--line);animation-delay:.15s}
.loom i:nth-child(3){background:var(--leaf);animation-delay:.3s}
@keyframes loom{0%,80%,100%{transform:scale(.6);opacity:.5}40%{transform:scale(1);opacity:1}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
.relabel{font-size:.78rem;color:var(--muted);margin-bottom:4px}
/* composer */
.composer-wrap{padding:8px 16px 14px;background:linear-gradient(180deg,transparent,var(--bg) 30%)}
.composer{max-width:860px;margin:0 auto;border:1.5px solid var(--line);background:var(--card);border-radius:20px;box-shadow:var(--shadow);padding:6px 6px 6px 8px;display:flex;align-items:flex-end;gap:6px}
.composer:focus-within{border-color:var(--accent)}
.composer textarea{flex:1;border:0;background:transparent;resize:none;min-height:40px;max-height:180px;padding:8px 4px;outline:none;line-height:1.45}
.composer .icon-btn{border:0;background:transparent}
.composer .send{background:var(--accent);color:var(--accent-ink);border-radius:14px}
.composer .send[disabled]{opacity:.45}
.comp-meta{max-width:860px;margin:6px auto 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center;font-size:.78rem;color:var(--muted)}
.comp-meta select{border:1px solid var(--line);background:var(--card);border-radius:8px;padding:2px 6px;font-size:.8rem;min-height:30px}
.attach-list{display:flex;gap:6px;flex-wrap:wrap}
.attach-list .pill button{background:none;border:0;cursor:pointer;color:var(--muted);padding:0 2px}
/* sheets & drawer */
.scrim{position:fixed;inset:0;background:rgba(10,8,20,.45);z-index:40}
.sheet{position:fixed;z-index:50;background:var(--card);color:var(--ink);box-shadow:0 10px 40px rgba(0,0,0,.3);display:flex;flex-direction:column;min-height:0}
.sheet.side{top:0;right:0;bottom:0;width:min(420px,100%);border-left:1px solid var(--line)}
.sheet header{display:flex;align-items:center;gap:8px;padding:12px 14px;border-bottom:1px solid var(--line)}
.sheet header h2{margin:0;font-size:1.05rem;flex:1;font-family:var(--font-head)}
.sheet .body{padding:12px 14px;overflow:auto;flex:1}
.src-card{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:10px;background:var(--bg)}
.src-card.hl{border-color:var(--saffron);box-shadow:0 0 0 3px color-mix(in srgb,var(--marigold) 35%,transparent)}
.src-card .n{display:inline-grid;place-items:center;width:1.7em;height:1.7em;border-radius:7px;background:var(--marigold);color:#1a1306;font-weight:700;font-size:.8rem;margin-right:6px}
.src-card .kind{font-size:.72rem;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}
.src-card blockquote{margin:6px 0 0;padding:4px 8px;border-left:3px solid var(--line);font-size:.85rem;color:var(--ink2)}
.field{display:grid;gap:4px;margin-bottom:10px}
.field label{font-size:.85rem;font-weight:600}
.field input,.field textarea,.field select{border:1px solid var(--line);background:var(--bg);border-radius:10px;padding:8px 10px;width:100%}
.field textarea{min-height:110px;resize:vertical}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px}
.tabs button{border:1px solid var(--line);background:var(--bg);border-radius:999px;padding:5px 12px;cursor:pointer}
.tabs button[aria-selected="true"]{background:var(--accent);color:var(--accent-ink);border-color:transparent}
.out{border:1px solid var(--line);border-radius:12px;padding:10px;background:var(--bg);font-size:.9rem;margin-top:8px}
.out h3{font-size:.95rem;margin:.4em 0}
.flash{perspective:600px}
.card-flip{border:1px solid var(--line);border-radius:12px;padding:12px;margin:6px 0;background:var(--card);cursor:pointer;width:100%;text-align:left}
.switch{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)}
.switch input{width:20px;height:20px;accent-color:var(--accent)}
.muted{color:var(--muted)} .err{color:var(--bad)} .okc{color:var(--ok)}
.toast{position:fixed;left:50%;bottom:90px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:8px 14px;border-radius:10px;z-index:80;font-size:.9rem;max-width:90vw}
.bottom-nav{display:none}
.drop{border:2px dashed var(--line);border-radius:14px;padding:16px;text-align:center;color:var(--muted)}
.drop.over{border-color:var(--accent);color:var(--accent)}
.notice-x{background:none;border:0;cursor:pointer;color:var(--muted);min-width:32px;min-height:32px;border-radius:8px}
.lang-note{font-size:.8rem;color:var(--warn);margin:0 0 6px}
.weak-note{display:inline-flex;align-items:center;gap:4px;border-radius:10px;padding:3px 9px;border:1px solid var(--warn);color:var(--warn);background:color-mix(in srgb,var(--marigold) 10%,transparent);font-size:.82rem}
.trust-numbers{margin:4px 0;font-variant-numeric:tabular-nums}
/* responsive */
@media (max-width:900px){
  .app{grid-template-columns:1fr}
  .rail{position:fixed;inset:0 auto 0 0;width:min(86vw,320px);z-index:50;transform:translateX(-102%);transition:transform .2s}
  .rail.open{transform:none;box-shadow:0 0 40px rgba(0,0,0,.35)}
  .topbar .menu{display:inline-grid}
  .bottom-nav{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--line);background:var(--bg2);padding-bottom:env(safe-area-inset-bottom)}
  .bottom-nav button{background:none;border:0;padding:6px 0 8px;font-size:.72rem;display:grid;justify-items:center;gap:2px;cursor:pointer;color:var(--ink2);min-height:52px}
  .bottom-nav button[aria-current="true"]{color:var(--accent);font-weight:700}
  .sheet.side{top:auto;left:0;width:100%;max-height:86dvh;border-radius:18px 18px 0 0;border-left:0}
  .toast{bottom:auto;top:64px}
}
@media (max-width:480px){
  body{font-size:15px}
  .topbar{padding:8px 10px;gap:6px}
  .topbar .pill .txt{display:none}
  .lang-select{max-width:108px}
  .thread{padding:12px 10px 20px}
  .composer-wrap{padding:6px 8px 8px}
  .answer{padding:12px 12px 8px 16px}
  .starters{grid-template-columns:1fr}
  .msg-user{max-width:92%}
  .notice{font-size:.8rem;padding:6px 10px;width:calc(100% - 16px)}
  #comp-hint{display:none}
  .act select{max-width:112px}
  .actions{gap:2px}
}
@media print{.rail,.topbar,.composer-wrap,.bottom-nav,.actions,.chips{display:none!important}.app{display:block}.scroll{overflow:visible}}
"""

INDIA_JS = """/* DocuMind AI - India-first interface (v15 "Bharat").
   Security: every model/document string is rendered with textContent or
   createTextNode; no HTML-string sinks are used anywhere. */
"use strict";
(function () {
var $ = function (id) { return document.getElementById(id); };
function el(tag, cls, text) {
  var e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = String(text);
  return e;
}
var LS = {
  get: function (k, d) { try { var v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set: function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* quota */ } }
};
var FENCE = "\\x60\\x60\\x60";
var DEFAULT_LANGS = [
  { code: "en", name: "English", native: "English", tts: "en-IN" },
  { code: "hi", name: "Hindi", native: "हिन्दी", tts: "hi-IN" },
  { code: "te", name: "Telugu", native: "తెలుగు", tts: "te-IN" },
  { code: "ta", name: "Tamil", native: "தமிழ்", tts: "ta-IN" },
  { code: "kn", name: "Kannada", native: "ಕನ್ನಡ", tts: "kn-IN" },
  { code: "ml", name: "Malayalam", native: "മലയാളം", tts: "ml-IN" },
  { code: "mr", name: "Marathi", native: "मराठी", tts: "mr-IN" },
  { code: "bn", name: "Bengali", native: "বাংলা", tts: "bn-IN" },
  { code: "gu", name: "Gujarati", native: "ગુજરાતી", tts: "gu-IN" },
  { code: "pa", name: "Punjabi", native: "ਪੰਜਾਬੀ", tts: "pa-IN" },
  { code: "or", name: "Odia", native: "ଓଡ଼ିଆ", tts: "or-IN" },
  { code: "as", name: "Assamese", native: "অসমীয়া", tts: "as-IN" },
  { code: "ur", name: "Urdu", native: "اردو", tts: "ur-IN" },
  { code: "sa", name: "Sanskrit", native: "संस्कृतम्", tts: "sa-IN" },
  { code: "de", name: "German", native: "Deutsch", tts: "de-DE" }
];
var LANGS = DEFAULT_LANGS.slice();
var GREETINGS = ["Namaste", "నమస్కారం", "வணக்கம்", "ನಮಸ್ಕಾರ", "നമസ്കാരം", "নমস্কার", "નમસ્તે", "ਸਤ ਸ੍ਰੀ ਅਕਾਲ", "ନମସ୍କାର", "नमस्कार", "Hello"];
var SCRIPT_LANG = [
  [/[\\u0C00-\\u0C7F]/, "te"], [/[\\u0B80-\\u0BFF]/, "ta"], [/[\\u0C80-\\u0CFF]/, "kn"],
  [/[\\u0D00-\\u0D7F]/, "ml"], [/[\\u0980-\\u09FF]/, "bn"], [/[\\u0A80-\\u0AFF]/, "gu"],
  [/[\\u0A00-\\u0A7F]/, "pa"], [/[\\u0B00-\\u0B7F]/, "or"], [/[\\u0600-\\u06FF]/, "ur"],
  [/[\\u0900-\\u097F]/, "hi"]
];
function detectLang(text) {
  for (var i = 0; i < SCRIPT_LANG.length; i++) if (SCRIPT_LANG[i][0].test(text || "")) return SCRIPT_LANG[i][1];
  return null;
}
function scriptFamily(code) {
  if (code === "mr" || code === "sa" || code === "hi") return "hi";
  if (code === "as" || code === "bn") return "bn";
  return code;
}
function langInfo(code) {
  for (var i = 0; i < LANGS.length; i++) if (LANGS[i].code === code) return LANGS[i];
  return null;
}
function newId(prefix) {
  var a = new Uint8Array(8); crypto.getRandomValues(a);
  return prefix + Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
}

/* ---------------- state ---------------- */
var state = {
  health: null, user: null, asking: false, controller: null, uploads: [],
  chats: LS.get("dmi_chats", []), currentId: null,
  replyLang: LS.get("dmi_reply_lang", "auto"),
  settings: Object.assign({ images: false, privacy: false, topk: 5, rate: 1 }, LS.get("dmi_settings", {}))
};
if (!Array.isArray(state.chats)) state.chats = [];
var sessionId = LS.get("dmi_session", null);
if (typeof sessionId !== "string" || !/^[A-Za-z0-9_-]{8,64}$/.test(sessionId)) {
  sessionId = newId("dmi-"); LS.set("dmi_session", sessionId);
}
function saveSettings() { LS.set("dmi_settings", state.settings); }

/* ---------------- toast ---------------- */
var toastTimer = null;
function toast(msg) {
  var t = $("toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.hidden = true; }, 2800);
}

/* ---------------- theme ---------------- */
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  var b = $("theme-btn");
  b.textContent = theme === "dark" ? "☀️" : "🌙";
  b.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
  var meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) meta.setAttribute("content", theme);
}
var savedTheme = LS.get("dmi_theme", null);
var urlTheme = new URLSearchParams(location.search).get("theme");
if (urlTheme === "dark" || urlTheme === "light") savedTheme = urlTheme;
applyTheme(savedTheme || (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
$("theme-btn").addEventListener("click", function () {
  var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  applyTheme(next); LS.set("dmi_theme", next);
});

/* ---------------- API ---------------- */
function api(path, options) {
  options = options || {};
  var method = options.method || "GET";
  var headers = { "Accept": "application/json" };
  if (method !== "GET") { headers["X-DocuMind-Request"] = "1"; headers["Content-Type"] = "application/json"; }
  return fetch(path, { method: method, headers: headers, credentials: "same-origin",
    body: options.body ? JSON.stringify(options.body) : undefined, signal: options.signal })
    .then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) {
          var msg = data.error || data.message || ("Request failed (" + res.status + ")");
          if (res.status === 429) msg = "Too many requests right now. Please wait a minute and try again.";
          var err = new Error(msg); err.status = res.status; throw err;
        }
        return data;
      });
    });
}

/* ---------------- languages ---------------- */
function orderLangs(list) {
  var en = [], indian = [], rest = [];
  list.forEach(function (l) {
    if (!l || !l.code) return;
    if (l.code === "en") en.push(l); else if (l.code === "de") rest.push(l); else indian.push(l);
  });
  return en.concat(indian, rest); /* India first, German last */
}
function fillLangSelect(sel, withAuto, current) {
  while (sel.firstChild) sel.removeChild(sel.firstChild);
  if (withAuto) { var o = el("option", "", "🌐 Auto (same as question)"); o.value = "auto"; sel.appendChild(o); }
  LANGS.forEach(function (l) {
    var opt = el("option", "", l.code === "en" ? "English" : (l.native + " · " + l.name));
    opt.value = l.code; opt.lang = l.code; sel.appendChild(opt);
  });
  sel.value = current || (withAuto ? "auto" : "en");
}
function renderLangUI() {
  fillLangSelect($("reply-lang"), true, state.replyLang);
  var rib = $("lang-ribbon"); while (rib.firstChild) rib.removeChild(rib.firstChild);
  LANGS.slice(0, 11).forEach(function (l) {
    var b = el("button", "", l.native); b.type = "button"; b.lang = l.code;
    b.setAttribute("aria-pressed", String(state.replyLang === l.code));
    b.title = "Answer in " + l.name;
    b.addEventListener("click", function () { setReplyLang(state.replyLang === l.code ? "auto" : l.code); });
    rib.appendChild(b);
  });
}
function setReplyLang(code) {
  state.replyLang = code; LS.set("dmi_reply_lang", code); renderLangUI();
  var info = langInfo(code);
  toast(code === "auto" ? "Answers follow your question's language" : "Answers in " + info.name + (info.native !== info.name ? " (" + info.native + ")" : ""));
}
$("reply-lang").addEventListener("change", function (e) { setReplyLang(e.target.value); });

/* ---------------- health ---------------- */
function setPill(kind, text, title) {
  var p = $("ai-pill"); p.className = "pill " + kind;
  p.querySelector(".txt").textContent = text; p.title = title || text;
  p.setAttribute("aria-label", "Server status: " + (title || text));
}
function showNotice(text) {
  var n = $("notice"); while (n.firstChild) n.removeChild(n.firstChild);
  var dismissed = false; try { dismissed = sessionStorage.getItem("dmi_notice") === text; } catch (e) { /* ignore */ }
  if (!text || dismissed) { n.hidden = true; return; }
  n.appendChild(el("span", "", text));
  var x = el("button", "notice-x", "✕"); x.type = "button"; x.setAttribute("aria-label", "Dismiss notice");
  x.addEventListener("click", function () { n.hidden = true; try { sessionStorage.setItem("dmi_notice", text); } catch (e) { /* ignore */ } });
  n.appendChild(x); n.hidden = false;
}
function loadHealth() {
  var ctl = ("AbortController" in window) ? new AbortController() : null;
  var timer = setTimeout(function () { if (ctl) ctl.abort(); }, 8000);
  return api("/api/health", { signal: ctl ? ctl.signal : undefined }).then(function (h) {
    clearTimeout(timer);
    state.health = h;
    var f = h.features || {};
    if (Array.isArray(f.language_options) && f.language_options.length) LANGS = orderLangs(f.language_options);
    renderLangUI();
    $("version").textContent = "DocuMind AI " + (h.version || "");
    if (!f.ai_configured) {
      setPill("warn", "Source mode", "Server AI is not configured: answers are quoted from trusted sources");
      showNotice("Server AI isn't switched on here, so answers are quoted from trusted sources with citations. Uploads, tools, voice and export all still work.");
    } else if (f.last_ai_error) {
      setPill("warn", "AI busy", "The AI model reported an error recently; answers may fall back to quoted sources");
      showNotice(null);
    } else {
      setPill("ok", "AI online", "AI configured: " + (f.ai_model || h.model || "Documind-1B"));
      showNotice(null);
    }
  }).catch(function () {
    clearTimeout(timer);
    setPill("bad", "Offline", "Could not reach the DocuMind server");
    showNotice("Can't reach the DocuMind server right now. Your saved chats are still here; try again in a moment.");
  });
}

/* ---------------- markdown (safe, DOM-only) ---------------- */
var INLINE_RE = /(\\x60[^\\x60\\n]+\\x60)|(\\*\\*[^*\\n]+\\*\\*)|(\\[([^\\]\\n]{1,200})\\]\\((https?:\\/\\/[^\\s)]+)\\))|(\\[(\\d{1,2})\\])|(https?:\\/\\/[^\\s<>()\\]]+)|(\\*[^*\\s][^*\\n]*\\*)/g;
function safeHref(url) { return /^https?:\\/\\//i.test(url) ? url : null; }
function inline(parent, text, ctx) {
  var last = 0, m;
  INLINE_RE.lastIndex = 0;
  while ((m = INLINE_RE.exec(text)) !== null) {
    if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
    if (m[1]) parent.appendChild(el("code", "", m[1].slice(1, -1)));
    else if (m[2]) parent.appendChild(el("strong", "", m[2].slice(2, -2)));
    else if (m[3]) {
      var href = safeHref(m[5]);
      if (href) { var a = el("a", "", m[4]); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; parent.appendChild(a); }
      else parent.appendChild(document.createTextNode(m[4]));
    } else if (m[6]) {
      var n = parseInt(m[7], 10);
      if (ctx && ctx.onCite) {
        var b = el("button", "cite", String(n)); b.type = "button";
        b.setAttribute("aria-label", "Show source " + n);
        b.addEventListener("click", (function (num) { return function () { ctx.onCite(num); }; })(n));
        parent.appendChild(b);
      } else parent.appendChild(document.createTextNode(m[6]));
    } else if (m[8]) {
      var u = m[8].replace(/[.,;:!?]+$/, ""); var trail = m[8].slice(u.length);
      var l = el("a", "", u); l.href = u; l.target = "_blank"; l.rel = "noopener noreferrer";
      parent.appendChild(l); if (trail) parent.appendChild(document.createTextNode(trail));
    } else if (m[9]) parent.appendChild(el("em", "", m[9].slice(1, -1)));
    last = INLINE_RE.lastIndex;
  }
  if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
}
function renderMD(container, text, ctx) {
  var lines = String(text || "").replace(/\\r\\n?/g, "\\n").split("\\n");
  var para = [], list = null, listType = null, i = 0;
  function flushPara() {
    if (!para.length) return;
    var p = el("p");
    para.forEach(function (ln, k) { if (k) p.appendChild(el("br")); inline(p, ln, ctx); });
    container.appendChild(p); para = [];
  }
  function flushList() { list = null; listType = null; }
  while (i < lines.length) {
    var line = lines[i];
    if (line.trim().indexOf(FENCE) === 0) {
      flushPara(); flushList();
      var lang = line.trim().slice(3).trim(); var code = []; i++;
      while (i < lines.length && lines[i].trim().indexOf(FENCE) !== 0) { code.push(lines[i]); i++; }
      i++;
      var pre = el("pre"); var c = el("code", "", code.join("\\n"));
      if (lang) c.setAttribute("data-lang", lang.replace(/[^a-z0-9+#-]/gi, "").slice(0, 20));
      pre.appendChild(c);
      var cb = el("button", "copy-code", "Copy"); cb.type = "button";
      cb.setAttribute("aria-label", "Copy code");
      cb.addEventListener("click", (function (t, btn) { return function () { copyText(t).then(function () { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy"; }, 1500); }); }; })(code.join("\\n"), cb));
      pre.appendChild(cb); container.appendChild(pre);
      continue;
    }
    var h = /^(#{1,4})\\s+(.*)$/.exec(line);
    var ul = /^\\s*[-*•]\\s+(.*)$/.exec(line);
    var ol = /^\\s*(\\d{1,3})[.)]\\s+(.*)$/.exec(line);
    var bq = /^>\\s?(.*)$/.exec(line);
    if (!line.trim()) { flushPara(); flushList(); }
    else if (h) { flushPara(); flushList(); var hn = el("h" + Math.min(4, h[1].length + 1)); inline(hn, h[2], ctx); container.appendChild(hn); }
    else if (ul || ol) {
      flushPara();
      var type = ul ? "ul" : "ol";
      if (!list || listType !== type) { list = el(type); listType = type; container.appendChild(list); if (ol && ol[1] !== "1") list.start = parseInt(ol[1], 10); }
      var li = el("li"); inline(li, ul ? ul[1] : ol[2], ctx); list.appendChild(li);
    } else if (bq) { flushPara(); flushList(); var q = el("blockquote"); inline(q, bq[1], ctx); container.appendChild(q); }
    else { flushList(); para.push(line); }
    i++;
  }
  flushPara();
}
function plainText(md) {
  return String(md || "").replace(/\\x60{3}[\\s\\S]*?\\x60{3}/g, " (code) ").replace(/\\[(\\d{1,2})\\]/g, "")
    .replace(/[*_#>\\x60]/g, "").replace(/\\[([^\\]]+)\\]\\((https?:[^)]+)\\)/g, "$1").replace(/\\s+\\n/g, "\\n").trim();
}
function copyText(t) {
  if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(t).catch(function () { return legacyCopy(t); });
  return Promise.resolve(legacyCopy(t));
}
function legacyCopy(t) {
  var ta = el("textarea"); ta.value = t; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
  document.body.appendChild(ta); ta.select();
  try { document.execCommand("copy"); } catch (e) { /* ignore */ }
  document.body.removeChild(ta);
}

/* ---------------- answer splitting ---------------- */
function splitAnswer(text) {
  text = String(text || "").trim();
  var fence = text.indexOf(FENCE);
  var head = fence > 0 ? text.slice(0, fence) : (fence === 0 ? "" : text);
  var paraEnd = head.indexOf("\\n\\n");
  var shortPart = paraEnd > 0 ? head.slice(0, paraEnd) : head;
  if (shortPart.length > 340) {
    var sentences = shortPart.match(/[^.!?।॥]+[.!?।॥]+(\\s*\\[\\d{1,2}\\])*\\s*/g);
    if (sentences && sentences.length > 2) shortPart = sentences.slice(0, 2).join("");
  }
  shortPart = shortPart.trim();
  if (!shortPart || text.length - shortPart.length < 40) return { short: text, rest: "" };
  return { short: shortPart, rest: text.slice(text.indexOf(shortPart) + shortPart.length).trim() };
}

/* ---------------- India context ---------------- */
var INDIA_RULES = [
  { re: /\\bupi\\b|\\bbhim\\b|phonepe|google ?pay|paytm/i, name: "UPI", url: "https://www.npci.org.in/what-we-do/upi/product-overview", site: "npci.org.in", tip: "Your UPI PIN is only needed to send money — never to receive it." },
  { re: /aadhaa?r|uidai/i, name: "Aadhaar", url: "https://uidai.gov.in/", site: "uidai.gov.in", tip: "Update Aadhaar only at uidai.gov.in or an Aadhaar Seva Kendra; never share the OTP." },
  { re: /\\bpan\\b|income ?tax|\\bitr\\b/i, name: "PAN / Income tax", url: "https://www.incometax.gov.in/", site: "incometax.gov.in" },
  { re: /passport/i, name: "Passport", url: "https://www.passportindia.gov.in/", site: "passportindia.gov.in" },
  { re: /\\bisro\\b|chandrayaan|gaganyaan|mangalyaan|aditya-?l1/i, name: "ISRO", url: "https://www.isro.gov.in/", site: "isro.gov.in" },
  { re: /\\bgst\\b/i, name: "GST", url: "https://www.gst.gov.in/", site: "gst.gov.in" },
  { re: /digilocker/i, name: "DigiLocker", url: "https://www.digilocker.gov.in/", site: "digilocker.gov.in" },
  { re: /irctc|indian railways?|train ticket|tatkal/i, name: "Railways", url: "https://www.irctc.co.in/", site: "irctc.co.in" },
  { re: /\\brbi\\b|repo rate|reserve bank/i, name: "RBI", url: "https://www.rbi.org.in/", site: "rbi.org.in" },
  { re: /\\bepfo?\\b|\\buan\\b|provident fund/i, name: "EPF", url: "https://www.epfindia.gov.in/", site: "epfindia.gov.in" },
  { re: /driving licen[cs]e|\\brto\\b|parivahan/i, name: "Driving licence", url: "https://parivahan.gov.in/", site: "parivahan.gov.in" },
  { re: /voter id|election commission|\\bepic\\b/i, name: "Voter ID", url: "https://voters.eci.gov.in/", site: "voters.eci.gov.in" },
  { re: /ayushman|\\babha\\b/i, name: "Ayushman Bharat", url: "https://abdm.gov.in/", site: "abdm.gov.in" },
  { re: /scholarship/i, name: "Scholarships", url: "https://scholarships.gov.in/", site: "scholarships.gov.in" }
];
function indiaCard(question, answer, requested, onLang) {
  var hay = question + "\\n" + answer;
  var hits = INDIA_RULES.filter(function (r) { return r.re.test(hay); }).slice(0, 2);
  var qLang = detectLang(question), aLang = detectLang(answer);
  var langOffer = qLang && aLang !== qLang && scriptFamily(requested) !== qLang ? langInfo(qLang) : null;
  if (!hits.length && !langOffer) return null;
  var card = el("aside", "india-card"); card.setAttribute("aria-label", "India context");
  card.appendChild(el("b", "", "🇮🇳 India context"));
  if (hits.length) {
    var ul = el("ul");
    hits.forEach(function (r) {
      var li = el("li"); li.appendChild(document.createTextNode(r.name + ": official source "));
      var a = el("a", "", r.site); a.href = r.url; a.target = "_blank"; a.rel = "noopener noreferrer"; li.appendChild(a);
      if (r.tip) li.appendChild(document.createTextNode(" — " + r.tip));
      ul.appendChild(li);
    });
    card.appendChild(ul);
  }
  if (langOffer) {
    var row = el("div", "row"); row.style.marginTop = "6px";
    row.appendChild(el("span", "", "You asked in " + langOffer.native + "."));
    var b = el("button", "chip", "Get this answer in " + langOffer.native); b.type = "button"; b.lang = langOffer.code;
    b.addEventListener("click", function () { onLang(langOffer.code); });
    row.appendChild(b); card.appendChild(row);
  }
  return card;
}

/* ---------------- chats ---------------- */
function saveChats() {
  state.chats.sort(function (a, b) { return (b.updated || 0) - (a.updated || 0); });
  state.chats = state.chats.slice(0, 40);
  LS.set("dmi_chats", state.chats);
  renderChatList();
}
function currentChat() {
  for (var i = 0; i < state.chats.length; i++) if (state.chats[i].id === state.currentId) return state.chats[i];
  return null;
}
function ensureChat(firstQuestion) {
  var c = currentChat();
  if (c) return c;
  c = { id: newId("c"), title: firstQuestion.slice(0, 60), updated: Date.now(), turns: [] };
  state.chats.unshift(c); state.currentId = c.id; $("chat-title").textContent = c.title;
  return c;
}
function renderChatList() {
  var ul = $("chat-list"); while (ul.firstChild) ul.removeChild(ul.firstChild);
  var term = ($("chat-search").value || "").toLowerCase();
  var shown = state.chats.filter(function (c) { return !term || (c.title || "").toLowerCase().indexOf(term) >= 0; });
  if (!shown.length) { var li0 = el("li", "muted", state.chats.length ? "No matching chats" : "Your chats stay in this browser."); li0.style.padding = "8px 10px"; li0.style.fontSize = ".85rem"; ul.appendChild(li0); return; }
  shown.forEach(function (c) {
    var li = el("li"); if (c.id === state.currentId) li.setAttribute("aria-current", "true");
    var b = el("button", "open", c.title || "Untitled chat"); b.type = "button"; b.title = c.title || "";
    b.addEventListener("click", function () { openChat(c.id); closeRail(); });
    var d = el("button", "del", "✕"); d.type = "button"; d.setAttribute("aria-label", "Delete chat: " + (c.title || "Untitled"));
    d.addEventListener("click", function () {
      if (!confirm("Delete this chat from this browser?")) return;
      state.chats = state.chats.filter(function (x) { return x.id !== c.id; });
      if (state.currentId === c.id) newChat();
      saveChats();
    });
    li.appendChild(b); li.appendChild(d); ul.appendChild(li);
  });
}
$("chat-search").addEventListener("input", renderChatList);
function clearThread() {
  var t = $("thread");
  Array.prototype.slice.call(t.children).forEach(function (n) { if (n.id !== "welcome") t.removeChild(n); });
}
function newChat() {
  stopSpeaking(); state.currentId = null; clearThread();
  $("welcome").hidden = false; $("chat-title").textContent = "New chat"; renderChatList();
  $("q").focus();
}
function openChat(id) {
  stopSpeaking(); state.currentId = id; clearThread();
  var c = currentChat(); if (!c) return newChat();
  $("welcome").hidden = true; $("chat-title").textContent = c.title || "Chat";
  var lastQ = "";
  c.turns.forEach(function (t) {
    if (t.role === "user") { if (!t.hidden) addUser(t.content); lastQ = t.content; }
    else { var card = addAnswerShell(t.relabel); finalize(card, t.data || { answer: t.content }, t.question || lastQ, true); }
  });
  renderChatList(); scrollBottom();
}
$("new-chat").addEventListener("click", function () { newChat(); closeRail(); });
function historyTurns() {
  var c = currentChat(); if (!c) return [];
  return c.turns.map(function (t) { return { role: t.role, content: String(t.content || "").slice(0, 4000) }; }).slice(-12);
}
function slimData(d) {
  var keep = ["answer", "answer_full", "citations", "confidence", "abstained", "mode", "label", "active_agent", "suggestions",
    "trust_panel", "verification", "reply_language", "images", "generated_images", "chat_id", "question"];
  var o = {};
  keep.forEach(function (k) { if (d[k] !== undefined) o[k] = d[k]; });
  ["images", "generated_images"].forEach(function (k) {
    if (Array.isArray(o[k])) o[k] = o[k].map(function (im) {
      var x = typeof im === "string" ? { url: im } : Object.assign({}, im);
      Object.keys(x).forEach(function (key) { if (typeof x[key] === "string" && x[key].length > 3000) delete x[key]; });
      return x;
    }).filter(function (x) { return x.url || x.thumbnail || x.image; });
  });
  return o;
}

/* ---------------- thread rendering ---------------- */
function scrollBottom() { var s = $("scroll"); s.scrollTop = s.scrollHeight; }
function addUser(text) {
  var lang = detectLang(text);
  var d = el("div", "msg-user", text); if (lang) d.lang = lang;
  $("thread").appendChild(d); return d;
}
function addAnswerShell(relabel) {
  var card = el("article", "answer"); card.setAttribute("aria-label", "DocuMind answer");
  if (relabel) card.appendChild(el("div", "relabel", relabel));
  var status = el("div", "status"); var loom = el("span", "loom"); loom.setAttribute("aria-hidden", "true");
  loom.appendChild(el("i")); loom.appendChild(el("i")); loom.appendChild(el("i"));
  status.appendChild(loom); status.appendChild(el("span", "status-text", "Thinking…"));
  card.appendChild(status);
  card._relabel = relabel || "";
  $("thread").appendChild(card); return card;
}
function modeTag(data) {
  var m = data.mode || "";
  if (data.abstained && m !== "error") return ["", "No confident answer"];
  if (m === "general-ai") return ["ai", "AI answer"];
  if (m === "research") return ["ai", "Research"];
  if (m === "image") return ["ai", "Image"];
  if (m === "chat") return ["", "Chat"];
  if (m === "error") return ["", "Error"];
  if (m === "stopped") return ["", "Stopped"];
  if (m === "extractive") return ["src", "Quoted from sources"];
  return ["", data.label || m || "Answer"];
}
function imageSrc(im) {
  var u = im.thumbnail || im.url || im.image || im.data_url || "";
  if (!u && im.b64_json) u = "data:image/png;base64," + im.b64_json;
  return (/^https:\\/\\//i.test(u) || /^data:image\\/(png|jpe?g|webp|gif);base64,/i.test(u) || /^\\/[^/]/.test(u)) ? u : "";
}
function addGallery(card, images, generated) {
  if (!Array.isArray(images) || !images.length) return;
  var g = el("div", "gallery"); g.setAttribute("aria-label", generated ? "Generated images" : "Related images");
  images.slice(0, 8).forEach(function (im) {
    if (typeof im === "string") im = { url: im };
    var src = imageSrc(im); if (!src) return;
    var fig = el("figure"); var img = el("img"); img.src = src; img.loading = "lazy";
    img.alt = im.title || im.prompt || (generated ? "Generated image" : "Related image");
    img.addEventListener("error", function () { if (fig.parentNode) fig.parentNode.removeChild(fig); });
    fig.appendChild(img);
    var credit = [generated ? "Generated" : null, im.title || im.prompt, im.license, im.provider].filter(Boolean).join(" · ");
    if (credit) fig.appendChild(el("figcaption", "", credit));
    g.appendChild(fig);
  });
  if (g.children.length) card.appendChild(g);
}
function setStatus(card, text) { var s = card.querySelector(".status-text"); if (s) s.textContent = text; }

var LOW_CONFIDENCE = 0.5;
var WARN_TEXT = {
  en: "⚠ Not fully sure — check the sources",
  hi: "⚠ पूरी तरह निश्चित नहीं — स्रोतों की जाँच करें",
  te: "⚠ పూర్తిగా నమ్మకం లేదు — మూలాలను చూడండి",
  ta: "⚠ முழுமையாக உறுதியாக இல்லை — மூலங்களைச் சரிபார்க்கவும்",
  kn: "⚠ ಸಂಪೂರ್ಣ ಖಚಿತವಿಲ್ಲ — ಮೂಲಗಳನ್ನು ಪರಿಶೀಲಿಸಿ",
  ml: "⚠ പൂർണ്ണമായും ഉറപ്പില്ല — സ്രോതസ്സുകൾ പരിശോധിക്കുക",
  mr: "⚠ पूर्ण खात्री नाही — स्रोतांची तपासणी करा",
  bn: "⚠ পুরোপুরি নিশ্চিত নয় — উৎসগুলো দেখে নিন",
  gu: "⚠ સંપૂર્ણ ખાતરી નથી — સ્રોતો તપાસો",
  pa: "⚠ ਪੂਰੀ ਤਰ੍ਹਾਂ ਯਕੀਨ ਨਹੀਂ — ਸਰੋਤਾਂ ਦੀ ਜਾਂਚ ਕਰੋ",
  or: "⚠ ପୂରା ନିଶ୍ଚିତ ନୁହେଁ — ଉତ୍ସ ଯାଞ୍ଚ କରନ୍ତୁ",
  as: "⚠ সম্পূৰ্ণ নিশ্চিত নহয় — উৎসসমূহ চাওক",
  ur: "⚠ پوری طرح یقین نہیں — ذرائع دیکھ لیں",
  sa: "⚠ न पूर्णतया निश्चितम् — स्रोतांसि पश्यतु",
  de: "⚠ Nicht ganz sicher — bitte die Quellen prüfen"
};
var HELD_TEXT = {
  en: "No reliable answer found — check the sources or upload a document",
  hi: "भरोसेमंद उत्तर नहीं मिला — स्रोत जाँचें या दस्तावेज़ अपलोड करें",
  te: "నమ్మదగిన సమాధానం దొరకలేదు — మూలాలను చూడండి లేదా పత్రాన్ని అప్‌లోడ్ చేయండి",
  ta: "நம்பகமான பதில் கிடைக்கவில்லை — மூலங்களைச் சரிபார்க்கவும் அல்லது ஆவணத்தைப் பதிவேற்றவும்",
  kn: "ವಿಶ್ವಾಸಾರ್ಹ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ — ಮೂಲಗಳನ್ನು ಪರಿಶೀಲಿಸಿ ಅಥವಾ ದಾಖಲೆ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ",
  ml: "വിശ്വസനീയമായ ഉത്തരം കണ്ടെത്തിയില്ല — സ്രോതസ്സുകൾ പരിശോധിക്കുക അല്ലെങ്കിൽ രേഖ അപ്‌ലോഡ് ചെയ്യുക",
  mr: "विश्वासार्ह उत्तर सापडले नाही — स्रोत तपासा किंवा दस्तऐवज अपलोड करा",
  bn: "নির্ভরযোগ্য উত্তর পাওয়া যায়নি — উৎস দেখুন বা একটি নথি আপলোড করুন",
  gu: "વિશ્વસનીય જવાબ મળ્યો નથી — સ્રોતો તપાસો અથવા દસ્તાવેજ અપલોડ કરો",
  pa: "ਭਰੋਸੇਯੋਗ ਜਵਾਬ ਨਹੀਂ ਮਿਲਿਆ — ਸਰੋਤ ਜਾਂਚੋ ਜਾਂ ਦਸਤਾਵੇਜ਼ ਅੱਪਲੋਡ ਕਰੋ",
  or: "ନିର୍ଭରଯୋଗ୍ୟ ଉତ୍ତର ମିଳିଲା ନାହିଁ — ଉତ୍ସ ଯାଞ୍ଚ କରନ୍ତୁ କିମ୍ବା ଏକ ଦଲିଲ ଅପଲୋଡ୍ କରନ୍ତୁ",
  as: "নিৰ্ভৰযোগ্য উত্তৰ পোৱা নগ'ল — উৎস চাওক বা এটা নথি আপলোড কৰক",
  ur: "قابلِ اعتماد جواب نہیں ملا — ذرائع دیکھیں یا دستاویز اپ لوڈ کریں",
  sa: "विश्वसनीयं उत्तरं न प्राप्तम् — स्रोतांसि पश्यतु वा दस्तावेजम् आरोपयतु",
  de: "Keine verlässliche Antwort gefunden — Quellen prüfen oder Dokument hochladen"
};
function finalize(card, data, question, restoring) {
  data = data || {};
  while (card.firstChild) card.removeChild(card.firstChild);
  if (card._relabel) card.appendChild(el("div", "relabel", card._relabel));
  card.classList.toggle("abstained", !!data.abstained);
  card.classList.toggle("error", data.mode === "error");
  var text = String(data.answer || "");
  if (data.answer_full && String(data.answer_full).length > text.length + 20) text = String(data.answer_full);
  var requested = data.reply_language && data.reply_language !== "auto" ? data.reply_language : null;
  var scriptLang = detectLang(text);
  var lang = scriptLang || (requested === "de" ? "de" : "en");
  card.lang = lang;
  var missedLang = requested && requested !== "en" && requested !== "de" && scriptFamily(requested) !== scriptLang && text.length > 0 && data.mode !== "error";
  var citations = Array.isArray(data.citations) ? data.citations : [];
  var ctx = { onCite: function (n) { openSources(data, text, n); } };

  var head = el("div", "a-head");
  head.appendChild(el("span", "agent", data.active_agent || "Documind-1B"));
  var mt = modeTag(data); head.appendChild(el("span", "tag " + mt[0], mt[1]));
  var li = langInfo(lang);
  if (li && li.code !== "en") head.appendChild(el("span", "tag", li.native));
  card.appendChild(head);
  if (missedLang) {
    var rq = langInfo(requested) || { native: requested, name: requested };
    card.appendChild(el("p", "lang-note", "This reply couldn't be written in " + rq.native + " (" + rq.name + ") — that needs the server AI, so it's shown as found in the sources."));
  }

  var parts = splitAnswer(text);
  var shortBox = el("div", "short md"); renderMD(shortBox, parts.short || "(empty answer)", ctx); card.appendChild(shortBox);
  if (parts.rest) {
    var det = el("details", "more");
    var sum = el("summary", "", parts.rest.indexOf(FENCE) >= 0 ? "Show code & details" : "Read the full answer");
    det.appendChild(sum);
    var restBox = el("div", "md"); renderMD(restBox, parts.rest, ctx); det.appendChild(restBox);
    card.appendChild(det);
  }
  addGallery(card, data.generated_images, true);
  addGallery(card, data.images, false);

  /* trust panel */
  if (data.mode !== "chat" && data.mode !== "error" && data.mode !== "stopped") {
    var trust = el("div", "trust");
    var tp = data.trust_panel || {};
    /* No numeric scores on the answer itself (per Lokesh, 16 Dec 2026).
       Only a plain-language note when the answer is weak. */
    var lowConf = typeof data.confidence === "number" && data.confidence < LOW_CONFIDENCE;
    var g = (tp.metrics && tp.metrics.grounding) || {};
    var weakGround = g.status === "fail" || (typeof tp.grounded_pct === "number" && tp.grounded_pct < 50);
    if (data.abstained || lowConf || weakGround) {
      var wlang = WARN_TEXT[card.lang] ? card.lang : "en";
      var w = el("span", "weak-note", data.abstained ? HELD_TEXT[wlang] : WARN_TEXT[wlang]);
      w.lang = wlang; if (wlang === "ur") w.dir = "rtl";
      w.setAttribute("role", "note");
      trust.appendChild(w);
    }
    var sb = el("button", "act", "📚 " + citations.length + (citations.length === 1 ? " source" : " sources")); sb.type = "button";
    sb.disabled = !citations.length; sb.addEventListener("click", function () { openSources(data, text, null); });
    trust.appendChild(sb);
    card.appendChild(trust);
    var metrics = tp.metrics && typeof tp.metrics === "object" ? tp.metrics : null;
    var checks = data.verification && data.verification.checks && typeof data.verification.checks === "object" ? data.verification.checks : null;
    if (metrics || checks || typeof data.confidence === "number") {
      var td = el("details", "trust-more"); td.appendChild(el("summary", "", "How was this checked?"));
      var ul = el("ul", "checks");
      [metrics, checks].forEach(function (obj) {
        if (!obj) return;
        Object.keys(obj).slice(0, 10).forEach(function (k) {
          var v = obj[k] || {}; var st = String(v.status || "unknown");
          var item = el("li", st === "pass" ? "pass" : st === "fail" ? "fail" : "warn",
            k.replace(/_/g, " ") + ": " + String(v.detail || st));
          ul.appendChild(item);
        });
      });
      td.appendChild(ul);
      var nums = [];
      if (typeof data.confidence === "number") nums.push("Confidence " + Math.round(Math.max(0, Math.min(1, data.confidence)) * 100) + "%");
      if (typeof tp.grounded_pct === "number") nums.push("Grounded " + Math.round(tp.grounded_pct) + "%");
      if (typeof tp.score === "number") nums.push("Trust score " + Math.round(tp.score) + (tp.score <= 1 ? "" : "/100"));
      if (nums.length) td.appendChild(el("p", "trust-numbers", nums.join(" · ")));
      if (tp.how_calculated) td.appendChild(el("p", "muted", String(tp.how_calculated)));
      card.appendChild(td);
    }
  }

  /* actions */
  var acts = el("div", "actions"); acts.setAttribute("role", "toolbar"); acts.setAttribute("aria-label", "Answer actions");
  function act(label, aria, fn) { var b = el("button", "act", label); b.type = "button"; b.setAttribute("aria-label", aria); b.title = aria; b.addEventListener("click", function () { fn(b); }); acts.appendChild(b); return b; }
  act("📋 Copy", "Copy answer", function (b) { copyText(plainText(text)).then(function () { b.textContent = "✓ Copied"; setTimeout(function () { b.textContent = "📋 Copy"; }, 1500); }); });
  var speakBtn = act("🔊 Listen", "Read answer aloud", function (b) { toggleSpeak(b, plainText(text), lang); });
  if (!("speechSynthesis" in window)) speakBtn.hidden = true;
  var lw = el("label", "act"); lw.appendChild(el("span", "", "🌐"));
  var ls = el("select"); ls.setAttribute("aria-label", "Get this answer in another language");
  var o0 = el("option", "", "Answer in…"); o0.value = ""; ls.appendChild(o0);
  LANGS.forEach(function (l) { var o = el("option", "", l.code === "en" ? "English" : l.native + " · " + l.name); o.value = l.code; ls.appendChild(o); });
  ls.addEventListener("change", function () { var v = ls.value; ls.value = ""; if (v) reAskIn(question, v); });
  lw.appendChild(ls); acts.appendChild(lw);
  act("↗ Share", "Share answer", function () { shareAnswer(question, text); });
  var ew = el("label", "act"); ew.appendChild(el("span", "", "⬇"));
  var es = el("select"); es.setAttribute("aria-label", "Export answer");
  [["", "Export…"], ["markdown", "Markdown (.md)"], ["txt", "Text (.txt)"], ["pdf", "PDF"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = p[0]; es.appendChild(o); });
  es.addEventListener("change", function () { var v = es.value; es.value = ""; if (v) exportAnswer(v, data, question, text); });
  ew.appendChild(es); acts.appendChild(ew);
  var up = act("👍", "Helpful", function () { rate("like", up, down); });
  var down = act("👎", "Not helpful", function () { rate("dislike", down, up); });
  function rate(kind, on, off) {
    on.setAttribute("aria-pressed", "true"); off.setAttribute("aria-pressed", "false");
    api("/api/feedback", { method: "POST", body: { rating: kind, question: question || "", answer: text.slice(0, 8000), agent: data.active_agent || "" } })
      .then(function () { toast("Thanks — feedback saved for training"); }).catch(function () { toast("Couldn't save feedback"); });
  }
  if (question) act("↻", "Regenerate answer", function () { ask(question, { regenerate: true, relabel: "↻ Regenerated" }); });
  card.appendChild(acts);

  /* follow-ups */
  var sugg = Array.isArray(data.suggestions) ? data.suggestions.filter(function (s) { return typeof s === "string" && s.trim(); }).slice(0, 4) : [];
  if (data.abstained) {
    sugg = sugg.slice(0, 2);
    var chipsA = el("div", "chips");
    var upl = el("button", "chip", "📎 Upload a document to answer from"); upl.type = "button";
    upl.addEventListener("click", function () { openPanel("docs"); }); chipsA.appendChild(upl);
    var rs = el("button", "chip", "🔎 Try Research mode"); rs.type = "button";
    rs.addEventListener("click", function () { $("agent").value = "researchmind-1b"; ask(question, { relabel: "🔎 Research mode" }); });
    chipsA.appendChild(rs);
    card.appendChild(chipsA);
  }
  if (sugg.length) {
    var chips = el("div", "chips"); chips.setAttribute("aria-label", "Suggested follow-ups");
    sugg.forEach(function (s) { var b = el("button", "chip", s); b.type = "button"; b.addEventListener("click", function () { ask(s); }); chips.appendChild(b); });
    card.appendChild(chips);
  }
  if (data.mode !== "error" && data.mode !== "chat") {
    var ic = indiaCard(question || "", text, requested, function (code) { reAskIn(question, code); });
    if (ic) card.appendChild(ic);
  }
  if (!restoring) scrollBottom();
}
function reAskIn(question, code) {
  var info = langInfo(code) || { native: code, name: code };
  if (!question) { toast("Nothing to translate yet"); return; }
  ask(question, { replyLang: code, relabel: "🌐 In " + info.native + (info.native !== info.name ? " (" + info.name + ")" : ""), hideUser: true });
}

/* ---------------- sources drawer ---------------- */
function citedSentences(text, n) {
  var tag = "[" + n + "]";
  return (String(text).match(/[^.!?।॥\\n]+[.!?।॥]*(\\s*\\[\\d{1,2}\\])*/g) || []).filter(function (s) { return s.indexOf(tag) >= 0; })
    .map(function (s) { return s.replace(/\\[\\d{1,2}\\]/g, "").trim(); }).filter(Boolean).slice(0, 3);
}
function openSources(data, text, highlight) {
  var cites = Array.isArray(data.citations) ? data.citations : [];
  var body = openSheet("Sources (" + cites.length + ")");
  if (!cites.length) {
    body.appendChild(el("p", "muted", data.mode === "general-ai" ? "This answer came from the AI's general knowledge, so there are no document sources to show." : "No sources were attached to this answer."));
    return;
  }
  body.appendChild(el("p", "muted", "Each number matches a [n] marker in the answer. Tap a marker to jump here."));
  var target = null;
  cites.forEach(function (c, idx) {
    var n = typeof c.number === "number" ? c.number : idx + 1;
    var card = el("div", "src-card"); card.id = "src-" + n; card.tabIndex = -1;
    var top = el("div"); top.appendChild(el("span", "n", String(n)));
    var title = c.kind === "checked" ? "DocuMind knowledge base" : (c.title || c.source || "Source");
    top.appendChild(el("strong", "", title)); card.appendChild(top);
    var kind = c.kind === "user_document" ? "Your document" : c.kind === "web" ? "Web source" : c.kind === "checked" ? "Verified built-in source" : (c.kind || "Source");
    card.appendChild(el("div", "kind", kind));
    if (c.heading) card.appendChild(el("div", "", "Section: " + c.heading));
    var href = c.url && safeHref(c.url);
    if (href) { var a = el("a", "", href.replace(/^https?:\\/\\//, "").slice(0, 70)); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; card.appendChild(a); }
    var used = citedSentences(text, n);
    if (used.length) { card.appendChild(el("div", "kind", "Used for")); used.forEach(function (s) { card.appendChild(el("blockquote", "", s)); }); }
    if (highlight === n) { card.classList.add("hl"); target = card; }
    body.appendChild(card);
  });
  if (target) setTimeout(function () { target.scrollIntoView({ block: "center" }); target.focus(); }, 30);
}

/* ---------------- speech ---------------- */
var speaking = null;
function stopSpeaking() {
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (speaking) { speaking.textContent = "🔊 Listen"; speaking.setAttribute("aria-pressed", "false"); speaking = null; }
}
function pickVoice(code) {
  var voices = speechSynthesis.getVoices() || [];
  var info = langInfo(code) || langInfo("en");
  var want = (info.tts || code).toLowerCase();
  var norm = function (v) { return String(v.lang || "").replace("_", "-").toLowerCase(); };
  return voices.filter(function (v) { return norm(v) === want; })[0]
    || (code === "en" ? voices.filter(function (v) { return norm(v) === "en-in"; })[0] : null)
    || voices.filter(function (v) { return norm(v).indexOf(code + "-") === 0 || norm(v) === code; })[0] || null;
}
function toggleSpeak(btn, text, lang) {
  if (speaking === btn) { stopSpeaking(); return; }
  stopSpeaking();
  var code = lang || detectLang(text) || "en";
  var u = new SpeechSynthesisUtterance(text.slice(0, 6000));
  var info = langInfo(code); u.lang = (info && info.tts) || code;
  var v = pickVoice(code);
  if (v) u.voice = v; else if (code !== "en") toast("No " + (info ? info.name : code) + " voice installed on this device — your browser will use its default voice.");
  u.rate = state.settings.rate || 1;
  u.onend = u.onerror = function () { if (speaking === btn) stopSpeaking(); };
  speaking = btn; btn.textContent = "⏹ Stop"; btn.setAttribute("aria-pressed", "true");
  speechSynthesis.speak(u);
}
if ("speechSynthesis" in window) { speechSynthesis.getVoices(); }

/* ---------------- share / export ---------------- */
function shareAnswer(question, text) {
  var body = (question ? "Q: " + question + "\\n\\n" : "") + plainText(text) + "\\n\\n— DocuMind AI";
  if (navigator.share) { navigator.share({ title: "DocuMind AI answer", text: body }).catch(function () { /* cancelled */ }); }
  else copyText(body).then(function () { toast("Answer copied — paste it anywhere to share"); });
}
function download(name, blob) {
  var a = el("a"); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
}
function safeName(q) { return (String(q || "documind-answer").replace(/[^\\p{L}\\p{N}]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 50) || "documind-answer"); }
function exportAnswer(fmt, data, question, text) {
  if (fmt === "txt") {
    var cites = (data.citations || []).map(function (c, i) { return "[" + (c.number || i + 1) + "] " + (c.kind === "checked" ? "DocuMind knowledge base" : (c.title || c.source || "Source")) + (c.url ? " — " + c.url : ""); });
    var t = (question ? "Question: " + question + "\\n\\n" : "") + plainText(text) + (cites.length ? "\\n\\nSources:\\n" + cites.join("\\n") : "") + "\\n\\n— DocuMind AI\\n";
    download(safeName(question) + ".txt", new Blob([t], { type: "text/plain;charset=utf-8" })); return;
  }
  api("/api/export", { method: "POST", body: { format: fmt, question: question || "", answer: text, agent: data.active_agent || "", trust_panel: data.trust_panel || null, citations: data.citations || [] } })
    .then(function (res) {
      var ex = res.export || {}; var blob;
      if (ex.content_base64) { var bin = atob(ex.content_base64); var bytes = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i); blob = new Blob([bytes], { type: ex.mime }); }
      else blob = new Blob([ex.content || ""], { type: ex.mime || "text/plain" });
      download(ex.filename || (safeName(question) + (fmt === "pdf" ? ".pdf" : ".md")), blob); toast("Exported");
    }).catch(function (e) { toast(e.message || "Export failed"); });
}

/* ---------------- ask ---------------- */
function setAsking(on) {
  state.asking = on;
  $("thread").setAttribute("aria-busy", String(on));
  $("stop-btn").hidden = !on; updateSend();
}
function updateSend() { $("send-btn").disabled = state.asking || !$("q").value.trim(); }
function parseSSE(buffer, onEvent) {
  var idx;
  while ((idx = buffer.indexOf("\\n\\n")) >= 0) {
    var block = buffer.slice(0, idx); buffer = buffer.slice(idx + 2);
    var ev = "message", dataText = "";
    block.split("\\n").forEach(function (line) {
      if (line.indexOf("event:") === 0) ev = line.slice(6).trim();
      else if (line.indexOf("data:") === 0) dataText += line.slice(5).trim();
    });
    if (dataText) { try { onEvent(ev, JSON.parse(dataText)); } catch (e) { /* skip bad event */ } }
  }
  return buffer;
}
function ask(question, opts) {
  opts = opts || {};
  question = String(question || "").trim();
  if (!question || state.asking) return;
  stopSpeaking();
  var chat = ensureChat(question);
  $("welcome").hidden = true;
  if (!opts.hideUser && !opts.regenerate) addUser(question);
  var card = addAnswerShell(opts.relabel);
  scrollBottom(); setAsking(true);
  var replyLang = opts.replyLang || state.replyLang || "auto";
  var payload = {
    question: question, model: $("agent").value || "auto", top_k: state.settings.topk || 5,
    session_id: sessionId, history: historyTurns(), images: !!state.settings.images,
    reply_language: replyLang, privacy_mode: !!state.settings.privacy
  };
  if (opts.source) payload.source = opts.source;
  if (opts.regenerate) payload.regenerate = true;
  if (chat.serverId && !payload.privacy_mode) payload.chat_id = chat.serverId;
  var streamed = "", finalData = null;
  state.controller = ("AbortController" in window) ? new AbortController() : null;
  var signal = state.controller ? state.controller.signal : undefined;
  var live = null;
  function onEvent(ev, data) {
    if (ev === "progress") setStatus(card, data.label || "Working…");
    else if (ev === "meta") { if (data.active_agent) setStatus(card, data.active_agent + " is answering…"); }
    else if (ev === "delta") {
      streamed += data.text || "";
      if (!live) { var s = card.querySelector(".status"); if (s) s.remove(); live = el("div", "short md"); card.appendChild(live); }
      while (live.firstChild) live.removeChild(live.firstChild);
      renderMD(live, streamed, null); scrollBottom();
    } else if (ev === "done") finalData = data;
    else if (ev === "error") finalData = { answer: data.error || "Something went wrong.", mode: "error", abstained: true, citations: [] };
  }
  fetch("/api/ask/stream", { method: "POST", credentials: "same-origin", signal: signal,
    headers: { "Content-Type": "application/json", "X-DocuMind-Request": "1" }, body: JSON.stringify(payload) })
    .then(function (res) {
      if (!res.ok) return res.json().catch(function () { return {}; }).then(function (d) {
        var e = new Error(res.status === 429 ? "Too many requests right now. Please wait a minute and try again." : (d.error || "Request failed (" + res.status + ")"));
        e.http = res.status; throw e;
      });
      if (!res.body || !res.body.getReader) throw new Error("no-stream");
      var reader = res.body.getReader(), dec = new TextDecoder(), buf = "";
      function pump() {
        return reader.read().then(function (r) {
          if (r.done) { parseSSE(buf + "\\n\\n", onEvent); return; }
          buf = parseSSE(buf + dec.decode(r.value, { stream: true }), onEvent);
          return pump();
        });
      }
      return pump().then(function () { if (!finalData) throw new Error("stream ended early"); });
    })
    .catch(function (err) {
      if (err && err.name === "AbortError") { finalData = { answer: streamed || "Stopped.", mode: "stopped", citations: [] }; return; }
      if (err && err.http) { finalData = { answer: err.message, mode: "error", abstained: true, citations: [] }; return; }
      if (streamed) { finalData = { answer: streamed, mode: "extractive", citations: [] }; return; }
      return api("/api/ask", { method: "POST", body: payload }).then(function (d) { finalData = d; })
        .catch(function (e2) { finalData = { answer: e2.status ? e2.message : "Couldn't reach the DocuMind server. Check your connection and try again.", mode: "error", abstained: true, citations: [] }; });
    })
    .then(function () {
      finalize(card, finalData, question);
      if (finalData && finalData.chat_id) chat.serverId = finalData.chat_id;
      chat.turns.push({ role: "user", content: question, hidden: !!(opts.hideUser || opts.regenerate) });
      chat.turns.push({ role: "assistant", content: finalData.answer || "", question: question, relabel: opts.relabel || "", data: slimData(finalData) });
      chat.turns = chat.turns.slice(-60); chat.updated = Date.now();
      saveChats(); setAsking(false); state.controller = null;
      if (window.matchMedia && !matchMedia("(max-width: 900px)").matches) $("q").focus();
    });
}
$("stop-btn").addEventListener("click", function () { if (state.controller) state.controller.abort(); });
var q = $("q");
function autoGrow() { q.style.height = "auto"; q.style.height = Math.min(q.scrollHeight, 180) + "px"; }
q.addEventListener("input", function () { autoGrow(); updateSend(); });
q.addEventListener("keydown", function (e) {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("composer").requestSubmit ? $("composer").requestSubmit() : submit(); }
});
function submit() { var v = q.value.trim(); if (!v || state.asking) return; q.value = ""; autoGrow(); updateSend(); ask(v); }
$("composer").addEventListener("submit", function (e) { e.preventDefault(); submit(); });

/* ---------------- starters & greeting ---------------- */
var STARTERS = [
  { t: "What is UPI and how does it work?", s: "India · payments" },
  { t: "ISRO గురించి సరళంగా చెప్పండి", s: "తెలుగు · Telugu", lang: "te" },
  { t: "आधार कार्ड में पता कैसे बदलें?", s: "हिन्दी · Hindi", lang: "hi" },
  { t: "How many hours can a Werkstudent work in Germany?", s: "Study abroad" },
  { t: "Write a Python function that checks if a string is a palindrome", s: "Code", agent: "codemind-1b" },
  { t: "Summarise my uploaded document", s: "Your documents", upload: true }
];
function renderStarters() {
  var box = $("starters");
  STARTERS.forEach(function (st) {
    var b = el("button", "starter"); b.type = "button";
    var bt = el("b", "", st.t); if (st.lang) bt.lang = st.lang; b.appendChild(bt); b.appendChild(el("small", "", st.s));
    b.addEventListener("click", function () {
      if (st.upload) {
        if (!state.uploads.length) { openPanel("docs"); toast("Upload a document first, then I'll summarise it"); return; }
        ask("Summarise the uploaded document " + state.uploads[0].source + ": key points, important details and conclusions.", { source: "__uploads__" }); return;
      }
      if (st.agent) $("agent").value = st.agent;
      ask(st.t, st.lang ? { replyLang: st.lang } : {});
    });
    box.appendChild(b);
  });
  var gi = 0, span = document.querySelector("#namaste span");
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!reduce && !new URLSearchParams(location.search).get("still")) setInterval(function () {
    if ($("welcome").hidden) return;
    gi = (gi + 1) % GREETINGS.length; span.textContent = GREETINGS[gi];
  }, 2600);
}

/* ---------------- sheet (panels + sources) ---------------- */
var lastFocus = null;
function openSheet(title) {
  lastFocus = document.activeElement;
  $("sheet-title").textContent = title;
  var body = $("sheet-body"); while (body.firstChild) body.removeChild(body.firstChild);
  $("sheet").hidden = false; $("scrim").hidden = false;
  setTimeout(function () { $("sheet-close").focus(); }, 0);
  return body;
}
function closeSheet() {
  if ($("sheet").hidden) return;
  $("sheet").hidden = true; if ($("rail").classList.contains("open")) return; $("scrim").hidden = true;
  setNav("chat");
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
$("sheet-close").addEventListener("click", closeSheet);
$("scrim").addEventListener("click", function () { closeSheet(); closeRail(); });
document.addEventListener("keydown", function (e) {
  if (e.key === "Escape") { if (!$("sheet").hidden) closeSheet(); else closeRail(); }
  if (e.key === "Tab" && !$("sheet").hidden) {
    var f = $("sheet").querySelectorAll("button,a[href],input,select,textarea,[tabindex]:not([tabindex='-1'])");
    f = Array.prototype.filter.call(f, function (n) { return !n.disabled && n.offsetParent !== null; });
    if (!f.length) return;
    if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
  }
});
function openRail() { $("rail").classList.add("open"); $("scrim").hidden = false; $("menu-btn").setAttribute("aria-expanded", "true"); var b = $("new-chat"); setTimeout(function () { b.focus(); }, 0); }
function closeRail() { if (!$("rail").classList.contains("open")) return; $("rail").classList.remove("open"); $("menu-btn").setAttribute("aria-expanded", "false"); if ($("sheet").hidden) $("scrim").hidden = true; }
$("menu-btn").addEventListener("click", function () { $("rail").classList.contains("open") ? closeRail() : openRail(); });
function setNav(name) {
  Array.prototype.forEach.call(document.querySelectorAll(".bottom-nav button"), function (b) {
    var key = b.getAttribute("data-panel") || b.getAttribute("data-nav");
    if (key === name) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
}
Array.prototype.forEach.call(document.querySelectorAll("[data-panel]"), function (b) {
  b.addEventListener("click", function () { closeRail(); openPanel(b.getAttribute("data-panel")); });
});
document.querySelector('[data-nav="chat"]').addEventListener("click", function () { closeSheet(); closeRail(); q.focus(); });
function openPanel(name) {
  setNav(name);
  if (name === "docs") return docsPanel();
  if (name === "tools") return toolsPanel();
  if (name === "account") return accountPanel();
  if (name === "settings") return settingsPanel();
}
function field(label, input, id) { var f = el("div", "field"); var l = el("label", "", label); input.id = id; l.htmlFor = id; f.appendChild(l); f.appendChild(input); return f; }

/* ---------------- uploads ---------------- */
function refreshUploads() {
  return api("/api/sources?session_id=" + encodeURIComponent(sessionId)).then(function (d) {
    state.uploads = Array.isArray(d.uploads) ? d.uploads : []; renderAttachList();
  }).catch(function () { /* offline */ });
}
function renderAttachList() {
  var box = $("attach-list"); while (box.firstChild) box.removeChild(box.firstChild);
  state.uploads.slice(0, 4).forEach(function (u) {
    var p = el("span", "pill"); p.appendChild(el("span", "", "📄 " + (u.source || u.title)));
    box.appendChild(p);
  });
}
function readAsText(file) { return file.text ? file.text() : new Promise(function (ok, bad) { var r = new FileReader(); r.onload = function () { ok(String(r.result)); }; r.onerror = bad; r.readAsText(file); }); }
function readAsB64(file) { return new Promise(function (ok, bad) { var r = new FileReader(); r.onload = function () { ok(String(r.result).split(",", 2)[1] || ""); }; r.onerror = function () { bad(new Error("Could not read that file.")); }; r.readAsDataURL(file); }); }
var scriptCache = {};
function loadScript(src) {
  if (!scriptCache[src]) scriptCache[src] = new Promise(function (ok, bad) { var s = document.createElement("script"); s.src = src; s.async = true; s.onload = ok; s.onerror = function () { bad(new Error("Could not load the OCR engine (are you offline?)")); }; document.head.appendChild(s); });
  return scriptCache[src];
}
function ocr(image, report) {
  return loadScript("https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js").then(function () {
    return window.Tesseract.createWorker("eng+hin", 1, { logger: function (m) { if (m.status === "recognizing text") report("Reading text… " + Math.round(m.progress * 100) + "%"); } });
  }).then(function (worker) {
    return worker.recognize(image).then(function (r) { return worker.terminate().then(function () { return (r.data.text || "").trim(); }); });
  });
}
function ocrPdf(file, report) {
  return loadScript("https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js").then(function () {
    window.pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js";
    return file.arrayBuffer();
  }).then(function (buf) { return window.pdfjsLib.getDocument({ data: buf }).promise; }).then(function (pdf) {
    var pages = Math.min(pdf.numPages, 5), text = "", p = 1;
    function next() {
      if (p > pages) return text.trim();
      return pdf.getPage(p).then(function (page) {
        var vp = page.getViewport({ scale: 2 }); var cv = document.createElement("canvas"); cv.width = vp.width; cv.height = vp.height;
        return page.render({ canvasContext: cv.getContext("2d"), viewport: vp }).promise.then(function () { return ocr(cv, function (m) { report("Page " + p + "/" + pages + ": " + m); }); });
      }).then(function (t) { if (t) text += t + "\\n\\n"; p++; return next(); });
    }
    return next();
  });
}
function uploadFile(file, report) {
  report = report || toast;
  if (!file) return Promise.resolve();
  if (file.size > 10 * 1024 * 1024) { report("File is too large (max 10 MB)."); return Promise.resolve(); }
  var name = file.name || "document.txt";
  var isText = /\\.(txt|md|csv|json|jsonl)$/i.test(name), isImg = /\\.(png|jpe?g|webp|gif|bmp|tiff?)$/i.test(name);
  var textName = name.replace(/\\.[^.]+$/, "") + ".txt";
  var post = function (body) { return api("/api/upload", { method: "POST", body: Object.assign({ session_id: sessionId }, body) }); };
  report("Uploading " + name + "…");
  var p;
  if (isText) p = readAsText(file).then(function (t) { return post({ filename: name, text: t }); });
  else if (isImg) p = ocr(file, report).then(function (t) { if (!t) throw new Error("No readable text found in that image."); return post({ filename: textName, text: t }); });
  else p = readAsB64(file).then(function (b64) { return post({ filename: name, content_base64: b64 }); }).then(function (d) {
    if (d && d.needs_ocr && /\\.pdf$/i.test(name)) { report("Scanned PDF — reading it in your browser…"); return ocrPdf(file, report).then(function (t) { if (!t) throw new Error("No readable text found in that PDF."); return post({ filename: textName, text: t }); }); }
    return d;
  });
  return p.then(function (d) {
    if (d && d.ok === false) throw new Error(d.message || "Upload failed.");
    report("✓ " + ((d && d.message) || ("Indexed " + name)));
    toast("✓ " + name + " ready — ask about it");
    return refreshUploads();
  }).catch(function (e) { report("✕ " + (e.message || "Upload failed.")); toast(e.message || "Upload failed."); });
}
$("attach-btn").addEventListener("click", function () { $("file-input").click(); });
$("file-input").addEventListener("change", function (e) { var f = e.target.files && e.target.files[0]; e.target.value = ""; uploadFile(f); });
document.addEventListener("dragover", function (e) { e.preventDefault(); });
document.addEventListener("drop", function (e) { e.preventDefault(); var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; if (f) uploadFile(f); });

function docsPanel() {
  var body = openSheet("My documents");
  body.appendChild(el("p", "muted", "Upload a PDF, Word (.docx), text file or a photo of a page. Text in photos and scanned PDFs is read in your browser. Files stay in server memory for this session only."));
  var drop = el("div", "drop"); drop.appendChild(el("p", "", "Drop a file here"));
  var pick = el("button", "btn primary", "Choose a file"); pick.type = "button";
  pick.addEventListener("click", function () { $("file-input").click(); }); drop.appendChild(pick);
  drop.addEventListener("dragover", function (e) { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", function () { drop.classList.remove("over"); });
  drop.addEventListener("drop", function (e) { e.preventDefault(); e.stopPropagation(); drop.classList.remove("over"); var f = e.dataTransfer.files[0]; if (f) uploadFile(f, report).then(renderList); });
  body.appendChild(drop);
  var status = el("p", "muted"); status.setAttribute("role", "status"); body.appendChild(status);
  function report(m) { status.textContent = m; }
  var det = el("details"); det.appendChild(el("summary", "", "…or paste text"));
  var ta = el("textarea"); var fn = el("input"); fn.value = "pasted-notes.txt";
  det.appendChild(field("File name", fn, "paste-name")); det.appendChild(field("Text", ta, "paste-text"));
  var pb = el("button", "btn", "Add text"); pb.type = "button";
  pb.addEventListener("click", function () {
    if (!ta.value.trim()) { report("Paste some text first."); return; }
    var name = (fn.value.trim() || "pasted-notes").replace(/\\.[^.]*$/, "") + ".txt";
    api("/api/upload", { method: "POST", body: { session_id: sessionId, filename: name, text: ta.value } })
      .then(function (d) { report("✓ " + (d.message || "Added")); ta.value = ""; return refreshUploads(); }).then(renderList)
      .catch(function (e) { report("✕ " + e.message); });
  });
  det.appendChild(pb); body.appendChild(det);
  var listBox = el("div"); body.appendChild(listBox);
  function renderList() {
    while (listBox.firstChild) listBox.removeChild(listBox.firstChild);
    listBox.appendChild(el("h3", "", "In this session (" + state.uploads.length + ")"));
    if (!state.uploads.length) { listBox.appendChild(el("p", "muted", "No documents yet.")); return; }
    state.uploads.forEach(function (u) {
      var c = el("div", "src-card"); c.appendChild(el("strong", "", u.source || u.title));
      c.appendChild(el("div", "kind", (u.chunks || 0) + " chunks · " + (u.characters || 0) + " characters"));
      var row = el("div", "row"); row.style.marginTop = "6px";
      [["Summarise", "Summarise the uploaded document " + (u.source || "") + ": key points, important details and conclusions."],
       ["Key dates & numbers", "List the important dates, deadlines and amounts in " + (u.source || "my document") + "."]].forEach(function (a) {
        var b = el("button", "btn small", a[0]); b.type = "button";
        b.addEventListener("click", function () { closeSheet(); ask(a[1], { source: "__uploads__" }); });
        row.appendChild(b);
      });
      c.appendChild(row); listBox.appendChild(c);
    });
    var clr = el("button", "btn small", "Remove all session documents"); clr.type = "button";
    clr.addEventListener("click", function () {
      if (!confirm("Remove all documents from this session?")) return;
      api("/api/session?session_id=" + encodeURIComponent(sessionId), { method: "DELETE" })
        .then(function () { state.uploads = []; renderAttachList(); renderList(); toast("Session documents removed"); })
        .catch(function (e) { toast(e.message); });
    });
    listBox.appendChild(clr);
  }
  refreshUploads().then(renderList); renderList();
}

/* ---------------- tools ---------------- */
function toolsPanel() {
  var body = openSheet("Tools");
  var tabs = el("div", "tabs"); tabs.setAttribute("role", "tablist"); body.appendChild(tabs);
  var pane = el("div"); pane.setAttribute("role", "tabpanel"); body.appendChild(pane);
  var defs = [["xray", "Document X-ray"], ["cv", "CV ↔ Job match"], ["exam", "Exam flashcards"]];
  defs.forEach(function (d, i) {
    var b = el("button", "", d[1]); b.type = "button"; b.setAttribute("role", "tab"); b.id = "tab-" + d[0];
    b.addEventListener("click", function () { select(d[0]); }); tabs.appendChild(b);
  });
  function select(key) {
    Array.prototype.forEach.call(tabs.children, function (b) { b.setAttribute("aria-selected", String(b.id === "tab-" + key)); });
    pane.setAttribute("aria-labelledby", "tab-" + key);
    while (pane.firstChild) pane.removeChild(pane.firstChild);
    var out = el("div", "out"); out.hidden = true; out.setAttribute("aria-live", "polite");
    var hint = state.uploads.length ? "Leave empty to use your uploaded document." : "Paste text here (or upload a document in My docs).";
    if (key === "cv") {
      var cv = el("textarea"); cv.placeholder = hint; var job = el("textarea"); job.placeholder = "Paste the job description";
      pane.appendChild(field("Your CV", cv, "tool-cv")); pane.appendChild(field("Job description", job, "tool-job"));
      var run = el("button", "btn primary", "Match my CV"); run.type = "button"; pane.appendChild(run); pane.appendChild(out);
      run.addEventListener("click", function () {
        if (!job.value.trim()) { out.hidden = false; out.textContent = "Paste a job description first."; return; }
        tool("/api/cv-match", { cv_text: cv.value, job_text: job.value, session_id: sessionId }, out, run, function (d) {
          var m = d.match || {};
          out.appendChild(el("h3", "", "Match: " + (m.match_pct !== undefined ? m.match_pct + "%" : "—")));
          list(out, "✓ Skills you have", m.present_skills); list(out, "✕ Missing skills", m.missing_skills);
          list(out, "Interview prep", m.interview_prep);
          if (Array.isArray(m.bullet_rewrites) && m.bullet_rewrites.length) list(out, "Stronger CV bullets", m.bullet_rewrites.map(function (r) { return r.rewrite || ""; }));
        });
      });
      return;
    }
    var ta = el("textarea"); ta.placeholder = hint;
    pane.appendChild(field(key === "xray" ? "Document text" : "Study notes", ta, "tool-text"));
    var btn = el("button", "btn primary", key === "xray" ? "X-ray it" : "Make flashcards"); btn.type = "button";
    pane.appendChild(btn); pane.appendChild(out);
    btn.addEventListener("click", function () {
      if (key === "xray") tool("/api/xray", { text: ta.value, session_id: sessionId }, out, btn, function (d) {
        var x = d.xray || {};
        list(out, "Summary", x.summary); list(out, "Dates", x.dates); list(out, "Amounts", x.amounts);
        list(out, "People & organisations", x.entities); list(out, "Risks", x.risks); list(out, "Missing", x.missing);
        if (Array.isArray(x.answerable_questions) && x.answerable_questions.length) {
          out.appendChild(el("h3", "", "Ask next"));
          var chips = el("div", "chips");
          x.answerable_questions.slice(0, 4).forEach(function (qq) { var c = el("button", "chip", qq); c.type = "button"; c.addEventListener("click", function () { closeSheet(); ask(qq); }); chips.appendChild(c); });
          out.appendChild(chips);
        }
      });
      else tool("/api/exam", { text: ta.value, session_id: sessionId }, out, btn, function (d) {
        var ex = d.exam || {}; var cards = Array.isArray(ex.flashcards) ? ex.flashcards : [];
        out.appendChild(el("h3", "", cards.length + " flashcards — tap to flip"));
        cards.slice(0, 20).forEach(function (fc) {
          var b = el("button", "card-flip", fc.front || ""); b.type = "button"; b.setAttribute("aria-pressed", "false");
          b.addEventListener("click", function () { var on = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", String(on)); b.textContent = on ? "✓ " + (fc.back || "") : (fc.front || ""); });
          out.appendChild(b);
        });
      });
    });
  }
  function list(out, title, items) {
    if (!Array.isArray(items) || !items.length) return;
    out.appendChild(el("h3", "", title)); var ul = el("ul");
    items.slice(0, 12).forEach(function (it) { ul.appendChild(el("li", "", typeof it === "string" ? it : (it.text || it.value || it.name || JSON.stringify(it)))); });
    out.appendChild(ul);
  }
  function tool(path, body, out, btn, render) {
    btn.disabled = true; out.hidden = false; out.textContent = "Working…";
    api(path, { method: "POST", body: body }).then(function (d) { out.textContent = ""; render(d); })
      .catch(function (e) { out.textContent = e.message || "That didn't work."; })
      .then(function () { btn.disabled = false; });
  }
  select("xray");
  var more = el("p", "muted"); more.style.marginTop = "14px";
  more.appendChild(document.createTextNode("Agent Team, Compare, Poster studio and the dashboard live in the "));
  var a = el("a", "", "classic view"); a.href = "/classic"; more.appendChild(a); more.appendChild(document.createTextNode("."));
  body.appendChild(more);
}

/* ---------------- account ---------------- */
function loadMe() { return api("/api/auth/me").then(function (d) { state.user = d && d.user ? d.user : null; }).catch(function () { state.user = null; }); }
function accountPanel() {
  var body = openSheet(state.user ? "Your account" : "Sign in");
  if (!state.user) {
    body.appendChild(el("p", "muted", "Optional. Signing in lets DocuMind remember facts you choose and keep your chats on the server. Guests can use everything else."));
    var mode = "login";
    var form = el("form"); form.noValidate = true;
    var name = el("input"); name.autocomplete = "name";
    var email = el("input"); email.type = "email"; email.autocomplete = "email"; email.required = true;
    var pw = el("input"); pw.type = "password"; pw.autocomplete = "current-password"; pw.required = true; pw.minLength = 8;
    var nameF = field("Name", name, "acc-name"); nameF.hidden = true;
    form.appendChild(nameF); form.appendChild(field("Email", email, "acc-email")); form.appendChild(field("Password", pw, "acc-pw"));
    var err = el("p", "err"); err.setAttribute("role", "alert"); form.appendChild(err);
    var row = el("div", "row"); var sub = el("button", "btn primary", "Sign in"); sub.type = "submit";
    var sw = el("button", "btn ghost", "Create an account instead"); sw.type = "button";
    row.appendChild(sub); row.appendChild(sw); form.appendChild(row); body.appendChild(form);
    sw.addEventListener("click", function () {
      mode = mode === "login" ? "signup" : "login"; nameF.hidden = mode === "login";
      sub.textContent = mode === "login" ? "Sign in" : "Create account"; sw.textContent = mode === "login" ? "Create an account instead" : "I already have an account";
      pw.autocomplete = mode === "login" ? "current-password" : "new-password";
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault(); err.textContent = "";
      if (!email.value.trim() || !pw.value) { err.textContent = "Enter your email and password."; return; }
      var payload = { email: email.value.trim(), password: pw.value }; if (mode === "signup" && name.value.trim()) payload.name = name.value.trim();
      sub.disabled = true;
      api(mode === "signup" ? "/api/auth/signup" : "/api/auth/login", { method: "POST", body: payload })
        .then(function (d) { state.user = d.user || null; pw.value = ""; toast("Signed in"); accountPanel(); })
        .catch(function (ex) { err.textContent = ex.message || "Sign in failed."; })
        .then(function () { sub.disabled = false; });
    });
    return;
  }
  body.appendChild(el("p", "", "Signed in as " + (state.user.name ? state.user.name + " · " : "") + (state.user.email || "")));
  body.appendChild(el("h3", "", "What DocuMind remembers"));
  var listBox = el("ul"); body.appendChild(listBox);
  var inp = el("input"); inp.maxLength = 1000; inp.placeholder = "e.g. I study Data Science in Berlin";
  body.appendChild(field("Add a memory", inp, "mem-new"));
  var add = el("button", "btn small", "Remember this"); add.type = "button"; body.appendChild(add);
  function load() {
    api("/api/memory").then(function (d) {
      while (listBox.firstChild) listBox.removeChild(listBox.firstChild);
      var items = d.memories || [];
      if (!items.length) listBox.appendChild(el("li", "muted", "Nothing saved yet."));
      items.forEach(function (m) {
        var li = el("li", "", m.text + " "); var del = el("button", "btn small ghost", "Forget"); del.type = "button";
        del.setAttribute("aria-label", "Forget: " + m.text);
        del.addEventListener("click", function () { api("/api/memory/" + encodeURIComponent(m.id), { method: "DELETE" }).then(load).catch(function (e) { toast(e.message); }); });
        li.appendChild(del); listBox.appendChild(li);
      });
    }).catch(function (e) { listBox.textContent = e.message; });
  }
  add.addEventListener("click", function () {
    var t = inp.value.trim(); if (!t) return;
    api("/api/memory", { method: "POST", body: { content: t, text: t } }).then(function () { inp.value = ""; load(); }).catch(function (e) { toast(e.message); });
  });
  load();
  var out = el("button", "btn", "Sign out"); out.type = "button"; out.style.marginTop = "16px";
  out.addEventListener("click", function () { api("/api/auth/logout", { method: "POST", body: {} }).catch(function () {}).then(function () { state.user = null; toast("Signed out"); accountPanel(); }); });
  body.appendChild(out);
}

/* ---------------- settings ---------------- */
function settingsPanel() {
  var body = openSheet("Settings");
  function sw(label, help, key) {
    var row = el("div", "switch"); var id = "set-" + key;
    var l = el("label", ""); l.htmlFor = id; l.appendChild(el("div", "", label)); l.appendChild(el("small", "muted", help));
    var c = el("input"); c.type = "checkbox"; c.id = id; c.checked = !!state.settings[key];
    c.addEventListener("change", function () { state.settings[key] = c.checked; saveSettings(); });
    row.appendChild(l); row.appendChild(c); body.appendChild(row);
  }
  var th = el("select"); [["light", "Light"], ["dark", "Dark"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = p[0]; th.appendChild(o); });
  th.value = document.documentElement.getAttribute("data-theme");
  th.addEventListener("change", function () { applyTheme(th.value); LS.set("dmi_theme", th.value); });
  body.appendChild(field("Theme", th, "set-theme"));
  var lang = el("select"); fillLangSelect(lang, true, state.replyLang);
  lang.addEventListener("change", function () { setReplyLang(lang.value); });
  body.appendChild(field("Answer language", lang, "set-lang"));
  sw("Add pictures to every answer", "Off: pictures (with credits) appear only when you ask to see something.", "images");
  sw("Privacy mode", "Nothing is saved on the server, even when signed in.", "privacy");
  var tk = el("select"); [[3, "3 (focused)"], [5, "5 (balanced)"], [8, "8 (broad)"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = String(p[0]); tk.appendChild(o); });
  tk.value = String(state.settings.topk || 5); tk.addEventListener("change", function () { state.settings.topk = parseInt(tk.value, 10); saveSettings(); });
  body.appendChild(field("Sources per answer", tk, "set-topk"));
  var rate = el("select"); [[0.8, "Slow"], [1, "Normal"], [1.2, "Fast"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = String(p[0]); rate.appendChild(o); });
  rate.value = String(state.settings.rate || 1); rate.addEventListener("change", function () { state.settings.rate = parseFloat(rate.value); saveSettings(); });
  body.appendChild(field("Read-aloud speed", rate, "set-rate"));
  var clr = el("button", "btn", "Delete all chats in this browser"); clr.type = "button";
  clr.addEventListener("click", function () { if (!confirm("Delete all saved chats from this browser?")) return; state.chats = []; saveChats(); newChat(); toast("Chats deleted"); });
  body.appendChild(clr);
  var p = el("p", "muted"); p.style.marginTop = "14px"; p.appendChild(document.createTextNode("Keyboard: Enter sends, Shift+Enter adds a line, Esc closes panels. Prefer the old layout? "));
  var a = el("a", "", "Open classic view"); a.href = "/classic"; p.appendChild(a); body.appendChild(p);
}

/* ---------------- boot ---------------- */
renderLangUI(); renderStarters(); renderChatList(); updateSend();
if (window.matchMedia && matchMedia("(max-width: 480px)").matches) q.placeholder = "Ask anything · हिन्दी · తెలుగు · தமிழ்…";
loadHealth(); refreshUploads(); loadMe();
var params = new URLSearchParams(location.search);
if (params.get("q")) ask(params.get("q"));
})();
"""
