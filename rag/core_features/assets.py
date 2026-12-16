"""Static assets for the v16 features (generated; edit the strings directly
or regenerate). Served by rag/core_features at /static/features.js,
/static/features.css, /static/share.js and /share/<id>.
"""

FEATURES_JS = """/* DocuMind AI v16 features: voice in/out, server OCR, chat history sync,
   share links, answers from a web link, and exam/study mode.
   Security: every server/model string is rendered with textContent;
   no HTML-string sinks. Talks only to same-origin /api/* routes. */
"use strict";
(function () {
var D = window.DocuMind;
if (!D) return;
var el = D.el, toast = D.toast, state = D.state;
var $ = function (id) { return document.getElementById(id); };
var hooks = window.DocuMindHooks = window.DocuMindHooks || {};
var FS = { voice: { stt: "browser", tts: "browser" }, ocr: { ocr: "browser" }, history: { history: "local" }, study: { ai: false } };

/* ---------------- helpers ---------------- */
var SVGNS = "http://www.w3.org/2000/svg";
var PATHS = {
  mic: [["rect", { x: 9, y: 3, width: 6, height: 11, rx: 3 }], ["path", { d: "M5 11a7 7 0 0 0 14 0" }], ["line", { x1: 12, y1: 18, x2: 12, y2: 21 }]],
  link: [["path", { d: "M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7" }], ["path", { d: "M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7" }]],
  cap: [["path", { d: "M2 9l10-5 10 5-10 5z" }], ["path", { d: "M6 11v5c3 2 9 2 12 0v-5" }]],
  more: [["circle", { cx: 5, cy: 12, r: 1.3 }], ["circle", { cx: 12, cy: 12, r: 1.3 }], ["circle", { cx: 19, cy: 12, r: 1.3 }]]
};
function svg(name, size) {
  var s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("width", size || 20); s.setAttribute("height", size || 20); s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "1.8");
  s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true");
  s.setAttribute("class", "ic");
  (PATHS[name] || []).forEach(function (p) { var n = document.createElementNS(SVGNS, p[0]); Object.keys(p[1]).forEach(function (k) { n.setAttribute(k, p[1][k]); }); s.appendChild(n); });
  return s;
}
function ownerKey() {
  var k = null;
  try { k = localStorage.getItem("dmi_owner"); } catch (e) { /* private mode */ }
  if (!k || !/^[a-f0-9]{32,64}$/.test(k)) {
    var a = new Uint8Array(16); crypto.getRandomValues(a);
    k = Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
    try { localStorage.setItem("dmi_owner", k); } catch (e) { /* ignore */ }
  }
  return k;
}
function call(path, method, body) {
  var headers = { "Accept": "application/json", "X-DocuMind-Owner": ownerKey() };
  if (method && method !== "GET") { headers["X-DocuMind-Request"] = "1"; headers["Content-Type"] = "application/json"; }
  return fetch(path, { method: method || "GET", headers: headers, credentials: "same-origin", body: body ? JSON.stringify(body) : undefined })
    .then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (d) {
        if (!res.ok) { var e = new Error(res.status === 429 ? "Too many requests right now. Please wait a minute." : (d.error || ("Request failed (" + res.status + ")"))); e.status = res.status; e.data = d; throw e; }
        return d;
      });
    });
}
function lang() { var l = state.replyLang || "auto"; return l === "auto" ? "" : l; }
function blobToB64(blob) {
  return new Promise(function (ok, bad) { var r = new FileReader(); r.onload = function () { ok(String(r.result)); }; r.onerror = function () { bad(new Error("Could not read the recording.")); }; r.readAsDataURL(blob); });
}
function setQuestion(text, append) {
  var q = $("q"); if (!q) return;
  q.value = append && q.value.trim() ? q.value.trim() + " " + text : text;
  q.dispatchEvent(new Event("input", { bubbles: true })); q.focus();
}
function iconBtn(id, name, label) {
  var b = el("button", "icon-btn round feat-btn"); b.type = "button"; b.id = id;
  b.setAttribute("aria-label", label); b.title = label; b.appendChild(svg(name)); return b;
}

/* ---------------- 1. voice in ---------------- */
var rec = null, recChunks = [], recStream = null, recTimer = null, recognizer = null, voiceTurn = false, serverSttBroken = false;
var micBtn = iconBtn("mic-btn", "mic", "Speak your question");
function micState(on, label) {
  micBtn.classList.toggle("recording", !!on); micBtn.setAttribute("aria-pressed", on ? "true" : "false");
  micBtn.title = on ? "Stop and transcribe" : "Speak your question"; micBtn.setAttribute("aria-label", micBtn.title);
  var hint = $("comp-hint"); if (hint) hint.textContent = label || "DocuMind AI can make mistakes. Check important information with the sources.";
}
function speechRecognitionCtor() { return window.SpeechRecognition || window.webkitSpeechRecognition || null; }
function browserListen() {
  var Ctor = speechRecognitionCtor();
  if (!Ctor) { toast("Voice input isn't supported in this browser. Try Chrome or Edge."); return; }
  var info = D.langInfo(lang() || "en") || {};
  recognizer = new Ctor(); recognizer.lang = info.tts || "en-IN"; recognizer.interimResults = true; recognizer.continuous = false;
  var base = $("q").value.trim();
  recognizer.onresult = function (e) {
    var txt = ""; for (var i = 0; i < e.results.length; i++) txt += e.results[i][0].transcript;
    setQuestion((base ? base + " " : "") + txt.trim());
  };
  recognizer.onerror = function (e) { if (e.error === "not-allowed") toast("Allow microphone access to use voice input."); else if (e.error !== "aborted" && e.error !== "no-speech") toast("Voice input stopped (" + e.error + ")."); };
  recognizer.onend = function () { recognizer = null; micState(false); };
  try { recognizer.start(); voiceTurn = true; micState(true, "Listening in " + (info.name || "English") + "… tap the mic to stop."); }
  catch (e) { recognizer = null; toast("Couldn't start voice input."); }
}
function stopRecording() {
  if (recognizer) { recognizer.stop(); return; }
  if (rec && rec.state !== "inactive") rec.stop();
}
function serverRecord() {
  navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
    recStream = stream; recChunks = [];
    var mime = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"].filter(function (m) { return window.MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(m); })[0] || "";
    rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
    rec.ondataavailable = function (e) { if (e.data && e.data.size) recChunks.push(e.data); };
    rec.onstop = function () {
      clearTimeout(recTimer); stream.getTracks().forEach(function (t) { t.stop(); });
      var type = (rec.mimeType || mime || "audio/webm").split(";")[0];
      var blob = new Blob(recChunks, { type: type }); rec = null;
      if (blob.size < 1200) { micState(false); toast("I didn't hear anything. Tap the mic and speak."); return; }
      micState(false, "Transcribing your voice…"); micBtn.disabled = true;
      blobToB64(blob).then(function (b64) {
        return call("/api/voice/transcribe", "POST", { audio_base64: b64, mime: type, language: lang() });
      }).then(function (d) {
        if (!d.text) { toast("I couldn't make out any words. Please try again."); return; }
        voiceTurn = true; setQuestion(d.text, true);
      }).catch(function (e) {
        if (e.data && e.data.fallback === "browser") {
          serverSttBroken = true;
          toast(speechRecognitionCtor() ? "Server voice recognition is unavailable; tap the mic again to use your browser's." : (e.message || "Voice recognition is unavailable."));
        } else toast(e.message || "Voice recognition failed.");
      }).then(function () { micBtn.disabled = false; micState(false); });
    };
    rec.start(); micState(true, "Recording… tap the mic again to stop (max 2 minutes).");
    recTimer = setTimeout(stopRecording, 120000);
  }).catch(function () { toast("Allow microphone access to use voice input."); micState(false); });
}
micBtn.addEventListener("click", function () {
  if (micBtn.classList.contains("recording")) { stopRecording(); return; }
  var canRecord = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  if (FS.voice.stt === "server" && canRecord && !serverSttBroken) serverRecord();
  else browserListen();
});

/* ---------------- 1b. voice out ---------------- */
var audioEl = null;
hooks.stopAudio = function () { if (audioEl) { try { audioEl.pause(); } catch (e) { /* ignore */ } audioEl = null; } };
hooks.speakFallback = function (btn, text, code, stop) {
  if (FS.voice.tts !== "browser+server") return false;
  call("/api/voice/speak", "POST", { text: D.plainText(text).slice(0, 600), language: code }).then(function (d) {
    audioEl = new Audio("data:" + d.mime + ";base64," + d.audio_base64);
    audioEl.onended = audioEl.onerror = function () { stop(); };
    return audioEl.play();
  }).catch(function (e) { toast(e.message || "No voice available for that language."); stop(); });
  return true;
};
var linkSources = {};
function linkCitations(data, card) {
  var cites = (data && data.citations) || [];
  var hit = null;
  cites.forEach(function (c) { if (c && linkSources[c.source]) { c.url = c.url || linkSources[c.source].url; c.title = linkSources[c.source].title || c.title; hit = hit || linkSources[c.source]; } });
  if (!hit || !card) return;
  var p = el("p", "link-src"); p.appendChild(document.createTextNode("Answered from: "));
  var a = el("a", "", hit.title || hit.url); a.href = hit.url; a.target = "_blank"; a.rel = "noopener nofollow"; p.appendChild(a);
  card.appendChild(p);
  var c = D.currentChat(); var last = c && c.turns[c.turns.length - 1];
  if (last && last.data) { last.data.citations = cites; D.saveChats(); }
}
hooks.answerDone = function (data, card) {
  linkCitations(data, card);
  if (!voiceTurn) return;
  voiceTurn = false;
  if (!data || data.mode === "error" || data.mode === "stopped") return;
  var b = card && card.querySelector('button[aria-label="Read answer aloud"]');
  if (b && !b.hidden) b.click();
};

/* ---------------- 2. OCR ---------------- */
var TESS = { en: "eng", hi: "hin", te: "tel", ta: "tam", kn: "kan", ml: "mal", bn: "ben", mr: "mar", gu: "guj", pa: "pan", or: "ori", ur: "urd", as: "asm", sa: "san", de: "deu" };
hooks.ocrLangs = function () { var c = TESS[lang()]; return !c || c === "eng" || c === "hin" ? "eng+hin" : "eng+" + c; };
function imageToDataUrl(image) {
  if (image && image.toDataURL) return Promise.resolve(image.toDataURL("image/jpeg", 0.9));
  if (image instanceof Blob) return blobToB64(image);
  return Promise.resolve(null);
}
hooks.serverOcr = function (image, report) {
  if (FS.ocr.ocr === "browser") return null;
  return imageToDataUrl(image).then(function (url) {
    if (!url || url.length > 11 * 1024 * 1024) return null;
    (report || toast)("Reading text with AI OCR…");
    return call("/api/ocr", "POST", { image_base64: url, language: lang() }).then(function (d) { return d.text || ""; });
  }).catch(function (e) { (report || toast)((e && e.message ? e.message + " " : "") + "Reading it in your browser instead…"); return null; });
};

/* ---------------- 3. chat history + share links ---------------- */
var synced = {}, syncTimer = null, suppressSync = false;
function serverHistory() { return FS.history.history === "supabase"; }
function toServerChat(c) { return { id: c.id, title: c.title || "Untitled chat", updated: c.updated || Date.now(), turns: c.turns || [] }; }
hooks.chatsSaved = function (chats) {
  if (!serverHistory() || suppressSync) return;
  clearTimeout(syncTimer);
  syncTimer = setTimeout(function () {
    chats.forEach(function (c) {
      if (!c.turns || !c.turns.length || synced[c.id] === c.updated) return;
      synced[c.id] = c.updated;
      call("/api/history/save", "POST", toServerChat(c)).catch(function () { delete synced[c.id]; });
    });
  }, 1200);
};
hooks.chatDeleted = function (id) { if (serverHistory()) call("/api/history/" + encodeURIComponent(id), "DELETE").catch(function () { /* offline */ }); };
function loadServerHistory() {
  if (!serverHistory()) return;
  call("/api/history").then(function (d) {
    if (!d || d.backend !== "supabase" || !Array.isArray(d.chats)) return;
    var byId = {}; state.chats.forEach(function (c) { byId[c.id] = c; });
    d.chats.forEach(function (s) {
      var local = byId[s.id];
      if (local && (local.updated || 0) >= (s.updated || 0)) { synced[s.id] = local.updated; return; }
      var turns = (s.turns || []).map(function (t) {
        return t.role === "assistant" ? { role: "assistant", content: t.content, question: t.question || "", data: { answer: t.content, citations: t.citations || [] } } : t;
      });
      var c = { id: s.id, title: s.title, updated: s.updated, turns: turns };
      synced[s.id] = s.updated;
      if (local) Object.assign(local, c); else state.chats.push(c);
    });
    suppressSync = true; D.saveChats(); suppressSync = false;
  }).catch(function () { /* stays local */ });
}
function renameChat(c) {
  var t = prompt("Rename chat", c.title || "");
  if (t === null) return;
  t = t.replace(/\\s+/g, " ").trim().slice(0, 120); if (!t) return;
  c.title = t; if (state.currentId === c.id) $("chat-title").textContent = t;
  suppressSync = true; D.saveChats(); suppressSync = false;
  if (serverHistory()) call("/api/history/rename", "POST", { id: c.id, title: t }).catch(function () { /* offline */ });
  toast("Chat renamed");
}
function deleteChat(c) {
  if (!confirm("Delete \\u201c" + (c.title || "this chat") + "\\u201d?")) return;
  state.chats = state.chats.filter(function (x) { return x.id !== c.id; });
  D.state.chats = state.chats;
  if (state.currentId === c.id) D.newChat();
  D.saveChats(); hooks.chatDeleted(c.id); toast("Chat deleted");
}
function shareChat(c) {
  toast("Creating a share link…");
  call("/api/share", "POST", { title: c.title, turns: c.turns }).then(function (d) {
    var url = location.origin + d.url;
    var body = D.openSheet("Share chat");
    body.appendChild(el("p", "", "Anyone with this link can read this chat. They can't see your other chats or reply in it."));
    var inp = el("input", "share-url"); inp.type = "text"; inp.readOnly = true; inp.value = url;
    inp.setAttribute("aria-label", "Share link"); body.appendChild(inp);
    var row = el("div", "row feat-row");
    var copy = el("button", "btn primary", "Copy link"); copy.type = "button";
    copy.addEventListener("click", function () { D.copyText(url).then(function () { toast("Link copied"); }); });
    var open = el("a", "btn", "Open"); open.href = d.url; open.target = "_blank"; open.rel = "noopener";
    row.appendChild(copy); row.appendChild(open);
    if (navigator.share) { var ns = el("button", "btn", "Share…"); ns.type = "button"; ns.addEventListener("click", function () { navigator.share({ title: c.title || "DocuMind AI chat", url: url }).catch(function () { /* cancelled */ }); }); row.appendChild(ns); }
    body.appendChild(row);
    if (!d.persistent) body.appendChild(el("p", "muted", "Note: this server has no permanent database configured, so the link may stop working after a restart."));
    D.copyText(url).then(function () { toast("Share link copied"); });
  }).catch(function (e) { toast(e.message || "Couldn't create a share link."); });
}
hooks.shareChat = function (c) { shareChat(c); return true; };
var openMenu = null;
function closeMenu() { if (openMenu) { openMenu.remove(); openMenu = null; } }
document.addEventListener("click", function (e) { if (openMenu && !openMenu.contains(e.target)) closeMenu(); }, true);
document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeMenu(); });
hooks.chatItem = function (li, c) {
  var more = el("button", "more"); more.type = "button"; more.appendChild(svg("more", 16));
  more.setAttribute("aria-label", "Options for chat: " + (c.title || "Untitled")); more.setAttribute("aria-haspopup", "menu");
  more.addEventListener("click", function (e) {
    e.stopPropagation(); closeMenu();
    var m = el("div", "chat-menu"); m.setAttribute("role", "menu");
    [["Share", function () { shareChat(c); }], ["Rename", function () { renameChat(c); }], ["Delete", function () { deleteChat(c); }]].forEach(function (it) {
      var b = el("button", it[0] === "Delete" ? "danger" : "", it[0]); b.type = "button"; b.setAttribute("role", "menuitem");
      b.addEventListener("click", function (ev) { ev.stopPropagation(); closeMenu(); it[1](); }); m.appendChild(b);
    });
    li.appendChild(m); openMenu = m; m.firstChild.focus();
  });
  var del = li.querySelector("button.del"); if (del) del.hidden = true;
  li.appendChild(more);
};

/* ---------------- 4. answer from a web link ---------------- */
var URL_RE = /(https?:\\/\\/[^\\s<>"']+|(?:^|\\s)(?:www\\.)[^\\s<>"']+\\.[a-z]{2,}[^\\s<>"']*)/i;
function readLink(url, question) {
  var host = url; try { host = new URL(/^https?:/i.test(url) ? url : "https://" + url).hostname; } catch (e) { /* keep */ }
  toast("Reading " + host + "…"); micState(false, "Reading " + host + "…");
  return call("/api/link", "POST", { url: url, session_id: D.sessionId() }).then(function (d) {
    micState(false); D.refreshUploads(); linkSources[d.source] = { url: d.url, title: d.title };
    var q = question || ("Summarise this page in simple points: " + d.url);
    D.ask(q, { source: d.source });
    return d;
  }).catch(function (e) { micState(false); toast(e.message || "Couldn't read that link."); setQuestion((question ? question + " " : "") + url); throw e; });
}
hooks.beforeAsk = function (text) {
  var m = text.match(URL_RE);
  if (!m || state.asking) return false;
  var url = m[0].trim().replace(/[).,;!?]+$/, "");
  var question = text.replace(m[0], " ").replace(/\\s+/g, " ").trim();
  if (question.length < 3) question = "";
  readLink(url, question || "").catch(function () { /* toast shown */ });
  return true;
};
function linkPanel() {
  var body = D.openSheet("Ask about a web page");
  body.appendChild(el("p", "muted", "Paste a link to a public web page or PDF. DocuMind reads it and answers with citations from that page. Tip: you can also paste a link straight into the message box."));
  var u = el("input", ""); u.type = "url"; u.placeholder = "https://…"; u.required = true;
  var qq = el("input", ""); qq.type = "text"; qq.placeholder = "e.g. What are the eligibility rules? (optional)";
  body.appendChild(D.field("Web link", u, "link-url")); body.appendChild(D.field("Your question", qq, "link-q"));
  var go = el("button", "btn primary", "Read and answer"); go.type = "button";
  go.addEventListener("click", function () {
    var v = u.value.trim(); if (!v) { u.focus(); return; }
    go.disabled = true; D.closeSheet();
    readLink(v, qq.value.trim()).catch(function () { /* toast */ }).then(function () { go.disabled = false; });
  });
  body.appendChild(go); setTimeout(function () { u.focus(); }, 30);
}
var linkBtn = iconBtn("link-btn", "link", "Ask about a web link");
linkBtn.addEventListener("click", linkPanel);

/* ---------------- 5. exam and study mode ---------------- */
function studyPanel() {
  var body = D.openSheet("Study mode");
  body.appendChild(el("p", "muted", "Make a practice quiz (MCQs with an answer key) or flashcards from your document, your notes or a topic."));
  var form = el("div", "study-form"); body.appendChild(form);
  var src = el("select", "");
  var uploads = state.uploads || [];
  uploads.forEach(function (d) { var o = el("option", "", d.title || d.source); o.value = "doc:" + d.source; src.appendChild(o); });
  if (uploads.length > 1) { var all = el("option", "", "All my uploads"); all.value = "doc:__uploads__"; src.appendChild(all); }
  var ot = el("option", "", "A topic"); ot.value = "topic"; src.appendChild(ot);
  var op = el("option", "", "Paste my notes"); op.value = "text"; src.appendChild(op);
  form.appendChild(D.field("Make it from", src, "study-src"));
  var topic = el("input", ""); topic.type = "text"; topic.placeholder = "e.g. Indian Constitution, photosynthesis, GST";
  var topicField = D.field("Topic", topic, "study-topic");
  var notes = el("textarea", ""); notes.placeholder = "Paste a chapter or your notes…";
  var notesField = D.field("Notes", notes, "study-notes");
  form.appendChild(topicField); form.appendChild(notesField);
  var count = el("select", ""); [5, 8, 10, 15].forEach(function (n) { var o = el("option", "", n + " questions"); o.value = n; if (n === 8) o.selected = true; count.appendChild(o); });
  form.appendChild(D.field("How many", count, "study-count"));
  var lsel = el("select", ""); var ao = el("option", "", "Same as the material"); ao.value = ""; lsel.appendChild(ao);
  D.langs().forEach(function (l) { var o = el("option", "", l.name + (l.native && l.native !== l.name ? " · " + l.native : "")); o.value = l.code; if (l.code === lang()) o.selected = true; lsel.appendChild(o); });
  form.appendChild(D.field("Language", lsel, "study-lang"));
  function sync() { topicField.hidden = src.value !== "topic"; notesField.hidden = src.value !== "text"; }
  src.addEventListener("change", sync); sync();
  var row = el("div", "row feat-row");
  var quizB = el("button", "btn primary", "Start quiz"); quizB.type = "button";
  var cardB = el("button", "btn", "Flashcards"); cardB.type = "button";
  row.appendChild(quizB); row.appendChild(cardB); form.appendChild(row);
  var out = el("div", "study-out"); out.setAttribute("aria-live", "polite"); body.appendChild(out);
  function make(kind) {
    var payload = { session_id: D.sessionId(), count: Number(count.value), language: lsel.value };
    if (src.value === "topic") { if (!topic.value.trim()) { topic.focus(); return; } payload.topic = topic.value.trim(); }
    else if (src.value === "text") { if (notes.value.trim().length < 80) { toast("Paste a bit more text (a paragraph or two)."); notes.focus(); return; } payload.text = notes.value; }
    else payload.source = src.value.slice(4);
    quizB.disabled = cardB.disabled = true;
    while (out.firstChild) out.removeChild(out.firstChild);
    out.appendChild(el("p", "muted", "Preparing your " + (kind === "quiz" ? "quiz" : "flashcards") + "…"));
    call("/api/study", "POST", payload).then(function (d) {
      var s = d.study; form.hidden = true;
      var back = el("button", "btn small ghost study-back", "← Change settings"); back.type = "button";
      back.addEventListener("click", function () { form.hidden = false; back.remove(); while (out.firstChild) out.removeChild(out.firstChild); });
      out.parentNode.insertBefore(back, out);
      if (kind === "quiz" && s.mcqs.length) runQuiz(out, s); else runCards(out, s);
    }).catch(function (e) {
      while (out.firstChild) out.removeChild(out.firstChild); out.appendChild(el("p", "err", e.message || "Couldn't make a study set."));
    }).then(function () { quizB.disabled = cardB.disabled = false; });
  }
  quizB.addEventListener("click", function () { make("quiz"); });
  cardB.addEventListener("click", function () { make("cards"); });
}
function methodNote(s) { return s.method === "ai" ? "Written by DocuMind AI from your material." : "Made offline from your material's own sentences."; }
function answerKeyText(s) {
  return s.title + "\\n\\n" + s.mcqs.map(function (m, i) {
    return (i + 1) + ". " + m.question + "\\n" + m.options.map(function (o, j) { return "   " + "ABCD"[j] + ") " + o; }).join("\\n") +
      "\\n   Answer: " + "ABCD"[m.answer_index] + ") " + m.options[m.answer_index] + (m.explanation ? "\\n   Why: " + m.explanation : "");
  }).join("\\n\\n") + "\\n\\n- DocuMind AI study mode";
}
function runQuiz(out, s) {
  var i = 0, score = 0, answers = [];
  function clear() { while (out.firstChild) out.removeChild(out.firstChild); }
  function show() {
    clear();
    if (i >= s.mcqs.length) return finish();
    var m = s.mcqs[i];
    out.appendChild(el("div", "quiz-progress", "Question " + (i + 1) + " of " + s.mcqs.length + " · Score " + score));
    var bar = el("div", "quiz-bar"); var fill = el("span", ""); fill.style.width = Math.round(i / s.mcqs.length * 100) + "%"; bar.appendChild(fill); out.appendChild(bar);
    out.appendChild(el("h3", "quiz-q", m.question));
    var list = el("div", "quiz-options"); list.setAttribute("role", "group");
    var expl = el("p", "quiz-expl"); expl.hidden = true;
    var next = el("button", "btn primary", i + 1 < s.mcqs.length ? "Next question" : "See my score"); next.type = "button"; next.hidden = true;
    next.addEventListener("click", function () { i++; show(); });
    m.options.forEach(function (o, j) {
      var b = el("button", "quiz-opt"); b.type = "button";
      b.appendChild(el("span", "letter", "ABCD"[j])); b.appendChild(el("span", "", o));
      b.addEventListener("click", function () {
        if (list.classList.contains("done")) return;
        list.classList.add("done");
        var right = j === m.answer_index; if (right) score++;
        answers.push(right);
        Array.prototype.forEach.call(list.children, function (x, k) { x.disabled = true; if (k === m.answer_index) x.classList.add("right"); else if (k === j) x.classList.add("wrong"); });
        expl.textContent = (right ? "Correct! " : "Not quite. The answer is " + "ABCD"[m.answer_index] + ". ") + (m.explanation || "");
        expl.className = "quiz-expl " + (right ? "okc" : "err"); expl.hidden = false; next.hidden = false; next.focus();
      });
      list.appendChild(b);
    });
    out.appendChild(list); out.appendChild(expl); out.appendChild(next);
    out.appendChild(el("p", "muted small", methodNote(s)));
    var first = list.querySelector("button"); if (first) first.focus();
  }
  function finish() {
    var pct = Math.round(score / s.mcqs.length * 100);
    var box = el("div", "quiz-score");
    box.appendChild(el("div", "big", score + " / " + s.mcqs.length));
    box.appendChild(el("div", "", pct + "% · " + (pct >= 80 ? "Excellent work!" : pct >= 50 ? "Good effort. Review the ones you missed." : "Keep practising. Read the answer key below.")));
    out.appendChild(box);
    var row = el("div", "row feat-row");
    var retry = el("button", "btn primary", "Retry quiz"); retry.type = "button"; retry.addEventListener("click", function () { i = 0; score = 0; answers = []; show(); });
    var dl = el("button", "btn", "Download answer key"); dl.type = "button";
    dl.addEventListener("click", function () { D.download((s.title || "quiz").replace(/[^\\p{L}\\p{N}]+/gu, "-").slice(0, 40) + "-answer-key.txt", new Blob([answerKeyText(s)], { type: "text/plain;charset=utf-8" })); });
    var cards = el("button", "btn", "Flashcards"); cards.type = "button"; cards.addEventListener("click", function () { runCards(out, s); });
    row.appendChild(retry); row.appendChild(dl); row.appendChild(cards); out.appendChild(row);
    var key = el("details", "quiz-key"); key.appendChild(el("summary", "", "Answer key"));
    var ol = el("ol", "");
    s.mcqs.forEach(function (m, k) {
      var li = el("li", answers[k] ? "right" : "wrong");
      li.appendChild(el("div", "", m.question));
      li.appendChild(el("strong", "", "ABCD"[m.answer_index] + ") " + m.options[m.answer_index]));
      if (m.explanation) li.appendChild(el("div", "muted", m.explanation));
      ol.appendChild(li);
    });
    key.appendChild(ol); out.appendChild(key);
  }
  show();
}
function runCards(out, s) {
  var cards = s.flashcards || [], i = 0;
  while (out.firstChild) out.removeChild(out.firstChild);
  if (!cards.length) { out.appendChild(el("p", "err", "No flashcards could be made from that material.")); return; }
  var counter = el("div", "quiz-progress");
  var card = el("button", "flashcard"); card.type = "button";
  var face = el("div", "face"); var hint = el("div", "hint muted"); card.appendChild(face); card.appendChild(hint);
  var flipped = false;
  function render() {
    counter.textContent = "Card " + (i + 1) + " of " + cards.length;
    face.textContent = flipped ? cards[i].back : cards[i].front;
    hint.textContent = flipped ? "Answer · tap to flip back" : "Tap to reveal the answer";
    card.classList.toggle("flipped", flipped);
    card.setAttribute("aria-label", (flipped ? "Answer: " : "Question: ") + face.textContent);
  }
  card.addEventListener("click", function () { flipped = !flipped; render(); });
  var row = el("div", "row feat-row");
  var prev = el("button", "btn", "Previous"); prev.type = "button"; prev.addEventListener("click", function () { i = (i - 1 + cards.length) % cards.length; flipped = false; render(); });
  var next = el("button", "btn primary", "Next card"); next.type = "button"; next.addEventListener("click", function () { i = (i + 1) % cards.length; flipped = false; render(); });
  row.appendChild(prev); row.appendChild(next);
  if (s.mcqs && s.mcqs.length) { var qz = el("button", "btn", "Take the quiz"); qz.type = "button"; qz.addEventListener("click", function () { runQuiz(out, s); }); row.appendChild(qz); }
  out.appendChild(counter); out.appendChild(card); out.appendChild(row); out.appendChild(el("p", "muted small", methodNote(s)));
  render(); card.focus();
}

/* ---------------- mount ---------------- */
function mount() {
  var send = $("send-btn");
  if (send && !$("mic-btn")) { send.parentNode.insertBefore(micBtn, send); }
  var attach = $("attach-btn");
  if (attach && !$("link-btn")) attach.parentNode.insertBefore(linkBtn, attach.nextSibling);
  var nav = document.querySelector(".rail-nav");
  if (nav && !$("study-nav")) {
    var b = el("button", "rail-item"); b.type = "button"; b.id = "study-nav";
    b.appendChild(svg("cap")); b.appendChild(el("span", "", "Study mode"));
    b.addEventListener("click", function () { D.closeRail(); studyPanel(); });
    nav.insertBefore(b, nav.firstChild);
  }
  D.renderChatList();
}
mount();
call("/api/features/status").then(function (s) {
  FS = s || FS; document.documentElement.setAttribute("data-features", "ready");
  loadServerHistory();
}).catch(function () { /* offline: browser fallbacks stay on */ });
var qs = new URLSearchParams(location.search);
if (qs.get("panel") === "study") studyPanel();
if (qs.get("panel") === "link") linkPanel();
window.DocuMindFeatures = { studyPanel: studyPanel, linkPanel: linkPanel, shareChat: shareChat, readLink: readLink };
})();
"""

FEATURES_CSS = """/* DocuMind AI v16 features (voice, links, study mode, chat menu, share). Uses the India UI tokens. */
.feat-btn{color:var(--ink2)}
.feat-btn:hover{color:var(--ink)}
#mic-btn.recording{color:#fff;background:#d93025;animation:dmi-pulse 1.4s ease-in-out infinite}
@keyframes dmi-pulse{0%,100%{box-shadow:0 0 0 0 rgba(217,48,37,.45)}50%{box-shadow:0 0 0 7px rgba(217,48,37,0)}}
@media (prefers-reduced-motion:reduce){#mic-btn.recording{animation:none}}
.chat-list li button.more{background:none;border:0;cursor:pointer;color:var(--muted);padding:6px 8px;border-radius:8px;opacity:0;display:grid;place-items:center}
.chat-list li.chat:hover button.more,.chat-list li.chat:focus-within button.more,.chat-list li.chat[aria-current="true"] button.more{opacity:1}
.chat-list li button.more:hover{color:var(--ink);background:var(--line)}
@media (hover:none){.chat-list li button.more{opacity:1}}
.chat-menu{position:absolute;right:4px;top:100%;z-index:40;background:var(--bg);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow-pop);padding:6px;min-width:150px;display:flex;flex-direction:column}
.chat-menu button{background:none;border:0;text-align:left;padding:8px 12px;border-radius:8px;cursor:pointer;font-size:.9rem}
.chat-menu button:hover,.chat-menu button:focus-visible{background:var(--hover)}
.chat-menu button.danger{color:var(--bad)}
.main:not(.is-empty) #share-btn{display:inline-flex}
.share-url{width:100%;border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--surface);font-family:var(--font-mono);font-size:.85rem;margin:6px 0 12px}
.feat-row{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 12px}
.feat-row a.btn{text-decoration:none;color:inherit}
.small{font-size:.82rem}
.link-src{font-size:.85rem;color:var(--muted);margin:8px 0 0}
.link-src a{color:var(--link);word-break:break-all}
.study-out{margin-top:8px}
.quiz-progress{font-size:.82rem;color:var(--muted);font-weight:600;margin-bottom:6px}
.quiz-bar{height:4px;background:var(--line);border-radius:4px;overflow:hidden;margin-bottom:12px}
.quiz-bar span{display:block;height:100%;background:var(--accent);transition:width .3s}
.quiz-q{font-size:1.02rem;font-weight:600;margin:0 0 12px;line-height:1.5}
.quiz-options{display:grid;gap:8px;margin-bottom:10px}
.quiz-opt{display:flex;gap:10px;align-items:flex-start;text-align:left;border:1px solid var(--line);background:var(--bg);border-radius:12px;padding:10px 12px;cursor:pointer;line-height:1.45}
.quiz-opt:hover:not([disabled]){background:var(--hover)}
.quiz-opt .letter{flex:none;width:24px;height:24px;border-radius:50%;display:grid;place-items:center;background:var(--surface);font-size:.78rem;font-weight:700}
.quiz-opt.right{border-color:var(--ok);background:color-mix(in srgb,var(--ok) 12%,var(--bg))}
.quiz-opt.right .letter{background:var(--ok);color:#fff}
.quiz-opt.wrong{border-color:var(--bad);background:color-mix(in srgb,var(--bad) 10%,var(--bg))}
.quiz-opt.wrong .letter{background:var(--bad);color:#fff}
.quiz-opt[disabled]{cursor:default;opacity:1}
.quiz-expl{margin:4px 0 12px;font-size:.92rem}
.quiz-score{text-align:center;border:1px solid var(--line);border-radius:16px;padding:18px;margin-bottom:12px;background:var(--surface)}
.quiz-score .big{font-size:2rem;font-weight:700}
.quiz-key ol{padding-left:20px}
.quiz-key li{margin-bottom:10px}
.quiz-key li.wrong>strong{color:var(--bad)}
.quiz-key li.right>strong{color:var(--ok)}
.flashcard{display:flex;flex-direction:column;justify-content:center;gap:10px;width:100%;min-height:190px;border:1px solid var(--line);border-radius:16px;background:var(--bg);box-shadow:var(--shadow);padding:20px;cursor:pointer;text-align:center;font-size:1.02rem;line-height:1.5;margin-bottom:10px}
.flashcard.flipped{background:var(--surface)}
.flashcard .hint{font-size:.8rem}
/* read-only shared chat page */
.share-page{max-width:var(--col);margin:0 auto;padding:16px 18px 60px}
.share-top{display:flex;align-items:center;gap:10px;padding:8px 0 14px;border-bottom:1px solid var(--line);margin-bottom:18px}
.share-top .brand{display:flex;align-items:center;gap:8px;font-weight:700;flex:1}
.share-top a{text-decoration:none}
.share-title{font-size:1.4rem;margin:6px 0 4px}
.share-meta{color:var(--muted);font-size:.85rem;margin-bottom:22px}
.share-turn{margin:0 0 20px}
.share-turn.user{display:flex;justify-content:flex-end}
.share-turn.user .bubble{background:var(--surface);border-radius:18px;padding:10px 16px;max-width:80%;white-space:pre-wrap}
.share-turn.assistant .md{white-space:normal}
.share-turn.assistant pre{background:var(--code-bg);color:var(--code-ink);padding:12px;border-radius:10px;overflow:auto;font-family:var(--font-mono);font-size:.88rem}
.share-cites{font-size:.85rem;color:var(--muted);margin-top:6px}
.share-cites a{color:var(--link)}
.share-foot{margin-top:30px;padding-top:16px;border-top:1px solid var(--line);display:flex;gap:8px;flex-wrap:wrap;align-items:center}
"""

SHARE_HTML = """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex">
<title>Shared chat · DocuMind AI</title>
<link rel="stylesheet" href="/static/india.css">
<link rel="stylesheet" href="/static/features.css">
</head>
<body>
<main class="share-page" id="share">
  <header class="share-top">
    <div class="brand"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9.2"/><circle cx="12" cy="12" r="1.8" fill="currentColor" stroke="none"/><path d="M12 3v7M12 14v7M3 12h7M14 12h7"/></svg><span>DocuMind AI</span></div>
    <a class="btn small" href="/">Try DocuMind AI</a>
  </header>
  <h1 class="share-title" id="share-title">Loading shared chat…</h1>
  <div class="share-meta" id="share-meta">Read-only</div>
  <div id="share-turns"></div>
  <footer class="share-foot" id="share-foot" hidden>
    <button class="btn primary" type="button" id="continue-btn">Continue this chat</button>
    <span class="muted small">Shared conversations are read-only. Continuing makes a private copy in your browser.</span>
  </footer>
</main>
<script src="/static/share.js" defer></script>
</body>
</html>
"""

SHARE_JS = """/* Read-only shared chat page (v16). textContent only, no HTML sinks. */
"use strict";
(function () {
var $ = function (id) { return document.getElementById(id); };
function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; }
try { var th = JSON.parse(localStorage.getItem("dmi_theme") || "null"); if (th === "dark" || th === "light") document.documentElement.setAttribute("data-theme", th); else if (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches) document.documentElement.setAttribute("data-theme", "dark"); } catch (e) { /* ignore */ }
var FENCE = "\\x60\\x60\\x60";
function renderText(container, text) {
  var parts = String(text || "").split(FENCE);
  parts.forEach(function (part, i) {
    if (i % 2 === 1) { var pre = el("pre"); pre.appendChild(el("code", "", part.replace(/^[a-zA-Z0-9_+-]*\\n/, ""))); container.appendChild(pre); return; }
    part.split(/\\n{2,}/).forEach(function (para) {
      para = para.trim(); if (!para) return;
      var p = el("p"); var lines = para.split("\\n");
      lines.forEach(function (ln, k) {
        var segs = ln.replace(/^#{1,6}\\s+/, "").split(/(\\*\\*[^*]+\\*\\*)/);
        segs.forEach(function (s) { if (/^\\*\\*[^*]+\\*\\*$/.test(s)) p.appendChild(el("strong", "", s.slice(2, -2))); else if (s) p.appendChild(document.createTextNode(s)); });
        if (k < lines.length - 1) p.appendChild(el("br"));
      });
      container.appendChild(p);
    });
  });
}
var id = (location.pathname.match(/^\\/share\\/([A-Za-z0-9_-]{8,32})/) || [])[1];
if (!id) { $("share-title").textContent = "Share link not found"; return; }
fetch("/api/share/" + encodeURIComponent(id), { headers: { "Accept": "application/json" }, credentials: "same-origin" })
  .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || "Share link not found"); return d.share; }); })
  .then(function (s) {
    document.title = (s.title || "Shared chat") + " · DocuMind AI";
    $("share-title").textContent = s.title || "Shared chat";
    $("share-meta").textContent = "Shared conversation · read-only" + (s.created ? " · " + String(s.created).slice(0, 10) : "");
    var box = $("share-turns");
    (s.turns || []).forEach(function (t) {
      if (t.hidden) return;
      var row = el("section", "share-turn " + (t.role === "user" ? "user" : "assistant"));
      if (t.role === "user") row.appendChild(el("div", "bubble", t.content));
      else {
        var md = el("div", "md"); renderText(md, t.content); row.appendChild(md);
        if (t.citations && t.citations.length) {
          var c = el("div", "share-cites"); c.appendChild(document.createTextNode("Sources: "));
          t.citations.forEach(function (ci, k) {
            if (k) c.appendChild(document.createTextNode(" · "));
            var label = (ci.n ? "[" + ci.n + "] " : "") + (ci.title || ci.source || "source");
            if (ci.url && /^https?:\\/\\//.test(ci.url)) { var a = el("a", "", label); a.href = ci.url; a.rel = "noopener nofollow"; a.target = "_blank"; c.appendChild(a); }
            else c.appendChild(document.createTextNode(label));
          });
          row.appendChild(c);
        }
      }
      box.appendChild(row);
    });
    $("share-foot").hidden = false;
    $("continue-btn").addEventListener("click", function () {
      try {
        var chats = JSON.parse(localStorage.getItem("dmi_chats") || "[]"); if (!Array.isArray(chats)) chats = [];
        var a = new Uint8Array(8); crypto.getRandomValues(a);
        var cid = "c" + Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
        chats.unshift({ id: cid, title: (s.title || "Shared chat").slice(0, 60), updated: Date.now(), turns: (s.turns || []).map(function (t) {
          return t.role === "assistant" ? { role: "assistant", content: t.content, question: t.question || "", data: { answer: t.content, citations: t.citations || [] } } : { role: "user", content: t.content, hidden: !!t.hidden };
        }) });
        localStorage.setItem("dmi_chats", JSON.stringify(chats.slice(0, 40)));
      } catch (e) { /* storage full */ }
      location.href = "/";
    });
  })
  .catch(function (e) { $("share-title").textContent = e.message || "Share link not found"; $("share-meta").textContent = ""; });
})();
"""
