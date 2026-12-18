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
<meta name="description" content="DocuMind AI — answers with sources, in English and every Indian language.">
<title>DocuMind AI</title>
<link rel="stylesheet" href="/static/india.css">
<link rel="stylesheet" href="/static/features.css">
</head>
<body>
<a class="skip" href="#q">Skip to question box</a>
<div class="app" id="app">
  <aside class="rail" id="rail" aria-label="Chats and tools">
    <div class="rail-top">
      <div class="brand"><svg class="logo" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9.2"/><circle cx="12" cy="12" r="1.8" fill="currentColor" stroke="none"/><path d="M12 3v7M12 14v7M3 12h7M14 12h7M5.6 5.6l5 5M13.4 13.4l5 5M18.4 5.6l-5 5M10.6 13.4l-5 5"/></svg><b>DocuMind AI</b></div>
      <button class="icon-btn" id="collapse-btn" type="button" aria-label="Close sidebar" title="Close sidebar"><svg class="ic" data-icon="sidebar" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
    </div>
    <button class="rail-item new" id="new-chat" type="button"><svg class="ic" data-icon="edit" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><span>New chat</span></button>
    <label class="sr-only" for="chat-search">Search chats</label>
    <div class="search-wrap"><svg class="ic" data-icon="search" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><input class="rail-search" id="chat-search" type="search" placeholder="Search chats" autocomplete="off"></div>
    <ul class="chat-list" id="chat-list" aria-label="Chat history"></ul>
    <nav class="rail-nav" aria-label="Tools and account">
      <button class="rail-item" type="button" data-panel="docs"><svg class="ic" data-icon="file" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><span>My documents</span></button>
      <button class="rail-item" type="button" data-panel="tools"><svg class="ic" data-icon="tool" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><span>Tools</span></button>
      <button class="rail-item" type="button" data-panel="settings"><svg class="ic" data-icon="sliders" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><span>Settings</span></button>
      <button class="rail-item" type="button" data-panel="account"><svg class="ic" data-icon="user" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><span id="account-label">Sign in</span></button>
    </nav>
    <div class="rail-foot">
      <span class="pill" id="ai-pill" role="status" title="Server status"><span class="dot"></span><span class="txt">Checking…</span></span>
      <div class="lang-wrap" title="Answer language"><svg class="ic" data-icon="globe" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg><label class="sr-only" for="reply-lang">Answer language</label><select class="lang-select" id="reply-lang"></select></div>
      <button class="icon-btn" id="share-btn" type="button" aria-label="Share this chat" title="Share this chat"><svg class="ic" data-icon="share" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
      <button class="icon-btn" id="theme-btn" type="button" aria-label="Switch to dark theme" title="Switch theme"><svg class="ic" data-icon="moon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
      <span id="version">DocuMind AI</span><a href="/classic">Classic view</a>
    </div>
  </aside>
  <main class="main" id="main">
    <header class="topbar">
      <button class="icon-btn" id="menu-btn" type="button" aria-label="Open sidebar" aria-controls="rail" aria-expanded="false" title="Open sidebar"><svg class="ic" data-icon="sidebar" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
      <div class="mode-wrap">
        <label class="sr-only" for="agent">Mode</label>
        <select id="agent" class="mode-select">
          <option value="auto">DocuMind · Auto</option>
          <option value="documind-1b">DocuMind · Answers</option>
          <option value="codemind-1b">CodeMind · Code</option>
          <option value="visionmind-1b">VisionMind · Images</option>
          <option value="researchmind-1b">ResearchMind · Research</option>
        </select>
        <svg class="ic" data-icon="chevron" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg>
      </div>
      <div class="title sr-only" id="chat-title">New chat</div>
      <span class="spacer"></span>
      <button class="icon-btn" id="header-new" type="button" aria-label="New chat" title="New chat"><svg class="ic" data-icon="edit" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
    </header>
    <div class="notice" id="notice" hidden></div>
    <div class="scroll" id="scroll">
      <div class="thread" id="thread" aria-live="polite" aria-busy="false">
        <section class="welcome" id="welcome" aria-labelledby="namaste">
          <div class="hero-mark">
            <canvas id="hero-particles" width="360" height="150" aria-hidden="true"></canvas>
            <p class="wordmark">Documind</p>
          </div>
          <h1 class="namaste" id="namaste">What can I help with?</h1>
          <p class="greet" aria-hidden="true"><span>Namaste</span> 🙏</p>
          <div class="starters" id="starters"></div>
          <div class="lang-ribbon" id="lang-ribbon" role="group" aria-label="Quick answer language"></div>
        </section>
      </div>
    </div>
    <div class="composer-wrap">
      <div class="attach-list" id="attach-list" aria-live="polite"></div>
      <form class="composer" id="composer" autocomplete="off">
        <button class="icon-btn round" type="button" id="attach-btn" aria-label="Upload a document (PDF, DOCX, TXT, image)" title="Upload a document"><svg class="ic" data-icon="plus" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
        <input type="file" id="file-input" hidden accept=".txt,.md,.csv,.json,.jsonl,.pdf,.docx,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff">
        <label class="sr-only" for="q">Your question</label>
        <textarea id="q" rows="1" placeholder="Ask anything" maxlength="8000"></textarea>
        <button class="icon-btn round call" type="button" id="voice-call-btn" aria-label="Start voice call" title="Voice call"><svg class="ic" data-icon="wave" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
        <button class="icon-btn round stop" type="button" id="stop-btn" aria-label="Stop generating" title="Stop" hidden><svg class="ic" data-icon="stop" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
        <button class="icon-btn round send" type="submit" id="send-btn" aria-label="Send question" title="Send (Enter)" hidden><svg class="ic" data-icon="arrowup" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
      </form>
      <p class="disclaimer" id="comp-hint">DocuMind AI can make mistakes. Check important information with the sources.</p>
    </div>
  </main>
</div>
<div class="scrim" id="scrim" hidden></div>
<section class="sheet side" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sheet-title" hidden>
  <header><h2 id="sheet-title">Panel</h2><button class="icon-btn" type="button" id="sheet-close" aria-label="Close panel"><svg class="ic" data-icon="x" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button></header>
  <div class="body" id="sheet-body"></div>
</section>
<div class="voice-call" id="voice-call" hidden>
  <header class="voice-top">
    <span class="voice-kicker">Documind</span>
    <button type="button" class="voice-pill" id="voice-picker" aria-haspopup="dialog" aria-controls="voice-sheet">
      <span id="voice-pill-label">Auto · Auto voice</span>
      <svg class="ic" data-icon="chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg>
    </button>
  </header>
  <div class="voice-stage">
    <canvas id="voice-orb" width="640" height="640" aria-hidden="true"></canvas>
    <p class="voice-state" id="voice-state">Listening</p>
    <p class="voice-caption" id="voice-caption" hidden></p>
  </div>
  <div class="voice-dock">
    <button type="button" class="voice-round" id="voice-captions" aria-label="Captions" title="Captions"><span class="cc-mark">CC</span></button>
    <button type="button" class="voice-round" id="voice-mute" aria-label="Mute" title="Mute"><svg class="ic" data-icon="mic" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
    <button type="button" class="voice-round" id="voice-interrupt" aria-label="Stop speaking" title="Stop speaking"><svg class="ic" data-icon="hand" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
    <button type="button" class="voice-round danger" id="voice-end" aria-label="End call" title="End call"><svg class="ic" data-icon="x" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg></button>
  </div>
  <div class="voice-sheet" id="voice-sheet" hidden role="dialog" aria-modal="true" aria-label="Language and voice">
    <div class="voice-sheet-card">
      <p class="voice-sheet-title">Language and voice</p>
      <label>Language<select id="voice-lang"></select></label>
      <label>Voice<select id="voice-id"></select></label>
      <button type="button" id="voice-sheet-done">Done</button>
    </div>
  </div>
</div>
<div class="toast" id="toast" role="status" hidden></div>
<script src="/static/india.js" defer></script>
<script src="/static/features.js" defer></script>
</body>
</html>
"""

INDIA_CSS = """
:root{
  --font-ui:ui-sans-serif,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,"Noto Sans","Noto Sans Devanagari","Noto Sans Telugu","Noto Sans Tamil","Noto Sans Kannada","Noto Sans Malayalam","Noto Sans Bengali","Noto Sans Gujarati","Noto Sans Gurmukhi","Noto Sans Oriya","Noto Sans Arabic","Nirmala UI",sans-serif;
  --font-mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,"Noto Sans Mono",monospace;
  --bg:#ffffff;--sidebar:#f9f9f9;--surface:#f4f4f4;--ink:#0d0d0d;--ink2:#5d5d5d;--muted:#6b6b6b;--line:#e5e5e5;--hover:#ececec;
  --primary:#000000;--primary-ink:#ffffff;
  --accent:#10a37f;--link:#0b7a5e;--focus:#10a37f;
  --ok:#0b7a5e;--warn:#9a5b00;--bad:#b3261e;
  --code-bg:#0d0d0d;--code-ink:#ececec;
  --shadow:0 1px 2px rgba(0,0,0,.05),0 4px 16px rgba(0,0,0,.06);
  --shadow-pop:0 8px 30px rgba(0,0,0,.16);
  --rail:260px;--col:768px;
  color-scheme:light;
}
:root[data-theme="dark"]{
  --bg:#212121;--sidebar:#171717;--surface:#2f2f2f;--ink:#ececec;--ink2:#b4b4b4;--muted:#a0a0a0;--line:#424242;--hover:#2a2a2a;
  --primary:#ffffff;--primary-ink:#000000;
  --accent:#10a37f;--link:#3ccfa5;--focus:#3ccfa5;
  --ok:#3ccfa5;--warn:#f0b35b;--bad:#ff8a80;
  --code-bg:#151515;--code-ink:#ececec;--chip:#303030;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 4px 16px rgba(0,0,0,.25);
  --shadow-pop:0 8px 30px rgba(0,0,0,.5);
  color-scheme:dark;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{font-family:var(--font-ui);background:var(--bg);color:var(--ink);font-size:16px;line-height:1.65;-webkit-text-size-adjust:100%;-webkit-font-smoothing:antialiased}
:lang(ur){font-family:"Noto Nastaliq Urdu","Noto Sans Arabic",var(--font-ui);line-height:2}
button,input,select,textarea{font:inherit;color:inherit}
a{color:var(--link)}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px;border-radius:8px}
.sr-only{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.skip{position:absolute;left:8px;top:-60px;background:var(--bg);color:var(--ink);padding:8px 12px;border-radius:8px;z-index:99;border:1px solid var(--line)}
.skip:focus{top:8px}
[hidden]{display:none!important}
.ic{flex:none;display:block}
.app{display:grid;grid-template-columns:var(--rail) 1fr;height:100dvh;transition:grid-template-columns .2s ease}
.app.collapsed{grid-template-columns:0 1fr}
/* sidebar */
.rail{background:var(--sidebar);display:flex;flex-direction:column;min-height:0;padding:10px 8px;gap:4px;overflow:hidden;min-width:0}
.app.collapsed .rail{visibility:hidden;padding:0}
.rail-top{display:flex;align-items:center;justify-content:space-between;padding:2px 4px 6px 8px}
.brand{display:flex;align-items:center;gap:8px;font-size:1rem}
.brand b{font-weight:600;white-space:nowrap}
.rail-item{display:flex;align-items:center;gap:10px;width:100%;background:none;border:0;border-radius:10px;padding:9px 10px;cursor:pointer;text-align:left;min-height:40px;color:var(--ink);font-size:.93rem}
.rail-item:hover{background:var(--hover)}
.rail-item.new{font-weight:500}
.rail-item span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.search-wrap{position:relative;margin:2px 0 6px}
.search-wrap .ic{position:absolute;left:12px;top:50%;transform:translateY(-50%);color:var(--muted);width:16px;height:16px;pointer-events:none}
.rail-search{width:100%;border:0;border-radius:10px;background:var(--hover);padding:8px 10px 8px 34px;min-height:38px;font-size:.92rem}
.rail-search::placeholder{color:var(--muted)}
.chat-list{list-style:none;margin:0;padding:0;overflow:auto;flex:1;min-height:0}
.chat-list .group{padding:14px 10px 4px;font-size:.74rem;font-weight:600;color:var(--muted)}
.chat-list .empty{padding:10px;font-size:.85rem;color:var(--muted)}
.chat-list li.chat{display:flex;align-items:center;border-radius:10px;position:relative}
.chat-list li.chat:hover,.chat-list li.chat:focus-within{background:var(--hover)}
.chat-list li.chat[aria-current="true"]{background:var(--hover)}
.chat-list li button.open{flex:1;min-width:0;text-align:left;background:none;border:0;padding:8px 10px;cursor:pointer;border-radius:10px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.92rem}
.chat-list li button.del{background:none;border:0;cursor:pointer;color:var(--muted);padding:6px 8px;border-radius:8px;opacity:0;display:grid;place-items:center}
.chat-list li.chat:hover button.del,.chat-list li.chat:focus-within button.del{opacity:1}
.chat-list li button.del:hover{color:var(--bad)}
@media (hover:none){.chat-list li button.del{opacity:1}}
.rail-nav{border-top:1px solid var(--line);padding-top:6px;margin-top:4px;display:grid;gap:2px}
.rail-foot{font-size:.74rem;color:var(--muted);display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;padding:6px 6px 2px}
.rail-foot .lang-wrap{flex:1;min-width:0}
.rail-foot .lang-select{max-width:none;width:100%}
/* buttons */
.btn{border:1px solid var(--line);background:var(--bg);border-radius:999px;padding:8px 16px;cursor:pointer;display:inline-flex;align-items:center;gap:6px;min-height:40px}
.btn:hover{background:var(--hover)}
.btn.primary{background:var(--primary);color:var(--primary-ink);border-color:transparent;font-weight:600}
.btn.primary:hover{opacity:.88}
.btn.ghost{background:transparent;border-color:transparent}
.btn.small{min-height:34px;padding:4px 12px;font-size:.86rem}
.btn[disabled]{opacity:.5;cursor:not-allowed}
.icon-btn{width:38px;height:38px;border-radius:10px;border:0;background:transparent;cursor:pointer;display:inline-grid;place-items:center;flex:none;color:var(--ink2)}
.icon-btn:hover{background:var(--hover);color:var(--ink)}
.icon-btn.round{border-radius:50%}
/* topbar */
.main{display:flex;flex-direction:column;min-width:0;min-height:0;position:relative}
.topbar{display:flex;align-items:center;gap:4px;padding:8px 12px;background:var(--bg);min-height:56px;z-index:5}
#menu-btn{display:none}
.app.collapsed #menu-btn{display:inline-grid}
.spacer{flex:1}
.mode-wrap{position:relative;display:inline-flex;align-items:center;border-radius:999px;border:1px solid var(--line)}
.mode-wrap:hover{background:var(--hover)}
.main:not(.is-empty) .notice{display:none}
.mode-select{appearance:none;-webkit-appearance:none;border:0;background:transparent;font-size:1.05rem;font-weight:600;padding:8px 30px 8px 12px;border-radius:10px;cursor:pointer;min-height:40px;max-width:230px;text-overflow:ellipsis}
.mode-wrap .ic{position:absolute;right:10px;width:14px;height:14px;color:var(--muted);pointer-events:none}
.mode-select option,.lang-select option{background:var(--bg);color:var(--ink);font-weight:400}
.lang-wrap{position:relative;display:inline-flex;align-items:center;border-radius:10px}
.lang-wrap:hover{background:var(--hover)}
.lang-wrap .ic{position:absolute;left:10px;width:17px;height:17px;color:var(--ink2);pointer-events:none}
.lang-select{appearance:none;-webkit-appearance:none;border:0;background:transparent;font-size:.88rem;padding:8px 8px 8px 34px;border-radius:10px;cursor:pointer;min-height:38px;max-width:150px;text-overflow:ellipsis}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:3px 10px;font-size:.78rem;border:1px solid var(--line);background:var(--bg);white-space:nowrap;color:var(--ink2)}
.pill .dot{width:8px;height:8px;border-radius:50%;background:var(--muted)}
.pill.ok .dot{background:var(--ok)} .pill.warn .dot{background:#d99200} .pill.bad .dot{background:var(--bad)}
.notice{display:flex;gap:8px;align-items:flex-start;justify-content:space-between;margin:4px auto 0;max-width:var(--col);width:calc(100% - 32px);border:1px solid var(--line);border-radius:12px;padding:8px 12px;font-size:.86rem;color:var(--ink2);background:var(--sidebar)}
.notice-x{background:none;border:0;cursor:pointer;color:var(--muted);min-width:32px;min-height:32px;border-radius:8px}
.scroll{flex:1;overflow:auto;min-height:0}
.thread{max-width:var(--col);margin:0 auto;padding:12px 16px 24px;display:flex;flex-direction:column;gap:26px}
/* empty state */
.main.is-empty{justify-content:center}
.main.is-empty .topbar{position:absolute;top:0;left:0;right:0}
.main.is-empty .scroll{flex:none;overflow:visible}
.main.is-empty .composer-wrap{padding-top:6px}
.welcome{text-align:center;padding:8px 0 4px}
.hero-mark{position:relative;height:132px;max-width:360px;margin:0 auto 4px;display:grid;place-items:end center}
.hero-mark canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.wordmark{position:relative;margin:0 0 6px;font-size:1.45rem;font-weight:600;letter-spacing:.14em}
.namaste{font-size:clamp(1.55rem,4.5vw,2rem);font-weight:600;line-height:1.3;margin:0 0 6px}
.greet{color:var(--ink2);margin:0 0 22px;min-height:1.6em;font-size:1.02rem}
.starters{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:0 auto;max-width:var(--col)}
.starter{border:1px solid var(--line);background:var(--bg);border-radius:18px;padding:9px 16px;cursor:pointer;font-size:.9rem;color:var(--ink2);text-align:left;max-width:100%}
.starter:hover{background:var(--hover);color:var(--ink)}
.lang-ribbon{display:flex;flex-wrap:wrap;gap:4px;justify-content:center;margin:18px 0 0}
.lang-ribbon button{border:0;background:transparent;border-radius:8px;padding:4px 9px;cursor:pointer;font-size:.86rem;color:var(--muted)}
.lang-ribbon button:hover{background:var(--hover);color:var(--ink)}
.lang-ribbon button[aria-pressed="true"]{background:var(--surface);color:var(--ink);font-weight:600}
/* messages */
.msg-user{align-self:flex-end;max-width:min(80%,560px);background:var(--surface);border-radius:20px;padding:10px 18px;white-space:pre-wrap;overflow-wrap:anywhere}
.answer{position:relative;padding-left:44px;overflow-wrap:anywhere;min-height:32px}
.avatar{position:absolute;left:0;top:0;width:30px;height:30px;border-radius:50%;border:1px solid var(--line);display:grid;place-items:center;color:var(--ink);background:var(--bg)}
.avatar svg{width:18px;height:18px}
.answer.error .short{color:var(--bad)}
.a-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0 0 4px;font-size:.78rem;color:var(--muted);min-height:30px}
.a-head .agent{font-weight:600;color:var(--ink)}
.tag{border-radius:999px;padding:0 8px;border:1px solid var(--line);font-size:.72rem}
.relabel{font-size:.78rem;color:var(--muted);margin-bottom:4px}
.lang-note{font-size:.8rem;color:var(--warn);margin:0 0 6px}
.short{font-size:1rem}
.short p:first-child{margin-top:0}
details.more{margin-top:6px}
details.more summary{cursor:pointer;color:var(--ink2);font-weight:500;font-size:.88rem;list-style:none;display:inline-flex;gap:6px;align-items:center;min-height:32px;padding:0 10px 0 6px;border-radius:8px}
details.more summary:hover{background:var(--hover)}
details.more summary::-webkit-details-marker{display:none}
details.more summary::before{content:"\\25B8";transition:transform .15s}
details.more[open] summary::before{transform:rotate(90deg)}
.md p{margin:.6em 0}
.md h1,.md h2,.md h3,.md h4{line-height:1.3;margin:1em 0 .35em;font-weight:600}
.md h1{font-size:1.3rem}.md h2{font-size:1.18rem}.md h3,.md h4{font-size:1.05rem}
.md ul,.md ol{padding-left:1.5em;margin:.5em 0}
.md li{margin:.2em 0}
.md code{font-family:var(--font-mono);background:var(--surface);padding:.1em .38em;border-radius:6px;font-size:.88em}
.md pre{position:relative;background:var(--code-bg);color:var(--code-ink);border-radius:12px;padding:14px 16px;overflow:auto;font-size:.86rem;margin:.8em 0}
.md pre code{background:none;padding:0;color:inherit}
.md pre .copy-code{position:absolute;top:8px;right:8px;display:inline-grid;place-items:center;width:30px;height:30px;border-radius:8px;border:1px solid rgba(255,255,255,.18);background:rgba(0,0,0,.25);color:#ddd;padding:0;cursor:pointer;opacity:.8}.md pre .copy-code:hover{opacity:1;background:rgba(255,255,255,.08)}.md pre .copy-code svg{width:15px;height:15px}
.md blockquote{border-left:3px solid var(--line);margin:.6em 0;padding:.1em .9em;color:var(--ink2)}
.md .table-wrap{overflow-x:auto;margin:.8em 0;border:1px solid var(--line);border-radius:10px}.md table{border-collapse:collapse;width:100%;font-size:.94em}.md thead th{background:var(--code-bg-soft,rgba(127,127,127,.08));font-weight:600;text-align:left}.md tbody tr:nth-child(even){background:rgba(127,127,127,.04)}.md hr{border:0;border-top:1px solid var(--line);margin:1.2em 0}.md blockquote{border-left:3px solid var(--line);margin:.6em 0;padding:.1em 0 .1em 12px;color:var(--muted,inherit)}
.md td,.md th{border-bottom:1px solid var(--line);padding:8px 12px;vertical-align:top}.md tr:last-child td{border-bottom:0}
.cite{display:inline-grid;place-items:center;min-width:1.4em;height:1.4em;padding:0 .3em;margin:0 2px;border-radius:999px;border:0;background:var(--surface);color:var(--ink2);font-size:.7em;font-weight:600;cursor:pointer;vertical-align:.2em;line-height:1}
.cite:hover{background:var(--ink);color:var(--bg)}
/* sources chips + notes */
.trust{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:10px;font-size:.8rem}
.src-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--bg);border-radius:999px;padding:3px 11px 3px 4px;cursor:pointer;font-size:.78rem;color:var(--ink2);max-width:220px}
.src-chip:hover{background:var(--hover);color:var(--ink)}
.src-chip i{font-style:normal;display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;background:var(--surface);color:var(--ink);font-size:.68rem;font-weight:600;flex:none}
.src-chip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.weak-note{display:inline-flex;align-items:center;gap:4px;border-radius:999px;padding:3px 11px;border:1px solid var(--warn);color:var(--warn);font-size:.8rem}
details.trust-more{font-size:.82rem;color:var(--ink2);margin-top:4px}
details.trust-more summary{cursor:pointer;color:var(--muted);min-height:28px;font-size:.8rem}
.checks{list-style:none;padding:0;margin:4px 0;display:grid;gap:2px}
.checks li::before{content:"\\25CF  ";color:var(--muted)}
.checks li.pass::before{color:var(--ok)} .checks li.fail::before{color:var(--bad)} .checks li.warn::before{color:var(--warn)}
.trust-numbers{margin:4px 0;font-variant-numeric:tabular-nums}
.actions{display:flex;flex-wrap:wrap;gap:2px;margin:6px 0 0 -8px;align-items:center}
.act{border:0;background:transparent;border-radius:8px;width:34px;height:34px;cursor:pointer;color:var(--muted);display:inline-grid;place-items:center;position:relative}
.act .ic{width:17px;height:17px}
.act:hover{background:var(--hover);color:var(--ink)}
.act[aria-pressed="true"]{color:var(--ink);background:var(--surface)}
.act select{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;font-size:16px}
.act:focus-within{outline:2px solid var(--focus);outline-offset:1px}
.act select:focus-visible{outline:none}
.chips{display:flex;flex-direction:column;align-items:flex-start;gap:2px;margin-top:10px}
.chip{border:0;background:transparent;border-radius:10px;padding:7px 12px 7px 8px;cursor:pointer;font-size:.9rem;text-align:left;color:var(--ink2);display:flex;gap:8px;align-items:center;max-width:100%}
.chip::before{content:"\\21B3";color:var(--muted)}
.chip:hover{background:var(--hover);color:var(--ink)}
.chips.inline{flex-direction:row;flex-wrap:wrap}
.chips.inline .chip{border:1px solid var(--line)}
.chips.inline .chip::before{content:none}
.india-card{margin-top:12px;border:1px solid var(--line);border-radius:14px;padding:10px 14px;background:var(--sidebar);font-size:.88rem}
.india-card b{font-weight:600}
.india-card ul{margin:4px 0 0;padding-left:1.2em}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:10px}
.gallery figure{margin:0;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--sidebar)}
.gallery img{color:transparent;font-size:0;width:100%;aspect-ratio:4/3;object-fit:cover;display:block}
.gallery figcaption{font-size:.72rem;padding:4px 8px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
/* Generated images: large (up to 512px), responsive, with download. */
.gallery.generated-gallery{display:flex;flex-direction:column;gap:12px}
.gallery.generated-gallery figure{width:min(512px,100%);max-width:100%}
.gallery.generated-gallery img{aspect-ratio:auto;height:auto;max-height:min(512px,75vh);object-fit:contain;background:var(--sidebar)}
.gallery.generated-gallery figcaption{white-space:normal}
.img-download{display:inline-block;margin:0 8px 8px;padding:5px 12px;border:1px solid var(--line);border-radius:8px;font-size:.8rem;color:var(--ink);text-decoration:none}
.img-download:hover{background:var(--hover, rgba(0,0,0,.05))}
.img-download[hidden]{display:none}
.img-missing{padding:14px;font-size:.85rem;color:var(--muted)}
.status{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:.9rem;min-height:30px}
.loom{display:inline-flex;gap:4px}
.loom i{width:8px;height:8px;border-radius:50%;background:var(--ink2);animation:loom 1.2s infinite ease-in-out}
.loom i:nth-child(2){animation-delay:.15s}.loom i:nth-child(3){animation-delay:.3s}
@keyframes loom{0%,80%,100%{transform:scale(.6);opacity:.4}40%{transform:scale(1);opacity:1}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
/* composer */
.composer-wrap{padding:6px 16px 8px}
.composer{max-width:var(--col);margin:0 auto;background:var(--surface);border-radius:28px;padding:6px 8px;display:flex;align-items:flex-end;gap:4px;border:1px solid transparent}
:root:not([data-theme="dark"]) .composer{background:var(--surface);border-color:var(--line);box-shadow:none}
:root[data-theme="dark"] .composer{background:#2f2f2f;border-color:#424242;box-shadow:none}
:root[data-theme="dark"] .msg-user{background:#2f2f2f}
.composer:focus-within{border-color:var(--ink2)}
.composer textarea{flex:1;border:0;background:transparent;resize:none;min-height:40px;max-height:200px;padding:9px 6px;outline:none;line-height:1.5;font-size:1rem}
.composer textarea::placeholder{color:var(--muted)}
.composer .icon-btn{width:36px;height:36px;margin-bottom:2px}
.composer [hidden]{display:none!important}
.composer .send,.composer .stop,.composer .call{background:var(--primary);color:var(--primary-ink);border-radius:50%}
.composer .send:hover,.composer .stop:hover,.composer .call:hover{background:var(--primary);color:var(--primary-ink);opacity:.85}
.composer .send[disabled]{opacity:.2;cursor:not-allowed}
#mic-btn.recording{color:#fff;background:#d93025;border-radius:50%}
.composer.busy .send{display:none}
.disclaimer{max-width:var(--col);margin:6px auto 0;text-align:center;font-size:.74rem;color:var(--muted);line-height:1.4}
.attach-list{max-width:var(--col);margin:0 auto 6px;display:flex;gap:6px;flex-wrap:wrap}
.attach-list .pill{background:var(--surface);border-color:transparent;color:var(--ink)}
/* sheets */
.scrim{position:fixed;inset:0;background:rgba(0,0,0,.4);z-index:40}
.sheet{position:fixed;z-index:50;background:var(--bg);color:var(--ink);box-shadow:var(--shadow-pop);display:flex;flex-direction:column;min-height:0}
.sheet.side{top:0;right:0;bottom:0;width:min(420px,100%);border-left:1px solid var(--line)}
.sheet header{display:flex;align-items:center;gap:8px;padding:10px 12px 10px 16px;border-bottom:1px solid var(--line)}
.sheet header h2{margin:0;font-size:1.02rem;flex:1;font-weight:600}
.sheet .body{padding:14px 16px;overflow:auto;flex:1}
.src-card{border:1px solid var(--line);border-radius:14px;padding:10px 14px;margin-bottom:10px;background:var(--bg)}
.src-card.hl{border-color:var(--ink2);background:var(--sidebar)}
.src-card .n{display:inline-grid;place-items:center;width:1.7em;height:1.7em;border-radius:50%;background:var(--surface);color:var(--ink);font-weight:600;font-size:.78rem;margin-right:8px}
.src-card .kind{font-size:.72rem;color:var(--muted);text-transform:uppercase;letter-spacing:.4px}
.src-card blockquote{margin:6px 0 0;padding:2px 10px;border-left:3px solid var(--line);font-size:.85rem;color:var(--ink2)}
.field{display:grid;gap:4px;margin-bottom:12px}
.field label{font-size:.85rem;font-weight:600}
.field input,.field textarea,.field select{border:1px solid var(--line);background:var(--bg);border-radius:12px;padding:9px 12px;width:100%}
.field textarea{min-height:110px;resize:vertical}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.tabs button{border:1px solid var(--line);background:var(--bg);border-radius:999px;padding:5px 14px;cursor:pointer}
.tabs button[aria-selected="true"]{background:var(--primary);color:var(--primary-ink);border-color:transparent}
.out{border:1px solid var(--line);border-radius:14px;padding:10px 14px;background:var(--sidebar);font-size:.9rem;margin-top:8px}
.out h3{font-size:.95rem;margin:.6em 0 .2em}
.card-flip{border:1px solid var(--line);border-radius:12px;padding:12px;margin:6px 0;background:var(--bg);cursor:pointer;width:100%;text-align:left}
.switch{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid var(--line)}
.switch input{width:20px;height:20px;accent-color:var(--accent)}
.muted{color:var(--muted)} .err{color:var(--bad)} .okc{color:var(--ok)}
.toast{position:fixed;left:50%;bottom:110px;transform:translateX(-50%);background:var(--primary);color:var(--primary-ink);padding:9px 16px;border-radius:999px;z-index:80;font-size:.88rem;max-width:90vw;box-shadow:var(--shadow-pop)}
.drop{border:2px dashed var(--line);border-radius:16px;padding:18px;text-align:center;color:var(--muted)}
.drop.over{border-color:var(--ink2);color:var(--ink)}
/* responsive */
@media (max-width:900px){
  .app,.app.collapsed{grid-template-columns:1fr}
  .rail,.app.collapsed .rail{position:fixed;inset:0 auto 0 0;width:min(84vw,300px);z-index:50;transform:translateX(-102%);transition:transform .2s;visibility:visible;padding:10px 8px;box-shadow:none}
  .app.collapsed .rail{visibility:hidden}
  .rail.open,.app.collapsed .rail.open{transform:none;visibility:visible;box-shadow:var(--shadow-pop)}
  #menu-btn,.app.collapsed #menu-btn{display:inline-grid}
  .sheet.side{top:auto;left:0;width:100%;max-height:88dvh;border-radius:20px 20px 0 0;border-left:0}
  .toast{bottom:auto;top:64px}
}
@media (max-width:600px),(max-height:700px){
  .main.is-empty{justify-content:flex-start}
  .main.is-empty .topbar{position:static}
  .main.is-empty .scroll{flex:1;overflow:auto}
}
@media (max-width:600px){
  .pill .txt{display:none}
  .pill{padding:3px 7px}
  .mode-select{font-size:.98rem;max-width:150px;padding-left:8px}
  .lang-select{max-width:44px;color:transparent;padding-right:0}
  .lang-select option{color:var(--ink)}
  #share-btn{display:inline-grid}
}
@media (max-width:480px){
  body{font-size:15px}
  .topbar{padding:6px 6px;gap:2px}
  .thread{padding:8px 12px 20px;gap:22px}
  .composer-wrap{padding:4px 10px 6px}
  .answer{padding-left:0;padding-top:0}
  .avatar{position:static;margin-bottom:6px;width:26px;height:26px}
  .msg-user{max-width:90%}
  .notice{font-size:.8rem;width:calc(100% - 20px)}
  .disclaimer{font-size:.7rem}
  .starter{font-size:.86rem}
}
@media print{.rail,.topbar,.composer-wrap,.actions,.chips{display:none!important}.app{display:block;height:auto}.scroll{overflow:visible}}

.learn-box{margin:10px 0 4px;padding:12px;border:1px solid var(--line, #e5e5e5);border-radius:12px;background:var(--surface);display:grid;gap:8px;max-width:640px}
.learn-box label{font-size:14px;font-weight:600}
.learn-box textarea{width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:8px 10px;border-radius:10px;border:1px solid var(--line, #d9d9d9);background:var(--bg, #fff);color:var(--ink);resize:vertical}
.learn-notice{margin:0;font-size:13px;color:var(--muted);line-height:1.45}
.learn-check{font-size:13px!important;font-weight:400!important;display:flex;gap:6px;align-items:flex-start}
.learn-actions{display:flex;gap:8px;flex-wrap:wrap}
/* overlay actions on generated images */
.gen-figure{position:relative}
.img-actions{position:absolute;top:8px;right:8px;display:flex;gap:6px;opacity:0;transition:opacity .15s ease;z-index:2}
.gen-figure:hover .img-actions,.gen-figure:focus-within .img-actions{opacity:1}
@media (hover:none),(max-width:768px){.img-actions{opacity:1}}
.img-act{width:32px;height:32px;border-radius:50%;border:0;display:grid;place-items:center;background:rgba(0,0,0,.55);color:#fff;cursor:pointer;padding:0;text-decoration:none;backdrop-filter:blur(4px)}
.img-act[hidden]{display:none}
.img-act:hover,.img-act:focus-visible{background:rgba(0,0,0,.8);outline:2px solid #fff;outline-offset:1px}
.reply-image-chip{display:flex;align-items:center;gap:8px;margin:0 auto 6px;max-width:var(--thread, 768px);padding:6px 8px;border:1px solid var(--line);border-radius:12px;font-size:12.5px}
.reply-image-chip[hidden]{display:none}
.reply-image-chip img{width:36px;height:36px;object-fit:cover;border-radius:8px;flex:0 0 auto}
.reply-image-label{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)}
.reply-image-x{border:0;background:transparent;color:inherit;font-size:18px;line-height:1;cursor:pointer;padding:2px 6px;border-radius:50%}

/* v17 */
.attach-list[hidden]{display:none}
.attach-list .pill.busy{opacity:.7}
.pill-x{display:inline-grid;place-items:center;border:0;background:transparent;color:inherit;padding:0;margin-left:2px;width:18px;height:18px;border-radius:50%;cursor:pointer}
.pill-x:hover{background:var(--line)}
.pill-x svg{width:12px;height:12px}
.user-files{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;justify-content:flex-end}
.img-ph{margin:8px 0;max-width:420px}
.img-ph-frame{aspect-ratio:1/1;border-radius:14px;display:grid;place-items:center;color:var(--muted);background:var(--surface);border:1px solid var(--line);animation:imgph 1.6s ease-in-out infinite}
.img-ph-frame svg{width:40px;height:40px;opacity:.55}
.img-ph-bar{height:6px;border-radius:999px;background:var(--line);overflow:hidden;margin-top:10px}
.img-ph-bar i{display:block;height:100%;width:0;background:var(--accent,#2563eb);transition:width .2s linear}
.img-ph-label{font-size:.82rem;color:var(--ink2);margin-top:6px;font-variant-numeric:tabular-nums}
@keyframes imgph{50%{opacity:.55}}
@media (prefers-reduced-motion:reduce){.img-ph-frame{animation:none}}
.short.full{font-size:1rem}

/* Phone layout. Desktop rules above stay as they are. */
html,body{overflow-x:hidden}
.app{height:100dvh;max-height:100dvh}
.topbar{padding-top:max(8px,env(safe-area-inset-top))}
.composer-wrap{padding-bottom:max(8px,env(safe-area-inset-bottom))}
.md pre,.md .table-wrap{max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}
.md pre code{white-space:pre}
.thread,.composer,.composer-wrap,.notice,.attach-list{max-width:100%}
.gallery img,.gallery.generated-gallery img,.img-ph{max-width:100%}
.attach-list .pill{max-width:100%;min-height:36px}
.chip,.starter{overflow-wrap:anywhere}
html.kb .disclaimer{display:none}
html.kb .app{height:var(--vvh,100dvh)}
@media (max-width:900px){
  .rail{width:min(88vw,320px);padding-top:max(12px,env(safe-area-inset-top));padding-bottom:max(12px,env(safe-area-inset-bottom));transition:transform .28s cubic-bezier(.2,.8,.2,1),box-shadow .28s}
  .scrim{background:rgba(0,0,0,.5)}
  .sheet.side{max-height:min(92dvh,100%);padding-bottom:env(safe-area-inset-bottom)}
  .sheet .body{overflow:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain}
  .scroll{-webkit-overflow-scrolling:touch;overscroll-behavior:contain}
  .composer .icon-btn,#menu-btn,.icon-btn{width:44px;height:44px}
  .composer textarea,.field input,.field textarea,.field select{font-size:16px}
  .act{width:44px;height:44px}
  .chips.inline{gap:8px}
  .chips.inline .chip{min-height:44px;padding:8px 14px}
  .img-ph{max-width:100%}
  .img-ph-frame{max-height:70vw}
}
@media (max-width:430px){
  .mode-select{max-width:46vw}
  .topbar{gap:0;padding-left:2px;padding-right:2px}
  .namaste{font-size:1.45rem}
  .starter{min-height:44px}
  .lang-ribbon button{min-height:40px;padding:8px 10px}
  .msg-user{max-width:92%}
}
@media (max-height:500px) and (orientation:landscape){
  .greet{display:none}
  .welcome{padding-top:52px}
  .lang-ribbon{margin-top:8px}
  .disclaimer{display:none}
  .namaste{font-size:1.25rem;margin-bottom:8px}
}
.voice-call{position:fixed;inset:0;z-index:120;display:flex;flex-direction:column;background:var(--bg);color:var(--ink);padding:calc(8px + env(safe-area-inset-top)) 18px calc(14px + env(safe-area-inset-bottom))}
.voice-call[hidden]{display:none!important}
.voice-top{display:flex;align-items:center;justify-content:space-between;min-height:48px;gap:12px}
.voice-kicker{letter-spacing:.2em;font-weight:600;font-size:.82rem}
.voice-pill{display:inline-flex;align-items:center;gap:6px;height:36px;max-width:62%;padding:0 12px;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--ink);font:inherit;cursor:pointer}
.voice-pill span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.voice-stage{flex:1;min-height:0;display:flex;flex-direction:column;align-items:center;justify-content:center;position:relative}
.voice-call canvas{width:min(360px,86vw);height:min(360px,86vw)}
.voice-state{margin:2px 0 0;font-size:1.02rem;font-weight:600;letter-spacing:.02em}
.voice-caption{position:absolute;left:8px;right:8px;bottom:0;margin:0;text-align:center;color:var(--ink2);max-height:4.6em;overflow:hidden;font-size:.95rem}
.voice-dock{display:flex;justify-content:center;align-items:center;gap:22px;padding:18px 0 6px}
.voice-round{width:58px;height:58px;border-radius:50%;border:1px solid var(--line);background:var(--surface);color:var(--ink);display:grid;place-items:center;cursor:pointer;padding:0}
.cc-mark{font-size:.78rem;font-weight:700;letter-spacing:.04em}
.voice-round.on{background:var(--ink);color:var(--bg)}
.voice-round.hot{box-shadow:0 0 0 2px var(--ink)}
.voice-round.danger{background:#d32f2f;border-color:#d32f2f;color:#fff}
.voice-sheet{position:absolute;inset:0;background:rgba(0,0,0,.45);display:flex;align-items:flex-end;z-index:3}
.voice-sheet[hidden]{display:none!important}
.voice-sheet-card{width:100%;background:var(--bg);color:var(--ink);border-radius:22px 22px 0 0;padding:18px 16px calc(18px + env(safe-area-inset-bottom));display:flex;flex-direction:column;gap:10px}
.voice-sheet-title{margin:0;font-weight:600}
.voice-sheet-card label{display:flex;flex-direction:column;gap:4px;font-size:.78rem;color:var(--muted)}
.voice-sheet-card select{min-height:44px;border-radius:12px;border:1px solid var(--line);background:var(--surface);color:var(--ink);padding:0 12px;font:inherit}
#voice-sheet-done{min-height:44px;border:0;border-radius:999px;background:var(--ink);color:var(--bg);font:inherit;cursor:pointer}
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
var ICONS = {
  sidebar: '<rect x="3" y="3" width="18" height="18" rx="3"/><line x1="9" y1="3" x2="9" y2="21"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  search: '<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
  tool: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  sliders: '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>',
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  chevron: '<polyline points="6 9 12 15 18 9"/>',
  globe: '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
  share: '<path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><polyline points="16 6 12 2 8 6"/><line x1="12" y1="2" x2="12" y2="15"/>',
  moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
  sun: '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>',
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  mic: '<rect x="9" y="2" width="6" height="11" rx="3"/><path d="M5 10a7 7 0 0 0 14 0"/><line x1="12" y1="17" x2="12" y2="21"/><line x1="8" y1="21" x2="16" y2="21"/>',
  micoff: '<line x1="1" y1="1" x2="23" y2="23"/><path d="M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V5a3 3 0 0 0-5.94-.6"/><path d="M17 16.95A7 7 0 0 1 5 12v-2m14 0v2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/>',
  wave: '<path d="M3 10v4M7 7v10M12 4v16M17 7v10M21 10v4"/>',
  cc: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 12.2c.5.8 1.2 1.2 2 1.2 1.2 0 1.8-.7 1.8-1.5s-.6-1.5-1.8-1.5c-.8 0-1.5.4-2 1.2M13 12.2c.5.8 1.2 1.2 2 1.2 1.2 0 1.8-.7 1.8-1.5s-.6-1.5-1.8-1.5c-.8 0-1.5.4-2 1.2"/>',
  hand: '<path d="M8 11V6a1.5 1.5 0 0 1 3 0v5"/><path d="M11 10V5a1.5 1.5 0 0 1 3 0v6"/><path d="M14 10.5V7a1.5 1.5 0 0 1 3 0v7.5"/><path d="M8 11.5c-1.8 0-3 1.4-3 3.2 0 3.2 2.4 5.3 6.2 5.3h2.2c3.2 0 5.6-2 5.6-5.1V12a1.5 1.5 0 0 0-3 0"/>',
  arrowup: '<line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  volume: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  thumbup: '<path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/>',
  thumbdown: '<path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"/>',
  refresh: '<polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>',
  book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>'
};
var LOGO_PATHS = '<circle cx="12" cy="12" r="9.2"/><circle cx="12" cy="12" r="1.8" fill="currentColor" stroke="none"/><path d="M12 3v7M12 14v7M3 12h7M14 12h7M5.6 5.6l5 5M13.4 13.4l5 5M18.4 5.6l-5 5M10.6 13.4l-5 5"/>';
/* Static, trusted SVG markup only (never user or model text). */
function svgFrom(inner, extra) {
  var doc = new DOMParser().parseFromString('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (extra || "1.8") + '" stroke-linecap="round" stroke-linejoin="round">' + inner + '</svg>', "image/svg+xml");
  var node = document.importNode(doc.documentElement, true);
  node.setAttribute("class", "ic"); node.setAttribute("aria-hidden", "true");
  return node;
}
function icon(name) { return svgFrom(ICONS[name] || ""); }
function setIcon(btn, name) { while (btn.firstChild) btn.removeChild(btn.firstChild); btn.appendChild(icon(name)); }
function avatarEl() { var a = el("span", "avatar"); a.setAttribute("aria-hidden", "true"); var s = svgFrom(LOGO_PATHS, "1.6"); s.setAttribute("class", "logo"); a.appendChild(s); return a; }
Array.prototype.forEach.call(document.querySelectorAll("svg.ic[data-icon]"), function (svg) {
  var name = svg.getAttribute("data-icon"); var src = icon(name);
  while (src.firstChild) svg.appendChild(src.firstChild);
});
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

/* ---------------- v16 feature hooks (rag/core_features, /static/features.js) ---------------- */
function hook(name) {
  var h = window.DocuMindHooks;
  if (!h || typeof h[name] !== "function") return undefined;
  try { return h[name].apply(null, Array.prototype.slice.call(arguments, 1)); } catch (e) { return undefined; }
}

/* ---------------- state ---------------- */
var state = {
  health: null, user: null, asking: false, controller: null, uploads: [],
  chats: LS.get("dmi_chats", []), currentId: null,
  replyLang: LS.get("dmi_reply_lang", "auto"), pending: [],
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
  setIcon(b, theme === "dark" ? "sun" : "moon");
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
  if (withAuto) { var o = el("option", "", "Auto"); o.value = "auto"; sel.appendChild(o); }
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
      var cb = el("button", "copy-code"); cb.type = "button"; cb.appendChild(icon("copy"));
      cb.setAttribute("aria-label", "Copy code"); cb.title = "Copy code";
      cb.addEventListener("click", (function (t, btn) { return function () { copyText(t).then(function () { btn.replaceChild(icon("check"), btn.firstChild); btn.title = "Copied"; setTimeout(function () { btn.replaceChild(icon("copy"), btn.firstChild); btn.title = "Copy code"; }, 1500); }); }; })(code.join("\\n"), cb));
      pre.appendChild(cb); container.appendChild(pre);
      continue;
    }
    if (/^\\s*\\|.*\\|\\s*$/.test(line) && i + 1 < lines.length && /^\\s*\\|?\\s*:?-{2,}:?\\s*(\\|\\s*:?-{2,}:?\\s*)*\\|?\\s*$/.test(lines[i + 1])) {
      flushPara(); flushList();
      var cells = function (ln) { return ln.trim().replace(/^\\||\\|$/g, "").split("|").map(function (s) { return s.trim(); }); };
      var aligns = cells(lines[i + 1]).map(function (s) { return /^:-+:$/.test(s) ? "center" : /-:$/.test(s) ? "right" : ""; });
      var wrap = el("div", "table-wrap"); var tbl = el("table"); var thead = el("thead"); var tr = el("tr");
      cells(line).forEach(function (c, k) { var th = el("th"); if (aligns[k]) th.style.textAlign = aligns[k]; inline(th, c, ctx); tr.appendChild(th); });
      thead.appendChild(tr); tbl.appendChild(thead); var tb = el("tbody"); i += 2;
      while (i < lines.length && /^\\s*\\|.*\\|\\s*$/.test(lines[i])) {
        var r = el("tr"); cells(lines[i]).forEach(function (c, k) { var td = el("td"); if (aligns[k]) td.style.textAlign = aligns[k]; inline(td, c, ctx); r.appendChild(td); });
        tb.appendChild(r); i++;
      }
      tbl.appendChild(tb); wrap.appendChild(tbl); container.appendChild(wrap);
      continue;
    }
    if (/^\\s*(-{3,}|\\*{3,}|_{3,})\\s*$/.test(line)) { flushPara(); flushList(); container.appendChild(el("hr")); i++; continue; }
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
function tryStoreChats(chats) {
  try { localStorage.setItem("dmi_chats", JSON.stringify(chats)); return true; } catch (e) { return false; }
}
function withoutStoredImages(chats) {
  return chats.map(function (c) {
    var x = Object.assign({}, c);
    x.turns = (c.turns || []).map(function (t) {
      if (!t.data || !Array.isArray(t.data.generated_images)) return t;
      var d = Object.assign({}, t.data); d.generated_images = [];
      return Object.assign({}, t, { data: d });
    });
    return x;
  });
}
function saveChats() {
  state.chats.sort(function (a, b) { return (b.updated || 0) - (a.updated || 0); });
  state.chats = state.chats.slice(0, 40);
  /* Quota fallback: drop stored (thumbnail) images first, then the
     oldest chats, so the chat text is never lost silently. */
  if (!tryStoreChats(state.chats) && !tryStoreChats(withoutStoredImages(state.chats))) {
    var n = state.chats.length;
    while (n > 1) { n = Math.floor(n / 2); if (tryStoreChats(withoutStoredImages(state.chats.slice(0, n)))) break; }
  }
  renderChatList();
  hook("chatsSaved", state.chats);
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
function chatGroup(ts) {
  var now = new Date(); var start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  var day = 86400000;
  if (ts >= start) return "Today";
  if (ts >= start - day) return "Yesterday";
  if (ts >= start - 7 * day) return "Previous 7 days";
  return "Older";
}
function renderChatList() {
  var ul = $("chat-list"); while (ul.firstChild) ul.removeChild(ul.firstChild);
  var term = ($("chat-search").value || "").toLowerCase();
  var shown = state.chats.filter(function (c) { return !term || (c.title || "").toLowerCase().indexOf(term) >= 0; });
  shown.sort(function (a, b) { return (b.updated || 0) - (a.updated || 0); });
  if (!shown.length) { ul.appendChild(el("li", "empty", state.chats.length ? "No matching chats" : "Your chats stay in this browser.")); return; }
  var lastGroup = "";
  shown.forEach(function (c) {
    var g = chatGroup(c.updated || 0);
    if (g !== lastGroup) { lastGroup = g; ul.appendChild(el("li", "group", g)); }
    var li = el("li", "chat"); if (c.id === state.currentId) li.setAttribute("aria-current", "true");
    var b = el("button", "open", c.title || "Untitled chat"); b.type = "button"; b.title = c.title || "";
    b.addEventListener("click", function () { openChat(c.id); closeRail(); });
    var d = el("button", "del"); d.type = "button"; d.appendChild(icon("x")); d.firstChild.style.width = "14px"; d.firstChild.style.height = "14px";
    d.setAttribute("aria-label", "Delete chat: " + (c.title || "Untitled"));
    d.addEventListener("click", function () {
      if (!confirm("Delete this chat from this browser?")) return;
      state.chats = state.chats.filter(function (x) { return x.id !== c.id; });
      if (state.currentId === c.id) newChat();
      saveChats(); pruneStoredImages(); hook("chatDeleted", c.id);
    });
    li.appendChild(b); li.appendChild(d); hook("chatItem", li, c); ul.appendChild(li);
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
  if (Array.isArray(o.images)) o.images = o.images.map(function (im) {
    var x = typeof im === "string" ? { url: im } : Object.assign({}, im);
    Object.keys(x).forEach(function (key) { if (typeof x[key] === "string" && x[key].length > 3000) delete x[key]; });
    return x;
  }).filter(function (x) { return x.url || x.thumbnail || x.image; });
  /* Generated images are large base64 data URIs. Storing them in
     localStorage filled it up, and dropping them (the old >3000 char
     rule) made images vanish when a saved chat was reopened. Keep a
     small "idb:<key>" reference in localStorage and put the image
     itself in IndexedDB. */
  if (Array.isArray(o.generated_images)) o.generated_images = o.generated_images.map(function (im) {
    var x = typeof im === "string" ? { url: im } : Object.assign({}, im);
    var u = x.url || x.image || "";
    if (/^data:image\\//i.test(u)) {
      var key = storeGeneratedImage(u);
      if (key) { x.url = "idb:" + key; delete x.image; delete x.thumbnail; }
      else if (u.length > 3000) { delete x.url; }
    }
    Object.keys(x).forEach(function (k) { if (typeof x[k] === "string" && x[k].length > 3000) delete x[k]; });
    return x;
  }).filter(function (x) { return x.url || x.thumbnail || x.image; });
  return o;
}

/* ---------------- generated image store (IndexedDB) ---------------- */
var IMG_STORE = "generated_images";
var imgMem = {};      /* key -> data URI (this session) */
var imgDbPromise = null;
function imgDb() {
  if (imgDbPromise) return imgDbPromise;
  imgDbPromise = new Promise(function (resolve) {
    try {
      if (!window.indexedDB) return resolve(null);
      var req = indexedDB.open("dmi_images", 1);
      req.onupgradeneeded = function () {
        var db = req.result;
        if (!db.objectStoreNames.contains(IMG_STORE)) db.createObjectStore(IMG_STORE);
      };
      req.onsuccess = function () { resolve(req.result); };
      req.onerror = function () { resolve(null); };
      req.onblocked = function () { resolve(null); };
    } catch (e) { resolve(null); }
  });
  return imgDbPromise;
}
function imgKey() {
  return "g-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
}
function idbPutImage(key, dataUri) {
  return imgDb().then(function (db) {
    if (!db) return false;
    return new Promise(function (resolve) {
      try {
        var tx = db.transaction(IMG_STORE, "readwrite");
        tx.objectStore(IMG_STORE).put({ data: dataUri, ts: Date.now() }, key);
        tx.oncomplete = function () { resolve(true); };
        tx.onerror = function () { resolve(false); };
        tx.onabort = function () { resolve(false); };
      } catch (e) { resolve(false); }
    });
  });
}
function idbGetImage(key) {
  if (imgMem[key]) return Promise.resolve(imgMem[key]);
  return imgDb().then(function (db) {
    if (!db) return null;
    return new Promise(function (resolve) {
      try {
        var req = db.transaction(IMG_STORE, "readonly").objectStore(IMG_STORE).get(key);
        req.onsuccess = function () { var v = req.result; resolve(v && v.data ? v.data : null); };
        req.onerror = function () { resolve(null); };
      } catch (e) { resolve(null); }
    });
  });
}
/* Fallback when IndexedDB is unavailable: a small JPEG thumbnail kept
   in localStorage (async; re-saves chats when ready). */
function makeThumbnail(dataUri, done) {
  try {
    var im = new Image();
    im.onload = function () {
      try {
        var max = 512, w = im.naturalWidth || max, h = im.naturalHeight || max;
        var s = Math.min(1, max / Math.max(w, h));
        var c = document.createElement("canvas");
        c.width = Math.max(1, Math.round(w * s)); c.height = Math.max(1, Math.round(h * s));
        var ctx = c.getContext("2d");
        ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, c.width, c.height);
        ctx.drawImage(im, 0, 0, c.width, c.height);
        done(c.toDataURL("image/jpeg", 0.72));
      } catch (e) { done(null); }
    };
    im.onerror = function () { done(null); };
    im.src = dataUri;
  } catch (e) { done(null); }
}
function replaceRef(ref, value) {
  var changed = false;
  state.chats.forEach(function (c) {
    (c.turns || []).forEach(function (t) {
      var list = t.data && t.data.generated_images;
      if (!Array.isArray(list)) return;
      list.forEach(function (im) { if (im && im.url === ref) { im.url = value; changed = true; } });
    });
  });
  if (changed) saveChats();
}
function dropRef(ref) {
  var changed = false;
  state.chats.forEach(function (c) {
    (c.turns || []).forEach(function (t) {
      var list = t.data && t.data.generated_images;
      if (!Array.isArray(list)) return;
      var keep = list.filter(function (im) { return !(im && im.url === ref); });
      if (keep.length !== list.length) { t.data.generated_images = keep; changed = true; }
    });
  });
  if (changed) saveChats();
}
function storeGeneratedImage(dataUri) {
  var key = imgKey();
  imgMem[key] = dataUri;
  idbPutImage(key, dataUri).then(function (ok) {
    if (ok) return;
    makeThumbnail(dataUri, function (thumb) {
      if (thumb) replaceRef("idb:" + key, thumb); else dropRef("idb:" + key);
    });
  });
  return key;
}
function storedImageKeys() {
  var keys = {};
  state.chats.forEach(function (c) {
    (c.turns || []).forEach(function (t) {
      var list = t.data && t.data.generated_images;
      if (!Array.isArray(list)) return;
      list.forEach(function (im) {
        if (im && typeof im.url === "string" && im.url.indexOf("idb:") === 0) keys[im.url.slice(4)] = true;
      });
    });
  });
  return keys;
}
/* Remove stored images that no saved chat references any more. */
function pruneStoredImages() {
  var keep = storedImageKeys();
  Object.keys(imgMem).forEach(function (k) { if (!keep[k]) delete imgMem[k]; });
  imgDb().then(function (db) {
    if (!db) return;
    try {
      var tx = db.transaction(IMG_STORE, "readwrite");
      var req = tx.objectStore(IMG_STORE).getAllKeys();
      req.onsuccess = function () {
        (req.result || []).forEach(function (k) { if (!keep[k]) tx.objectStore(IMG_STORE).delete(k); });
      };
    } catch (e) { /* ignore */ }
  });
}
function dataUriToBlobUrl(dataUri) {
  try {
    var parts = String(dataUri).split(",");
    var mime = (parts[0].match(/data:([^;]+)/) || [])[1] || "image/png";
    var bin = atob(parts[1] || "");
    var arr = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
    return URL.createObjectURL(new Blob([arr], { type: mime }));
  } catch (e) { return dataUri; }
}
function downloadName(dataUri, prompt) {
  var ext = /^data:image\\/jpe?g/i.test(dataUri) ? "jpg" : /^data:image\\/webp/i.test(dataUri) ? "webp" : "png";
  var base = String(prompt || "documind-image").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40);
  return (base || "documind-image") + "." + ext;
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
  card.appendChild(avatarEl());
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
/* ---------- overlay actions: download arrow + reply arrow ---------- */
var replyImage = null;
function svgIcon(paths) {
  var ns = "http://www.w3.org/2000/svg";
  var svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("width", "16"); svg.setAttribute("height", "16");
  svg.setAttribute("fill", "none"); svg.setAttribute("stroke", "currentColor"); svg.setAttribute("stroke-width", "2.2");
  svg.setAttribute("stroke-linecap", "round"); svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  paths.forEach(function (d) { var pth = document.createElementNS(ns, "path"); pth.setAttribute("d", d); svg.appendChild(pth); });
  return svg;
}
function imageActions() {
  var box = el("div", "img-actions");
  var dl = el("a", "img-act");
  dl.setAttribute("aria-label", "Download image"); dl.title = "Download image"; dl.hidden = true;
  dl.appendChild(svgIcon(["M12 4v11", "m7 10 5 5 5-5", "M5 20h14"]));
  var reply = el("button", "img-act");
  reply.type = "button";
  reply.setAttribute("aria-label", "Reply to this image"); reply.title = "Reply to this image";
  reply.appendChild(svgIcon(["M9 17 4 12l5-5", "M20 18v-2a4 4 0 0 0-4-4H4"]));
  box.appendChild(dl); box.appendChild(reply);
  return { box: box, dl: dl, reply: reply };
}
function replyChip() {
  var chip = document.getElementById("reply-image-chip");
  if (chip) return chip;
  chip = el("div", "reply-image-chip"); chip.id = "reply-image-chip"; chip.hidden = true;
  var wrap = $("composer").parentNode;
  wrap.insertBefore(chip, $("composer"));
  return chip;
}
function setReplyImage(src, prompt) {
  if (!src) return;
  replyImage = { src: src, prompt: String(prompt || "").trim() };
  var chip = replyChip();
  while (chip.firstChild) chip.removeChild(chip.firstChild);
  var thumb = el("img"); thumb.src = src; thumb.alt = ""; chip.appendChild(thumb);
  chip.appendChild(el("span", "reply-image-label", "Replying to image" + (replyImage.prompt ? ": " + replyImage.prompt : "")));
  var x = el("button", "reply-image-x", "\\u00d7"); x.type = "button";
  x.setAttribute("aria-label", "Cancel reply to image"); x.title = "Cancel reply";
  x.addEventListener("click", clearReplyImage);
  chip.appendChild(x);
  chip.hidden = false;
  q.placeholder = "Describe the change, e.g. make it more realistic";
  q.focus();
}
function clearReplyImage() {
  replyImage = null;
  var chip = document.getElementById("reply-image-chip");
  if (chip) { chip.hidden = true; while (chip.firstChild) chip.removeChild(chip.firstChild); }
  q.placeholder = "Ask anything";
}
function replyQuestion(text) {
  /* A reply becomes an image request about that image. Only the prompt
     text is sent to the server, never the image data. */
  if (!replyImage) return text;
  var subject = replyImage.prompt;
  clearReplyImage();
  if (!subject) return text;
  if (/^(please\\s+)?(generate|create|draw|make|paint)\\s+(an?\\s+)?(image|picture|photo)\\b/i.test(text) && !/\\b(it|this|that)\\b/i.test(text)) return text;
  return "generate an image of " + subject + ". Edit: " + text;
}
function addGallery(card, images, generated) {
  if (!Array.isArray(images) || !images.length) return;
  var g = el("div", generated ? "gallery generated-gallery" : "gallery");
  g.setAttribute("aria-label", generated ? "Generated images" : "Related images");
  images.slice(0, 8).forEach(function (im) {
    if (typeof im === "string") im = { url: im };
    var ref = typeof im.url === "string" && im.url.indexOf("idb:") === 0 ? im.url.slice(4) : null;
    var src = ref ? "" : imageSrc(im);
    if (!ref && !src) return;
    var fig = el("figure"); var img = el("img"); img.loading = generated ? "eager" : "lazy";
    img.alt = im.title || im.prompt || (generated ? "Generated image" : "Related image");
    img.addEventListener("error", function () { if (fig.parentNode) fig.parentNode.removeChild(fig); });
    fig.appendChild(img);
    var credit = [generated ? "Generated" : null, im.title || im.prompt, im.license, im.provider].filter(Boolean).join(" · ");
    if (credit) fig.appendChild(el("figcaption", "", credit));
    if (generated) {
      fig.classList.add("gen-figure");
      var actions = imageActions();
      fig.appendChild(actions.box);
      fig._download = actions.dl;
      fig._prompt = im.prompt || im.title || "";
      actions.reply.addEventListener("click", function () {
        setReplyImage(img.src, fig._prompt);
      });
    }
    g.appendChild(fig);
    if (ref) {
      idbGetImage(ref).then(function (data) {
        if (data) showGenerated(fig, img, data, im);
        else missingImage(fig);
      });
    } else if (generated) {
      showGenerated(fig, img, src, im);
    } else {
      img.src = src;
    }
  });
  if (g.children.length) card.appendChild(g);
}
function showGenerated(fig, img, src, im) {
  img.src = src;
  var dl = fig._download;
  if (!dl) return;
  dl.href = /^data:/i.test(src) ? dataUriToBlobUrl(src) : src;
  dl.download = downloadName(src, im.prompt || im.title);
  if (/^https:/i.test(src)) { dl.target = "_blank"; dl.rel = "noopener noreferrer"; }
  dl.hidden = false;
}
function missingImage(fig) {
  while (fig.firstChild) fig.removeChild(fig.firstChild);
  fig.appendChild(el("div", "img-missing", "This generated image is no longer saved in this browser."));
}
/* v17: image placeholder card with a progress bar. Progress is
   simulated towards 95% from the expected provider time (server
   progress events can push it further) and jumps to 100% when the
   image arrives; finalize() then shows the image automatically. */
var IMAGE_ASK_RE = /\\b(generate|create|draw|make|paint|design|render)\\b[^.?!]{0,40}\\b(image|picture|photo|drawing|painting|poster|logo|illustration|wallpaper)\\b/i;
function startImagePlaceholder(card) {
  if (card._ph) return card._ph;
  var s = card.querySelector(".status"); if (s) s.hidden = true;
  var box = el("div", "img-ph"); box.setAttribute("role", "progressbar"); box.setAttribute("aria-label", "Generating image");
  box.setAttribute("aria-valuemin", "0"); box.setAttribute("aria-valuemax", "100");
  var frame = el("div", "img-ph-frame"); frame.appendChild(svgIcon(["M3 5h18v14H3z", "M8.5 10.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3", "M21 15l-5-5L5 19"]));
  var bar = el("div", "img-ph-bar"), fill = el("i"); bar.appendChild(fill);
  var label = el("div", "img-ph-label", "");
  box.appendChild(frame); box.appendChild(bar); box.appendChild(label); card.appendChild(box);
  var pct = 0, t0 = Date.now(), expected = 15000;
  function set(v) {
    pct = Math.max(pct, Math.min(100, v)); fill.style.width = pct.toFixed(1) + "%";
    box.setAttribute("aria-valuenow", String(Math.round(pct)));
    label.textContent = (pct >= 100 ? "Done · " : "Creating your image… ") + Math.round(pct) + "%";
  }
  var timer = setInterval(function () { set(95 * (1 - Math.exp(-(Date.now() - t0) / (expected / 2.5)))); }, 200);
  card._ph = {
    bump: function (p) { if (typeof p === "number" && p < 100) set(Math.min(95, p)); },
    finish: function () { clearInterval(timer); set(100); },
    cancel: function () { clearInterval(timer); if (box.parentNode) box.parentNode.removeChild(box); if (s) s.hidden = false; card._ph = null; }
  };
  set(2); scrollBottom();
  return card._ph;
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
  card.appendChild(avatarEl());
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

  /* v17: the full answer always stays expanded (no fold or "show more"). */
  var shortBox = el("div", "short md full"); renderMD(shortBox, text.trim() || "(empty answer)", ctx); card.appendChild(shortBox);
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
    var groups = [], byLabel = {};
    citations.forEach(function (c, i) {
      var n = typeof c.number === "number" ? c.number : i + 1;
      var label = c.kind === "checked" ? "DocuMind knowledge base" : (c.title || c.source || "Source");
      var href = c.url && safeHref(c.url);
      if (href) { try { label = new URL(href).hostname.replace(/^www\\./, ""); } catch (e) { /* keep title */ } }
      if (byLabel[label]) { byLabel[label].nums.push(n); return; }
      byLabel[label] = { label: label, nums: [n] }; groups.push(byLabel[label]);
    });
    groups.slice(0, 4).forEach(function (g) {
      var chip = el("button", "src-chip"); chip.type = "button";
      chip.appendChild(el("i", "", g.nums.length > 2 ? g.nums[0] + "–" + g.nums[g.nums.length - 1] : g.nums.join(","))); chip.appendChild(el("span", "", g.label));
      chip.setAttribute("aria-label", "Source " + g.nums.join(", ") + ": " + g.label); chip.title = g.label;
      chip.addEventListener("click", function () { openSources(data, text, g.nums[0]); });
      trust.appendChild(chip);
    });
    if (groups.length > 4) {
      var more = el("button", "src-chip"); more.type = "button"; more.appendChild(el("span", "", "+" + (groups.length - 4) + " more"));
      more.addEventListener("click", function () { openSources(data, text, null); });
      trust.appendChild(more);
    }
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
  function act(iconName, aria, fn) { var b = el("button", "act"); b.type = "button"; b.appendChild(icon(iconName)); b.setAttribute("aria-label", aria); b.title = aria; b.addEventListener("click", function () { fn(b); }); acts.appendChild(b); return b; }
  act("copy", "Copy answer", function (b) { copyText(plainText(text)).then(function () { setIcon(b, "check"); setTimeout(function () { setIcon(b, "copy"); }, 1500); }); });
  var speakBtn = act("volume", "Read answer aloud", function (b) { toggleSpeak(b, plainText(text), lang); });
  if (!("speechSynthesis" in window)) speakBtn.hidden = true;
  var up = act("thumbup", "Good answer", function () { rate("like", up, down); });
  var down = act("thumbdown", "Bad answer", function () { rate("dislike", down, up); });
  function rate(kind, on, off) {
    on.setAttribute("aria-pressed", "true"); off.setAttribute("aria-pressed", "false");
    learnBox(card, kind, function (extra) {
      var body = { rating: kind, question: question || "", answer: text.slice(0, 8000), agent: data.active_agent || "",
        mode: data.mode || "", language: lang || "", session_id: sessionId,
        consent: !!extra.consent && !state.settings.privacy, privacy_mode: !!state.settings.privacy };
      if (extra.correction) body.correction = extra.correction.slice(0, 4000);
      api("/api/feedback", { method: "POST", body: body })
        .then(function (d) { toast(d && d.stored === "feedback" ? (body.correction ? "Thanks — your correction will be reviewed before Documind learns it" : "Thanks — Documind will learn from this") : "Thanks for the feedback"); })
        .catch(function () { toast("Couldn't save feedback"); });
    });
  }
  if (question) act("refresh", "Regenerate answer", function () { ask(question, { regenerate: true, relabel: "Regenerated" }); });
  act("share", "Share answer", function () { shareAnswer(question, text); });
  var lw = el("label", "act"); lw.title = "Get this answer in another language"; lw.appendChild(icon("globe"));
  var ls = el("select"); ls.setAttribute("aria-label", "Get this answer in another language");
  var o0 = el("option", "", "Answer in…"); o0.value = ""; ls.appendChild(o0);
  LANGS.forEach(function (l) { var o = el("option", "", l.code === "en" ? "English" : l.native + " · " + l.name); o.value = l.code; ls.appendChild(o); });
  ls.addEventListener("change", function () { var v = ls.value; ls.value = ""; if (v) reAskIn(question, v); });
  lw.appendChild(ls); acts.appendChild(lw);
  var ew = el("label", "act"); ew.title = "Export answer"; ew.appendChild(icon("download"));
  var es = el("select"); es.setAttribute("aria-label", "Export answer");
  [["", "Export…"], ["markdown", "Markdown (.md)"], ["txt", "Text (.txt)"], ["pdf", "PDF"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = p[0]; es.appendChild(o); });
  es.addEventListener("change", function () { var v = es.value; es.value = ""; if (v) exportAnswer(v, data, question, text); });
  ew.appendChild(es); acts.appendChild(ew);
  if (citations.length) act("book", "Show sources", function () { openSources(data, text, null); });
  card.appendChild(acts);

  /* follow-ups */
  var sugg = Array.isArray(data.suggestions) ? data.suggestions.filter(function (s) { return typeof s === "string" && s.trim(); }).slice(0, 4) : [];
  if (data.abstained) {
    sugg = sugg.slice(0, 2);
    var chipsA = el("div", "chips inline");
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
  hook("stopAudio");
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (speaking) { setIcon(speaking, "volume"); speaking.setAttribute("aria-pressed", "false"); speaking = null; }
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
  if (!v && code !== "en" && hook("speakFallback", btn, text, code, stopSpeaking)) { speaking = btn; setIcon(btn, "stop"); btn.setAttribute("aria-pressed", "true"); return; }
  if (v) u.voice = v; else if (code !== "en") toast("No " + (info ? info.name : code) + " voice installed on this device — your browser will use its default voice.");
  u.rate = state.settings.rate || 1;
  u.onend = u.onerror = function () { if (speaking === btn) stopSpeaking(); };
  speaking = btn; setIcon(btn, "stop"); btn.setAttribute("aria-pressed", "true");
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
  $("stop-btn").hidden = !on; $("composer").classList.toggle("busy", on); updateSend();
}
function updateSend() {
  var empty = (!$("q").value.trim() && !state.pending.length);
  var mic = $("mic-btn");
  var dictating = !!(mic && mic.classList.contains("recording"));
  var ready = !state.asking && !empty;
  var idle = !state.asking && empty && !dictating;
  $("send-btn").hidden = !ready;
  $("send-btn").disabled = state.asking || empty;
  if (mic) mic.hidden = state.asking || (!idle && !dictating);
  if ($("voice-call-btn")) $("voice-call-btn").hidden = !idle;
}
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
  if (!opts.hideUser && !opts.regenerate) {
    addUser(question);
    if (opts.attachments && opts.attachments.length) {
      var ub = $("thread").lastElementChild, ar = el("div", "user-files");
      opts.attachments.forEach(function (n) { ar.appendChild(el("span", "pill", "📄 " + n)); });
      if (ub) ub.appendChild(ar);
    }
  }
  var card = addAnswerShell(opts.relabel);
  scrollBottom(); setAsking(true);
  var replyLang = opts.replyLang || state.replyLang || "auto";
  var payload = {
    question: opts.modelQuestion || question, model: $("agent").value || "auto", top_k: state.settings.topk || 5,
    session_id: sessionId, history: historyTurns(), images: !!state.settings.images,
    reply_language: replyLang, privacy_mode: !!state.settings.privacy,
    learn_consent: state.settings.learn === true && !state.settings.privacy
  };
  if (opts.source) payload.source = opts.source;
  if (opts.regenerate) payload.regenerate = true;
  if (chat.serverId && !payload.privacy_mode) payload.chat_id = chat.serverId;
  var streamed = "", finalData = null;
  state.controller = ("AbortController" in window) ? new AbortController() : null;
  var signal = state.controller ? state.controller.signal : undefined;
  var live = null;
  if (($("agent").value === "visionmind-1b" && !/^(in|answer in|reply in)\\s+\\w+$/i.test(question)) || IMAGE_ASK_RE.test(question)) startImagePlaceholder(card);
  function onEvent(ev, data) {
    if (ev === "progress") { if (card._ph) card._ph.bump(data.percent); else setStatus(card, data.label || "Working…"); }
    else if (ev === "meta") {
      if (data.intent === "image_generate") startImagePlaceholder(card);
      else if (card._ph) card._ph.cancel();
      if (data.active_agent && !card._ph) setStatus(card, data.active_agent + " is answering…");
    }
    else if (ev === "delta" && card._ph) { streamed += data.text || ""; }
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
      function rest() {
      finalize(card, finalData, question);
      if (finalData && finalData.chat_id) chat.serverId = finalData.chat_id;
      chat.turns.push({ role: "user", content: question, hidden: !!(opts.hideUser || opts.regenerate) });
      chat.turns.push({ role: "assistant", content: finalData.answer || "", question: question, relabel: opts.relabel || "", data: slimData(finalData) });
      chat.turns = chat.turns.slice(-60); chat.updated = Date.now();
      saveChats(); setAsking(false); state.controller = null;
      hook("answerDone", finalData, card, question);
      if (window.matchMedia && !matchMedia("(max-width: 900px)").matches) $("q").focus();
      }
      if (card._ph) { card._ph.finish(); setTimeout(rest, 320); } else rest();
    });
}
$("stop-btn").addEventListener("click", function () { if (state.controller) state.controller.abort(); });
var q = $("q");
function autoGrow() { q.style.height = "auto"; q.style.height = Math.min(q.scrollHeight, 180) + "px"; }
q.addEventListener("input", function () { autoGrow(); updateSend(); });
q.addEventListener("keydown", function (e) {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("composer").requestSubmit ? $("composer").requestSubmit() : submit(); }
});
q.addEventListener("focus", function () {
  setTimeout(function () { var box = $("composer"); if (box && box.scrollIntoView) box.scrollIntoView({ block: "nearest" }); }, 80);
});
if (window.visualViewport) {
  var fitViewport = function () {
    var vv = window.visualViewport;
    var keyboard = Math.max(0, window.innerHeight - vv.height - vv.offsetTop);
    document.documentElement.style.setProperty("--vvh", vv.height + "px");
    document.documentElement.classList.toggle("kb", keyboard > 80);
    var app = $("app");
    if (app) app.style.height = vv.height + "px";
  };
  window.visualViewport.addEventListener("resize", fitViewport);
  window.visualViewport.addEventListener("scroll", fitViewport);
  fitViewport();
}
var DOC_PROMPT = { en: "Summarize this document", hi: "इस दस्तावेज़ का सारांश दीजिए", te: "ఈ పత్రాన్ని సంక్షిప్తంగా వివరించండి", ta: "இந்த ஆவணத்தைச் சுருக்கமாகக் கூறுங்கள்", kn: "ಈ ದಾಖಲೆಯ ಸಾರಾಂಶ ನೀಡಿ", ml: "ഈ രേഖയുടെ സംഗ്രഹം നൽകൂ", mr: "या दस्तऐवजाचा सारांश द्या", bn: "এই নথির সারাংশ দিন", gu: "આ દસ્તાવેજનો સાર આપો", pa: "ਇਸ ਦਸਤਾਵੇਜ਼ ਦਾ ਸਾਰ ਦਿਓ" };
function submit() {
  if (state.asking) return;
  if (!q.value.trim() && !state.pending.length) return;
  function go() {
    var v = q.value.trim(), opts = {};
    var ready = state.pending.filter(function (f) { return f.source; });
    if (ready.length) {
      if (!v) v = DOC_PROMPT[state.replyLang] || DOC_PROMPT.en;
      if (ready.length === 1) opts.source = ready[0].source;
      opts.attachments = ready.map(function (f) { return f.name; });
    }
    state.pending = []; renderAttachList();
    if (!v) { updateSend(); return; }
    if (replyImage) v = replyQuestion(v);
    q.value = ""; autoGrow(); updateSend();
    if (!hook("beforeAsk", v)) ask(v, opts);
  }
  if (state.pending.some(function (f) { return f.busy; })) { toast("Finishing the upload…"); uploadWait.then(go); } else go();
}
$("composer").addEventListener("submit", function (e) { e.preventDefault(); submit(); });

/* ---------------- starters & greeting ---------------- */
var STARTERS = [
  { t: "Explain photosynthesis simply", s: "Education" },
  { t: "Write a Python function", s: "Coding", agent: "codemind-1b" },
  { t: "Draft a one-page business plan", s: "Business" },
  { t: "Summarise my uploaded PDF", s: "Documents", upload: true },
  { t: "What is Ayushman Bharat?", s: "Healthcare" }
];
var headerNew = $("header-new");
if (headerNew) headerNew.addEventListener("click", function () { $("new-chat").click(); });
function renderStarters() {
  var box = $("starters");
  STARTERS.forEach(function (st) {
    var b = el("button", "starter", st.t); b.type = "button"; b.title = st.s; if (st.lang) b.lang = st.lang;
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
  var gi = 0, span = document.querySelector(".greet span");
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
var mobileMQ = window.matchMedia ? matchMedia("(max-width: 900px)") : { matches: false };
function setCollapsed(on) {
  $("app").classList.toggle("collapsed", on); LS.set("dmi_rail_collapsed", on);
  $("menu-btn").setAttribute("aria-expanded", String(!on));
  if (on) $("menu-btn").focus(); else $("new-chat").focus();
}
$("menu-btn").addEventListener("click", function () {
  if (mobileMQ.matches) { $("rail").classList.contains("open") ? closeRail() : openRail(); }
  else setCollapsed(false);
});
$("collapse-btn").addEventListener("click", function () { if (mobileMQ.matches) closeRail(); else setCollapsed(true); });
if (!mobileMQ.matches && LS.get("dmi_rail_collapsed", false) === true) { $("app").classList.add("collapsed"); $("menu-btn").setAttribute("aria-expanded", "false"); }
function syncEmpty() { $("main").classList.toggle("is-empty", !$("welcome").hidden); }
new MutationObserver(syncEmpty).observe($("welcome"), { attributes: true, attributeFilter: ["hidden"] });
syncEmpty();
function fitMode() { var m = $("agent"); var t = m.options[m.selectedIndex] ? m.options[m.selectedIndex].text : ""; m.style.width = "calc(" + (t.length * 0.56 + 1) + "em + 34px)"; }
$("agent").addEventListener("change", fitMode); fitMode();
$("share-btn").addEventListener("click", function () {
  var c = currentChat();
  if (!c || !c.turns.length) { toast("Nothing to share yet — ask something first"); return; }
  if (hook("shareChat", c)) return;
  var body = c.turns.map(function (t) { return (t.role === "user" ? "You: " : "DocuMind AI: ") + plainText(t.content); }).join("\\n\\n") + "\\n\\n— DocuMind AI";
  if (navigator.share) navigator.share({ title: c.title || "DocuMind AI chat", text: body }).catch(function () { /* cancelled */ });
  else copyText(body).then(function () { toast("Chat copied — paste it anywhere to share"); });
});
function setNav(name) {
  Array.prototype.forEach.call(document.querySelectorAll(".bottom-nav button"), function (b) {
    var key = b.getAttribute("data-panel") || b.getAttribute("data-nav");
    if (key === name) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
}
Array.prototype.forEach.call(document.querySelectorAll("[data-panel]"), function (b) {
  b.addEventListener("click", function () { closeRail(); openPanel(b.getAttribute("data-panel")); });
});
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
/* v17: chips show only files attached since the last send; sending
   includes them in the question and clears the chips. */
var uploadWait = Promise.resolve();
function renderAttachList() {
  var box = $("attach-list"); while (box.firstChild) box.removeChild(box.firstChild);
  state.pending.forEach(function (f) {
    var p = el("span", "pill" + (f.busy ? " busy" : "")); p.appendChild(el("span", "", "📄 " + f.name + (f.busy ? " …" : "")));
    var x = el("button", "pill-x"); x.type = "button"; x.setAttribute("aria-label", "Remove " + f.name); x.title = "Remove";
    x.appendChild(svgIcon(["M18 6 6 18", "M6 6l12 12"]));
    x.addEventListener("click", function () { var i = state.pending.indexOf(f); if (i >= 0) state.pending.splice(i, 1); renderAttachList(); updateSend(); });
    p.appendChild(x); box.appendChild(p);
  });
  box.hidden = !state.pending.length;
}
function readAsText(file) { return file.text ? file.text() : new Promise(function (ok, bad) { var r = new FileReader(); r.onload = function () { ok(String(r.result)); }; r.onerror = bad; r.readAsText(file); }); }
function readAsB64(file) { return new Promise(function (ok, bad) { var r = new FileReader(); r.onload = function () { ok(String(r.result).split(",", 2)[1] || ""); }; r.onerror = function () { bad(new Error("Could not read that file.")); }; r.readAsDataURL(file); }); }
var scriptCache = {};
function loadScript(src) {
  if (!scriptCache[src]) scriptCache[src] = new Promise(function (ok, bad) { var s = document.createElement("script"); s.src = src; s.async = true; s.onload = ok; s.onerror = function () { bad(new Error("Could not load the OCR engine (are you offline?)")); }; document.head.appendChild(s); });
  return scriptCache[src];
}
function ocr(image, report) {
  // v16: server OCR (HF vision model / OCR.space) first when configured,
  // then tesseract.js in the browser with the matching Indic language.
  var server = hook("serverOcr", image, report);
  return (server && server.then ? server : Promise.resolve(null)).then(function (t) {
    if (typeof t === "string" && t.trim()) return t.trim();
    return browserOcr(image, report);
  });
}
function browserOcr(image, report) {
  var langs = hook("ocrLangs") || "eng+hin";
  return loadScript("https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js").then(function () {
    return window.Tesseract.createWorker(langs, 1, { logger: function (m) { if (m.status === "recognizing text") report("Reading text… " + Math.round(m.progress * 100) + "%"); } });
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
  var entry = { name: name, busy: true, source: "" };
  state.pending.push(entry); renderAttachList(); updateSend();
  var p;
  if (isText) p = readAsText(file).then(function (t) { return post({ filename: name, text: t }); });
  else if (isImg) p = ocr(file, report).then(function (t) { if (!t) throw new Error("No readable text found in that image."); return post({ filename: textName, text: t }); });
  else p = readAsB64(file).then(function (b64) { return post({ filename: name, content_base64: b64 }); }).then(function (d) {
    if (d && d.needs_ocr && /\\.pdf$/i.test(name)) { report("Scanned PDF — reading it in your browser…"); return ocrPdf(file, report).then(function (t) { if (!t) throw new Error("No readable text found in that PDF."); return post({ filename: textName, text: t }); }); }
    return d;
  });
  var done = p.then(function (d) {
    if (d && d.ok === false) throw new Error(d.message || "Upload failed.");
    entry.busy = false; entry.source = (d && ((d.document && d.document.source) || d.source || d.filename)) || name; renderAttachList(); updateSend();
    report("✓ " + ((d && d.message) || ("Indexed " + name)));
    toast("✓ " + name + " ready — ask about it");
    return refreshUploads();
  }).catch(function (e) {
    var i = state.pending.indexOf(entry); if (i >= 0) state.pending.splice(i, 1); renderAttachList(); updateSend();
    report("✕ " + (e.message || "Upload failed.")); toast(e.message || "Upload failed.");
  });
  uploadWait = Promise.all([uploadWait, done]).then(function () {}, function () {});
  return done;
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
function updateAccountLabel() { var l = $("account-label"); if (l) l.textContent = state.user ? (state.user.name || state.user.email || "Account") : "Sign in"; }
function loadMe() { return api("/api/auth/me").then(function (d) { state.user = d && d.user ? d.user : null; updateAccountLabel(); }).catch(function () { state.user = null; }); }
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
        .then(function (d) { state.user = d.user || null; updateAccountLabel(); pw.value = ""; toast("Signed in"); accountPanel(); })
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
  out.addEventListener("click", function () { api("/api/auth/logout", { method: "POST", body: {} }).catch(function () {}).then(function () { state.user = null; updateAccountLabel(); toast("Signed out"); accountPanel(); }); });
  body.appendChild(out);
}

/* ---------------- learning from feedback (consent-gated) ---------------- */
var LEARN_NOTICE = "Share your questions, answers and feedback so Documind can learn. Phone numbers, emails, Aadhaar/PAN numbers and addresses are removed before anything is stored, and nothing is used to train the model without review.";
function learnBox(card, kind, send) {
  var old = card.querySelector(".learn-box"); if (old) old.remove();
  var undecided = state.settings.learn !== true && state.settings.learn !== false;
  if (state.settings.privacy || (!undecided && kind === "like")) { send({ consent: state.settings.learn === true && !state.settings.privacy }); return; }
  var box = el("div", "learn-box"); box.setAttribute("role", "group"); box.setAttribute("aria-label", "Feedback");
  var ta = null;
  if (kind === "dislike") {
    var lab = el("label", "", "What should the answer be? (optional)"); var tid = newId("corr-"); lab.htmlFor = tid; box.appendChild(lab);
    ta = el("textarea"); ta.id = tid; ta.rows = 3; ta.maxLength = 4000; ta.placeholder = "Write the correct answer or what was wrong…"; box.appendChild(ta);
  }
  var cb = null;
  if (undecided) {
    box.appendChild(el("p", "learn-notice", LEARN_NOTICE));
    var cw = el("label", "learn-check"); cb = el("input"); cb.type = "checkbox"; cb.checked = true;
    cw.appendChild(cb); cw.appendChild(document.createTextNode(" Always share my chats to help Documind improve (change anytime in Settings)")); box.appendChild(cw);
  }
  var row = el("div", "learn-actions");
  var ok = el("button", "btn primary", undecided ? "Share feedback" : "Send"); ok.type = "button";
  var no = el("button", "btn", undecided ? "Don't share" : "Cancel"); no.type = "button";
  ok.addEventListener("click", function () {
    if (cb) { state.settings.learn = !!cb.checked; saveSettings(); }
    send({ consent: true, correction: ta ? ta.value.trim() : "" }); box.remove();
  });
  no.addEventListener("click", function () {
    if (undecided) { state.settings.learn = false; saveSettings(); }
    send({ consent: false }); box.remove();
  });
  row.appendChild(ok); row.appendChild(no); box.appendChild(row);
  card.appendChild(box); if (ta) ta.focus();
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
  sw("Help improve Documind", LEARN_NOTICE + " Off by default; privacy mode always turns it off.", "learn");
  var tk = el("select"); [[3, "3 (focused)"], [5, "5 (balanced)"], [8, "8 (broad)"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = String(p[0]); tk.appendChild(o); });
  tk.value = String(state.settings.topk || 5); tk.addEventListener("change", function () { state.settings.topk = parseInt(tk.value, 10); saveSettings(); });
  body.appendChild(field("Sources per answer", tk, "set-topk"));
  var rate = el("select"); [[0.8, "Slow"], [1, "Normal"], [1.2, "Fast"]].forEach(function (p) { var o = el("option", "", p[1]); o.value = String(p[0]); rate.appendChild(o); });
  rate.value = String(state.settings.rate || 1); rate.addEventListener("change", function () { state.settings.rate = parseFloat(rate.value); saveSettings(); });
  body.appendChild(field("Read-aloud speed", rate, "set-rate"));
  var clr = el("button", "btn", "Delete all chats in this browser"); clr.type = "button";
  clr.addEventListener("click", function () { if (!confirm("Delete all saved chats from this browser?")) return; state.chats = []; saveChats(); pruneStoredImages(); newChat(); toast("Chats deleted"); });
  body.appendChild(clr);
  var p = el("p", "muted"); p.style.marginTop = "14px"; p.appendChild(document.createTextNode("Keyboard: Enter sends, Shift+Enter adds a line, Esc closes panels. Prefer the old layout? "));
  var a = el("a", "", "Open classic view"); a.href = "/classic"; p.appendChild(a); body.appendChild(p);
}

/* ---------------- v16 public surface for /static/features.js ---------------- */
window.DocuMind = {
  state: state, api: api, ask: ask, toast: toast, el: el, icon: icon, setIcon: setIcon,
  sessionId: function () { return sessionId; }, saveChats: saveChats, renderChatList: renderChatList,
  currentChat: currentChat, openChat: openChat, newChat: newChat, openSheet: openSheet, closeSheet: closeSheet,
  field: field, refreshUploads: refreshUploads, langs: function () { return LANGS; }, langInfo: langInfo,
  detectLang: detectLang, renderMD: renderMD, plainText: plainText, copyText: copyText, download: download,
  closeRail: closeRail, stopSpeaking: stopSpeaking
};

/* ---------------- boot ---------------- */
(function heroParticles() {
  var canvas = $("hero-particles");
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d");
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var dots = [];
  for (var i = 0; i < 42; i++) dots.push({ x: Math.random(), y: Math.random(), vx: (Math.random() - 0.5) * 0.0016, vy: (Math.random() - 0.5) * 0.0016, r: 1 + Math.random() * 1.4 });
  function frame() {
    var welcome = $("welcome");
    if (welcome && welcome.hidden) { requestAnimationFrame(frame); return; }
    var w = canvas.width, h = canvas.height;
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    ctx.clearRect(0, 0, w, h);
    var ink = dark ? "rgba(236,236,236," : "rgba(13,13,13,";
    for (var a = 0; a < dots.length; a++) {
      for (var b = a + 1; b < dots.length; b++) {
        var dx = (dots[a].x - dots[b].x) * w, dy = (dots[a].y - dots[b].y) * h;
        var dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 78) { ctx.strokeStyle = ink + (1 - dist / 78) * 0.28 + ")"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(dots[a].x * w, dots[a].y * h); ctx.lineTo(dots[b].x * w, dots[b].y * h); ctx.stroke(); }
      }
    }
    dots.forEach(function (d) {
      ctx.fillStyle = ink + "0.85)"; ctx.beginPath(); ctx.arc(d.x * w, d.y * h, d.r, 0, 6.28); ctx.fill();
      if (!reduce) { d.x += d.vx; d.y += d.vy; if (d.x < 0 || d.x > 1) d.vx *= -1; if (d.y < 0 || d.y > 1) d.vy *= -1; }
    });
    requestAnimationFrame(frame);
  }
  frame();
})();
renderLangUI(); renderStarters(); renderChatList(); updateSend();
loadHealth(); refreshUploads(); loadMe();
var params = new URLSearchParams(location.search);
if (params.get("q")) ask(params.get("q"));

/* ---------------- live voice call ---------------- */
var callOn = false, callMuted = false, callGen = 0, callAudio = null, callRec = null;
var callVoice = "auto", callCaptions = false, callPreview = false;
var VOICE_LOCALES = { te: "te-IN", hi: "hi-IN", ta: "ta-IN", kn: "kn-IN", ml: "ml-IN", bn: "bn-IN", mr: "mr-IN", gu: "gu-IN", pa: "pa-IN", ur: "ur-PK", en: "en-IN", "en-US": "en-US", "en-GB": "en-GB", de: "de-DE", es: "es-ES", fr: "fr-FR", it: "it-IT", pt: "pt-BR", ar: "ar-SA", ja: "ja-JP", ko: "ko-KR", zh: "zh-CN" };
function setCallState(name) {
  $("voice-state").textContent = name;
  $("voice-call").setAttribute("data-state", name);
  if ($("voice-interrupt")) $("voice-interrupt").classList.toggle("hot", name === "Speaking");
}
function setCallCaption(text) { var c = $("voice-caption"); c.hidden = !callCaptions; c.textContent = text || ""; if (callCaptions && text) c.hidden = false; }
function refreshVoicePill() {
  var lang = $("voice-lang"), voice = $("voice-id");
  var lt = lang.selectedIndex >= 0 ? lang.options[lang.selectedIndex].text : "Auto";
  var vt = voice.selectedIndex >= 0 ? voice.options[voice.selectedIndex].text : "Auto voice";
  $("voice-pill-label").textContent = lt + " · " + vt;
}
function fillVoicePickers(data) {
  var lang = $("voice-lang"), voice = $("voice-id");
  if (lang.options.length) { refreshVoicePill(); return; }
  [["auto", "Auto"], ["te", "Telugu"], ["hi", "Hindi"], ["ta", "Tamil"], ["kn", "Kannada"], ["ml", "Malayalam"], ["bn", "Bengali"], ["mr", "Marathi"], ["gu", "Gujarati"], ["pa", "Punjabi"], ["ur", "Urdu"], ["en", "English · India"], ["en-US", "English · US"], ["en-GB", "English · UK"], ["de", "German"], ["es", "Spanish"], ["fr", "French"], ["it", "Italian"], ["pt", "Portuguese"], ["ar", "Arabic"], ["ja", "Japanese"], ["ko", "Korean"], ["zh", "Mandarin"]].forEach(function (pair) {
    var o = el("option", "", pair[1]); o.value = pair[0]; lang.appendChild(o);
  });
  var o0 = el("option", "", "Auto voice"); o0.value = "auto"; voice.appendChild(o0);
  (data && data.voices || []).forEach(function (v) {
    var o = el("option", "", v.label || v.id); o.value = v.id; voice.appendChild(o);
  });
  refreshVoicePill();
}
var audioCtx = null, analyser = null, levelBuf = null, callLevel = 0, micStream = null, orbRunning = false;
function ensureAudio() {
  var AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return null;
  if (!audioCtx) audioCtx = new AC();
  if (audioCtx.state === "suspended") audioCtx.resume();
  if (!analyser) { analyser = audioCtx.createAnalyser(); analyser.fftSize = 256; levelBuf = new Uint8Array(analyser.fftSize); }
  return audioCtx;
}
function wirePlayback(audio) {
  try {
    var ctx = ensureAudio();
    if (!ctx || audio._wired) return;
    var src = ctx.createMediaElementSource(audio);
    src.connect(analyser);
    src.connect(ctx.destination);
    audio._wired = true;
  } catch (e) { /* device motion keeps the orb alive */ }
}
function startMicMeter() {
  if (micStream || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
  navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
    micStream = stream;
    var ctx = ensureAudio();
    if (!ctx) return;
    ctx.createMediaStreamSource(stream).connect(analyser);
  }).catch(function () { /* no mic meter; the orb still breathes */ });
}
function stopMicMeter() {
  if (!micStream) return;
  micStream.getTracks().forEach(function (track) { track.stop(); });
  micStream = null;
}
function readLevel(now, stateName) {
  var measured = 0;
  if (analyser && levelBuf) {
    analyser.getByteTimeDomainData(levelBuf);
    var sum = 0;
    for (var i = 0; i < levelBuf.length; i++) { var v = (levelBuf[i] - 128) / 128; sum += v * v; }
    measured = Math.min(1, Math.sqrt(sum / levelBuf.length) * 3.4);
  }
  var alive = stateName === "Speaking" ? (0.46 + 0.4 * Math.abs(Math.sin(now / 140) * Math.sin(now / 86)))
    : stateName === "Thinking" ? (0.22 + 0.14 * Math.sin(now / 240))
    : stateName === "Listening" ? (0.14 + 0.1 * Math.sin(now / 480))
    : 0.04;
  var target = stateName === "Muted" ? 0.04 : (measured > 0.05 ? measured : alive);
  callLevel += (target - callLevel) * 0.22;
  return callLevel;
}
function orbColors(stateName) {
  if (stateName === "Muted") return ["#5b6b80", "#3d4c63", "#7d8da3", "#2a3648"];
  if (stateName === "Thinking") return ["#22d3ee", "#4f46e5", "#7c3aed", "#312e81"];
  if (stateName === "Speaking") return ["#22d3ee", "#2563eb", "#7c3aed", "#e879f9"];
  return ["#67e8f9", "#22d3ee", "#38bdf8", "#6366f1"];
}
function traceBlob(ctx, cx, cy, base, energy, time, harmonics, spin) {
  ctx.beginPath();
  var steps = 120;
  for (var i = 0; i <= steps; i++) {
    var a = (i / steps) * 6.283185;
    var wobble = 0;
    for (var h = 1; h <= harmonics; h++) {
      wobble += Math.sin(a * h + time * (0.7 + h * 0.33) + spin) * (energy * base * 0.22 / h);
      wobble += Math.cos(a * (h + 0.5) - time * 0.45) * (energy * base * 0.08 / h);
    }
    var r = base + wobble;
    var x = cx + Math.cos(a) * r;
    var y = cy + Math.sin(a) * r * 0.93;
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  ctx.closePath();
}
function fillSwirl(ctx, cx, cy, base, energy, time, harmonics, spin, colors, turn, alpha) {
  ctx.save();
  traceBlob(ctx, cx, cy, base, energy, time, harmonics, spin);
  ctx.clip();
  ctx.translate(cx, cy);
  ctx.rotate(turn);
  var span = base * 1.8;
  var wash = ctx.createLinearGradient(-span, -span * 0.4, span, span * 0.6);
  wash.addColorStop(0, colors[0]);
  wash.addColorStop(0.38, colors[1]);
  wash.addColorStop(0.7, colors[2]);
  wash.addColorStop(1, colors[3]);
  ctx.globalAlpha = alpha;
  ctx.fillStyle = wash;
  ctx.fillRect(-span * 2, -span * 2, span * 4, span * 4);
  var glow = ctx.createRadialGradient(-base * 0.25, -base * 0.32, base * 0.05, 0, 0, base);
  glow.addColorStop(0, "rgba(255,255,255,0.85)");
  glow.addColorStop(0.28, colors[0]);
  glow.addColorStop(1, "rgba(255,255,255,0)");
  ctx.globalAlpha = alpha * 0.85;
  ctx.fillStyle = glow;
  ctx.fillRect(-span * 2, -span * 2, span * 4, span * 4);
  ctx.restore();
}
function orbLoop() {
  if (orbRunning) return;
  var canvas = $("voice-orb"); if (!canvas) return;
  orbRunning = true;
  var ctx = canvas.getContext("2d");
  function draw(now) {
    if ($("voice-call").hidden) { orbRunning = false; return; }
    var stateName = $("voice-call").getAttribute("data-state") || "Listening";
    var energy = readLevel(now, stateName);
    var w = canvas.width, h = canvas.height, cx = w / 2, cy = h / 2;
    ctx.clearRect(0, 0, w, h);
    var t = now / (stateName === "Thinking" ? 240 : stateName === "Speaking" ? 140 : 420);
    var base = stateName === "Muted" ? 118 : 132 + energy * 28;
    var colors = orbColors(stateName);
    var dim = stateName === "Muted" ? 0.42 : 1;
    var spin = stateName === "Thinking" ? t * 0.9 : t * 0.45;
    ctx.save();
    ctx.filter = "blur(34px)";
    ctx.globalAlpha = 0.55 * dim;
    traceBlob(ctx, cx, cy, base * 1.22, energy * 0.65, t, 3, 0.3);
    ctx.fillStyle = colors[0];
    ctx.fill();
    ctx.restore();
    fillSwirl(ctx, cx, cy, base, energy, t, stateName === "Speaking" ? 6 : 4, 0.15, colors, spin, 0.96 * dim);
    ctx.save();
    ctx.globalCompositeOperation = "screen";
    fillSwirl(ctx, cx + 8, cy + 10, base * 0.78, energy * 1.15, t * 1.35, 5, 1.2, [colors[3], colors[2], colors[0], colors[1]], -spin * 1.6, 0.55 * dim);
    ctx.restore();
    ctx.save();
    ctx.filter = "blur(12px)";
    ctx.globalAlpha = 0.55 * dim;
    traceBlob(ctx, cx - base * 0.16, cy - base * 0.22, base * 0.32, energy * 0.35, t * 0.8, 2, 2);
    ctx.fillStyle = "#f4feff";
    ctx.fill();
    ctx.restore();
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
}
function stopCallAudio() {
  callGen++;
  if (callAudio) { try { callAudio.pause(); } catch (e) { /* ignore */ } callAudio = null; }
  if (window.speechSynthesis) speechSynthesis.cancel();
  if (callRec) { try { callRec.onend = null; callRec.stop(); } catch (e2) { /* ignore */ } callRec = null; }
}
function deviceSpeak(text, locale) {
  return new Promise(function (resolve) {
    var mine = callGen;
    if (!window.speechSynthesis || !text) { resolve(); return; }
    var utter = new SpeechSynthesisUtterance(text);
    utter.lang = locale || "en-IN";
    utter.onend = function () { if (mine === callGen) resolve(); };
    utter.onerror = function () { resolve(); };
    speechSynthesis.speak(utter);
  });
}
function playNeural(text) {
  var mine = ++callGen;
  var voice = $("voice-id").value || "auto";
  if ($("voice-lang").value !== "auto") voice = voice === "auto" ? $("voice-lang").value : voice;
  return fetch("/api/voice/neural", {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json", "Accept": "audio/mpeg, application/json", "X-DocuMind-Request": "1" },
    body: JSON.stringify({ text: text || "", voice: voice })
  }).then(function (res) {
    var type = res.headers.get("content-type") || "";
    if (type.indexOf("audio/") === 0) {
      return res.blob().then(function (blob) {
        if (mine !== callGen) return;
        var url = URL.createObjectURL(blob);
        var audio = new Audio(url); callAudio = audio;
        wirePlayback(audio);
        return new Promise(function (resolve) {
          audio.onended = function () { URL.revokeObjectURL(url); resolve(); };
          audio.onerror = function () { resolve(deviceSpeak(text, "en-IN")); };
          audio.play().catch(function () { resolve(deviceSpeak(text, "en-IN")); });
        });
      });
    }
    return res.json().then(function (d) { return deviceSpeak((d && d.spoken) || text, (d && d.locale) || "en-IN"); });
  }).catch(function () { return deviceSpeak(text, VOICE_LOCALES[$("voice-lang").value] || "en-IN"); });
}
function listenOnce() {
  return new Promise(function (resolve) {
    var Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) { resolve(""); return; }
    var rec = new Rec(); callRec = rec;
    var lang = $("voice-lang").value;
    rec.lang = VOICE_LOCALES[lang] || "en-IN";
    rec.interimResults = true; rec.maxAlternatives = 1;
    var heard = "", done = false;
    function finish(value) { if (done) return; done = true; callRec = null; resolve(value || ""); }
    rec.onresult = function (event) {
      heard = "";
      for (var i = 0; i < event.results.length; i++) heard += event.results[i][0].transcript;
      if (callCaptions) setCallCaption(heard);
      if (event.results[event.results.length - 1].isFinal) finish(heard.trim());
    };
    rec.onerror = function () { finish(heard.trim()); };
    rec.onend = function () { finish(heard.trim()); };
    setTimeout(function () { try { rec.stop(); } catch (e) { finish(heard.trim()); } }, 12000);
    try { rec.start(); } catch (e2) { finish(""); }
  });
}
function waitAsk(question) {
  return new Promise(function (resolve) {
    if (!question || state.asking) { resolve({}); return; }
    window.DocuMindHooks = window.DocuMindHooks || {};
    var previous = window.DocuMindHooks.answerDone;
    var settled = false;
    function finish(data) {
      if (settled) return;
      settled = true;
      window.DocuMindHooks.answerDone = previous;
      resolve(data || {});
    }
    window.DocuMindHooks.answerDone = function (data, card, q) {
      if (typeof previous === "function") { try { previous(data, card, q); } catch (e) { /* ignore */ } }
      finish(data);
    };
    setTimeout(function () { finish({}); }, 90000);
    ask(question, { modelQuestion: question + "\\n\\nReply out loud in two or three short sentences. No lists, headings, or markdown." });
    if (!state.asking) finish({});
  });
}
function callLoop() {
  if (!callOn || callMuted || callPreview) return;
  setCallState("Listening");
  listenOnce().then(function (heard) {
    if (!callOn || callMuted) return;
    if (!heard) { setCallCaption("Waiting for the microphone…"); setTimeout(callLoop, 700); return; }
    setCallState("Thinking");
    if (callCaptions) setCallCaption(heard);
    waitAsk(heard).then(function (data) {
      if (!callOn) return;
      var answer = (data && (data.answer || data.answer_full)) || "";
      setCallState("Speaking");
      if (callCaptions) setCallCaption(answer);
      playNeural(answer).then(function () { if (callOn && !callMuted) callLoop(); });
    });
  });
}
function openVoice(preview) {
  callPreview = !!preview; callOn = !preview; callMuted = false;
  $("voice-call").hidden = false;
  setCallState(preview || "Listening");
  orbLoop();
  api("/api/voice/catalog").then(fillVoicePickers).catch(function () { fillVoicePickers(null); });
  if (!preview) { startMicMeter(); callLoop(); }
}
function closeVoice() {
  callOn = false; callPreview = false;
  stopCallAudio();
  stopMicMeter();
  $("voice-sheet").hidden = true;
  $("voice-call").hidden = true;
}
function openVoiceSheet() { $("voice-sheet").hidden = false; }
$("voice-call-btn").addEventListener("click", function () { openVoice(false); });
$("voice-end").addEventListener("click", closeVoice);
$("voice-mute").addEventListener("click", function () {
  callMuted = !callMuted;
  $("voice-mute").classList.toggle("on", callMuted);
  $("voice-mute").setAttribute("aria-label", callMuted ? "Unmute" : "Mute");
  $("voice-mute").title = callMuted ? "Unmute" : "Mute";
  setIcon($("voice-mute"), callMuted ? "micoff" : "mic");
  if (callMuted) { stopCallAudio(); setCallState("Muted"); }
  else if (callOn) callLoop();
});
$("voice-interrupt").addEventListener("click", function () {
  stopCallAudio();
  if (callOn && !callMuted) { setCallState("Listening"); callLoop(); }
});
$("voice-captions").addEventListener("click", function () {
  callCaptions = !callCaptions;
  $("voice-captions").classList.toggle("on", callCaptions);
  $("voice-caption").hidden = !callCaptions;
});
$("voice-picker").addEventListener("click", openVoiceSheet);
$("voice-sheet-done").addEventListener("click", function () { $("voice-sheet").hidden = true; refreshVoicePill(); });
$("voice-sheet").addEventListener("click", function (e) { if (e.target === $("voice-sheet")) $("voice-sheet").hidden = true; });
$("voice-lang").addEventListener("change", function () { if ($("voice-lang").value !== "auto") $("voice-id").value = "auto"; refreshVoicePill(); });
$("voice-id").addEventListener("change", refreshVoicePill);
setTimeout(function () {
  var mic = $("mic-btn"), call = $("voice-call-btn"), link = $("link-btn");
  if (mic && call) call.parentNode.insertBefore(mic, call);
  var nav = document.querySelector(".rail-nav");
  if (link && nav) {
    link.className = "rail-item";
    if (!link.querySelector("span")) link.appendChild(el("span", "", "Web link"));
    nav.appendChild(link);
  }
  if (mic) new MutationObserver(function () { updateSend(); }).observe(mic, { attributes: true, attributeFilter: ["class"] });
  updateSend();
}, 0);
if (params.get("call") === "1") openVoice("Listening");
if (params.get("call") === "speaking") openVoice("Speaking");
})();
try { setTimeout(pruneStoredImages, 1500); } catch (e) { /* ignore */ }
"""
