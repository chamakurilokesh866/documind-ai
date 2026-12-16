/* DocuMind Studio - documents (PDF, Word, slides, Excel, CSV, Markdown,
   HTML) and email/message drafts inside the chat.
   Loaded after /static/india.js. Security: all text is rendered with
   textContent; nothing is ever sent on the user's behalf (mail/WhatsApp
   links only open the user's own app with a pre-filled draft). */
"use strict";
(function () {
var $ = function (id) { return document.getElementById(id); };
if (!$("composer") || !$("thread")) return;

function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
function lsGet(k, d) { try { var v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } }
function sessionId() { var s = lsGet("dmi_session", null); return typeof s === "string" ? s : null; }
function replyLang() { var l = lsGet("dmi_reply_lang", "auto"); return typeof l === "string" ? l : "auto"; }
function toast(msg) { var t = $("toast"); if (!t) return; t.textContent = msg; t.hidden = false; clearTimeout(toast._t); toast._t = setTimeout(function () { t.hidden = true; }, 2800); }
function scrollBottom() { var s = $("scroll"); if (s) s.scrollTop = s.scrollHeight; }
function api(path, body) {
  var opts = { method: body ? "POST" : "GET", credentials: "same-origin", headers: { "Accept": "application/json" } };
  if (body) { opts.headers["Content-Type"] = "application/json"; opts.headers["X-DocuMind-Request"] = "1"; opts.body = JSON.stringify(body); }
  return fetch(path, opts).then(function (res) {
    return res.json().catch(function () { return {}; }).then(function (d) {
      if (!res.ok) { var e = new Error(res.status === 429 ? "Too many requests right now. Please wait a minute and try again." : (d.error || ("Request failed (" + res.status + ")"))); e.status = res.status; throw e; }
      return d;
    });
  });
}
function copy(text) {
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text).then(function () { toast("Copied"); });
  var ta = el("textarea"); ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0"; document.body.appendChild(ta); ta.select();
  try { document.execCommand("copy"); toast("Copied"); } catch (e) { toast("Copy failed"); }
  ta.remove(); return Promise.resolve();
}
var SVG = "http://www.w3.org/2000/svg";
var ICONS = {
  file: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M9 13h6 M9 17h4",
  down: "M12 4v11 M7 10l5 5 5-5 M5 20h14",
  mail: "M4 6h16v12H4z M4 7l8 6 8-6",
  copy: "M9 9h10v10H9z M5 15V5h10",
  redo: "M20 11a8 8 0 1 0-2.3 5.7 M20 5v6h-6",
  print: "M7 9V4h10v5 M6 18H4v-7h16v7h-2 M7 14h10v6H7z",
  chat: "M4 5h16v11H8l-4 4z",
  spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"
};
function icon(name) {
  var s = document.createElementNS(SVG, "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", "18"); s.setAttribute("height", "18");
  s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "1.8"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true"); s.setAttribute("class", "ic");
  (ICONS[name] || "").split(" M").forEach(function (d, i) { var p = document.createElementNS(SVG, "path"); p.setAttribute("d", (i ? "M" : "") + d); s.appendChild(p); });
  return s;
}
function btn(label, cls, iconName) { var b = el("button", "btn small " + (cls || "")); b.type = "button"; if (iconName) b.appendChild(icon(iconName)); b.appendChild(document.createTextNode(label)); return b; }
function linkBtn(label, href, cls, iconName, newTab) {
  var a = el("a", "btn small " + (cls || "")); a.href = href; if (iconName) a.appendChild(icon(iconName)); a.appendChild(document.createTextNode(label));
  if (newTab) { a.target = "_blank"; a.rel = "noopener noreferrer"; } return a;
}
function iconOnly(b, label) {
  Array.prototype.slice.call(b.childNodes).forEach(function (n) { if (n.nodeType === 3) b.removeChild(n); });
  b.classList.add("icon-only"); b.setAttribute("aria-label", label); b.title = label; return b;
}
function fmtSize(n) { return n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }

var META = null;
function meta() { if (META) return Promise.resolve(META); return api("/api/studio/meta").then(function (m) { META = m; return m; }); }
function langName(code) {
  if (!META) return code;
  for (var i = 0; i < META.languages.length; i++) if (META.languages[i].code === code) return META.languages[i].native;
  return code;
}

/* ---------- chat thread helpers ---------- */
function showThread() { var w = $("welcome"); if (w) w.hidden = true; var m = $("main"); if (m) m.classList.remove("is-empty"); }
function addUser(text) { var d = el("div", "msg-user", text); $("thread").appendChild(d); return d; }
function avatar() {
  var a = document.querySelector("#thread .answer .avatar");
  if (a) return a.cloneNode(true);
  var s = el("span", "avatar"); s.setAttribute("aria-hidden", "true"); s.appendChild(icon("spark")); return s;
}
function newCard(kindLabel) {
  var card = el("article", "answer studio-card"); card.setAttribute("aria-label", "DocuMind Studio");
  card.appendChild(avatar());
  var head = el("div", "a-head"); head.appendChild(el("span", "agent", "DocuMind Studio"));
  head.appendChild(el("span", "tag", kindLabel)); card.appendChild(head);
  var status = el("div", "status studio-status"); var loom = el("span", "loom"); loom.appendChild(el("i")); loom.appendChild(el("i")); loom.appendChild(el("i"));
  status.appendChild(loom); status.appendChild(el("span", "status-text", "Working…")); card.appendChild(status);
  $("thread").appendChild(card); scrollBottom();
  return card;
}
function setStatus(card, t) { var s = card.querySelector(".status-text"); if (s) s.textContent = t; }
function clearBody(card) { Array.prototype.slice.call(card.children).forEach(function (c) { if (!c.classList.contains("avatar") && !c.classList.contains("a-head")) c.remove(); }); }
function showError(card, msg, retry) {
  clearBody(card); card.classList.add("error");
  card.appendChild(el("p", "short", msg));
  if (retry) { var r = iconOnly(btn("Try again", "", "redo"), "Try again"); r.addEventListener("click", function () { card.classList.remove("error"); retry(); }); card.appendChild(r); }
}

/* ---------- documents ---------- */
var busy = false;
function runDocument(payload, card) {
  busy = true;
  var steps = ["Planning the outline…", "Writing the content…", "Laying out PDF, Word, slides and sheets…"], n = 0;
  setStatus(card, steps[0]);
  var timer = setInterval(function () { n = Math.min(n + 1, steps.length - 1); setStatus(card, steps[n]); }, 6000);
  return api("/api/studio/document", payload).then(function (d) {
    clearInterval(timer); renderDocument(card, d.document, payload);
  }).catch(function (e) {
    clearInterval(timer); showError(card, e.message || "Could not create the document.", function () { runDocument(payload, card); });
  }).then(function () { busy = false; scrollBottom(); });
}
function renderDocument(card, doc, payload) {
  clearBody(card);
  var head = card.querySelector(".a-head");
  head.appendChild(el("span", "tag", doc.template_label));
  if (doc.language && doc.language !== "en") head.appendChild(el("span", "tag", langName(doc.language)));
  var box = el("div", "doc-card");
  var top = el("div", "doc-top"); var ic = el("div", "doc-icon"); ic.appendChild(icon("file")); top.appendChild(ic);
  var tt = el("div", "doc-titles"); var h = el("div", "doc-title", doc.title); tt.appendChild(h);
  var sub = [doc.preview.blocks + " blocks"]; if (doc.preview.tables) sub.push(doc.preview.tables + (doc.preview.tables > 1 ? " tables" : " table"));
  if (doc.sources_used && doc.sources_used.length) sub.push("from " + doc.sources_used.join(", "));
  tt.appendChild(el("div", "doc-sub", sub.join(" · "))); top.appendChild(tt); box.appendChild(top);
  if (doc.preview.excerpt) box.appendChild(el("p", "doc-excerpt", doc.preview.excerpt));
  if (doc.preview.headings && doc.preview.headings.length) {
    var ol = el("ol", "doc-outline"); doc.preview.headings.slice(0, 8).forEach(function (t) { ol.appendChild(el("li", "", t)); });
    if (doc.preview.headings.length > 8) ol.appendChild(el("li", "more-li", "+ " + (doc.preview.headings.length - 8) + " more sections"));
    box.appendChild(ol);
  }
  (doc.notes || []).forEach(function (t) { box.appendChild(el("p", "doc-note", t)); });
  var row = el("div", "dl-row");
  var html = null;
  doc.files.forEach(function (f) {
    if (f.format === "html") html = f;
    var a = linkBtn(f.label, f.url, f.format === doc.primary ? "primary" : "", "down");
    a.setAttribute("download", f.filename); a.title = f.filename + " · " + fmtSize(f.size);
    row.appendChild(a);
  });
  box.appendChild(row);
  var acts = el("div", "dl-row secondary");
  if (html) acts.appendChild(iconOnly(linkBtn("Print / Save as PDF", html.url + "?inline=1", "ghost", "print", true), "Print or save as PDF"));
  var again = iconOnly(btn("Regenerate", "ghost", "redo"), "Regenerate");
  again.addEventListener("click", function () { var c = newCard("Document"); runDocument(payload, c); });
  acts.appendChild(again);
  var edit = iconOnly(btn("Change template or format", "ghost", "spark"), "Change template or format");
  edit.addEventListener("click", function () { openStudio("document", payload); });
  acts.appendChild(edit);
  box.appendChild(acts);
  if (doc.language && doc.language !== "en" && doc.pdf_indic_shaping !== "harfbuzz")
    box.appendChild(el("p", "doc-hint", "Tip: for the sharpest " + langName(doc.language) + " lettering in PDF, use Word or \"Print / Save as PDF\"."));
  box.appendChild(el("p", "doc-hint", "Files stay available for about an hour."));
  card.appendChild(box);
}

/* ---------- drafts ---------- */
function runDraft(payload, card) {
  busy = true; setStatus(card, "Drafting…");
  return api("/api/studio/draft", payload).then(function (d) { renderDraft(card, d.draft, payload); })
    .catch(function (e) { showError(card, e.message || "Could not create the draft.", function () { runDraft(payload, card); }); })
    .then(function () { busy = false; scrollBottom(); });
}
function encode(s) { return encodeURIComponent(s); }
function renderDraft(card, d, payload) {
  clearBody(card);
  var head = card.querySelector(".a-head");
  Array.prototype.slice.call(head.querySelectorAll(".tag")).slice(1).forEach(function (t) { t.remove(); });
  var first = head.querySelector(".tag"); if (first) first.textContent = d.kind_label;
  if (d.language !== "en") head.appendChild(el("span", "tag", langName(d.language)));
  var box = el("div", "draft-card");
  var subj = null;
  if (d.kind === "email" || d.kind === "letter") {
    var sl = el("label", "draft-label", d.kind === "email" ? "Subject" : "Subject line");
    subj = el("input", "draft-subject"); subj.type = "text"; subj.value = d.subject || ""; subj.setAttribute("aria-label", "Subject");
    sl.appendChild(subj); box.appendChild(sl);
  }
  var body = el("textarea", "draft-body"); body.value = d.body || ""; body.setAttribute("aria-label", "Message"); body.rows = Math.min(16, Math.max(5, (d.body || "").split("\n").length + 1));
  box.appendChild(body);
  if (d.note) box.appendChild(el("p", "doc-note", d.note));
  var row = el("div", "dl-row");
  var cp = iconOnly(btn("Copy", "", "copy"), "Copy message");
  cp.addEventListener("click", function () { copy((subj && subj.value ? "Subject: " + subj.value + "\n\n" : "") + body.value); });
  row.appendChild(cp);
  if (subj) { var cs = iconOnly(btn("Copy subject", "", "copy"), "Copy subject"); cs.addEventListener("click", function () { copy(subj.value); }); row.appendChild(cs); }
  if (d.kind === "email" || d.kind === "letter") {
    var mail = iconOnly(linkBtn("Open in mail app", "#", "", "mail"), "Open in mail app");
    mail.addEventListener("click", function () { mail.href = "mailto:" + encode(d.to || "") + "?subject=" + encode(subj ? subj.value : "") + "&body=" + encode(body.value.slice(0, 1800)); });
    row.appendChild(mail);
  }
  if (d.kind === "whatsapp" || d.kind === "sms" || d.kind === "email") {
    var wa = iconOnly(linkBtn("WhatsApp", "#", "", "chat", true), "Send on WhatsApp");
    wa.addEventListener("click", function () { wa.href = "https://wa.me/?text=" + encode(body.value.slice(0, 1800)); });
    row.appendChild(wa);
  }
  if (d.kind === "sms") { var sms = iconOnly(linkBtn("SMS app", "#", "", "chat"), "Open in SMS app"); sms.addEventListener("click", function () { sms.href = "sms:?&body=" + encode(body.value.slice(0, 600)); }); row.appendChild(sms); }
  if (d.kind === "linkedin") { var li = iconOnly(linkBtn("Open LinkedIn", "#", "", "share", true), "Post on LinkedIn"); li.addEventListener("click", function () { copy(body.value); li.href = "https://www.linkedin.com/feed/?shareActive=true&text=" + encode(body.value.slice(0, 2800)); }); row.appendChild(li); }
  box.appendChild(row);
  var tune = el("div", "dl-row secondary");
  var regen = iconOnly(btn("Regenerate", "ghost", "redo"), "Regenerate");
  regen.addEventListener("click", function () { var p = Object.assign({}, payload, { variant: (d.variant || 0) + 1 }); var c = newCard(d.kind_label); runDraft(p, c); });
  tune.appendChild(regen);
  (META ? META.tones : [{ id: "formal", label: "Formal" }, { id: "friendly", label: "Friendly" }, { id: "short", label: "Short" }]).forEach(function (t) {
    var b = btn(t.label, "ghost chip-tone" + (t.id === d.tone ? " on" : ""));
    b.setAttribute("aria-pressed", t.id === d.tone ? "true" : "false");
    b.addEventListener("click", function () { if (t.id === d.tone) return; var c = newCard(d.kind_label); runDraft(Object.assign({}, payload, { tone: t.id, variant: 0 }), c); });
    tune.appendChild(b);
  });
  var ls = el("select", "draft-lang"); ls.setAttribute("aria-label", "Draft language");
  meta().then(function (m) {
    m.languages.forEach(function (l) { var o = el("option", "", l.native + " · " + l.name); o.value = l.code; if (l.code === d.language) o.selected = true; ls.appendChild(o); });
  }).catch(function () {});
  ls.addEventListener("change", function () { var c = newCard(d.kind_label); runDraft(Object.assign({}, payload, { language: ls.value, variant: 0 }), c); });
  tune.appendChild(ls);
  if (d.kind === "letter" || d.kind === "email") {
    var asDoc = iconOnly(btn("Make it a PDF / Word", "ghost", "file"), "Make it a PDF or Word file");
    asDoc.addEventListener("click", function () {
      var paras = body.value.split(/\n{2,}/).map(function (p) { return { type: "paragraph", text: p }; });
      if (subj && subj.value) paras.splice(0, 0, { type: "paragraph", text: "**Subject: " + subj.value + "**" });
      var c = newCard("Document");
      runDocument({ prompt: payload.prompt, template: payload.template || "letter_formal", format: "pdf", language: d.language,
        doc: { title: subj && subj.value ? subj.value : "Letter", blocks: paras }, session_id: sessionId(), use_uploads: false }, c);
    });
    tune.appendChild(asDoc);
  }
  box.appendChild(tune);
  box.appendChild(el("p", "doc-hint", "Nothing is sent automatically — review it, then send it yourself."));
  card.appendChild(box);
}

/* ---------- routing chat messages ---------- */
var HINT = /(pdf|docx?|word|pptx?|power ?point|slides?|presentation|deck|excel|xlsx|spreadsheet|csv|markdown|html|report|resume|r[eé]sum[eé]|\bcv\b|bio-?data|letter|invoice|bill|quotation|minutes|proposal|assignment|notes|e-?mail|\bmail|whats ?app|\bsms\b|message|\bmsg\b|linked ?in|draft|document|application|wish|caption|पीडीएफ|ईमेल|मेल|पत्र|संदेश|रिपोर्ट|बायोडाटा|आवेदन|नोट्स|बिल|ఈమెయిల్|మెయిల్|లేఖ|ఉత్తరం|సందేశం|మెసేజ్|రిపోర్ట్|నివేదిక|దరఖాస్తు|అర్జీ|బయోడేటా|మின்னஞ்சல்|மின்னஞ்சல்|கடிதம்|செய்தி|அறிக்கை|விண்ணப்பம்|ಇಮೇಲ್|ಪತ್ರ|ഇമെയിൽ|കത്ത്|ইমেল|চিঠি|ઈમેલ|પત્ર|ਪੱਤਰ|ਈਮੇਲ)/i;
var bypass = false;
function route(text, intent) {
  var q = $("q"); q.value = ""; q.dispatchEvent(new Event("input", { bubbles: true }));
  showThread(); addUser(text);
  if (intent.kind === "document") {
    var card = newCard("Document");
    runDocument({ prompt: text, template: intent.template, format: intent.format, language: intent.language, session_id: sessionId(), reply_language: replyLang() }, card);
  } else {
    var c = newCard("Draft");
    runDraft({ prompt: text, kind: intent.draft_kind, tone: intent.tone, language: intent.language, template: intent.template, reply_language: replyLang() }, c);
  }
}
document.addEventListener("submit", function (e) {
  if (!e.target || e.target.id !== "composer") return;
  if (bypass) { bypass = false; return; }
  var q = $("q"); var text = (q.value || "").trim();
  if (!text || !HINT.test(text)) return;
  e.preventDefault(); e.stopImmediatePropagation();
  if (busy) { toast("Still working on your last document…"); return; }
  busy = true;
  api("/api/studio/intent", { text: text, reply_language: replyLang() }).then(function (d) {
    busy = false;
    if (d && d.intent) route(text, d.intent);
    else { bypass = true; e.target.requestSubmit ? e.target.requestSubmit() : e.target.dispatchEvent(new Event("submit", { cancelable: true })); }
  }).catch(function () { busy = false; bypass = true; e.target.requestSubmit ? e.target.requestSubmit() : null; });
}, true);

/* ---------- Studio panel ---------- */
function field(label, input) { var f = el("div", "field"); var l = el("label", "", label); var id = "st-" + Math.random().toString(36).slice(2, 8); input.id = id; l.htmlFor = id; f.appendChild(l); f.appendChild(input); return f; }
function select(options, value) { var s = el("select"); options.forEach(function (o) { var op = el("option", "", o.label); op.value = o.id; if (o.id === value) op.selected = true; s.appendChild(op); }); return s; }
function openSheet(title) {
  $("sheet-title").textContent = title; var b = $("sheet-body"); while (b.firstChild) b.removeChild(b.firstChild);
  $("sheet").hidden = false; $("scrim").hidden = false; return b;
}
function closeSheet() { var c = $("sheet-close"); if (c) c.click(); }
function openStudio(mode, preset) {
  preset = preset || {};
  var rail = $("rail"); if (rail && rail.classList.contains("open")) { rail.classList.remove("open"); }
  meta().then(function (m) {
    var body = openSheet("Studio");
    body.appendChild(el("p", "muted", "Create documents with a clean professional layout, or draft emails and messages. Nothing is sent for you."));
    var tabs = el("div", "studio-tabs"); var tDoc = btn("Document", mode !== "draft" ? "primary" : ""); var tMsg = btn("Email / message", mode === "draft" ? "primary" : "");
    tDoc.addEventListener("click", function () { openStudio("document", preset); }); tMsg.addEventListener("click", function () { openStudio("draft", preset); });
    tabs.appendChild(tDoc); tabs.appendChild(tMsg); body.appendChild(tabs);
    var langs = [{ id: "auto", label: "Auto (same as my request)" }].concat(m.languages.map(function (l) { return { id: l.code, label: l.native + " · " + l.name }; }));
    var prompt = el("textarea"); prompt.rows = 5; prompt.value = preset.prompt || "";
    if (mode !== "draft") {
      prompt.placeholder = "e.g. Project proposal for a mobile app that helps farmers sell directly to buyers";
      body.appendChild(field("What should the document be about?", prompt));
      var tpl = select(m.templates.map(function (t) { return { id: t.id, label: t.label }; }), preset.template || "report");
      body.appendChild(field("Template", tpl));
      var fmt = select(m.formats, preset.format || "pdf"); body.appendChild(field("Main format (all formats are included)", fmt));
      var lang = select(langs, preset.language || "auto"); body.appendChild(field("Language", lang));
      var wrap = el("label", "studio-check"); var cb = el("input"); cb.type = "checkbox"; cb.checked = preset.use_uploads !== false; wrap.appendChild(cb); wrap.appendChild(document.createTextNode(" Use my uploaded documents")); body.appendChild(wrap);
      var go = btn("Create document", "primary", "file"); go.style.marginTop = "12px";
      go.addEventListener("click", function () {
        var p = prompt.value.trim(); if (!p) { prompt.focus(); return; }
        closeSheet(); showThread(); addUser(p);
        var payload = { prompt: p, template: tpl.value, format: fmt.value, session_id: sessionId(), use_uploads: cb.checked, reply_language: replyLang() };
        if (lang.value !== "auto") payload.language = lang.value;
        runDocument(payload, newCard("Document"));
      });
      body.appendChild(go);
    } else {
      prompt.placeholder = "e.g. Email to my manager asking for leave on Friday for my sister's wedding";
      body.appendChild(field("What do you want to say?", prompt));
      var kind = select(m.draft_kinds, preset.kind || "email"); body.appendChild(field("Type", kind));
      var tone = select(m.tones, preset.tone || "formal"); body.appendChild(field("Tone", tone));
      var lang2 = select(langs, preset.language || "auto"); body.appendChild(field("Language", lang2));
      var to = el("input"); to.type = "email"; to.placeholder = "name@example.com (optional, only fills the mail app)"; body.appendChild(field("To", to));
      var go2 = btn("Draft it", "primary", "mail"); go2.style.marginTop = "12px";
      go2.addEventListener("click", function () {
        var p = prompt.value.trim(); if (!p) { prompt.focus(); return; }
        closeSheet(); showThread(); addUser(p);
        var payload = { prompt: p, kind: kind.value, tone: tone.value, to: to.value.trim(), reply_language: replyLang() };
        if (lang2.value !== "auto") payload.language = lang2.value;
        runDraft(payload, newCard("Draft"));
      });
      body.appendChild(go2);
    }
    setTimeout(function () { prompt.focus(); }, 0);
  }).catch(function (e) { toast(e.message || "Studio is unavailable right now."); });
}
function addRailButton() {
  var nav = document.querySelector(".rail-nav"); if (!nav || nav.querySelector("[data-studio]")) return;
  var b = el("button", "rail-item"); b.type = "button"; b.setAttribute("data-studio", "1");
  b.appendChild(icon("spark")); b.appendChild(el("span", "", "Studio · docs & mail"));
  b.addEventListener("click", function () { openStudio("document"); });
  nav.insertBefore(b, nav.firstChild);
}
addRailButton();
window.DocuMindStudio = { open: openStudio };
})();
