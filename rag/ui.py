"""Embedded single-page app UI for DocuMind AI (Documind-1B).

v4 reference design: dark charcoal/purple ChatGPT-style layout with
sidebar search, prompt templates, discover topics, settings and a
profile footer; intent routing is automatic (greetings chat back,
sources are picked from the message, general questions use labelled
AI general answers). Layout: sidebar with chats/documents, an empty
state with suggestion cards, and a bottom composer whose bottom row
holds the attach button, the model chooser pill (Auto / Documind-1B /
CodeMind-1B; 2B/3B shown as coming soon) and an Auto switch. No build step and no external assets for the core UI, so
it works offline. The only CDN use is lazy: Tesseract.js (OCR,
eng+deu) and pdf.js (rendering scanned PDF pages for OCR) load on
demand when a user uploads an image or a scanned PDF.

Honesty note: "Documind-1B" is the product name of our retrieval +
server AI engine, not a claim about parameter count; the UI says so.

All user/document text is rendered through ``textContent`` and a safe
markdown subset that builds DOM nodes -- user text is never injected
as HTML. No API key is asked for, accepted or stored in the browser;
AI generation is configured by the operator via server environment
variables only, and ask payloads carry ``model: "documind-1b"``.
"""

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DocuMind AI — Documind-1B bilingual document assistant</title>
<meta name="description" content="Ask in English or German. Upload your CV or PDF and get grounded guidance with citations. AI answers are configured on the server; no key is asked in the browser.">
<style>
:root{
  --bg:#17171f;--bg2:#1e1e28;--panel:rgba(42,42,56,.85);--panel2:rgba(52,52,70,.6);
  --line:rgba(180,170,220,.16);--ink:#f2f0fa;--muted:#a7a3bd;--teal:#b79cff;
  --blue:#8b5cf6;--blue2:#7c3aed;--amber:#ffb400;--red:#ff7a7a;--radius:16px;
  --shadow:0 18px 50px rgba(0,0,0,.5);--composer:#262633;--purple:#8b5cf6;
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  color:var(--ink);background:
  radial-gradient(900px 500px at 85% -10%,rgba(139,92,246,.22),transparent 60%),
  radial-gradient(800px 520px at -10% 110%,rgba(90,50,200,.26),transparent 60%),
  linear-gradient(150deg,var(--bg),var(--bg2) 60%,#23232f)}
a{color:var(--teal)}
button{font:inherit;cursor:pointer;color:inherit;background:none;border:0}
input,select,textarea{font:inherit;color:var(--ink)}
:focus-visible{outline:2px solid var(--teal);outline-offset:2px;border-radius:6px}
[hidden]{display:none!important}
.app{display:grid;grid-template-columns:302px 1fr;height:100dvh}
/* ---------- sidebar ---------- */
.sidebar{padding:18px 14px 22px;border-right:1px solid var(--line);
  background:rgba(24,24,33,.92);backdrop-filter:blur(14px);
  display:flex;flex-direction:column;gap:18px;overflow-y:auto}
.logo{display:flex;gap:11px;align-items:center;padding:2px 4px}
.logo-mark{width:44px;height:44px;border-radius:12px;flex:0 0 auto;position:relative;
  background:linear-gradient(140deg,#7c3aed,#a855f7);box-shadow:var(--shadow)}
.logo-mark::before{content:"";position:absolute;left:13px;top:9px;width:17px;height:22px;
  background:#fff;border-radius:3px;box-shadow:inset 0 -12px 0 -7px #0a4d8f}
.logo-mark::after{content:"";position:absolute;right:7px;bottom:7px;width:13px;height:13px;
  border:3.5px solid var(--teal);border-radius:50%;background:radial-gradient(circle at center,var(--amber) 0 3.5px,transparent 4.5px)}
.logo h1{font-size:21px;margin:0;letter-spacing:.2px}
.logo h1 span{color:var(--teal)}
.logo p{margin:2px 0 0;color:var(--muted);font-size:12px;line-height:1.35}
.btn{background:linear-gradient(120deg,var(--blue2),var(--blue));color:#fff;border:0;
  border-radius:11px;padding:10px 16px;font-weight:700;font-size:14px}
.btn:disabled{opacity:.45;cursor:not-allowed}
.btn.ghost{background:rgba(255,255,255,.07);border:1px solid var(--line);color:var(--ink);font-weight:600}
.btn.small{padding:7px 12px;font-size:13px;border-radius:9px}
.btn.danger{background:rgba(255,90,90,.13);border:1px solid rgba(255,122,122,.4);color:#ffb3b3}
#new-chat{width:100%;text-align:left;display:flex;justify-content:space-between;align-items:center}
#new-chat small{font-weight:500;opacity:.85;font-size:12px}
.side-section h2{font-size:12px;text-transform:uppercase;letter-spacing:.09em;color:var(--teal);margin:0 4px 4px}
.helper{font-size:12px;color:var(--muted);line-height:1.5;margin:0 4px 9px}
.chat-list{display:flex;flex-direction:column;gap:3px}
.chat-row{display:flex;align-items:center;gap:4px;border-radius:10px;padding:2px 2px 2px 10px}
.chat-row:hover{background:rgba(255,255,255,.06)}
.chat-row.active{background:rgba(45,220,190,.13);box-shadow:inset 0 0 0 1px rgba(45,220,190,.3)}
.chat-open{flex:1;text-align:left;font-size:13.5px;padding:7px 2px;white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis;min-width:0}
.chat-del{flex:0 0 auto;width:28px;height:28px;border-radius:8px;color:var(--muted);font-size:15px;line-height:1}
.chat-del:hover{color:#ffb3b3;background:rgba(255,90,90,.14)}
.doc{display:flex;justify-content:space-between;gap:8px;padding:8px 10px;border:1px solid var(--line);
  border-radius:10px;background:var(--panel2);font-size:13px;margin-top:7px;word-break:break-word}
.doc small{color:var(--muted);white-space:nowrap}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.status{font-size:13px;line-height:1.5;color:var(--muted);white-space:pre-wrap;word-break:break-word;margin:8px 4px 0}
.status:empty{margin:0}
.status.ok{color:#7df0d4}.status.err{color:var(--red)}
.quick{display:grid;grid-template-columns:1fr;gap:7px}
.quick button{text-align:left;background:var(--panel2);border:1px solid var(--line);color:var(--ink);
  border-radius:11px;padding:9px 12px;font-size:13.5px;line-height:1.4}
.quick button small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
.quick button:hover:not(:disabled){border-color:var(--teal)}
.quick button:disabled{opacity:.45;cursor:not-allowed}
label.f{display:block;font-size:12px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.05em;margin:12px 4px 5px}
select,input[type=text],textarea{width:100%;background:rgba(4,14,34,.75);
  border:1px solid var(--line);border-radius:10px;padding:10px 12px;font-size:14px}
textarea{resize:vertical;min-height:70px;line-height:1.45}
details.sources summary{cursor:pointer;font-size:13px;font-weight:700;color:var(--ink);
  list-style:none;padding:4px}
details.sources summary::-webkit-details-marker{display:none}
details.sources summary small{display:block;color:var(--muted);font-weight:500;font-size:12px;margin-top:2px}
.src-list{margin-top:8px;display:flex;flex-direction:column;gap:5px;font-size:12.5px;color:var(--muted);padding:0 4px}
.src-list div{display:flex;justify-content:space-between;gap:8px;word-break:break-word}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 11px;
  font-size:12px;font-weight:700;background:rgba(45,220,190,.14);color:#7df0d4;border:1px solid rgba(45,220,190,.35)}
.pill.off{background:rgba(255,255,255,.07);color:var(--muted);border-color:var(--line)}
.pill .dot{width:8px;height:8px;border-radius:50%;background:currentColor;flex:0 0 auto}
.footnote{font-size:11.5px;color:var(--muted);line-height:1.55;margin:auto 4px 0;padding-top:8px;
  border-top:1px dashed var(--line)}
.toggle-line{display:flex;gap:8px;align-items:flex-start;font-size:13.5px;margin:10px 4px 0;cursor:pointer}
.toggle-line small{display:block;color:var(--muted);font-size:12px;line-height:1.45}
.toggle-line input{margin-top:3px;accent-color:var(--teal);width:16px;height:16px;flex:0 0 auto}
/* ---------- main / top bar ---------- */
.main{display:flex;flex-direction:column;min-width:0;height:100dvh}
.topbar{display:flex;align-items:center;gap:12px;padding:12px 20px;border-bottom:1px solid var(--line);
  background:rgba(24,24,33,.65);backdrop-filter:blur(12px);position:relative;z-index:30}
.menu-btn{display:none;width:40px;height:40px;border-radius:10px;border:1px solid var(--line);
  background:rgba(255,255,255,.06);font-size:18px;flex:0 0 auto}
.topbar .spacer{flex:1}
.menu{position:absolute;top:calc(100% + 8px);left:0;width:min(340px,88vw);z-index:60;
  background:#262633;border:1px solid var(--line);border-radius:15px;box-shadow:var(--shadow);padding:7px}
.menu-item{display:flex;gap:11px;align-items:flex-start;width:100%;text-align:left;
  padding:11px 12px;border-radius:11px;font-size:14px;line-height:1.35}
.menu-item:hover:not(.disabled){background:rgba(255,255,255,.07)}
.menu-item .mi-icon{flex:0 0 auto;width:34px;height:34px;border-radius:9px;display:grid;place-items:center;
  background:rgba(45,220,190,.13);color:var(--teal)}
.menu-item .mi-title{font-weight:700;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.menu-item .mi-sub{display:block;color:var(--muted);font-size:12.5px;margin-top:2px;font-weight:400}
.menu-item.disabled{opacity:.52;cursor:not-allowed}
.menu-item .check{margin-left:auto;color:var(--teal);font-weight:800;flex:0 0 auto}
.badge-soon{font-size:10.5px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;
  background:rgba(255,180,0,.16);color:#ffd28a;border:1px solid rgba(255,180,0,.4);
  border-radius:999px;padding:2px 8px}
.menu-foot{font-size:11.5px;color:var(--muted);line-height:1.5;padding:9px 12px 6px;
  border-top:1px dashed var(--line);margin-top:5px}
/* ---------- chat ---------- */
.chat{flex:1;overflow-y:auto;padding:26px 20px 18px;display:flex;flex-direction:column;gap:20px}
.chat-inner{width:100%;max-width:820px;margin:0 auto;display:flex;flex-direction:column;gap:20px}
.empty{text-align:center;margin:4vh auto 0;max-width:760px;width:100%}
.empty .logo-mark{width:58px;height:58px;border-radius:16px;margin:0 auto 16px}
.empty h2{font-size:30px;margin:0 0 8px;font-weight:750}
.empty>p{color:var(--muted);line-height:1.6;margin:0 auto 24px;max-width:560px;font-size:15px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:11px;text-align:left}
.card-btn{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px 15px;
  text-align:left;line-height:1.4;backdrop-filter:blur(10px);transition:border-color .15s,transform .15s}
.card-btn:hover{border-color:var(--teal);transform:translateY(-1px)}
.card-btn .ci{width:36px;height:36px;border-radius:10px;display:grid;place-items:center;
  background:rgba(45,220,190,.13);color:var(--teal);margin-bottom:11px}
.card-btn strong{display:block;font-size:14.5px;margin-bottom:3px}
.card-btn small{color:var(--muted);font-size:12.5px;line-height:1.45;display:block}
.chips-label{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);
  margin:26px 0 10px;font-weight:700}
.chips{display:flex;flex-wrap:wrap;gap:8px;justify-content:center}
.chip{border:1px solid var(--line);background:rgba(255,255,255,.06);color:var(--ink);
  border-radius:999px;padding:7px 13px;font-size:13px;text-align:left}
.chip:hover{border-color:var(--teal)}
.msg{line-height:1.65;word-wrap:break-word;font-size:15.5px}
.msg.user{align-self:flex-end;background:linear-gradient(120deg,#7c3aed,#a855f7);
  color:#fff;max-width:80%;border-radius:20px;border-bottom-right-radius:7px;
  padding:12px 17px;box-shadow:var(--shadow);white-space:pre-wrap}
.msg.bot{align-self:stretch;display:flex;gap:13px}
.msg.bot .avatar{flex:0 0 auto;width:34px;height:34px;border-radius:10px;position:relative;margin-top:2px;
  background:linear-gradient(140deg,#7c3aed,#a855f7)}
.msg.bot .avatar::before{content:"";position:absolute;left:10px;top:7px;width:13px;height:17px;
  background:#fff;border-radius:2px;box-shadow:inset 0 -9px 0 -5px #0a4d8f}
.msg.bot .avatar::after{content:"";position:absolute;right:5px;bottom:5px;width:10px;height:10px;
  border:3px solid var(--teal);border-radius:50%}
.msg.bot .bot-col{flex:1;min-width:0}
.msg.bot .bot-name{font-size:12.5px;font-weight:750;color:var(--muted);margin-bottom:5px}
.msg.bot .md p{margin:0 0 9px}.msg.bot .md p:last-child{margin-bottom:0}
.msg.bot .md ul,.msg.bot .md ol{margin:6px 0 10px;padding-left:22px}
.msg.bot .md li{margin:3px 0}
.msg.bot .md code{background:rgba(255,255,255,.12);border-radius:5px;padding:1px 6px;font-size:13.5px}
.msg.bot .md pre{background:rgba(4,14,34,.8);border:1px solid var(--line);border-radius:11px;
  padding:12px;overflow-x:auto;white-space:pre-wrap}
.msg.bot .md h3,.msg.bot .md h4{margin:12px 0 6px;font-size:16px;color:var(--teal)}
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
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:11px}
.actions button{background:rgba(255,255,255,.07);border:1px solid var(--line);color:var(--muted);
  border-radius:999px;padding:5px 13px;font-size:12.5px}
.actions button:hover{color:var(--ink);border-color:var(--teal)}
.followups{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:11px;margin-top:13px}
.gallery figure{margin:0;background:rgba(4,14,34,.6);border:1px solid var(--line);
  border-radius:12px;overflow:hidden}
.gallery img{width:100%;height:118px;object-fit:cover;display:block;background:#0a1c3d}
.gallery figcaption{font-size:11.5px;color:var(--muted);line-height:1.45;padding:8px 10px;word-break:break-word}
.msg.user img.preview{max-width:260px;width:100%;border-radius:12px;display:block;margin-bottom:8px}
.typing{display:inline-flex;gap:5px;align-items:center;padding:6px 0}
.typing i{width:8px;height:8px;border-radius:50%;background:var(--teal);animation:blink 1.1s infinite}
.typing i:nth-child(2){animation-delay:.18s}.typing i:nth-child(3){animation-delay:.36s}
@keyframes blink{0%,80%,100%{opacity:.25}40%{opacity:1}}
/* ---------- composer ---------- */
.composer{padding:8px 20px 14px;background:linear-gradient(transparent,rgba(23,23,31,.8) 30%)}
.composer-inner{max-width:820px;margin:0 auto;position:relative}
.progress{height:8px;background:rgba(255,255,255,.1);border-radius:99px;overflow:hidden;display:none;margin:0 2px 8px}
.progress>div{height:100%;width:0;background:linear-gradient(90deg,var(--blue),var(--teal));transition:width .25s}
#composer-status{margin:0 4px 8px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:0 2px 9px;font-size:13px}
.toolbar .tool{display:inline-flex;align-items:center;gap:8px;color:var(--muted)}
.toolbar .tool>span{font-weight:700;color:var(--ink)}
.toolbar select{width:auto;max-width:250px;padding:6px 9px;font-size:13px;border-radius:9px}
.switch{position:relative;width:42px;height:24px;flex:0 0 auto}
.switch input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
.switch .track{position:absolute;inset:0;border-radius:999px;background:rgba(255,255,255,.16);
  border:1px solid var(--line);transition:.15s;pointer-events:none}
.switch .track::after{content:"";position:absolute;left:3px;top:3px;width:16px;height:16px;
  border-radius:50%;background:#cfe2ff;transition:.15s}
.switch input:checked+.track{background:rgba(45,220,190,.45)}
.switch input:checked+.track::after{transform:translateX(18px);background:#fff}
.switch input:focus-visible+.track{outline:2px solid var(--teal);outline-offset:2px}
.switch input:disabled{cursor:not-allowed}
.lang{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden}
.lang button{padding:5px 13px;font-size:13px;font-weight:700;color:var(--muted)}
.lang button[aria-pressed="true"]{background:rgba(45,220,190,.22);color:#7df0d4}
.composer-box{display:flex;align-items:flex-end;gap:6px;background:var(--composer);
  border:1px solid var(--line);border-radius:26px;padding:8px 8px 8px 10px;
  box-shadow:var(--shadow);position:relative}
.composer-box:focus-within{border-color:rgba(45,220,190,.55)}
.icon-btn{flex:0 0 auto;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;
  color:var(--muted);font-size:21px;line-height:1}
.icon-btn:hover:not(:disabled){background:rgba(255,255,255,.09);color:var(--ink)}
.icon-btn:disabled{opacity:.4;cursor:not-allowed}
#q{flex:1;border:0;background:transparent;resize:none;min-height:24px;max-height:180px;
  padding:9px 4px;font-size:16px;line-height:1.45;outline:none}
#q::placeholder{color:var(--muted)}
#send-btn{flex:0 0 auto;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;
  background:linear-gradient(120deg,#7c3aed,#a855f7);color:#fff}
#send-btn:disabled{opacity:.35;cursor:not-allowed}
#attach-menu{left:0;top:auto;bottom:calc(100% + 10px)}
.hint{font-size:12px;color:var(--muted);margin:9px 4px 0;line-height:1.55;text-align:center}
.backdrop{display:none}
.drop-overlay{position:fixed;inset:0;z-index:90;background:rgba(3,10,24,.82);
  display:none;place-items:center;padding:24px}
.drop-overlay.show{display:grid}
.drop-box{border:2px dashed var(--teal);border-radius:24px;padding:52px 60px;text-align:center;
  background:rgba(10,34,71,.85);max-width:560px}
.drop-box strong{font-size:24px;display:block;margin-bottom:9px}
.drop-box span{color:var(--muted);line-height:1.6;font-size:14.5px}
@media(max-width:860px){
  .app{grid-template-columns:1fr}
  .sidebar{position:fixed;inset:0 auto 0 0;width:min(88vw,320px);z-index:70;
    transform:translateX(-105%);transition:transform .25s;background:#1b1b24}
  .sidebar.open{transform:none;box-shadow:var(--shadow)}
  .backdrop{display:block;position:fixed;inset:0;z-index:65;background:rgba(2,8,20,.6);
    opacity:0;pointer-events:none;transition:opacity .25s}
  .backdrop.show{opacity:1;pointer-events:auto}
  .menu-btn{display:grid;place-items:center}
  .chat{padding:18px 14px 12px}
  .composer{padding:6px 10px 10px}
  .topbar{padding:10px 12px}
  .msg.user{max-width:92%}
  .empty h2{font-size:25px}
  .toolbar select{max-width:180px}
  .topbar .pill{display:none}
}

/* ---------- v4 reference design ---------- */
.search-box{display:flex;align-items:center;gap:8px;background:rgba(255,255,255,.05);
  border:1px solid var(--line);border-radius:12px;padding:0 12px}
.search-box input{flex:1;background:transparent;border:0;outline:none;padding:11px 0;font-size:14px;min-width:0}
.search-box input::placeholder{color:var(--muted)}
.kbd{font-size:11px;color:var(--muted);background:rgba(255,255,255,.08);
  border-radius:6px;padding:2px 7px;white-space:nowrap}
.nav-btn{display:flex;align-items:center;gap:11px;width:100%;text-align:left;
  padding:10px 12px;border-radius:11px;font-size:14px;color:var(--ink)}
.nav-btn:hover{background:rgba(255,255,255,.06)}
.nav-btn .kbd{margin-left:auto}
.nav-btn[aria-expanded="true"]{background:rgba(139,92,246,.16)}
.side-panel{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px}
.side-panel h3{margin:0 0 9px;font-size:13px}
.template-btn,.discover-btn{display:block;width:100%;text-align:left;background:rgba(255,255,255,.05);
  border:1px solid var(--line);border-radius:11px;padding:9px 12px;font-size:13.5px;margin-top:7px;line-height:1.4}
.template-btn:hover,.discover-btn:hover{border-color:var(--purple)}
.template-btn small,.discover-btn small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
.profile{display:flex;align-items:center;gap:11px;padding:12px 6px 2px;
  border-top:1px solid var(--line);margin-top:auto}
.profile .avatar-l{width:38px;height:38px;border-radius:50%;flex:0 0 auto;display:grid;place-items:center;
  background:linear-gradient(140deg,#7c3aed,#a855f7);color:#fff;font-weight:800}
.profile strong{display:block;font-size:14px}
.profile small{color:var(--muted);font-size:12px}
.msg.bot .bot-col{background:#2b2b38;border:1px solid var(--line);
  border-radius:18px;border-bottom-left-radius:7px;padding:14px 17px;max-width:88%}
.route-chip{display:inline-flex;gap:6px;align-items:center;background:rgba(139,92,246,.16);
  color:#d6c6ff;border:1px solid rgba(139,92,246,.4);border-radius:999px;
  padding:3px 11px;font-size:12px;font-weight:700}
.badge.chat{background:rgba(139,92,246,.2);color:#d6c6ff}
.badge.general{background:rgba(255,180,0,.16);color:#ffd28a}
.model-pill{flex:0 0 auto;display:inline-flex;align-items:center;gap:6px;
  background:linear-gradient(120deg,#7c3aed,#a855f7);color:#fff;font-weight:750;
  font-size:13px;border-radius:999px;padding:8px 14px}
.model-pill:hover{filter:brightness(1.12)}
.chat-row .chat-ico{flex:0 0 auto;color:var(--muted);font-size:13px}
.toolbar{margin:0 2px 4px}
/* v5: code blocks + CodeMind-1B accent */
.code-block{background:#0d1117;border:1px solid var(--line);border-radius:12px;
  margin:10px 0;overflow:hidden}
.code-head{display:flex;align-items:center;justify-content:space-between;gap:10px;
  padding:7px 12px;background:rgba(255,255,255,.06);border-bottom:1px solid var(--line)}
.code-lang{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#7ee2a8}
.copy-code{font-size:12px;font-weight:700;color:var(--muted);border:1px solid var(--line);
  border-radius:8px;padding:4px 10px;background:rgba(255,255,255,.05)}
.copy-code:hover{color:var(--ink);border-color:#2ea043}
.code-block pre{margin:0;padding:13px 14px;overflow-x:auto;background:transparent;
  border:0;border-radius:0;white-space:pre;font-family:ui-monospace,SFMono-Regular,
  Menlo,Consolas,"Liberation Mono",monospace;font-size:13.5px;line-height:1.55}
.code-block code{background:transparent;padding:0;font-size:13.5px}
.tok-kw{color:#ff7b72;font-weight:600}.tok-str{color:#a5d6ff}
.tok-com{color:#8b949e;font-style:italic}.tok-num{color:#79c0ff}
.tok-fn{color:#d2a8ff}
.badge.codemind{background:rgba(46,160,67,.22);color:#7ee2a8}
.route-chip.autoswitch{background:rgba(46,160,67,.16);color:#7ee2a8;
  border-color:rgba(46,160,67,.45)}
body.agent-codemind{--purple:#2ea043;--blue:#2ea043;--blue2:#238636;--teal:#7ee2a8}
body.agent-codemind .model-pill{background:linear-gradient(120deg,#238636,#2ea043)}
body.agent-codemind .logo-mark{background:linear-gradient(140deg,#238636,#2ea043)}

/* ---------- v5.1 professional compact polish ---------- */
:root{--bg:#212121;--bg2:#212121;--panel:#2a2a2a;--panel2:#2a2a2a;
  --line:rgba(255,255,255,.10);--ink:#ececec;--muted:#a3a3a3;
  --teal:#c4b5fd;--blue:#7c6aae;--blue2:#6d5ca8;--radius:12px;
  --shadow:none;--composer:#2f2f2f;--purple:#a78bfa}
body{background:var(--bg)}
.app{grid-template-columns:272px 1fr}
.sidebar{padding:14px 12px 16px;gap:14px;background:#171717;backdrop-filter:none}
.logo{gap:9px}.logo-mark{width:34px;height:34px;border-radius:9px;background:#4c3a75;box-shadow:none}
.logo h1{font-size:17px;font-weight:650}.logo p{font-size:11px}
.btn{background:rgba(255,255,255,.08);border:1px solid var(--line);color:var(--ink);
  border-radius:9px;padding:8px 12px;font-weight:600;font-size:13.5px}
.btn:hover:not(:disabled){background:rgba(255,255,255,.12)}
.side-section h2{font-size:11px;color:var(--muted);letter-spacing:.07em}
.helper{font-size:11.5px;line-height:1.45}
.nav-btn{padding:8px 10px;border-radius:8px;font-size:13.5px}
.nav-btn[aria-expanded="true"]{background:rgba(255,255,255,.07)}
.chat-open{font-size:13px;padding:6px 2px}
.chat-row{border-radius:8px}.chat-row.active{background:rgba(255,255,255,.07);box-shadow:none}
.search-box{border-radius:9px;padding:0 10px}.search-box input{padding:9px 0;font-size:13.5px}
.quick button,.template-btn,.discover-btn{border-radius:9px;padding:8px 11px;font-size:13px}
.side-panel{border-radius:10px;padding:10px;background:transparent}
.profile .avatar-l{width:32px;height:32px;background:#4c3a75;font-size:13px}
.profile strong{font-size:13px}.footnote{font-size:11px}
.pill{padding:3px 9px;font-size:11.5px;font-weight:600;background:rgba(255,255,255,.06);
  color:var(--muted);border-color:var(--line)}
.topbar{padding:8px 16px;background:transparent;backdrop-filter:none;border-bottom:1px solid var(--line)}
.top-agent{display:flex;align-items:baseline;gap:8px;min-width:0}
.top-agent-name{font-size:13.5px;font-weight:650;white-space:nowrap}
.top-agent-sub{font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.menu-btn{width:34px;height:34px;border-radius:8px}
.chat{padding:22px 20px 14px;gap:16px}.chat-inner{gap:16px}
.empty h2{font-size:26px;font-weight:650}
.card-btn{background:transparent;border-radius:12px;padding:13px;backdrop-filter:none;transition:border-color .15s}
.card-btn:hover{border-color:rgba(255,255,255,.28);transform:none}
.card-btn .ci{width:30px;height:30px;border-radius:8px;background:rgba(255,255,255,.06);color:var(--muted);margin-bottom:8px}
.card-btn strong{font-size:13.5px}.card-btn small{font-size:12px}
.chip{padding:5px 11px;font-size:12.5px;background:transparent}
.chip:hover{border-color:rgba(255,255,255,.3)}
.msg{font-size:15px;line-height:1.6}
.msg.user{background:#2f2f2f;color:var(--ink);border-radius:18px;border-bottom-right-radius:6px;
  padding:9px 14px;box-shadow:none}
.msg.bot{gap:10px}
.msg.bot .avatar{width:28px;height:28px;border-radius:8px;background:#4c3a75}
.msg.bot .avatar::before{left:8px;top:6px;width:11px;height:14px}
.msg.bot .avatar::after{right:4px;bottom:4px;width:8px;height:8px;border-width:2.5px}
.msg.bot .bot-col{background:transparent;border:0;border-radius:0;padding:2px 0;max-width:100%}
.msg.bot .bot-name{font-size:11.5px;font-weight:600;margin-bottom:3px}
.msg.bot .md code{background:rgba(255,255,255,.08);font-size:13px}
.msg.bot .md h3,.msg.bot .md h4{color:var(--ink);font-size:15px}
/* compact answer footer */
.meta{gap:5px;margin-top:8px;font-size:11px}
.badge,.route-chip{border-radius:999px;padding:1px 7px;font-size:11px;font-weight:600;
  line-height:1.5;background:rgba(255,255,255,.05);color:var(--muted);
  border:1px solid var(--line)}
.badge.ai,.badge.chat,.badge.general,.badge.extractive,.badge.codemind,
.route-chip.autoswitch{background:rgba(255,255,255,.05);color:var(--muted);border-color:var(--line)}
.badge.abstained,.badge.error{background:rgba(255,110,110,.08);color:#d99;border-color:rgba(255,110,110,.25)}
.meter{height:4px;min-width:70px;max-width:140px;background:rgba(255,255,255,.08)}
.meter>div{background:#8a8a8a}
.notice{margin-top:8px;font-size:12px;color:#cbb27a;background:transparent;
  border-color:rgba(255,180,0,.25);border-radius:8px;padding:6px 9px}
details.cites{margin-top:8px;padding-top:7px}
details.cites summary{font-size:12px;font-weight:600;color:var(--muted)}
.src,.chunk{font-size:12px;margin:5px 0}
.answer-actions{display:flex;gap:4px;flex-wrap:wrap;align-items:center;margin-top:7px}
.answer-actions button{height:26px;min-width:26px;border-radius:7px;display:inline-flex;
  align-items:center;justify-content:center;gap:5px;padding:0 7px;font-size:11.5px;
  color:var(--muted);background:transparent;border:1px solid transparent}
.answer-actions button:hover{color:var(--ink);background:rgba(255,255,255,.06)}
.answer-actions button[aria-pressed="true"]{background:rgba(255,255,255,.10);color:var(--ink)}
.followups{gap:5px;margin-top:7px}
.followups .chip{padding:3px 9px;font-size:11.5px;color:var(--muted)}
.followups .chip:hover{color:var(--ink)}
.gallery{gap:8px;margin-top:10px}.gallery figure{border-radius:10px;background:transparent}
/* composer with in-field model chooser */
.composer{background:transparent;padding:6px 20px 12px}
.composer-box{display:flex;flex-direction:column;align-items:stretch;gap:2px;
  background:var(--composer);border:1px solid var(--line);border-radius:18px;
  padding:8px 8px 6px;box-shadow:none;position:relative}
.composer-box:focus-within{border-color:rgba(255,255,255,.28)}
#q{width:100%;flex:0 1 auto;padding:2px 6px 4px;font-size:15.5px;
  min-height:26px;max-height:180px;overflow-y:auto}
.composer-row{display:flex;flex-direction:row;flex-wrap:nowrap;align-items:center;
  gap:5px;width:100%;min-height:32px}
.composer-row>*{flex:0 0 auto}
.composer-spacer{flex:1 1 auto;min-width:8px}
.icon-btn{width:32px;height:32px;font-size:19px;flex:0 0 auto}
.icon-btn:hover:not(:disabled){background:rgba(255,255,255,.08)}
#send-btn{width:32px;height:32px;flex:0 0 auto;background:#ececec;color:#171717}
#send-btn:disabled{opacity:.3}
.model-wrap{position:relative;flex:0 1 auto;min-width:0}
.model-pill{background:rgba(255,255,255,.06);border:1px solid var(--line);color:var(--ink);
  font-weight:600;font-size:12.5px;border-radius:999px;padding:5px 11px;white-space:nowrap;
  max-width:100%;overflow:hidden;text-overflow:ellipsis}
.model-pill:hover{background:rgba(255,255,255,.10);filter:none}
body.agent-codemind .model-pill{background:rgba(46,160,67,.14);border-color:rgba(46,160,67,.45);color:#9fd8ae}
body.agent-codemind .logo-mark{background:#2c5c38}
#model-menu{top:auto;bottom:calc(100% + 8px);left:0;width:min(320px,86vw);
  background:#2a2a2a;border-radius:12px;box-shadow:0 10px 34px rgba(0,0,0,.45);padding:6px}
#attach-menu{bottom:calc(100% + 8px);background:#2a2a2a;border-radius:12px;
  box-shadow:0 10px 34px rgba(0,0,0,.45)}
.menu-item{padding:9px 10px;border-radius:9px;font-size:13.5px}
.menu-item .mi-icon{width:30px;height:30px;border-radius:8px;background:rgba(255,255,255,.06);color:var(--muted)}
.menu-item .mi-sub{font-size:12px}
.badge-soon{background:rgba(255,255,255,.08);color:var(--muted);border-color:var(--line);font-size:10px}
.auto-toggle{display:inline-flex;align-items:center;gap:7px;font-size:12.5px;
  color:var(--muted);cursor:pointer;padding:4px 2px;white-space:nowrap;flex:0 0 auto}
.switch-small{width:34px;height:20px}
.switch-small .track::after{left:2px;top:2px;width:14px;height:14px;background:#bdbdbd}
.switch-small input:checked+.track{background:#6d5ca8}
.switch-small input:checked+.track::after{transform:translateX(14px);background:#fff}
.hint{font-size:11.5px;margin-top:7px}
.code-block{border-radius:10px}.code-head{padding:6px 10px}
@media(max-width:860px){
  .composer{padding:6px 10px 10px}
  .top-agent-sub{display:none}
  #mic-btn{display:none}
  .model-pill{max-width:42vw;overflow:hidden;text-overflow:ellipsis}
  .auto-toggle{gap:5px}
}
@media(max-width:480px){
  .composer-row{flex-wrap:wrap;row-gap:2px}
  .composer-spacer{display:none}
  .model-pill{max-width:52vw}
  .auto-toggle{margin-left:auto}
  #auto-label{display:none}
}
</style>
</head>
<body>
<div class="app">
  <div class="backdrop" id="backdrop" aria-hidden="true"></div>
  <aside class="sidebar" id="sidebar" aria-label="Chats, documents and settings">
    <div class="logo">
      <div class="logo-mark" aria-hidden="true"></div>
      <div>
        <h1>Documind <span>AI</span></h1>
        <p>Ask your documents and the world.<br>English · Deutsch · with citations.</p>
      </div>
    </div>

    <div class="search-box">
      <span aria-hidden="true">⌕</span>
      <input type="text" id="chat-search" placeholder="Search"
        title="Search your chats" aria-label="Search chats">
      <span class="kbd" aria-hidden="true">⌘S</span>
    </div>

    <button class="btn" id="new-chat" type="button"
      title="Start a new chat (your previous chats stay saved below)"
      aria-label="New chat — start a fresh conversation">
      <span>⊕ New Chat</span><span class="kbd" aria-hidden="true">⌘N</span>
    </button>

    <section class="side-section" aria-label="Chat history">
      <h2>Chats</h2>
      <p class="helper">Saved in this browser only. Click a chat to reopen it, × to delete it.</p>
      <div class="chat-list" id="chat-list"></div>
      <p class="helper" id="chat-empty-note">No chats yet — ask your first question below.</p>
      <button class="nav-btn" id="view-all-history" type="button"
        title="View all chat history" aria-label="View all history">
        <span aria-hidden="true">◷</span> View All History
        <span class="kbd" aria-hidden="true">⌘A</span></button>
    </section>

    <nav aria-label="Templates, discover and settings">
      <button class="nav-btn" id="nav-templates" type="button" aria-expanded="false"
        title="Prompt Templates — ready-made prompts"
        aria-label="Prompt Templates">
        <span aria-hidden="true">🔖</span> Prompt Templates
        <span class="kbd" aria-hidden="true">⌘T</span></button>
      <div class="side-panel" id="panel-templates" hidden>
        <h3>Prompt Templates</h3>
        <button class="template-btn" type="button" data-template="cv-summary"
          aria-label="Template: CV summary">CV summary<small>Summarise my uploaded CV</small></button>
        <button class="template-btn" type="button" data-template="job-match"
          aria-label="Template: job match">Job match<small>Match my CV to a job description</small></button>
        <button class="template-btn" type="button" data-template="explain"
          aria-label="Template: explain simply">Explain simply<small>Explain a topic like I'm new to it</small></button>
        <button class="template-btn" type="button" data-template="german"
          aria-label="Template: German translation">German translation<small>Translate and explain a German word</small></button>
        <button class="template-btn" type="button" data-template="debug-code"
          aria-label="Template: debug my code">Debug my code<small>Find and fix the bug (CodeMind-1B)</small></button>
        <button class="template-btn" type="button" data-template="explain-code"
          aria-label="Template: explain code">Explain code<small>What does this code do?</small></button>
        <button class="template-btn" type="button" data-template="sql-query"
          aria-label="Template: SQL query">SQL query<small>Write a query for my table</small></button>
        <button class="template-btn" type="button" data-template="python-function"
          aria-label="Template: Python function">Python function<small>Write a function that…</small></button>
        <button class="template-btn" type="button" data-template="interview"
          aria-label="Template: interview prep">Interview prep<small>Practice questions for Werkstudent roles</small></button>
      </div>
      <button class="nav-btn" id="nav-discover" type="button" aria-expanded="false"
        title="Discover — explore world topics"
        aria-label="Discover topics">
        <span aria-hidden="true">◎</span> Discover
        <span class="kbd" aria-hidden="true">⌘D</span></button>
      <div class="side-panel" id="panel-discover" hidden>
        <h3>Discover</h3>
        <button class="discover-btn" type="button" data-discover="geography"
          aria-label="Discover geography">🌍 Geography<small>Capitals, rivers, countries</small></button>
        <button class="discover-btn" type="button" data-discover="science"
          aria-label="Discover science">🔬 Science<small>Space, physics, how things work</small></button>
        <button class="discover-btn" type="button" data-discover="history"
          aria-label="Discover history">🏛 History<small>Empires, inventions, turning points</small></button>
        <button class="discover-btn" type="button" data-discover="berlin"
          aria-label="Discover Berlin life">🐻 Berlin life<small>Anmeldung, transport, Werkstudent rules</small></button>
        <button class="discover-btn" type="button" data-discover="careers"
          aria-label="Discover careers">💼 Careers<small>CVs, interviews, job skills</small></button>
        <button class="discover-btn" type="button" data-discover="money"
          aria-label="Discover money and taxes">💶 Money<small>Salary, tax and insurance in Germany</small></button>
      </div>
      <button class="nav-btn" id="nav-settings" type="button" aria-expanded="false"
        title="Settings — language, images, sources"
        aria-label="Settings">
        <span aria-hidden="true">⚙</span> Settings
        <span class="kbd" aria-hidden="true">⌘G</span></button>
      <div class="side-panel" id="panel-settings" hidden>
        <h3>Settings</h3>
        <p class="helper">Sources are picked automatically from your
          message. Override them here only if you want to.</p>
        <div id="settings-slot"></div>
        <div class="row" style="margin-top:11px">
          <button class="btn ghost small" id="clear-chats" type="button"
            title="Delete all chats saved in this browser"
            aria-label="Clear all chats">Clear chats</button>
          <button class="btn danger small" id="clear-uploads-settings" type="button"
            title="Remove all uploaded documents from server memory"
            aria-label="Clear uploads">Clear uploads</button>
        </div>
      </div>
    </nav>

    <section class="side-section" aria-label="Your uploaded documents">
      <h2>Your documents</h2>
      <p class="helper">Uploads stay in server memory for this session only
        (auto-deleted after ~2 hours, never saved to disk). Use the + button
        in the message box, or drag &amp; drop a file anywhere.</p>
      <div id="docs"></div>
      <p class="helper" id="docs-empty">Nothing uploaded yet. Try your CV, a PDF or a photo of a document.</p>
      <p class="status" id="upload-status" aria-live="polite"></p>
      <div class="row" style="margin-top:9px">
        <button class="btn ghost small" id="paste-toggle" type="button"
          title="Paste CV or document text instead of uploading a file"
          aria-label="Paste text instead of uploading a file">Paste text instead</button>
        <button class="btn danger small" id="clear-docs" type="button"
          title="Remove all your uploaded documents from server memory"
          aria-label="Clear my uploads from server memory">Clear my uploads</button>
      </div>
      <div id="paste-box" hidden>
        <label class="f" for="paste-name">Document name</label>
        <input type="text" id="paste-name" value="pasted-text.txt">
        <label class="f" for="paste-text">Text to add</label>
        <textarea id="paste-text" placeholder="Paste your CV or any text here…"></textarea>
        <div class="row" style="margin-top:9px">
          <button class="btn small" id="paste-add" type="button"
            aria-label="Add pasted text as a document">Add pasted text</button>
        </div>
      </div>
    </section>

    <section class="side-section" aria-label="CV guidance">
      <h2>CV guidance</h2>
      <p class="helper" id="cv-helper">Upload your CV first — these buttons then ask about it for you.</p>
      <div class="quick">
        <button type="button" data-cv="summary" disabled
          title="Summarise the CV you uploaded"
          aria-label="Summarise my CV">Summarise my CV<small>Education, experience, skills, projects</small></button>
        <button type="button" data-cv="skills" disabled
          title="List the skills and tools in your uploaded CV"
          aria-label="Skills in my CV">Skills in my CV<small>Tools, languages and technologies listed</small></button>
        <button type="button" data-cv="improve" disabled
          title="Improve your CV for Werkstudent (working student) roles in Berlin"
          aria-label="Improve my CV for Werkstudent roles">Improve my CV for Werkstudent roles<small>Keywords and gaps vs. Berlin job guidance</small></button>
      </div>
      <label class="f" for="jd">Job description (for matching)</label>
      <textarea id="jd" placeholder="Paste a job description here, then match it against your CV…"></textarea>
      <div class="row" style="margin-top:9px">
        <button class="btn small" id="match-jd" type="button" disabled
          title="Compare your uploaded CV with the job description above"
          aria-label="Match my CV to this job description">Match my CV to this job</button>
      </div>
    </section>

    <section class="side-section" aria-label="Built-in knowledge">
      <h2>Built-in knowledge</h2>
      <details class="sources">
        <summary id="src-summary">Built-in sources<small>Loading source list…</small></summary>
        <div class="src-list" id="src-list"></div>
      </details>
      <p class="helper">World knowledge, Berlin/Germany life, jobs and careers.
        Not legal, tax or medical advice.</p>
    </section>

    <section class="side-section" aria-label="Answer options">
      <h2>Answer options</h2>
      <label class="f" for="topk">Passages to search (top-k)</label>
      <select id="topk" title="How many document passages each answer is grounded in"
        aria-label="Passages to search, top-k">
        <option value="3">3 — focused</option>
        <option value="5" selected>5 — balanced (recommended)</option>
        <option value="8">8 — broad</option>
      </select>
      <label class="toggle-line">
        <input type="checkbox" id="debug">
        <span>Show retrieved chunks<small>See the exact passages and scores behind each answer.</small></span>
      </label>
    </section>

    <section class="side-section" aria-label="AI status">
      <h2>AI status</h2>
      <div class="row"><span class="pill off" id="ai-pill"><span class="dot"></span><span class="pill-text">AI: checking…</span></span></div>
      <p class="helper" id="ai-status-note" style="margin-top:9px">Checking server AI status…</p>
      <p class="helper">No API key is asked for or stored in this browser.
        AI generation is configured by the operator on the server only.
        Without it, answers stay extractive, cited and offline-capable.</p>
    </section>

    <div class="profile" aria-label="Profile">
      <span class="avatar-l" aria-hidden="true">L</span>
      <span><strong>Lokesh Chamakuri</strong><small>Builder · Berlin</small></span>
    </div>
    <p class="footnote">Documind-1B is our retrieval + server AI engine.
      Answers cite their sources and say so when the documents do not
      contain the answer, instead of guessing.</p>
  </aside>

  <main class="main">
    <div class="topbar">
      <button class="menu-btn" id="menu-btn" type="button"
        title="Open sidebar — chats, documents and settings"
        aria-label="Open sidebar" aria-expanded="false">☰</button>
      <div class="top-agent" aria-label="Current agent">
        <span class="top-agent-name" id="top-agent-name">Auto</span>
        <span class="top-agent-sub" id="top-agent-sub">Auto-switches Documind-1B / CodeMind-1B</span>
      </div>
      <div class="spacer"></div>
      <span class="pill off" id="ai-pill-top" title="Whether server AI generation is configured">
        <span class="dot"></span><span class="pill-text">AI: checking…</span></span>
    </div>

    <div class="chat" id="chat" aria-live="polite">
      <div class="chat-inner" id="chat-inner">
        <div class="empty" id="empty">
          <div class="logo-mark" aria-hidden="true"></div>
          <h2>How can I help?</h2>
          <p>Ask about the world, Berlin life, science, jobs and careers,
             upload your CV, write code with CodeMind-1B, or just chat.
             Document answers are grounded, with citations.</p>
          <div class="cards">
            <button class="card-btn" type="button" data-action="world"
              title="Ask about the world — fills in an example question"
              aria-label="Ask about the world">
              <span class="ci" aria-hidden="true"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3z"/></svg></span>
              <strong>Ask about the world</strong>
              <small>History, science, Berlin life, careers…</small>
            </button>
            <button class="card-btn" type="button" data-action="cv"
              title="Upload your CV for summary, skills and job-match guidance"
              aria-label="Upload your CV">
              <span class="ci" aria-hidden="true"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5z"/><path d="M14 3v5h5M9 13h6M9 17h6"/></svg></span>
              <strong>Upload your CV</strong>
              <small>Summary, skills and job-match guidance</small>
            </button>
            <button class="card-btn" type="button" data-action="pdf"
              title="Upload a PDF and get a summary of it"
              aria-label="Summarise a PDF">
              <span class="ci" aria-hidden="true"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h10"/></svg></span>
              <strong>Summarise a PDF</strong>
              <small>Upload a PDF, get the key points with citations</small>
            </button>
            <button class="card-btn" type="button" data-action="code"
              title="Write code with CodeMind-1B — the coding agent"
              aria-label="Write code with CodeMind-1B">
              <span class="ci" aria-hidden="true"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m8 8-4 4 4 4M16 8l4 4-4 4M13 5l-2 14"/></svg></span>
              <strong>Write code</strong>
              <small>CodeMind-1B writes, debugs &amp; explains code</small>
            </button>
            <button class="card-btn" type="button" data-action="chat"
              title="Just chat — jokes, opinions, advice, stories"
              aria-label="Just chat">
              <span class="ci" aria-hidden="true"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z"/></svg></span>
              <strong>Just chat</strong>
              <small>Jokes, opinions, advice, stories &amp; poems</small>
            </button>
            <button class="card-btn" type="button" data-action="images"
              title="Find images with source and licence credit"
              aria-label="Find images">
              <span class="ci" aria-hidden="true"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="m5 19 5-5 3 3 3-3 3 3"/></svg></span>
              <strong>Find images</strong>
              <small>Pictures with source &amp; licence attribution</small>
            </button>
          </div>
          <p class="chips-label">Try an example · English / Deutsch</p>
          <div class="chips" id="chips"></div>
        </div>
      </div>
    </div>

    <div class="composer">
      <div class="composer-inner">
        <p class="status" id="composer-status" aria-live="polite"></p>
        <div class="progress" id="progress" role="progressbar" aria-label="Upload or OCR progress"
          aria-valuemin="0" aria-valuemax="100"><div id="progress-fill"></div></div>
        <div class="toolbar" aria-label="Answer settings">
          <span class="tool">
            <span id="images-label">Images</span>
            <span class="switch">
              <input type="checkbox" id="images" checked aria-labelledby="images-label"
                title="Images on/off — include credited pictures in answers when relevant">
              <span class="track" aria-hidden="true"></span>
            </span>
            <span id="images-state">on</span>
          </span>
          <label class="tool" for="source">
            <span>Sources</span>
            <select id="source" title="Limit answers to one source, or search everything"
              aria-label="Source filter — which documents to search">
              <option value="">Auto — pick sources for me</option>
            </select>
          </label>
          <span class="tool">
            <span id="lang-label">Language</span>
            <span class="lang" role="group" aria-labelledby="lang-label">
              <button type="button" id="lang-en" aria-pressed="true"
                title="Answer language: English" aria-label="Language English">EN</button>
              <button type="button" id="lang-de" aria-pressed="false"
                title="Antwortsprache: Deutsch" aria-label="Language German, Deutsch">DE</button>
            </span>
          </span>
        </div>
        <form id="form">
          <div class="composer-box">
            <textarea id="q" rows="1" maxlength="8000" autocomplete="off"
              placeholder="Message Documind-1B…"
              title="Type your question in English or German"
              aria-label="Message Documind-1B"></textarea>
            <div class="composer-row">
            <button class="icon-btn" id="attach-btn" type="button" aria-haspopup="menu" aria-expanded="false"
              title="Attach — upload a CV/PDF/DOCX, an image for OCR, or paste a job description"
              aria-label="Attach or add a document">+</button>
            <div class="menu" id="attach-menu" role="menu" aria-label="Attach or add" hidden>
              <button class="menu-item" type="button" role="menuitem" data-attach="doc"
                title="Upload CV, PDF or DOCX"
                aria-label="Upload CV, PDF or DOCX — add a document to ask questions about">
                <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4m0 0 4 4m-4-4L8 8"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg></span>
                <span>
                  <span class="mi-title">Upload CV / PDF / DOCX</span>
                  <span class="mi-sub">Add a document to ask questions about · max 10 MB</span>
                </span>
              </button>
              <button class="menu-item" type="button" role="menuitem" data-attach="image"
                title="Upload an image for OCR — text is read in your browser"
                aria-label="Upload image for OCR — photo or scan, text read in your browser">
                <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="m5 19 5-5 3 3 3-3 3 3"/></svg></span>
                <span>
                  <span class="mi-title">Upload image for OCR</span>
                  <span class="mi-sub">Photo or scan · text is read in your browser (EN + DE)</span>
                </span>
              </button>
              <button class="menu-item" type="button" role="menuitem" data-attach="jd"
                title="Paste a job description to match against your CV"
                aria-label="Paste job description — match it against your CV">
                <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/></svg></span>
                <span>
                  <span class="mi-title">Paste job description</span>
                  <span class="mi-sub">Match its requirements against your CV</span>
                </span>
              </button>
              <p class="menu-foot">Scanned PDFs and images are OCRed in your
                browser — only the extracted text is sent. You can also drag
                &amp; drop a file anywhere on this page.</p>
            </div>
            <div class="model-wrap">
              <button class="model-pill" id="model-pill" type="button" aria-haspopup="menu" aria-expanded="false"
                title="Choose model — Auto, Documind-1B or CodeMind-1B"
                aria-label="Model selector, currently Auto">Auto · Documind-1B <span aria-hidden="true">▾</span></button>
        <div class="menu" id="model-menu" role="menu" aria-label="Choose a model" hidden>
          <button class="menu-item" type="button" role="menuitemradio" aria-checked="true"
            data-model="auto"
            title="Auto — Documind-1B for chat/documents, CodeMind-1B for coding"
            aria-label="Auto, selected. Automatically switches between Documind-1B and CodeMind-1B">
            <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 12a8 8 0 0 1 14-5l2 2M20 12a8 8 0 0 1-14 5l-2-2"/><path d="M20 4v5h-5M4 20v-5h5"/></svg></span>
            <span>
              <span class="mi-title">Auto</span>
              <span class="mi-sub">Switches agent automatically per message</span>
            </span>
            <span class="check" aria-hidden="true">✓</span>
          </button>
          <button class="menu-item" type="button" role="menuitemradio" aria-checked="false"
            data-model="documind-1b"
            title="Documind-1B — the active model"
            aria-label="Documind-1B. Fast, documents, world knowledge and chat">
            <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5L13 2z"/></svg></span>
            <span>
              <span class="mi-title">Documind-1B</span>
              <span class="mi-sub">Fast · documents + world knowledge</span>
            </span>
            <span class="check" aria-hidden="true">✓</span>
          </button>
          <button class="menu-item" type="button" role="menuitemradio" aria-checked="false"
            data-model="codemind-1b"
            title="CodeMind-1B — coding agent, coding only"
            aria-label="CodeMind-1B coding agent. Write, debug and explain code only">
            <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m8 8-4 4 4 4M16 8l4 4-4 4M13 5l-2 14"/></svg></span>
            <span>
              <span class="mi-title">CodeMind-1B</span>
              <span class="mi-sub">Coding Agent · write, debug, explain code</span>
            </span>
            <span class="check" aria-hidden="true">✓</span>
          </button>
          <button class="menu-item disabled" type="button" role="menuitemradio" aria-checked="false"
            aria-disabled="true" data-model="documind-2b"
            title="Documind-2B — coming soon, not available yet"
            aria-label="Documind-2B, coming soon, not available yet">
            <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg></span>
            <span>
              <span class="mi-title">Documind-2B <span class="badge-soon">Coming soon</span></span>
              <span class="mi-sub">Larger model, in training</span>
            </span>
          </button>
          <button class="menu-item disabled" type="button" role="menuitemradio" aria-checked="false"
            aria-disabled="true" data-model="documind-3b"
            title="Documind-3B — coming soon, not available yet"
            aria-label="Documind-3B, coming soon, not available yet">
            <span class="mi-icon" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg></span>
            <span>
              <span class="mi-title">Documind-3B <span class="badge-soon">Coming soon</span></span>
              <span class="mi-sub">Larger model, in training</span>
            </span>
          </button>
          <p class="menu-foot">Auto picks Documind-1B for documents/chat and
            CodeMind-1B for coding. Product names, not parameter-count
            claims. Documind-2B/3B are in training, not selectable yet.</p>
            </div>
            </div>
            <div class="composer-spacer" aria-hidden="true"></div>
            <label class="auto-toggle" title="Auto switch agents per message — on: coding goes to CodeMind-1B automatically; off: locked to the selected model">
              <span id="auto-label">Auto</span>
              <span class="switch switch-small">
                <input type="checkbox" id="auto-toggle" checked aria-labelledby="auto-label"
                  aria-label="Auto switch agents">
                <span class="track" aria-hidden="true"></span>
              </span>
            </label>
            <button class="icon-btn" id="mic-btn" type="button" disabled
              title="Voice coming soon" aria-label="Voice input — voice coming soon">
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>
            </button>
            <button class="icon-btn" id="settings-gear" type="button"
              title="Settings — language, images, sources"
              aria-label="Open settings">
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="3.2"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14.2 3h-4l-.4 2.7a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2l.4 2.7h4l.4-2.7a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z"/></svg>
            </button>
            <button id="send-btn" type="submit" disabled
              title="Send message (Enter)" aria-label="Send message">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5m0 0-6 6m6-6 6 6"/></svg>
            </button>
            </div>
          </div>
        </form>
        <input type="file" id="file" hidden
          accept=".pdf,.docx,.txt,.md,.csv,.json,.jsonl,.png,.jpg,.jpeg,.webp">
        <p class="hint">Documind-1B can make mistakes. Document answers
          cite sources; check important info. · Enter to send ·
          Shift+Enter for a new line ·
          <span id="mode-hint">Checking AI mode…</span></p>
      </div>
    </div>
  </main>
</div>
<div class="drop-overlay" id="drop-overlay" aria-hidden="true">
  <div class="drop-box">
    <strong>Drop to upload</strong>
    <span>CV, PDF, DOCX, text or image (OCR in your browser) · max 10 MB.<br>
    It stays in server memory for this session only.</span>
  </div>
</div>
<script>
"use strict";
const $ = id => document.getElementById(id);
const chat = $("chat"), chatInner = $("chat-inner"), q = $("q"),
      form = $("form"), sendBtn = $("send-btn");
const MODEL_ID = "documind-1b";
/* v5.1 agents: selected model + Auto switch (persisted).
   Auto ON  -> payload model "auto" (server switches per message).
   Auto OFF -> locked to the selected Documind-1B / CodeMind-1B. */
const _legacyAgent = localStorage.getItem("documind_agent");
let selectedAgent = ["documind-1b", "codemind-1b"].includes(
  localStorage.getItem("documind_selected_agent"))
  ? localStorage.getItem("documind_selected_agent")
  : _legacyAgent === "codemind-1b" ? "codemind-1b" : "documind-1b";
let autoSwitch = localStorage.getItem("documind_auto_switch") !== null
  ? localStorage.getItem("documind_auto_switch") === "1"
  : !["documind-1b", "codemind-1b"].includes(_legacyAgent);
let agentMode = autoSwitch ? "auto" : selectedAgent;
const AGENT_UI = {
  "auto": { name: "Auto", sub: "Auto-switches Documind-1B / CodeMind-1B",
            pill: "✦ Auto" },
  "documind-1b": { name: "Documind-1B",
            sub: "Fast · documents + world knowledge + chat",
            pill: "✦ Documind-1B" },
  "codemind-1b": { name: "CodeMind-1B",
            sub: "Coding Agent · coding only",
            pill: "✦ CodeMind-1B" }
};
function agentPlaceholder() {
  if (!autoSwitch && selectedAgent === "codemind-1b")
    return lang === "de" ? "CodeMind-1B zum Coden fragen…"
                         : "Ask CodeMind-1B to code...";
  return lang === "de" ? "Nachricht an Documind-1B…"
                       : "Message Documind-1B…";
}
function applyAgentMode() {
  agentMode = autoSwitch ? "auto" : selectedAgent;
  const ui = AGENT_UI[agentMode];
  const sel = AGENT_UI[selectedAgent];
  $("top-agent-name").textContent = ui.name;
  $("top-agent-sub").textContent = ui.sub;
  const pill = $("model-pill");
  pill.replaceChildren(document.createTextNode(
    autoSwitch ? "Auto · " + sel.name + " " : sel.name + " "));
  const chev = el("span", "", "▾");
  chev.setAttribute("aria-hidden", "true");
  pill.appendChild(chev);
  pill.title = autoSwitch
    ? "Model: Auto (switches to CodeMind-1B for coding) — click to choose"
    : "Model: " + sel.name + " (locked) — click to choose";
  pill.setAttribute("aria-label",
    "Model selector, currently " + (autoSwitch ? "Auto" : sel.name));
  $("auto-toggle").checked = autoSwitch;
  document.body.classList.toggle("agent-codemind",
    !autoSwitch && selectedAgent === "codemind-1b");
  document.querySelectorAll("#model-menu .menu-item").forEach(item => {
    const selected = item.dataset.model === agentMode;
    item.setAttribute("aria-checked", String(selected));
    const check = item.querySelector(".check");
    if (check) check.style.visibility = selected ? "visible" : "hidden";
  });
  q.placeholder = agentPlaceholder();
  localStorage.setItem("documind_agent", agentMode);
  localStorage.setItem("documind_selected_agent", selectedAgent);
  localStorage.setItem("documind_auto_switch", autoSwitch ? "1" : "0");
}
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
let pendingAfterUpload = null; /* "summarise" after the Summarise-a-PDF card */
let asking = false;

/* ---------- language EN/DE ---------- */
let lang = localStorage.getItem("documind_lang") === "de" ? "de" : "en";
function applyLang() {
  $("lang-en").setAttribute("aria-pressed", String(lang === "en"));
  $("lang-de").setAttribute("aria-pressed", String(lang === "de"));
  q.placeholder = agentPlaceholder();
  document.documentElement.lang = lang;
  localStorage.setItem("documind_lang", lang);
}
$("lang-en").addEventListener("click", () => { lang = "en"; applyLang(); q.focus(); });
$("lang-de").addEventListener("click", () => { lang = "de"; applyLang(); q.focus(); });
applyLang();

/* ---------- menus (model selector + attach) ---------- */
const MENUS = [
  { btn: $("model-pill"), menu: $("model-menu") },
  { btn: $("attach-btn"), menu: $("attach-menu") }
];
function closeMenus(except) {
  MENUS.forEach(({ btn, menu }) => {
    if (menu !== except) { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); }
  });
}
MENUS.forEach(({ btn, menu }) => {
  btn.addEventListener("click", e => {
    e.stopPropagation();
    const open = menu.hidden;
    closeMenus(open ? menu : null);
    menu.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
  });
  menu.addEventListener("click", e => e.stopPropagation());
});
document.addEventListener("click", () => closeMenus(null));
document.addEventListener("keydown", e => {
  if (e.key === "Escape") {
    closeMenus(null);
    closeSidebar();
  }
});
document.querySelectorAll("#model-menu .menu-item").forEach(item => {
  item.addEventListener("click", () => {
    if (item.getAttribute("aria-disabled") === "true") return; /* coming soon: do nothing */
    if (item.dataset.model === "auto") {
      autoSwitch = true;
      applyAgentMode();
    } else if (AGENT_UI[item.dataset.model]) {
      selectedAgent = item.dataset.model;
      autoSwitch = false; /* picking a model locks to it */
      applyAgentMode();
    }
    closeMenus(null);
    q.focus();
  });
});
applyAgentMode();
$("auto-toggle").addEventListener("change", e => {
  autoSwitch = e.target.checked;
  applyAgentMode();
  q.focus();
});

/* ---------- mobile sidebar ---------- */
function closeSidebar() {
  $("sidebar").classList.remove("open");
  $("backdrop").classList.remove("show");
  $("menu-btn").setAttribute("aria-expanded", "false");
}
$("menu-btn").addEventListener("click", () => {
  const open = !$("sidebar").classList.contains("open");
  $("sidebar").classList.toggle("open", open);
  $("backdrop").classList.toggle("show", open);
  $("menu-btn").setAttribute("aria-expanded", String(open));
});
$("backdrop").addEventListener("click", closeSidebar);

/* ---------- AI status (server-configured; no key in browser) ---------- */
try { localStorage.removeItem("documind_llm"); } catch (e) {}
function setAiPills(text, on) {
  [$("ai-pill"), $("ai-pill-top")].forEach(pill => {
    pill.querySelector(".pill-text").textContent = text;
    pill.classList.toggle("off", !on);
  });
}
async function refreshAiStatus() {
  const note = $("ai-status-note"), hint = $("mode-hint");
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const features = data.features || {};
        if (features.images === false) {
      $("images").checked = false;
      $("images").disabled = true;
      $("images-state").textContent = "unavailable";
    }
    if (features.ai_configured) {
      setAiPills("AI: server-configured", true);
      note.textContent = "AI generation is configured on the server" +
        (features.ai_model ? " (model: " + features.ai_model + ")" : "") +
        ". Document answers are grounded with citations; general " +
        "questions get labelled AI general answers." +
        (features.last_ai_error
          ? " Last AI error: " + features.last_ai_error.replace(/_/g, " ") + "."
          : "");
      hint.textContent = "AI mode — server-configured, grounded in documents.";
    } else {
      setAiPills("AI: extractive mode", false);
      note.textContent = "Server AI is not configured, so answers are " +
        "extractive quotes from the documents, with citations.";
      hint.textContent = "Extractive mode — cited quotes from the documents.";
    }
  } catch (e) {
    setAiPills("AI: extractive mode", false);
    note.textContent = "Could not check server AI status; extractive answers still work.";
    hint.textContent = "Extractive mode — cited quotes from the documents.";
  }
}
refreshAiStatus();

/* ---------- sources + uploads list ---------- */
async function refreshSources() {
  try {
    const res = await fetch("/api/sources?session_id=" + encodeURIComponent(sessionId));
    const data = await res.json();
    uploads = data.uploads || [];
    const sources = data.sources || [];
    const totalChunks = sources.reduce((sum, s) => sum + (s.chunks || 0), 0);
    const summary = $("src-summary");
    summary.replaceChildren();
    summary.appendChild(document.createTextNode(
      "Built-in sources (" + sources.length + ")"));
    summary.appendChild(el("small", "",
      totalChunks + " passages · world, Berlin, jobs & careers — click to list"));
    const list = $("src-list");
    list.replaceChildren();
    sources.forEach(s => {
      const row = el("div");
      row.appendChild(el("span", "", s.source));
      row.appendChild(el("small", "", s.kind + " · " + s.chunks));
      list.appendChild(row);
    });
    const sel = $("source");
    const keep = sel.value;
    sel.replaceChildren();
    const all = el("option", "", "Auto — pick sources for me"); all.value = "";
    sel.appendChild(all);
    if (uploads.length) {
      const mine = el("option", "", "★ My uploads only"); mine.value = "__uploads__";
      sel.appendChild(mine);
      uploads.forEach(d => {
        const o = el("option", "", "★ " + d.source); o.value = d.source;
        sel.appendChild(o);
      });
    }
    sources.forEach(s => {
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
  $("docs-empty").hidden = uploads.length > 0;
}
function refreshCvButtons() {
  const has = uploads.length > 0;
  document.querySelectorAll("[data-cv]").forEach(b => { b.disabled = !has; });
  $("match-jd").disabled = !has;
  $("cv-helper").textContent = has
    ? "Grounded in your uploaded CV plus the built-in Werkstudent/CV documents."
    : "Upload your CV first — these buttons then ask about it for you.";
}

/* ---------- upload + OCR ---------- */
function uploadStatus(text, ok) {
  [$("upload-status"), $("composer-status")].forEach(n => {
    n.textContent = text;
    n.className = "status" + (ok === true ? " ok" : ok === false ? " err" : "");
  });
}
function setProgress(pct) {
  const bar = $("progress");
  if (pct === null) { bar.style.display = "none"; return; }
  bar.style.display = "block";
  bar.setAttribute("aria-valuenow", String(Math.round(pct)));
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
async function afterUpload(filename, message) {
  lastUploadName = filename;
  uploadStatus(message + " Ask about it below, or use CV guidance in the sidebar.", true);
  await refreshSources();
  if (pendingAfterUpload === "summarise") {
    pendingAfterUpload = null;
    ask("Summarise the uploaded document " + filename +
        ": key points, important details and conclusions.", "__uploads__");
  }
}
async function uploadText(filename, text) {
  const data = await postUpload({ filename: filename, text: text });
  uploads = data.uploads || uploads;
  await afterUpload(filename, data.message);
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
    pendingAfterUpload = null;
    uploadStatus("File is too large (max 10 MB).", false);
    return;
  }
  try {
    setProgress(12);
    if (IMAGE_RE.test(file.name)) {
      addUserImage(file);
      const text = await ocrImage(file, file.name);
      if (!text) throw new Error("OCR found no text in that image. Try a clearer image or paste the text instead.");
      setProgress(85);
      await uploadText(file.name.replace(/\.[^.]+$/, "") + "-ocr.txt", text);
      setProgress(null);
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
        if (!text) throw new Error("OCR found no text in that PDF. Try uploading a page image/screenshot or paste the text instead.");
        setProgress(85);
        await uploadText(file.name, text);
      } else {
        throw new Error(data.message || "This file needs OCR in the browser.");
      }
      setProgress(null);
      return;
    }
    uploads = data.uploads || uploads;
    setProgress(100);
    await afterUpload(file.name, data.message);
    setProgress(null);
  } catch (err) {
    pendingAfterUpload = null;
    setProgress(null);
    uploadStatus(
      (err && err.message ? err.message : "Upload failed.") +
      " If OCR could not load (offline/CDN blocked), paste the text instead (sidebar → Paste text instead).",
      false
    );
  }
}
const fileInput = $("file");
const ACCEPT_DOC = ".pdf,.docx,.txt,.md,.csv,.json,.jsonl";
const ACCEPT_ALL = ACCEPT_DOC + ",.png,.jpg,.jpeg,.webp";
function pickFile(accept, pending) {
  pendingAfterUpload = pending || null;
  fileInput.accept = accept;
  fileInput.click();
}
fileInput.addEventListener("change", () => {
  handleFile(fileInput.files[0]);
  fileInput.value = "";
});
/* Drag & drop anywhere, with a full-page overlay. */
let dragDepth = 0;
document.addEventListener("dragenter", e => {
  e.preventDefault();
  dragDepth++;
  $("drop-overlay").classList.add("show");
});
document.addEventListener("dragover", e => e.preventDefault());
document.addEventListener("dragleave", e => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (!dragDepth) $("drop-overlay").classList.remove("show");
});
document.addEventListener("drop", e => {
  e.preventDefault();
  dragDepth = 0;
  $("drop-overlay").classList.remove("show");
  if (e.dataTransfer && e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});
$("paste-toggle").addEventListener("click", () => {
  $("paste-box").hidden = !$("paste-box").hidden;
  if (!$("paste-box").hidden) $("paste-text").focus();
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
/* Attach menu actions. */
document.querySelectorAll("[data-attach]").forEach(item => {
  item.addEventListener("click", () => {
    closeMenus(null);
    const kind = item.dataset.attach;
    if (kind === "doc") pickFile(ACCEPT_DOC);
    else if (kind === "image") pickFile("image/*");
    else if (kind === "jd") {
      if (window.innerWidth <= 860) $("menu-btn").click();
      $("jd").focus();
      uploadStatus(uploads.length
        ? "Paste the job description in the sidebar, then “Match my CV to this job”."
        : "Paste the job description in the sidebar — and upload your CV first so it can be matched.");
    }
  });
});

/* ---------- chat history (multiple chats, localStorage) ---------- */
function newId() {
  return "c-" + (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, "")
    : Math.random().toString(36).slice(2) + Date.now().toString(36));
}
let chats = [];
try { chats = JSON.parse(localStorage.getItem("documind_chats") || "[]"); } catch (e) { chats = []; }
if (!Array.isArray(chats)) chats = [];
/* Migrate the single-chat history saved by the previous UI. */
try {
  const old = JSON.parse(localStorage.getItem("documind_chat") || "[]");
  if (Array.isArray(old) && old.length && !chats.length) {
    chats = [{ id: newId(), title: chatTitle(old), updated: Date.now(), turns: old.slice(-60) }];
  }
  localStorage.removeItem("documind_chat");
} catch (e) {}
let activeChatId = localStorage.getItem("documind_active_chat");
if (!chats.some(c => c.id === activeChatId)) {
  activeChatId = chats.length ? chats[0].id : null;
}
function chatTitle(turns) {
  const first = (turns || []).find(t => t.role === "user");
  const text = first ? String(first.content || "").trim() : "";
  return text ? (text.length > 44 ? text.slice(0, 44) + "…" : text) : "New chat";
}
function activeChat() { return chats.find(c => c.id === activeChatId) || null; }
function historyTurns() {
  const c = activeChat();
  return c ? c.turns : [];
}
function saveChats() {
  chats = chats.slice(0, 40);
  localStorage.setItem("documind_chats", JSON.stringify(chats));
  if (activeChatId) localStorage.setItem("documind_active_chat", activeChatId);
}
function renderChatList() {
  const list = $("chat-list");
  list.replaceChildren();
  const query = ($("chat-search").value || "").trim().toLowerCase();
  [...chats].sort((a, b) => b.updated - a.updated)
    .filter(c => !query || (c.title || "").toLowerCase().includes(query))
    .forEach(c => {
    const row = el("div", "chat-row" + (c.id === activeChatId ? " active" : ""));
    const ico = el("span", "chat-ico", "💬");
    ico.setAttribute("aria-hidden", "true");
    row.appendChild(ico);
    const open = el("button", "chat-open", c.title || "New chat");
    open.type = "button";
    open.title = "Reopen chat: " + (c.title || "New chat");
    open.setAttribute("aria-label", "Reopen chat: " + (c.title || "New chat"));
    open.addEventListener("click", () => openChat(c.id));
    const del = el("button", "chat-del", "×");
    del.type = "button";
    del.title = "Delete this chat from this browser";
    del.setAttribute("aria-label", "Delete chat: " + (c.title || "New chat"));
    del.addEventListener("click", () => deleteChat(c.id));
    row.appendChild(open);
    row.appendChild(del);
    list.appendChild(row);
  });
  $("chat-empty-note").hidden = chats.length > 0;
}
function showEmpty(show) { $("empty").hidden = !show; }
function renderTurns() {
  [...chatInner.querySelectorAll(".msg")].forEach(n => n.remove());
  const turns = historyTurns();
  showEmpty(!turns.length);
  turns.forEach(turn => {
    if (turn.role === "user") chatInner.appendChild(el("div", "msg user", turn.content));
    else chatInner.appendChild(botShell(turn.content).box);
  });
  scrollChat();
}
function openChat(id) {
  activeChatId = id;
  saveChats();
  renderChatList();
  renderTurns();
  closeSidebar();
  q.focus();
}
function deleteChat(id) {
  chats = chats.filter(c => c.id !== id);
  if (activeChatId === id) {
    activeChatId = chats.length ? chats[0].id : null;
    renderTurns();
  }
  saveChats();
  renderChatList();
}
function ensureChat() {
  let c = activeChat();
  if (!c) {
    c = { id: newId(), title: "New chat", updated: Date.now(), turns: [] };
    chats.unshift(c);
    activeChatId = c.id;
  }
  return c;
}
$("new-chat").addEventListener("click", () => {
  const current = activeChat();
  if (!current || current.turns.length) {
    const c = { id: newId(), title: "New chat", updated: Date.now(), turns: [] };
    chats.unshift(c);
    activeChatId = c.id;
    saveChats();
  }
  renderChatList();
  renderTurns();
  closeSidebar();
  q.focus();
});

/* ---------- example chips (EN/DE) + suggestion cards ---------- */
const EXAMPLES = [
  "What is the capital of France and when was the Eiffel Tower built?",
  "Wie funktioniert der Nahverkehr in Berlin mit U-Bahn und S-Bahn?",
  "How many hours per week can a Werkstudent work during the semester?",
  "Explain how photosynthesis and the water cycle work",
  "What does Bewerbung mean in English?",
  "Welche Skills braucht ein Working Student Data Analyst?",
  "Show me pictures of Berlin and the Brandenburg Gate",
  "Write a Python function to check for prime numbers",
  "Tell me a joke and let's just chat"
];
EXAMPLES.forEach(t => {
  const b = el("button", "chip", t);
  b.type = "button";
  b.title = "Ask: " + t;
  b.setAttribute("aria-label", "Ask example: " + t);
  b.addEventListener("click", () => ask(t));
  $("chips").appendChild(b);
});
function fillComposer(text) {
  q.value = text;
  autoGrow();
  updateSend();
  q.focus();
}
document.querySelectorAll("[data-action]").forEach(card => {
  card.addEventListener("click", () => {
    const action = card.dataset.action;
    if (action === "world") {
      fillComposer(lang === "de"
        ? "Was ist die Hauptstadt von Frankreich und wann wurde der Eiffelturm gebaut?"
        : "What is the capital of France and when was the Eiffel Tower built?");
    } else if (action === "cv") {
      pickFile(ACCEPT_DOC);
    } else if (action === "pdf") {
      pickFile(".pdf", "summarise");
    } else if (action === "code") {
      fillComposer(lang === "de"
        ? "Schreib eine Python-Funktion, die "
        : "Write a Python function that ");
    } else if (action === "chat") {
      fillComposer(lang === "de"
        ? "Erzähl einen Witz und lass uns reden"
        : "Tell me a joke and let's just chat");
    } else if (action === "images") {
      if (!$("images").disabled) { $("images").checked = true; syncImagesState(); }
      fillComposer(lang === "de"
        ? "Zeig mir Bilder von Berlin und dem Brandenburger Tor"
        : "Show me pictures of Berlin and the Brandenburg Gate");
    }
  });
});

/* ---------- safe markdown (DOM nodes + textContent only) ---------- */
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

/* ---------- v5: code blocks (highlight + copy, XSS-safe) ---------- */
const CODE_KEYWORDS = new Set((
  "def return if elif else for while import from class try except " +
  "finally with as pass break continue and or not in is None True " +
  "False lambda yield raise global nonlocal assert del async await " +
  "function const let var new typeof instanceof switch case default " +
  "throw catch void int float double char bool public private " +
  "static final extends implements interface enum package " +
  "SELECT FROM WHERE GROUP BY ORDER LIMIT JOIN LEFT INNER OUTER " +
  "ON INSERT INTO VALUES UPDATE DELETE CREATE TABLE AS DISTINCT " +
  "COUNT SUM AVG HAVING UNION ALL AND OR NOT NULL"
).split(/\s+/));
function highlightCode(codeEl, code) {
  /* Lightweight self-written tokenizer: comments, strings,
     keywords, numbers, function calls. DOM text nodes only. */
  const re = /(\/\/[^\n]*|#[^\n]*|--[^\n]*|\/\*[\s\S]*?\*\/)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|\b(\d+(?:\.\d+)?)\b|([A-Za-z_][A-Za-z0-9_]*)/g;
  let last = 0, m;
  while ((m = re.exec(code)) !== null) {
    if (m.index > last)
      codeEl.appendChild(document.createTextNode(code.slice(last, m.index)));
    let cls = "";
    if (m[1]) cls = "tok-com";
    else if (m[2]) cls = "tok-str";
    else if (m[3]) cls = "tok-num";
    else if (m[4] && CODE_KEYWORDS.has(m[4])) cls = "tok-kw";
    else if (m[4] && code[re.lastIndex] === "(") cls = "tok-fn";
    if (cls) codeEl.appendChild(el("span", cls, m[0]));
    else codeEl.appendChild(document.createTextNode(m[0]));
    last = m.index + m[0].length;
  }
  if (last < code.length)
    codeEl.appendChild(document.createTextNode(code.slice(last)));
}
function codeBlock(code, langName) {
  const wrap = el("div", "code-block");
  const head = el("div", "code-head");
  head.appendChild(el("span", "code-lang", langName || "code"));
  const copy = el("button", "copy-code", "Copy code");
  copy.type = "button";
  copy.title = "Copy this code to the clipboard";
  copy.setAttribute("aria-label", "Copy code");
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code);
      copy.textContent = "Copied ✓";
    } catch (e) { copy.textContent = "Copy failed"; }
    setTimeout(() => { copy.textContent = "Copy code"; }, 1600);
  });
  head.appendChild(copy);
  wrap.appendChild(head);
  const pre = el("pre");
  const codeEl = el("code");
  if (langName) codeEl.className = "language-" + langName;
  highlightCode(codeEl, code);
  pre.appendChild(codeEl);
  wrap.appendChild(pre);
  return wrap;
}
function renderMarkdown(container, text) {
  container.replaceChildren();
  container.classList.add("md");
  const lines = String(text || "").split("\n");
  let list = null, inCode = false, codeBuf = [], codeLang = "";
  const flushList = () => { list = null; };
  lines.forEach(line => {
    if (line.trim().startsWith("```")) {
      if (inCode) {
        container.appendChild(codeBlock(codeBuf.join("\n"), codeLang));
        codeBuf = []; codeLang = ""; inCode = false;
      } else {
        inCode = true; flushList();
        codeLang = line.trim().slice(3).trim().split(/\s+/)[0]
          .replace(/[^a-zA-Z0-9+#-]/g, "").toLowerCase();
      }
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
  if (inCode && codeBuf.length)
    container.appendChild(codeBlock(codeBuf.join("\n"), codeLang));
}

/* ---------- message rendering ---------- */
function scrollChat() { chat.scrollTop = chat.scrollHeight; }
function addUser(t) {
  showEmpty(false);
  chatInner.appendChild(el("div", "msg user", t));
  scrollChat();
}
function addUserImage(file) {
  showEmpty(false);
  const box = el("div", "msg user");
  const img = document.createElement("img");
  img.className = "preview";
  img.alt = file.name;
  img.src = URL.createObjectURL(file);
  box.appendChild(img);
  box.appendChild(el("div", "", "Uploaded image: " + file.name + " (OCR in your browser)"));
  chatInner.appendChild(box);
  scrollChat();
}
function botShell(markdownText) {
  const box = el("div", "msg bot");
  box.appendChild(el("div", "avatar")).setAttribute("aria-hidden", "true");
  const col = el("div", "bot-col");
  col.appendChild(el("div", "bot-name", "Documind-1B"));
  const bodyEl = el("div");
  if (markdownText !== undefined) renderMarkdown(bodyEl, markdownText);
  col.appendChild(bodyEl);
  box.appendChild(col);
  return { box: box, col: col, bodyEl: bodyEl };
}
function modeLabel(data) {
  if (data.abstained) return ["abstained", "Abstained — not in the documents"];
  if (data.mode === "ai" || data.mode === "llm") return ["ai", "AI answer · documents"];
  if (data.active_agent === "CodeMind-1B")
    return ["codemind", data.label || "CodeMind-1B coding answer"];
  if (data.mode === "general-ai") return ["general", data.label || "AI general answer — not from documents"];
  if (data.mode === "chat") return ["chat", "Chat"];
  if (data.mode === "error") return ["error", "Error"];
  return ["extractive", "Extractive answer · documents"];
}
function addGallery(col, images) {
  if (!images || !images.length) return;
  const gallery = el("div", "gallery");
  gallery.setAttribute("aria-label", "Images with attribution");
  images.forEach(im => {
    const fig = el("figure");
    const link = el("a");
    link.href = im.source_page || im.image;
    link.target = "_blank"; link.rel = "noopener noreferrer";
    link.title = "Open image source page";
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
  col.appendChild(gallery);
}
function finalizeBot(shell, data, question, sourceOverride) {
  const col = shell.col;
  renderMarkdown(shell.bodyEl, data.answer);
  if (data.llm_error) col.appendChild(el("div", "notice", data.llm_error));
  const meta = el("div", "meta");
  const nameEl = col.querySelector(".bot-name");
  if (nameEl && data.active_agent) nameEl.textContent = data.active_agent;
  const [cls, label] = modeLabel(data);
  meta.appendChild(el("span", "badge " + cls, label));
  if (data.auto_switched) {
    meta.appendChild(el("span", "route-chip autoswitch",
      "Auto-switched to CodeMind-1B"));
  }
  if (data.sources_used && data.sources_used.length) {
    meta.appendChild(el("span", "route-chip",
      "Used: " + data.sources_used.join(" · ")));
  } else if (data.mode === "general-ai") {
    meta.appendChild(el("span", "route-chip",
      data.active_agent === "CodeMind-1B"
        ? "Used: CodeMind-1B coding agent"
        : "Used: AI general knowledge"));
  }
  /* Confidence is only meaningful for document-grounded answers —
     never for greetings, general AI answers or abstentions. */
  const documentAnswer = !data.abstained &&
    (data.mode === "ai" || data.mode === "llm" || data.mode === "extractive");
  if (documentAnswer) {
    const pct = Math.round((data.confidence || 0) * 100);
    meta.appendChild(el("span", "", "Confidence " + pct + "%"));
    const meter = el("div", "meter"), fill = el("div");
    meter.setAttribute("role", "meter");
    meter.setAttribute("aria-label", "Answer confidence");
    meter.setAttribute("aria-valuemin", "0");
    meter.setAttribute("aria-valuemax", "100");
    meter.setAttribute("aria-valuenow", String(pct));
    fill.style.width = pct + "%";
    meter.appendChild(fill);
    meta.appendChild(meter);
  }
  col.appendChild(meta);
  addGallery(col, data.images);
  if (data.citations && data.citations.length) {
    const det = el("details", "cites");
    det.open = true;
    det.appendChild(el("summary", "", "Sources (" + data.citations.length + ") — click to collapse"));
    data.citations.forEach(c => {
      let text = "[" + c.number + "] " + c.source + (c.heading ? " — " + c.heading : "");
      if (c.row_id !== null && c.row_id !== undefined) text += " (row " + c.row_id + ")";
      det.appendChild(el("div", "src", text));
    });
    col.appendChild(det);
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
    col.appendChild(det);
  }
  const iconActions = el("div", "answer-actions");
  const feedbackKey = "documind_feedback";
  let feedback = {};
  try { feedback = JSON.parse(localStorage.getItem(feedbackKey) || "{}"); } catch (e) {}
  const fbId = (question || "") + "|" + String(data.answer || "").slice(0, 80);
  [["like", "👍", "Like this answer"], ["dislike", "👎", "Dislike this answer"]]
    .forEach(([kind, glyph, label]) => {
      const b = el("button", "", glyph);
      b.type = "button";
      b.title = label;
      b.setAttribute("aria-label", label);
      b.setAttribute("aria-pressed", String(feedback[fbId] === kind));
      b.addEventListener("click", () => {
        feedback[fbId] = feedback[fbId] === kind ? null : kind;
        try { localStorage.setItem(feedbackKey, JSON.stringify(feedback)); } catch (e) {}
        iconActions.querySelectorAll("button").forEach(x =>
          x.setAttribute("aria-pressed", "false"));
        b.setAttribute("aria-pressed", String(feedback[fbId] === kind));
      });
      iconActions.appendChild(b);
    });
  const actions = iconActions;
  const copyBtn = el("button", "", "⧉ Copy");
  copyBtn.type = "button";
  copyBtn.title = "Copy this answer to the clipboard";
  copyBtn.setAttribute("aria-label", "Copy answer");
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.answer_full || data.answer);
      copyBtn.textContent = "✓ Copied";
      setTimeout(() => { copyBtn.textContent = "⧉ Copy"; }, 1600);
    } catch (e) { copyBtn.textContent = "Copy failed"; }
  });
  actions.appendChild(copyBtn);
  if (question) {
    const regen = el("button", "", "↻ Regenerate");
    regen.type = "button";
    regen.title = "Ask the same question again";
    regen.setAttribute("aria-label", "Regenerate answer");
    regen.addEventListener("click", () => ask(question, sourceOverride, true));
    actions.appendChild(regen);
  }
  col.appendChild(actions);
  if (!data.abstained && data.mode !== "error") {
    const follow = el("div", "followups");
    const followUps = (data.suggestions && data.suggestions.length)
      ? data.suggestions
      : lang === "de"
      ? ["Erzähl mir mehr dazu", "Erklär es einfach", "In English please"]
      : ["Tell me more about this", "Explain it simply", "Auf Deutsch bitte"];
    followUps.forEach(t => {
      const chip = el("button", "chip", t);
      chip.type = "button";
      chip.title = "Follow-up: " + t;
      chip.setAttribute("aria-label", "Follow-up question: " + t);
      chip.addEventListener("click", () => ask(t));
      follow.appendChild(chip);
    });
    col.appendChild(follow);
  }
  scrollChat();
}

/* ---------- ask (SSE streaming, /api/ask fallback) ---------- */
async function ask(question, sourceOverride, isRegenerate) {
  question = (question || "").trim();
  if (!question || asking) return;
  asking = true;
  const chatRecord = ensureChat();
  if (!isRegenerate) addUser(question);
  sendBtn.disabled = true;
  sendBtn.title = "Documind-1B is answering…";
  sendBtn.setAttribute("aria-label", "Answering, please wait");
  const shell = botShell();
  const typing = el("span", "typing");
  typing.setAttribute("aria-label", "Documind-1B is typing");
  typing.appendChild(el("i")); typing.appendChild(el("i")); typing.appendChild(el("i"));
  shell.bodyEl.appendChild(typing);
  chatInner.appendChild(shell.box);
  scrollChat();
  const payload = {
    question: question,
    model: agentMode,
    language: lang,
    top_k: parseInt($("topk").value, 10),
    source: sourceOverride !== undefined ? sourceOverride : ($("source").value || null),
    session_id: sessionId,
    history: historyTurns().slice(-12),
    images: $("images").checked
  };
  if (payload.images === undefined) delete payload.images;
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
        if (event === "meta" && data.active_agent) {
          const nameEl = shell.col.querySelector(".bot-name");
          if (nameEl) nameEl.textContent = data.active_agent;
          if (data.auto_switched) {
            $("model-pill").textContent = "CodeMind-1B";
            document.body.classList.add("agent-codemind");
          }
        } else if (event === "delta") {
          streamedText += data.text || "";
          renderMarkdown(shell.bodyEl, streamedText);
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
          answer: "Could not reach the Documind server. Is it still running?",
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
  finalizeBot(shell, finalData, question, sourceOverride);
  applyAgentMode(); /* restore pill/accent after any auto-switch */
  if (!isRegenerate) {
    chatRecord.turns.push({ role: "user", content: question });
    chatRecord.turns.push({ role: "assistant", content: finalData.answer || "" });
    chatRecord.turns = chatRecord.turns.slice(-60);
    chatRecord.title = chatTitle(chatRecord.turns);
    chatRecord.updated = Date.now();
    saveChats();
    renderChatList();
  }
  asking = false;
  sendBtn.title = "Send message (Enter)";
  sendBtn.setAttribute("aria-label", "Send message");
  updateSend();
  q.focus();
}

/* ---------- composer ---------- */
function autoGrow() {
  q.style.height = "auto";
  q.style.height = Math.min(q.scrollHeight, 180) + "px";
}
function updateSend() {
  sendBtn.disabled = asking || !q.value.trim();
}
q.addEventListener("input", () => { autoGrow(); updateSend(); });
q.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    form.requestSubmit();
  }
});
form.addEventListener("submit", e => {
  e.preventDefault();
  const question = q.value.trim();
  if (!question) return;
  q.value = "";
  autoGrow();
  updateSend();
  ask(question);
});
function syncImagesState() {
  $("images-state").textContent = $("images").checked ? "on" : "off";
}
$("images").addEventListener("change", syncImagesState);
syncImagesState();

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
    if (item) { closeSidebar(); ask(item.q, item.source); }
  });
});
$("match-jd").addEventListener("click", async () => {
  const jd = $("jd").value.trim();
  if (!jd) { uploadStatus("Paste a job description first.", false); return; }
  try {
    await uploadText("job-description.txt", jd);
    closeSidebar();
    ask(
      "Match my CV to this job description: which required skills and experience match, " +
      "which requirements are missing or weak, and what should I improve or highlight?",
      null
    );
  } catch (err) {
    uploadStatus(err.message || "Could not add the job description.", false);
  }
});

/* ---------- init ---------- */
renderChatList();
renderTurns();
refreshSources();
autoGrow();
updateSend();
q.focus();

/* ---------- v4: search, panels, templates, discover, settings ---------- */
$("settings-slot").appendChild(document.querySelector(".toolbar"));
$("chat-search").addEventListener("input", renderChatList);
$("view-all-history").addEventListener("click", () => {
  $("chat-search").value = "";
  renderChatList();
  $("chat-list").scrollIntoView({ behavior: "smooth", block: "nearest" });
});
function togglePanel(btnId, panelId) {
  const btn = $(btnId), panel = $(panelId);
  btn.addEventListener("click", () => {
    const open = panel.hidden;
    ["panel-templates", "panel-discover", "panel-settings"].forEach(id => {
      if (id !== panelId) $(id).hidden = true;
    });
    ["nav-templates", "nav-discover", "nav-settings"].forEach(id => {
      if (id !== btnId) $(id).setAttribute("aria-expanded", "false");
    });
    panel.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
  });
}
togglePanel("nav-templates", "panel-templates");
togglePanel("nav-discover", "panel-discover");
togglePanel("nav-settings", "panel-settings");
function openSettings() {
  if ($("panel-settings").hidden) $("nav-settings").click();
  $("sidebar").classList.add("open");
  $("backdrop").classList.add("show");
  $("panel-settings").scrollIntoView({ behavior: "smooth", block: "nearest" });
}
$("settings-gear").addEventListener("click", openSettings);
$("clear-chats").addEventListener("click", () => {
  chats = [];
  activeChatId = null;
  saveChats();
  renderChatList();
  renderTurns();
});
$("clear-uploads-settings").addEventListener("click", () => $("clear-docs").click());
const TEMPLATES = {
  "cv-summary": () => uploads.length
    ? ask("Summarise my CV: education, experience, skills and projects",
          "__uploads__")
    : fillComposer("Summarise my CV (upload it first with the + button)"),
  "job-match": () => fillComposer(
    "Match my CV to this job description: "),
  "explain": () => fillComposer("Explain simply: "),
  "german": () => fillComposer(
    lang === "de" ? "Was bedeutet das Wort: " : "What does the German word mean: "),
  "debug-code": () => fillComposer("Debug my code: "),
  "explain-code": () => fillComposer("Explain this code: "),
  "sql-query": () => fillComposer(
    "Write a SQL query to count users per city from a users table"),
  "python-function": () => fillComposer(
    "Write a Python function that "),
  "interview": () => ask(
    "Give me interview practice questions for a Werkstudent data role in Berlin")
};
document.querySelectorAll("[data-template]").forEach(btn => {
  btn.addEventListener("click", () => {
    closeSidebar();
    (TEMPLATES[btn.dataset.template] || (() => {}))();
  });
});
const DISCOVER = {
  geography: "What is the capital of France and when was the Eiffel Tower built?",
  science: "Explain how photosynthesis and the water cycle work",
  history: "Tell me a turning point in world history and why it mattered",
  berlin: "How does Anmeldung work in Berlin and how many hours can a Werkstudent work?",
  careers: "What skills does a Working Student Data Analyst need?",
  money: "How do salary, tax and health insurance work for a Werkstudent in Germany?"
};
document.querySelectorAll("[data-discover]").forEach(btn => {
  btn.addEventListener("click", () => {
    closeSidebar();
    ask(DISCOVER[btn.dataset.discover]);
  });
});
document.addEventListener("keydown", e => {
  if (!(e.metaKey || e.ctrlKey)) return;
  const key = e.key.toLowerCase();
  if (key === "n") { e.preventDefault(); $("new-chat").click(); }
  else if (key === "s") {
    e.preventDefault();
    $("sidebar").classList.add("open");
    $("chat-search").focus();
  }
  else if (key === "t") { e.preventDefault(); $("nav-templates").click(); }
  else if (key === "d") { e.preventDefault(); $("nav-discover").click(); }
  else if (key === "g") { e.preventDefault(); openSettings(); }
});
</script>
</body>
</html>
"""
