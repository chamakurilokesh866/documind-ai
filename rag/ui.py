"""Embedded single-page app UI for DocuMind AI.

No build step and no external assets for the core UI, so it works
offline. The only CDN use is lazy: Tesseract.js (OCR, eng+deu) and
pdf.js (rendering scanned PDF pages for OCR) load on demand when a
user uploads an image or a scanned PDF. All user/document text is
rendered through ``textContent`` — never ``innerHTML``.
"""

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DocuMind AI — Bilingual RAG Assistant</title>
<meta name="description" content="Ask in English or German. Upload your CV or PDF and get grounded guidance with citations. Bring your own AI key for AI answers.">
<style>
:root{
  --bg:#050f26;--bg2:#081a3d;--panel:rgba(13,34,72,.72);--panel2:rgba(18,44,92,.62);
  --line:rgba(120,180,255,.18);--ink:#eaf2ff;--muted:#9db8dd;--teal:#2ddcbe;
  --blue:#2f7bff;--blue2:#0759f5;--amber:#ffb400;--red:#ff7a7a;--radius:16px;
  --shadow:0 18px 50px rgba(0,0,0,.45);
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  color:var(--ink);background:
  radial-gradient(900px 500px at 85% -10%,rgba(0,180,200,.28),transparent 60%),
  radial-gradient(800px 520px at -10% 110%,rgba(90,50,200,.30),transparent 60%),
  linear-gradient(150deg,var(--bg),var(--bg2) 60%,#0a2a5e);}
a{color:var(--teal)}
button{font:inherit;cursor:pointer}
input,select,textarea{font:inherit;color:var(--ink)}
:focus-visible{outline:2px solid var(--teal);outline-offset:2px}
.app{display:grid;grid-template-columns:340px 1fr;min-height:100dvh}
/* ---------- sidebar ---------- */
.sidebar{padding:20px 16px 28px;border-right:1px solid var(--line);
  background:rgba(5,15,38,.55);backdrop-filter:blur(14px);
  display:flex;flex-direction:column;gap:16px;overflow-y:auto;max-height:100dvh;position:sticky;top:0}
.logo{display:flex;gap:12px;align-items:center}
.logo-mark{width:52px;height:52px;border-radius:14px;flex:0 0 auto;position:relative;
  background:linear-gradient(140deg,#0a2a5e,#0096aa);box-shadow:var(--shadow)}
.logo-mark::before{content:"";position:absolute;left:15px;top:11px;width:20px;height:26px;
  background:#fff;border-radius:3px;box-shadow:inset 0 -14px 0 -8px #0a4d8f}
.logo-mark::after{content:"";position:absolute;right:8px;bottom:8px;width:15px;height:15px;
  border:4px solid var(--teal);border-radius:50%;background:radial-gradient(circle at center,var(--amber) 0 4px,transparent 5px)}
.logo h1{font-size:23px;margin:0;letter-spacing:.2px}
.logo h1 span{color:var(--teal)}
.logo p{margin:2px 0 0;color:var(--muted);font-size:12.5px;line-height:1.35}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);
  padding:15px;backdrop-filter:blur(10px)}
.card h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--teal);
  margin:0 0 10px}
.card p.note{font-size:12.5px;color:var(--muted);line-height:1.5;margin:9px 0 0}
.drop{border:1.5px dashed rgba(45,220,190,.55);border-radius:13px;padding:18px 12px;
  text-align:center;color:var(--muted);font-size:13.5px;line-height:1.5;transition:.15s;background:rgba(45,220,190,.05)}
.drop.over{border-color:var(--teal);background:rgba(45,220,190,.14);color:var(--ink)}
.drop strong{color:var(--ink)}
.btn{background:linear-gradient(120deg,var(--blue2),var(--blue));color:#fff;border:0;
  border-radius:11px;padding:10px 16px;font-weight:700;font-size:14px}
.btn:disabled{opacity:.5;cursor:not-allowed}
.btn.ghost{background:rgba(255,255,255,.07);border:1px solid var(--line);color:var(--ink);font-weight:600}
.btn.small{padding:7px 12px;font-size:13px;border-radius:9px}
.btn.danger{background:rgba(255,90,90,.14);border:1px solid rgba(255,122,122,.4);color:#ffb3b3}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.status{font-size:13px;line-height:1.5;color:var(--muted);white-space:pre-wrap;word-break:break-word}
.status.ok{color:#7df0d4}.status.err{color:var(--red)}
.progress{height:8px;background:rgba(255,255,255,.1);border-radius:99px;overflow:hidden;display:none;margin-top:9px}
.progress>div{height:100%;width:0;background:linear-gradient(90deg,var(--blue),var(--teal));transition:width .25s}
.doc{display:flex;justify-content:space-between;gap:8px;padding:8px 10px;border:1px solid var(--line);
  border-radius:10px;background:var(--panel2);font-size:13px;margin-top:8px;word-break:break-word}
.doc small{color:var(--muted);white-space:nowrap}
.quick{display:grid;grid-template-columns:1fr;gap:8px}
.quick button{text-align:left;background:var(--panel2);border:1px solid var(--line);color:var(--ink);
  border-radius:11px;padding:10px 12px;font-size:13.5px;line-height:1.4}
.quick button:hover:not(:disabled){border-color:var(--teal)}
.quick button:disabled{opacity:.45;cursor:not-allowed}
label.f{display:block;font-size:12px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.05em;margin:12px 0 5px}
label.f:first-of-type{margin-top:0}
select,input[type=text],input[type=password],textarea{width:100%;background:rgba(4,14,34,.75);
  border:1px solid var(--line);border-radius:10px;padding:10px 12px;font-size:14px}
textarea{resize:vertical;min-height:74px;line-height:1.45}
details.sources summary{cursor:pointer;font-size:13px;font-weight:700;color:var(--teal);
  text-transform:uppercase;letter-spacing:.08em}
.src-list{margin-top:10px;display:flex;flex-direction:column;gap:5px;font-size:12.5px;color:var(--muted)}
.src-list div{display:flex;justify-content:space-between;gap:8px;word-break:break-word}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 11px;
  font-size:12px;font-weight:700;background:rgba(45,220,190,.14);color:#7df0d4;border:1px solid rgba(45,220,190,.35)}
.pill.off{background:rgba(255,255,255,.07);color:var(--muted);border-color:var(--line)}
/* ---------- main ---------- */
.main{display:flex;flex-direction:column;min-width:0;max-height:100dvh}
.topbar{padding:18px 24px 12px;border-bottom:1px solid var(--line);
  background:rgba(5,15,38,.45);backdrop-filter:blur(12px)}
.topbar .row{justify-content:space-between}
.topbar h2{margin:0;font-size:19px}
.topbar p{margin:4px 0 0;color:var(--muted);font-size:13.5px;line-height:1.45;max-width:760px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:13px}
.chip{border:1px solid var(--line);background:rgba(255,255,255,.06);color:var(--ink);
  border-radius:999px;padding:7px 13px;font-size:13px;text-align:left}
.chip:hover{border-color:var(--teal)}
.controls{display:flex;flex-wrap:wrap;gap:14px;align-items:end;margin-top:13px}
.controls>div{min-width:170px}
.controls label.f{margin:0 0 5px}
.toggle{display:flex;gap:7px;align-items:center;font-size:13.5px;color:var(--muted);padding-bottom:10px}
.chat{flex:1;overflow-y:auto;padding:22px 24px;display:flex;flex-direction:column;gap:15px}
.empty{margin:auto;text-align:center;color:var(--muted);max-width:520px;line-height:1.6;font-size:15px}
.empty strong{color:var(--ink);font-size:19px;display:block;margin-bottom:8px}
.msg{border-radius:18px;padding:15px 17px;line-height:1.6;white-space:pre-wrap;word-wrap:break-word;font-size:15px}
.msg.user{align-self:flex-end;background:linear-gradient(120deg,var(--blue2),var(--blue));
  color:#fff;max-width:78%;border-bottom-right-radius:6px;box-shadow:var(--shadow)}
.msg.bot{align-self:flex-start;background:var(--panel);border:1px solid var(--line);
  max-width:92%;border-bottom-left-radius:6px;backdrop-filter:blur(10px)}
.msg.loading{color:var(--muted);font-style:italic}
.meta{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:13px;font-size:12px;color:var(--muted)}
.badge{border-radius:999px;padding:3px 11px;font-weight:800;letter-spacing:.02em}
.badge.extractive{background:rgba(45,220,190,.15);color:#7df0d4}
.badge.ai{background:rgba(90,150,255,.2);color:#a9c8ff}
.badge.abstained,.badge.error{background:rgba(255,110,110,.16);color:#ffb3b3}
.meter{flex:1;min-width:130px;height:9px;background:rgba(255,255,255,.1);border-radius:99px;overflow:hidden}
.meter>div{height:100%;background:linear-gradient(90deg,var(--blue),var(--teal));border-radius:99px;transition:width .4s}
.notice{margin-top:11px;font-size:13px;color:#ffd28a;background:rgba(255,180,0,.1);
  border:1px solid rgba(255,180,0,.3);border-radius:10px;padding:9px 12px;line-height:1.5}
details.cites{margin-top:11px;border-top:1px dashed var(--line);padding-top:10px}
details.cites summary{cursor:pointer;font-weight:700;font-size:13px;color:var(--teal)}
.src,.chunk{font-size:13px;color:var(--muted);margin:7px 0;line-height:1.5;word-break:break-word}
.chunk{background:rgba(4,14,34,.6);border:1px solid var(--line);border-radius:11px;
  padding:11px 13px;color:var(--ink);white-space:pre-wrap}
.composer{padding:14px 24px 20px;border-top:1px solid var(--line);background:rgba(5,15,38,.5);backdrop-filter:blur(12px)}
.composer form{display:flex;gap:10px}
#q{flex:1;padding:15px 17px;border-radius:15px;font-size:16px;background:rgba(4,14,34,.85)}
#ask{border-radius:15px;padding:0 28px;font-size:16px}
.hint{font-size:12px;color:var(--muted);margin:9px 2px 0;line-height:1.5}
.menu-btn{display:none}
.msg.bot .md p{margin:0 0 9px}.msg.bot .md p:last-child{margin-bottom:0}
.msg.bot .md ul,.msg.bot .md ol{margin:6px 0 10px;padding-left:22px}
.msg.bot .md li{margin:3px 0}
.msg.bot .md code{background:rgba(255,255,255,.12);border-radius:5px;padding:1px 6px;font-size:13.5px}
.msg.bot .md pre{background:rgba(4,14,34,.8);border:1px solid var(--line);border-radius:11px;
  padding:12px;overflow-x:auto;white-space:pre-wrap}
.msg.bot .md h3,.msg.bot .md h4{margin:12px 0 6px;font-size:16px;color:var(--teal)}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:11px}
.actions button{background:rgba(255,255,255,.07);border:1px solid var(--line);color:var(--muted);
  border-radius:999px;padding:5px 12px;font-size:12.5px}
.actions button:hover{color:var(--ink);border-color:var(--teal)}
.followups{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:11px;margin-top:13px}
.gallery figure{margin:0;background:rgba(4,14,34,.6);border:1px solid var(--line);
  border-radius:12px;overflow:hidden}
.gallery img{width:100%;height:118px;object-fit:cover;display:block;background:#0a1c3d}
.gallery figcaption{font-size:11.5px;color:var(--muted);line-height:1.45;padding:8px 10px;word-break:break-word}
.msg.user img.preview{max-width:260px;width:100%;border-radius:12px;display:block;margin-bottom:8px}
.typing{display:inline-flex;gap:5px;align-items:center}
.typing i{width:8px;height:8px;border-radius:50%;background:var(--teal);animation:blink 1.1s infinite}
.typing i:nth-child(2){animation-delay:.18s}.typing i:nth-child(3){animation-delay:.36s}
@keyframes blink{0%,80%,100%{opacity:.25}40%{opacity:1}}
@media(max-width:900px){
  .app{grid-template-columns:1fr}
  .sidebar{position:fixed;inset:0 auto 0 0;width:min(88vw,350px);z-index:40;transform:translateX(-105%);
    transition:transform .25s;background:#071633;max-height:100dvh}
  .sidebar.open{transform:none;box-shadow:var(--shadow)}
  .menu-btn{display:inline-block}
  .chat{padding:16px}.topbar,.composer{padding-left:16px;padding-right:16px}
  .msg.user,.msg.bot{max-width:96%}
  .composer form{flex-direction:column}#ask{padding:14px}
}
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar" id="sidebar">
    <div class="logo">
      <div class="logo-mark" aria-hidden="true"></div>
      <div>
        <h1>DocuMind <span>AI</span></h1>
        <p>Bilingual EN/DE RAG assistant.<br>Grounded answers, citations, no guessing.</p>
      </div>
    </div>

    <section class="card" aria-label="Upload documents">
      <h2>Upload CV / PDF / Docs</h2>
      <div class="drop" id="drop" tabindex="0" role="button" aria-label="Upload a document">
        <strong>Drag &amp; drop your CV here</strong><br>
        or click to browse<br>
        <small>PDF · DOCX · TXT · MD · CSV · JSON · image (OCR) · max 10 MB</small>
      </div>
      <input type="file" id="file" hidden
        accept=".pdf,.docx,.txt,.md,.csv,.json,.jsonl,.png,.jpg,.jpeg,.webp">
      <div class="progress" id="progress"><div id="progress-fill"></div></div>
      <p class="status" id="upload-status" aria-live="polite"></p>
      <div id="docs"></div>
      <div class="row" style="margin-top:10px">
        <button class="btn ghost small" id="paste-toggle" type="button">Paste text instead</button>
        <button class="btn danger small" id="clear-docs" type="button">Clear my uploads</button>
      </div>
      <div id="paste-box" hidden>
        <label class="f" for="paste-name">Document name</label>
        <input type="text" id="paste-name" value="pasted-text.txt">
        <label class="f" for="paste-text">Text</label>
        <textarea id="paste-text" placeholder="Paste your CV or any text here…"></textarea>
        <div class="row" style="margin-top:9px">
          <button class="btn small" id="paste-add" type="button">Add pasted text</button>
        </div>
      </div>
      <p class="note">Privacy: uploads stay in server memory for your session only
        (auto-deleted after ~2 hours). They are never saved to disk.
        Scanned PDFs and images are OCRed <em>in your browser</em> — only the
        extracted text is sent.</p>
    </section>

    <section class="card" aria-label="CV guidance">
      <h2>CV Guidance</h2>
      <div class="quick">
        <button type="button" data-cv="summary" disabled>Summarise my CV</button>
        <button type="button" data-cv="skills" disabled>Skills in my CV</button>
        <button type="button" data-cv="improve" disabled>Improve my CV for Werkstudent roles</button>
      </div>
      <label class="f" for="jd">Job description (for matching)</label>
      <textarea id="jd" placeholder="Paste a job description here, then match it against your CV…"></textarea>
      <div class="row" style="margin-top:9px">
        <button class="btn small" id="match-jd" type="button" disabled>Match my CV to this job</button>
      </div>
      <p class="note">Upload your CV first. Guidance is grounded in your CV plus
        the built-in Werkstudent/CV documents — best with an AI key below.</p>
    </section>

    <section class="card" aria-label="AI settings">
      <h2>AI Settings · Bring Your Own Key</h2>
      <div class="row"><span class="pill off" id="ai-pill">Extractive mode (no key)</span></div>
      <label class="f" for="provider">Provider</label>
      <select id="provider">
        <option value="openai">OpenAI</option>
        <option value="nvidia">NVIDIA NIM</option>
        <option value="openrouter">OpenRouter</option>
        <option value="custom">Custom (OpenAI-compatible)</option>
      </select>
      <label class="f" for="base-url">Base URL</label>
      <input type="text" id="base-url" placeholder="https://api.openai.com/v1" autocomplete="off">
      <label class="f" for="model">Model</label>
      <input type="text" id="model" placeholder="gpt-4o-mini" autocomplete="off">
      <label class="f" for="api-key">API key</label>
      <input type="password" id="api-key" placeholder="sk-…" autocomplete="off">
      <div class="row" style="margin-top:12px">
        <button class="btn small" id="save-key" type="button">Save in browser</button>
        <button class="btn ghost small" id="test-key" type="button">Test connection</button>
        <button class="btn danger small" id="clear-key" type="button">Clear key</button>
      </div>
      <p class="status" id="key-status" aria-live="polite"></p>
      <p class="note">Your key is stored only in this browser (localStorage).
        It is sent to this server only so the server can call your provider
        for your question — it is never stored or logged on the server.
        Without a key, answers stay extractive and fully offline-capable.</p>
    </section>

    <section class="card">
      <details class="sources">
        <summary>Built-in sources</summary>
        <div class="src-list" id="src-list"></div>
      </details>
      <p class="note">Built-in documents about the world, Berlin/Germany life,
        world knowledge, Berlin/Germany life, jobs and careers. Not legal, tax or medical advice.</p>
    </section>
  </aside>

  <main class="main">
    <div class="topbar">
      <div class="row">
        <div>
          <h2>Ask your documents</h2>
          <p>English or German — ask about the world, Berlin life, science, history,
             jobs and careers, or upload your CV/document and ask about it.</p>
        </div>
        <button class="btn ghost small menu-btn" id="menu-btn" type="button">☰ Upload &amp; Settings</button>
      </div>
      <div class="chips" id="chips"></div>
      <div class="controls">
        <div>
          <label class="f" for="source">Source filter</label>
          <select id="source"><option value="">All sources (incl. my uploads)</option></select>
        </div>
        <div>
          <label class="f" for="topk">Top-k chunks</label>
          <select id="topk"><option>3</option><option selected>5</option><option>8</option></select>
        </div>
        <label class="toggle"><input type="checkbox" id="images" checked> Images</label>
        <label class="toggle"><input type="checkbox" id="debug"> Show retrieved chunks</label>
        <button class="btn ghost small" id="new-chat" type="button">＋ New chat</button>
      </div>
    </div>

    <div class="chat" id="chat" aria-live="polite">
      <div class="empty" id="empty">
        <strong>How can I guide you?</strong>
        Try an example above, upload your CV for personal guidance,
        or add your own AI key in Settings for fluent AI answers —
        always grounded in documents, with citations.
      </div>
    </div>

    <div class="composer">
      <form id="form">
        <input id="q" type="text" maxlength="2000" autocomplete="off"
          placeholder="Ask anything — world, Berlin, science, your CV…">
        <button class="btn" id="ask" type="submit">Ask</button>
      </form>
      <p class="hint">Enter to send · Answers cite their sources and abstain instead of guessing ·
        <span id="mode-hint">Extractive mode — add an AI key for AI answers.</span></p>
    </div>
  </main>
</div>
<script>
"use strict";
const $ = id => document.getElementById(id);
const chat = $("chat"), q = $("q"), form = $("form"), askBtn = $("ask");
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
/* ---------- session ---------- */
let sessionId = localStorage.getItem("documind_session");
if (!sessionId) {
  sessionId = "s-" + (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, "")
    : Math.random().toString(36).slice(2) + Date.now().toString(36));
  localStorage.setItem("documind_session", sessionId);
}
let uploads = [];
let lastUploadName = null;

/* ---------- AI settings (BYOK, browser-only storage) ---------- */
const PRESETS = {
  openai:     { base_url: "https://api.openai.com/v1",          model: "gpt-4o-mini" },
  nvidia:     { base_url: "https://integrate.api.nvidia.com/v1", model: "meta/llama-3.1-8b-instruct" },
  openrouter: { base_url: "https://openrouter.ai/api/v1",        model: "openai/gpt-4o-mini" },
  custom:     { base_url: "",                                    model: "" }
};
function loadSettings() {
  try { return JSON.parse(localStorage.getItem("documind_llm") || "null"); }
  catch (e) { return null; }
}
function currentSettings() {
  return {
    provider: $("provider").value,
    base_url: $("base-url").value.trim(),
    model: $("model").value.trim(),
    api_key: $("api-key").value.trim()
  };
}
function refreshAiPill() {
  const s = loadSettings();
  const pill = $("ai-pill");
  if (s && s.api_key) {
    pill.textContent = "AI mode ready · " + (s.model || "custom model");
    pill.classList.remove("off");
    $("mode-hint").textContent = "AI mode — answers use your key, grounded in documents.";
  } else {
    pill.textContent = "Extractive mode (no key)";
    pill.classList.add("off");
    $("mode-hint").textContent = "Extractive mode — add an AI key for AI answers.";
  }
}
(function initSettings() {
  const s = loadSettings();
  if (s) {
    $("provider").value = PRESETS[s.provider] ? s.provider : "custom";
    $("base-url").value = s.base_url || "";
    $("model").value = s.model || "";
    $("api-key").value = s.api_key || "";
  } else {
    $("base-url").value = PRESETS.openai.base_url;
    $("model").value = PRESETS.openai.model;
  }
  refreshAiPill();
})();
$("provider").addEventListener("change", () => {
  const p = PRESETS[$("provider").value];
  if (p) { $("base-url").value = p.base_url; $("model").value = p.model; }
});
function keyStatus(text, ok) {
  const n = $("key-status");
  n.textContent = text;
  n.className = "status" + (ok === true ? " ok" : ok === false ? " err" : "");
}
$("save-key").addEventListener("click", () => {
  const s = currentSettings();
  if (!s.api_key) { keyStatus("Enter an API key first, or stay in extractive mode.", false); return; }
  if (!s.base_url || !s.model) { keyStatus("Base URL and model are required.", false); return; }
  localStorage.setItem("documind_llm", JSON.stringify(s));
  refreshAiPill();
  keyStatus("Saved in this browser only. Use Test connection to verify.", true);
});
$("clear-key").addEventListener("click", () => {
  localStorage.removeItem("documind_llm");
  $("api-key").value = "";
  refreshAiPill();
  keyStatus("Key cleared from this browser. Extractive mode is active.", true);
});
$("test-key").addEventListener("click", async () => {
  const s = currentSettings();
  if (!s.api_key) { keyStatus("Enter an API key first.", false); return; }
  keyStatus("Testing connection…");
  try {
    const res = await fetch("/api/test-key", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ llm: s })
    });
    const data = await res.json();
    if (data.ok) {
      localStorage.setItem("documind_llm", JSON.stringify(s));
      refreshAiPill();
      keyStatus(data.message + " Saved in this browser.", true);
    } else {
      keyStatus(data.message || data.error || "Connection failed.", false);
    }
  } catch (e) {
    keyStatus("Could not reach the DocuMind server to test the key.", false);
  }
});

/* ---------- sources + uploads list ---------- */
async function refreshSources() {
  try {
    const res = await fetch("/api/sources?session_id=" + encodeURIComponent(sessionId));
    const data = await res.json();
    uploads = data.uploads || [];
    const list = $("src-list");
    list.replaceChildren();
    (data.sources || []).forEach(s => {
      const row = el("div");
      row.appendChild(el("span", "", s.source));
      row.appendChild(el("small", "", s.kind + " · " + s.chunks));
      list.appendChild(row);
    });
    const sel = $("source");
    const keep = sel.value;
    sel.replaceChildren();
    const all = el("option", "", "All sources (incl. my uploads)"); all.value = "";
    sel.appendChild(all);
    if (uploads.length) {
      const mine = el("option", "", "★ My uploads only"); mine.value = "__uploads__";
      sel.appendChild(mine);
      uploads.forEach(d => {
        const o = el("option", "", "★ " + d.source); o.value = d.source;
        sel.appendChild(o);
      });
    }
    (data.sources || []).forEach(s => {
      const o = el("option", "", s.source + " (" + s.kind + ")");
      o.value = s.source;
      sel.appendChild(o);
    });
    sel.value = [...sel.options].some(o => o.value === keep) ? keep : "";
    renderDocs();
    refreshCvButtons();
  } catch (e) { /* server briefly unavailable; UI still usable */ }
}
function renderDocs() {
  const box = $("docs");
  box.replaceChildren();
  uploads.forEach(d => {
    const row = el("div", "doc");
    row.appendChild(el("span", "", "★ " + d.source));
    row.appendChild(el("small", "", d.chunks + " chunks"));
    box.appendChild(row);
  });
}
function refreshCvButtons() {
  const has = uploads.length > 0;
  document.querySelectorAll("[data-cv]").forEach(b => { b.disabled = !has; });
  $("match-jd").disabled = !has;
}

/* ---------- upload + OCR ---------- */
function uploadStatus(text, ok) {
  const n = $("upload-status");
  n.textContent = text;
  n.className = "status" + (ok === true ? " ok" : ok === false ? " err" : "");
}
function setProgress(pct) {
  const bar = $("progress");
  if (pct === null) { bar.style.display = "none"; return; }
  bar.style.display = "block";
  $("progress-fill").style.width = Math.max(0, Math.min(100, pct)) + "%";
}
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(new Error("Could not read that file."));
    reader.readAsDataURL(file);
  });
}
async function postUpload(payload) {
  const res = await fetch("/api/upload", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(Object.assign({ session_id: sessionId }, payload))
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Upload failed.");
  return data;
}
async function uploadText(filename, text) {
  const data = await postUpload({ filename: filename, text: text });
  uploads = data.uploads || uploads;
  lastUploadName = filename;
  uploadStatus(data.message, true);
  await refreshSources();
  return data;
}
const scriptCache = {};
function loadScript(src) {
  if (!scriptCache[src]) {
    scriptCache[src] = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(new Error("Could not load " + src));
      document.head.appendChild(s);
    });
  }
  return scriptCache[src];
}
async function ocrImage(image, label) {
  uploadStatus("Loading OCR engine (Tesseract.js, English + German)… first use downloads it.");
  await loadScript("https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js");
  const worker = await Tesseract.createWorker("eng+deu", 1, {
    logger: m => {
      if (m.status === "recognizing text") {
        setProgress(Math.round(m.progress * 100));
        uploadStatus("OCR " + label + "… " + Math.round(m.progress * 100) + "%");
      }
    }
  });
  try {
    const result = await worker.recognize(image);
    return (result.data.text || "").trim();
  } finally {
    await worker.terminate();
    setProgress(null);
  }
}
async function ocrPdf(file) {
  uploadStatus("Scanned PDF detected. Rendering pages in your browser for OCR…");
  await loadScript("https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js");
  pdfjsLib.GlobalWorkerOptions.workerSrc =
    "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js";
  const buffer = await file.arrayBuffer();
  const pdf = await pdfjsLib.getDocument({ data: buffer }).promise;
  const pages = Math.min(pdf.numPages, 5);
  let text = "";
  for (let p = 1; p <= pages; p++) {
    const page = await pdf.getPage(p);
    const viewport = page.getViewport({ scale: 2 });
    const canvas = document.createElement("canvas");
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    await page.render({ canvasContext: canvas.getContext("2d"), viewport: viewport }).promise;
    const pageText = await ocrImage(canvas, "page " + p + "/" + pages);
    if (pageText) text += pageText + "\n\n";
  }
  if (pdf.numPages > pages) {
    uploadStatus("OCR done for first " + pages + " pages (of " + pdf.numPages + ").", true);
  }
  return text.trim();
}
const IMAGE_RE = /\.(png|jpe?g|webp|gif|bmp|tiff?)$/i;
async function handleFile(file) {
  if (!file) return;
  if (file.size > 10 * 1024 * 1024) {
    uploadStatus("File is too large (max 10 MB).", false);
    return;
  }
  try {
    if (IMAGE_RE.test(file.name)) {
      addUserImage(file);
      const text = await ocrImage(file, file.name);
      if (!text) throw new Error("OCR found no text in that image. Try a clearer image, paste the text, or use an AI vision model key.");
      await uploadText(file.name.replace(/\.[^.]+$/, "") + "-ocr.txt", text);
      return;
    }
    uploadStatus("Uploading " + file.name + "…");
    const data = await postUpload({
      filename: file.name,
      content_base64: await fileToBase64(file)
    });
    if (data.needs_ocr) {
      if (/\.pdf$/i.test(file.name)) {
        const text = await ocrPdf(file);
        if (!text) throw new Error("OCR found no text in that PDF. Try uploading a page image/screenshot, paste the text, or use an AI vision model key.");
        await uploadText(file.name, text);
      } else {
        throw new Error(data.message || "This file needs OCR in the browser.");
      }
      return;
    }
    uploads = data.uploads || uploads;
    lastUploadName = file.name;
    uploadStatus(data.message, true);
    await refreshSources();
  } catch (err) {
    setProgress(null);
    uploadStatus(
      (err && err.message ? err.message : "Upload failed.") +
      " If OCR could not load (offline/CDN blocked), paste the text instead or add an AI key and paste your CV text.",
      false
    );
  }
}
const drop = $("drop"), fileInput = $("file");
drop.addEventListener("click", () => fileInput.click());
drop.addEventListener("keydown", e => {
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
});
fileInput.addEventListener("change", () => {
  handleFile(fileInput.files[0]);
  fileInput.value = "";
});
["dragenter", "dragover"].forEach(ev =>
  drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach(ev =>
  drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", e => handleFile(e.dataTransfer.files[0]));
$("paste-toggle").addEventListener("click", () => {
  $("paste-box").hidden = !$("paste-box").hidden;
});
$("paste-add").addEventListener("click", async () => {
  const text = $("paste-text").value.trim();
  if (!text) { uploadStatus("Paste some text first.", false); return; }
  try {
    await uploadText($("paste-name").value.trim() || "pasted-text.txt", text);
    $("paste-text").value = "";
  } catch (err) {
    uploadStatus(err.message || "Could not add that text.", false);
  }
});
$("clear-docs").addEventListener("click", async () => {
  try {
    await fetch("/api/session/clear", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId })
    });
    uploads = [];
    lastUploadName = null;
    uploadStatus("Your uploads were cleared from server memory.", true);
    await refreshSources();
  } catch (e) {
    uploadStatus("Could not clear uploads. Is the server running?", false);
  }
});

/* ---------- chat ---------- */
const EXAMPLES = [
  "What is the capital of France and when was the Eiffel Tower built?",
  "Wie funktioniert der Nahverkehr in Berlin mit U-Bahn und S-Bahn?",
  "How many hours per week can a Werkstudent work during the semester?",
  "Explain how photosynthesis and the water cycle work",
  "What does Bewerbung mean in English?",
  "Welche Skills braucht ein Working Student Data Analyst?",
  "Show me pictures of Berlin and the Brandenburg Gate"
];
const chips = $("chips");
EXAMPLES.forEach(t => {
  const b = el("button", "chip", t);
  b.type = "button";
  b.addEventListener("click", () => ask(t));
  chips.appendChild(b);
});
/* ---------- chat: markdown, history, streaming ---------- */
let history = [];
try { history = JSON.parse(localStorage.getItem("documind_chat") || "[]"); } catch (e) { history = []; }
let lastQuestion = null;
function saveHistory() {
  localStorage.setItem("documind_chat", JSON.stringify(history.slice(-30)));
}
function scrollChat() { chat.scrollTop = chat.scrollHeight; }
function addUser(t) {
  const empty = $("empty");
  if (empty) empty.remove();
  chat.appendChild(el("div", "msg user", t));
  scrollChat();
}
function addUserImage(file) {
  const empty = $("empty");
  if (empty) empty.remove();
  const box = el("div", "msg user");
  const img = document.createElement("img");
  img.className = "preview";
  img.alt = file.name;
  img.src = URL.createObjectURL(file);
  box.appendChild(img);
  box.appendChild(el("div", "", "Uploaded image: " + file.name + " (OCR in your browser)"));
  chat.appendChild(box);
  scrollChat();
}
/* Safe markdown subset: HTML is never injected; nodes are built with
   textContent, links only allow http(s). */
function renderInline(parent, text) {
  const re = /(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`\n]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
    const tok = m[0];
    if (tok.startsWith("**")) parent.appendChild(el("strong", "", tok.slice(2, -2)));
    else if (tok.startsWith("`")) parent.appendChild(el("code", "", tok.slice(1, -1)));
    else if (tok.startsWith("[")) {
      const close = tok.indexOf("](");
      const a = el("a", "", tok.slice(1, close));
      a.href = tok.slice(close + 2, -1);
      a.target = "_blank"; a.rel = "noopener noreferrer";
      parent.appendChild(a);
    } else parent.appendChild(el("em", "", tok.slice(1, -1)));
    last = m.index + tok.length;
  }
  if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
}
function renderMarkdown(container, text) {
  container.replaceChildren();
  container.classList.add("md");
  const lines = String(text || "").split("\n");
  let list = null, inCode = false, codeBuf = [];
  const flushList = () => { list = null; };
  lines.forEach(line => {
    if (line.trim().startsWith("```")) {
      if (inCode) {
        const pre = el("pre", "", codeBuf.join("\n"));
        container.appendChild(pre);
        codeBuf = []; inCode = false;
      } else { inCode = true; flushList(); }
      return;
    }
    if (inCode) { codeBuf.push(line); return; }
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (heading) {
      flushList();
      const h = el(heading[1].length <= 2 ? "h3" : "h4");
      renderInline(h, heading[2]);
      container.appendChild(h);
    } else if (bullet || numbered) {
      const tag = bullet ? "ul" : "ol";
      if (!list || list.tagName !== tag.toUpperCase()) {
        list = el(tag);
        container.appendChild(list);
      }
      const li = el("li");
      renderInline(li, (bullet || numbered)[1]);
      list.appendChild(li);
    } else if (line.trim()) {
      flushList();
      const para = el("p");
      renderInline(para, line.trim());
      container.appendChild(para);
    } else flushList();
  });
  if (inCode && codeBuf.length) container.appendChild(el("pre", "", codeBuf.join("\n")));
}
function modeLabel(data) {
  if (data.abstained) return ["abstained", "Abstained"];
  if (data.mode === "llm") return ["ai", "AI"];
  if (data.mode === "error") return ["error", "Error"];
  return ["extractive", "Extractive"];
}
function addGallery(box, images) {
  if (!images || !images.length) return;
  const gallery = el("div", "gallery");
  images.forEach(im => {
    const fig = el("figure");
    const link = el("a");
    link.href = im.source_page || im.image;
    link.target = "_blank"; link.rel = "noopener noreferrer";
    const img = document.createElement("img");
    img.src = im.thumbnail;
    img.alt = im.title || "Retrieved image";
    img.loading = "lazy";
    link.appendChild(img);
    fig.appendChild(link);
    const cap = el("figcaption");
    cap.appendChild(el("strong", "", im.title || "Image"));
    const credit = [im.attribution, im.license, im.provider].filter(Boolean).join(" · ");
    if (credit) cap.appendChild(el("div", "", credit));
    if (im.source_page) {
      const src = el("a", "", "Source");
      src.href = im.source_page;
      src.target = "_blank"; src.rel = "noopener noreferrer";
      cap.appendChild(src);
    }
    fig.appendChild(cap);
    gallery.appendChild(fig);
  });
  box.appendChild(gallery);
}
function finalizeBot(box, bodyEl, data, question) {
  renderMarkdown(bodyEl, data.answer);
  if (data.llm_error) box.appendChild(el("div", "notice", data.llm_error));
  const meta = el("div", "meta");
  const [cls, label] = modeLabel(data);
  meta.appendChild(el("span", "badge " + cls, label));
  const pct = Math.round((data.confidence || 0) * 100);
  meta.appendChild(el("span", "", "Confidence " + pct + "%"));
  const meter = el("div", "meter"), fill = el("div");
  fill.style.width = pct + "%";
  meter.appendChild(fill);
  meta.appendChild(meter);
  box.appendChild(meta);
  addGallery(box, data.images);
  if (data.citations && data.citations.length) {
    const det = el("details", "cites");
    det.open = true;
    det.appendChild(el("summary", "", "Sources (" + data.citations.length + ")"));
    data.citations.forEach(c => {
      let label2 = "[" + c.number + "] " + c.source + (c.heading ? " — " + c.heading : "");
      if (c.row_id !== null && c.row_id !== undefined) label2 += " (row " + c.row_id + ")";
      det.appendChild(el("div", "src", label2));
    });
    box.appendChild(det);
  }
  if ($("debug").checked && data.chunks && data.chunks.length) {
    const det = el("details", "cites");
    det.appendChild(el("summary", "", "Retrieved chunks (" + data.chunks.length + ")"));
    data.chunks.forEach((c, i) => {
      const d = el("div", "chunk");
      d.appendChild(el("strong", "", "#" + (i + 1) + " " + c.source + " — " + c.heading + " · score " + c.score));
      d.appendChild(el("div", "", c.text));
      d.appendChild(el("div", "src", "matched: " + (c.matched_terms || []).join(", ")));
      det.appendChild(d);
    });
    box.appendChild(det);
  }
  const actions = el("div", "actions");
  const copyBtn = el("button", "", "Copy answer");
  copyBtn.type = "button";
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.answer_full || data.answer);
      copyBtn.textContent = "Copied ✓";
      setTimeout(() => { copyBtn.textContent = "Copy answer"; }, 1600);
    } catch (e) { copyBtn.textContent = "Copy failed"; }
  });
  actions.appendChild(copyBtn);
  if (question) {
    const regen = el("button", "", "Regenerate");
    regen.type = "button";
    regen.addEventListener("click", () => ask(question, undefined, true));
    actions.appendChild(regen);
  }
  box.appendChild(actions);
  if (!data.abstained && data.mode !== "error") {
    const follow = el("div", "followups");
    ["Tell me more about this", "Explain it simply", "Auf Deutsch bitte"].forEach(t => {
      const chip = el("button", "chip", t);
      chip.type = "button";
      chip.addEventListener("click", () => ask(t));
      follow.appendChild(chip);
    });
    box.appendChild(follow);
  }
  scrollChat();
}
function addBot(data, question) {
  const box = el("div", "msg bot");
  const bodyEl = el("div");
  box.appendChild(bodyEl);
  chat.appendChild(box);
  finalizeBot(box, bodyEl, data, question);
}
async function ask(question, sourceOverride, isRegenerate) {
  question = (question || "").trim();
  if (!question) return;
  if (!isRegenerate) addUser(question);
  lastQuestion = question;
  askBtn.disabled = true;
  askBtn.textContent = "Thinking…";
  const box = el("div", "msg bot");
  const bodyEl = el("div");
  const typing = el("span", "typing");
  typing.appendChild(el("i")); typing.appendChild(el("i")); typing.appendChild(el("i"));
  bodyEl.appendChild(typing);
  box.appendChild(bodyEl);
  chat.appendChild(box);
  scrollChat();
  const settings = loadSettings();
  const payload = {
    question: question,
    top_k: parseInt($("topk").value, 10),
    source: sourceOverride !== undefined ? sourceOverride : ($("source").value || null),
    session_id: sessionId,
    history: history.slice(-12),
    images: $("images").checked ? undefined : false
  };
  if (payload.images === undefined) delete payload.images;
  if (settings && settings.api_key) payload.llm = settings;
  let streamedText = "";
  let finalData = null;
  try {
    const res = await fetch("/api/ask/stream", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok || !res.body) throw new Error("stream unavailable");
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf("\n\n")) >= 0) {
        const block = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        let event = "message", dataText = "";
        block.split("\n").forEach(line => {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          if (line.startsWith("data:")) dataText += line.slice(5).trim();
        });
        if (!dataText) continue;
        const data = JSON.parse(dataText);
        if (event === "delta") {
          streamedText += data.text || "";
          renderMarkdown(bodyEl, streamedText);
          scrollChat();
        } else if (event === "done") {
          finalData = data;
        } else if (event === "error") {
          finalData = { answer: data.error || "Something went wrong.", confidence: 0,
                        abstained: true, mode: "error", citations: [], chunks: [], images: [] };
        }
      }
    }
    if (!finalData) throw new Error("stream ended early");
  } catch (err) {
    if (!streamedText) {
      try {
        const res = await fetch("/api/ask", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        finalData = res.ok ? data : {
          answer: data.error || "Something went wrong.", confidence: 0,
          abstained: true, mode: "error", citations: [], chunks: [], images: []
        };
      } catch (e2) {
        finalData = {
          answer: "Could not reach the DocuMind server. Is it still running?",
          confidence: 0, abstained: true, mode: "error",
          citations: [], chunks: [], images: []
        };
      }
    } else {
      finalData = {
        answer: streamedText, confidence: 0, abstained: false,
        mode: "extractive", citations: [], chunks: [], images: []
      };
    }
  }
  finalizeBot(box, bodyEl, finalData, question);
  if (!isRegenerate) {
    history.push({ role: "user", content: question });
    history.push({ role: "assistant", content: finalData.answer || "" });
    saveHistory();
  }
  askBtn.disabled = false;
  askBtn.textContent = "Ask";
}
form.addEventListener("submit", e => {
  e.preventDefault();
  const question = q.value.trim();
  if (!question) return;
  q.value = "";
  ask(question);
});
$("new-chat").addEventListener("click", () => {
  history = [];
  saveHistory();
  chat.replaceChildren();
  const empty = el("div", "empty");
  empty.id = "empty";
  empty.appendChild(el("strong", "", "How can I guide you?"));
  empty.appendChild(document.createTextNode(
    "Ask about the world, Berlin life, jobs — or upload your CV for personal guidance."));
  chat.appendChild(empty);
  q.focus();
});
(function restoreHistory() {
  if (!history.length) return;
  const empty = $("empty");
  if (empty) empty.remove();
  history.forEach(turn => {
    if (turn.role === "user") {
      chat.appendChild(el("div", "msg user", turn.content));
    } else {
      const box = el("div", "msg bot");
      const bodyEl = el("div");
      renderMarkdown(bodyEl, turn.content);
      box.appendChild(bodyEl);
      chat.appendChild(box);
    }
  });
  scrollChat();
})();

/* ---------- CV guidance quick actions ---------- */
const CV_QUESTIONS = {
  summary: {
    q: "Summarise my CV: education, work experience, skills, projects and languages in my uploaded CV resume.",
    source: "__uploads__"
  },
  skills: {
    q: "Which skills, tools, programming languages and technologies are listed in my uploaded CV resume?",
    source: "__uploads__"
  },
  improve: {
    q: "How can I improve my CV for Werkstudent working student roles in Berlin? Compare my uploaded CV skills and experience with CV keywords and application guidance.",
    source: null
  }
};
document.querySelectorAll("[data-cv]").forEach(btn => {
  btn.addEventListener("click", () => {
    const item = CV_QUESTIONS[btn.dataset.cv];
    if (item) ask(item.q, item.source);
  });
});
$("match-jd").addEventListener("click", async () => {
  const jd = $("jd").value.trim();
  if (!jd) { uploadStatus("Paste a job description first.", false); return; }
  try {
    await uploadText("job-description.txt", jd);
    ask(
      "Match my CV to this job description: which required skills and experience match, " +
      "which requirements are missing or weak, and what should I improve or highlight?",
      null
    );
  } catch (err) {
    uploadStatus(err.message || "Could not add the job description.", false);
  }
});

/* ---------- mobile sidebar ---------- */
$("menu-btn").addEventListener("click", () => $("sidebar").classList.toggle("open"));
chat.addEventListener("click", () => $("sidebar").classList.remove("open"));

refreshSources();
q.focus();
</script>
</body>
</html>
"""
