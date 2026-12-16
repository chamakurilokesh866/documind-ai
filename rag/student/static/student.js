/* DocuMind Student Hub: profile, scholarships & schemes, college predictor,
   exam planner and student link cards, plus chat intents.
   Privacy: the profile lives only in localStorage (key dmi_student_profile)
   and is sent only with a Student Hub request to compute matches; it is
   never stored server-side. All text is rendered with textContent. */
"use strict";
(function () {
var $ = function (id) { return document.getElementById(id); };
if (!$("composer") || !$("thread")) return;
var PKEY = "dmi_student_profile", CKEY = "dmi_student_consent", RKEY = "dmi_student_reminders";
function el(t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; }
function lsGet(k, d) { try { var v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } }
function lsSet(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
function profile() { return lsGet(CKEY, false) ? lsGet(PKEY, {}) : {}; }
function clientId() { var c = lsGet("dmi_student_cid", null); if (!c) { c = Math.random().toString(36).slice(2) + Date.now().toString(36); lsSet("dmi_student_cid", c); } return c; }
function toast(m) { var t = $("toast"); if (!t) return; t.textContent = m; t.hidden = false; clearTimeout(toast._t); toast._t = setTimeout(function () { t.hidden = true; }, 2800); }
function api(path, body) {
  var o = { method: body ? "POST" : "GET", credentials: "same-origin", headers: { "Accept": "application/json" } };
  if (body) { o.headers["Content-Type"] = "application/json"; o.headers["X-DocuMind-Request"] = "1"; body.client_id = clientId(); o.body = JSON.stringify(body); }
  return fetch(path, o).then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) { if (!r.ok) { var e = new Error(d.error || ("Request failed (" + r.status + ")")); e.data = d; throw e; } return d; }); });
}
var SVG = "http://www.w3.org/2000/svg";
var ICONS = {
  cap: "M2 9l10-5 10 5-10 5z M6 11v5c3 2 9 2 12 0v-5 M22 9v6",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c1-4 4-6 8-6s7 2 8 6",
  award: "M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12z M8.5 14l-1.5 7 5-3 5 3-1.5-7",
  build: "M3 21h18 M5 21V10l7-5 7 5v11 M9 21v-6h6v6",
  cal: "M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4",
  brief: "M3 8h18v12H3z M8 8V5h8v3 M3 13h18",
  globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3 12h18 M12 3c3 3 3 15 0 18 M12 3c-3 3-3 15 0 18",
  route: "M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M18 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M8 17h6a3 3 0 0 0 0-6h-4a3 3 0 0 1 0-6h6",
  save: "M5 4h11l3 3v13H5z M8 4v5h7 M8 14h8v6H8z",
  trash: "M4 7h16 M9 7V4h6v3 M6 7l1 13h10l1-13",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-5-5",
  ext: "M14 4h6v6 M20 4l-9 9 M18 14v6H4V6h6",
  chat: "M4 5h16v11H8l-4 4z",
  file: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5",
  bell: "M6 16V11a6 6 0 1 1 12 0v5l2 2H4z M10 21h4",
  star: "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"
};
function icon(n) { var s = document.createElementNS(SVG, "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", "18"); s.setAttribute("height", "18"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "1.8"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true"); s.setAttribute("class", "ic"); (ICONS[n] || "").split(" M").forEach(function (d, i) { var p = document.createElementNS(SVG, "path"); p.setAttribute("d", (i ? "M" : "") + d); s.appendChild(p); }); return s; }
function ib(name, label, cls) { var b = el("button", "sh-ib " + (cls || "")); b.type = "button"; b.appendChild(icon(name)); b.setAttribute("aria-label", label); b.title = label; return b; }
function linkIb(href, label) { var a = el("a", "sh-ib"); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; a.appendChild(icon("ext")); a.setAttribute("aria-label", label); a.title = label; return a; }
var META = null;
function meta() { return META ? Promise.resolve(META) : api("/api/student/meta").then(function (m) { META = m; return m; }); }
var LBL = { level: { class9: "Class 9", class10: "Class 10", class11: "Class 11", class12: "Class 12", diploma: "Diploma / Polytechnic", ug: "UG (B.Tech, B.Sc, B.A…)", pg: "PG (M.Tech, M.Sc, MBA…)", phd: "PhD" },
  income_band: { lt1: "Below ₹1 lakh", "1to2_5": "₹1 – 2.5 lakh", "2_5to5": "₹2.5 – 5 lakh", "5to8": "₹5 – 8 lakh", gt8: "Above ₹8 lakh" },
  gender: { female: "Female", male: "Male", other: "Other" }, status: { eligible: "Likely eligible", check: "Check details", not_eligible: "Not eligible" } };
function sel(opts, val, labels) { var s = el("select"); var o0 = el("option", "", "—"); o0.value = ""; s.appendChild(o0); opts.forEach(function (o) { var op = el("option", "", (labels && labels[o]) || o); op.value = o; if (o === val) op.selected = true; s.appendChild(op); }); return s; }
function fld(label, input) { var l = el("label", "", label); l.appendChild(input); return l; }
function openSheet(title) { $("sheet-title").textContent = title; var b = $("sheet-body"); while (b.firstChild) b.removeChild(b.firstChild); $("sheet").hidden = false; $("scrim").hidden = false; return b; }
function closeSheet() { var c = $("sheet-close"); if (c) c.click(); }

/* ---------- cards (shared by panel and chat) ---------- */
function schemeCards(box, rows, disc) {
  if (!rows.length) box.appendChild(el("p", "sh-note", "No matching schemes in our list yet. Check the National Scholarship Portal."));
  rows.forEach(function (r) {
    var c = el("div", "sh-card"); var h = el("h4"); h.appendChild(el("span", "", r.name)); h.appendChild(el("span", "sh-badge " + r.status, LBL.status[r.status])); c.appendChild(h);
    c.appendChild(el("p", "", r.summary));
    if (r.reasons.length) { var ul = el("ul"); r.reasons.forEach(function (x) { ul.appendChild(el("li", "", x)); }); c.appendChild(ul); }
    if (r.missing.length) c.appendChild(el("p", "sh-note", "Add to your profile: " + r.missing.join(", ")));
    c.appendChild(el("p", "", "Amount: " + r.amount + " · Deadline: " + r.deadline));
    var src = el("p", "sh-src"); src.appendChild(document.createTextNode(r.verified ? "Verified " + r.last_verified + " · " : "Not yet verified · ")); var a = el("a", "", "source"); a.href = r.source; a.target = "_blank"; a.rel = "noopener noreferrer"; src.appendChild(a); c.appendChild(src);
    var row = el("div", "sh-row"); row.appendChild(linkIb(r.portal, "Open official portal"));
    var ask = ib("chat", "Ask about this scheme"); ask.addEventListener("click", function () { closeSheet(); var q = $("q"); q.value = "Explain " + r.name + ": eligibility, documents and how to apply"; q.focus(); }); row.appendChild(ask);
    c.appendChild(row); box.appendChild(c);
  });
  if (disc) box.appendChild(el("div", "sh-disc", disc));
}
function predictCards(box, d) {
  if (d.note) box.appendChild(el("p", "sh-note", d.note));
  else if (!d.results.length) box.appendChild(el("p", "sh-note", "No colleges in the loaded official data match this rank and category."));
  d.results.forEach(function (r) {
    var c = el("div", "sh-card"); var h = el("h4"); h.appendChild(el("span", "", r.institute)); h.appendChild(el("span", "sh-badge " + r.band, r.band)); c.appendChild(h);
    c.appendChild(el("p", "", r.program + " · " + r.seat_type + " · " + r.quota));
    c.appendChild(el("p", "sh-src", r.exam + " " + r.year + " round " + r.round + " closing rank " + r.closing_rank)); box.appendChild(c);
  });
  box.appendChild(el("div", "sh-disc", d.disclaimer));
}
function linkCard(box, info) {
  var c = el("div", "sh-card sh-links"); c.appendChild(el("h4", "", info.title));
  info.items.forEach(function (it) { var a = el("a"); a.href = it.url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.appendChild(icon("ext")); a.appendChild(document.createTextNode(it.name)); c.appendChild(a); });
  if (info.tips) { var ul = el("ul"); info.tips.forEach(function (t) { ul.appendChild(el("li", "", t)); }); c.appendChild(ul); }
  var row = el("div", "sh-row");
  (info.studio || []).forEach(function (s) { var b = ib("file", s.label + " in Studio"); b.addEventListener("click", function () { closeSheet(); if (window.DocuMindStudio) window.DocuMindStudio.open("document", { template: s.template, prompt: s.prompt || "" }); else toast("Studio is loading…"); }); row.appendChild(b); });
  c.appendChild(row); box.appendChild(c);
}
function upgradeCard(box, m) {
  if (!m || m.plan.pro) return;
  var c = el("div", "sh-pro"); var h = el("strong"); h.appendChild(document.createTextNode("Documind Student Pro (coming soon)")); c.appendChild(h);
  c.appendChild(el("p", "", "Free: " + m.plan.limits.predictor_per_day + " college predictions and " + m.plan.limits.plans_per_day + " study plans a day. Pro will add unlimited use and detailed counselling reports."));
  box.appendChild(c);
  (m.sponsored || []).forEach(function (s) { var sp = el("div", "sh-card"); sp.appendChild(el("span", "sh-badge", s.label)); sp.appendChild(el("p", "", s.title)); box.appendChild(sp); });
}

/* ---------- panel ---------- */
var TABS = [["profile", "user", "Profile"], ["schemes", "award", "Scholarships"], ["college", "build", "College"], ["plan", "cal", "Exams"], ["internship", "brief", "Jobs"], ["abroad", "globe", "Abroad"], ["career", "route", "Career"]];
function openHub(tab) {
  var rail = $("rail"); if (rail) rail.classList.remove("open");
  meta().then(function (m) {
    var body = openSheet("Student Hub"); var tabs = el("div", "sh-tabs"); tabs.setAttribute("role", "tablist");
    TABS.forEach(function (t) { var b = el("button", "sh-tab" + (t[0] === tab ? " on" : "")); b.type = "button"; b.setAttribute("role", "tab"); b.appendChild(icon(t[1])); b.appendChild(el("span", "", t[2])); b.addEventListener("click", function () { openHub(t[0]); }); tabs.appendChild(b); });
    body.appendChild(tabs); var box = el("div"); body.appendChild(box);
    ({ profile: tabProfile, schemes: tabSchemes, college: tabCollege, plan: tabPlan })[tab] ? ({ profile: tabProfile, schemes: tabSchemes, college: tabCollege, plan: tabPlan })[tab](box, m) : linkCard(box, m.links[tab]);
    upgradeCard(body, m);
  }).catch(function (e) { toast(e.message || "Student Hub is unavailable."); });
}
function tabProfile(box, m) {
  var p = lsGet(PKEY, {}); var g = el("div", "sh-grid");
  var lv = sel(m.levels, p.level, LBL.level), st = sel(Object.keys(m.states), p.state, m.states), ct = sel(m.categories, p.category), inc = sel(m.income_bands, p.income_band, LBL.income_band), gd = sel(m.genders, p.gender, LBL.gender);
  var dis = el("input"); dis.type = "checkbox"; dis.checked = !!p.disability;
  var ex = el("input"); ex.placeholder = "e.g. JEE, NEET, UPSC"; ex.value = (p.exams || []).join(", ");
  [["Class / degree", lv], ["State", st], ["Category", ct], ["Family income (per year)", inc], ["Gender", gd], ["Target exams", ex], ["Person with disability", dis]].forEach(function (f) { g.appendChild(fld(f[0], f[1])); });
  box.appendChild(g);
  var cons = el("label", "sh-note"); var cb = el("input"); cb.type = "checkbox"; cb.checked = !!lsGet(CKEY, false); cons.appendChild(cb); cons.appendChild(document.createTextNode(" I agree to save this profile in this browser to personalise results. " + m.privacy)); box.appendChild(cons);
  var row = el("div", "sh-row"); var save = ib("save", "Save profile", "primary"); var del = ib("trash", "Delete my profile");
  save.addEventListener("click", function () { if (!cb.checked) { toast("Please tick the consent box to save."); return; }
    lsSet(CKEY, true); lsSet(PKEY, { level: lv.value || undefined, state: st.value || undefined, category: ct.value || undefined, income_band: inc.value || undefined, gender: gd.value || undefined, disability: dis.checked, exams: ex.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean) }); toast("Profile saved in this browser"); openHub("schemes"); });
  del.addEventListener("click", function () { try { localStorage.removeItem(PKEY); localStorage.removeItem(CKEY); localStorage.removeItem(RKEY); } catch (e) {} toast("Profile deleted"); openHub("profile"); });
  row.appendChild(save); row.appendChild(del); box.appendChild(row);
}
function tabSchemes(box, m) {
  if (!lsGet(CKEY, false)) box.appendChild(el("p", "sh-note", "Fill in your profile for personalised matches. Showing general results."));
  api("/api/student/schemes", { profile: profile() }).then(function (d) { schemeCards(box, d.results, d.disclaimer); }).catch(function (e) { toast(e.message); });
}
function tabCollege(box, m) {
  var p = profile(); var g = el("div", "sh-grid"); var rk = el("input"); rk.type = "number"; rk.min = "1"; rk.placeholder = "e.g. 15000";
  var ct = sel(m.categories, p.category || "GEN"); var gd = sel(m.genders, p.gender, LBL.gender);
  g.appendChild(fld("Your rank (CRL / category rank)", rk)); g.appendChild(fld("Category", ct)); g.appendChild(fld("Gender", gd)); box.appendChild(g);
  box.appendChild(el("p", "sh-note", "Uses only official published closing ranks (" + m.cutoff_rows + " rows loaded)."));
  var out = el("div"); var go = ib("search", "Predict colleges", "primary"); var row = el("div", "sh-row"); row.appendChild(go); box.appendChild(row); box.appendChild(out);
  go.addEventListener("click", function () { while (out.firstChild) out.removeChild(out.firstChild);
    api("/api/student/predict", { rank: rk.value, category: ct.value || "GEN", gender: gd.value || "any" }).then(function (d) { predictCards(out, d); }).catch(function (e) { out.appendChild(el("p", "sh-note", e.message)); }); });
}
function tabPlan(box, m) {
  var g = el("div", "sh-grid"); var exs = el("select"); m.exams.forEach(function (e) { var o = el("option", "", e.name); o.value = e.id; exs.appendChild(o); });
  var dt = el("input"); dt.type = "date"; var hr = el("input"); hr.type = "number"; hr.min = "1"; hr.max = "16"; hr.value = "4"; var sb = el("input"); sb.placeholder = "Physics, Chemistry, Maths";
  g.appendChild(fld("Exam", exs)); g.appendChild(fld("Exam date (from the official notice)", dt)); g.appendChild(fld("Hours per day", hr)); g.appendChild(fld("Subjects", sb)); box.appendChild(g);
  var off = el("p", "sh-src"); box.appendChild(off);
  function setOff() { var e = m.exams.filter(function (x) { return x.id === exs.value; })[0]; while (off.firstChild) off.removeChild(off.firstChild); off.appendChild(document.createTextNode("Official site (" + e.by + "): ")); var a = el("a", "", e.url); a.href = e.url; a.target = "_blank"; a.rel = "noopener noreferrer"; off.appendChild(a); }
  exs.addEventListener("change", setOff); setOff();
  var out = el("div"); var row = el("div", "sh-row"); var go = ib("cal", "Build my study plan", "primary"); var rem = ib("bell", "Save exam-date reminder"); row.appendChild(go); row.appendChild(rem); box.appendChild(row);
  var rems = lsGet(RKEY, []); if (rems.length) { var rl = el("ul", "sh-note"); rems.forEach(function (r) { rl.appendChild(el("li", "", r.exam + ": " + r.date)); }); box.appendChild(rl); }
  box.appendChild(out);
  rem.addEventListener("click", function () { if (!dt.value) { toast("Enter the exam date first"); return; } var r = lsGet(RKEY, []); r.push({ exam: exs.options[exs.selectedIndex].text, date: dt.value }); lsSet(RKEY, r.slice(-20)); toast("Reminder saved in this browser"); });
  go.addEventListener("click", function () { while (out.firstChild) out.removeChild(out.firstChild);
    api("/api/student/plan", { exam_date: dt.value, hours_per_day: hr.value, subjects: sb.value.split(",") }).then(function (d) {
      var c = el("div", "sh-card"); c.appendChild(el("h4", "", d.days + " days · " + d.total_hours + " hours")); c.appendChild(el("p", "", d.phases.map(function (p) { return p.name + " " + p.days + "d"; }).join(" → ")));
      var ul = el("ul"); d.plan.slice(0, 14).forEach(function (x) { ul.appendChild(el("li", "", x.date + " · " + x.task + " (" + x.hours + "h)")); }); c.appendChild(ul);
      if (d.plan.length > 14) c.appendChild(el("p", "sh-note", "…and " + (d.plan.length - 14) + " more days. Upload notes and use Study mode for mock quizzes."));
      out.appendChild(c);
    }).catch(function (e) { out.appendChild(el("p", "sh-note", e.message)); }); });
}

/* ---------- chat intents ---------- */
var HINT = /scholar|scheme|yojana|stipend|epass|college|rank|josaa|plan|time ?table|prepare|visa|abroad|masters|intern|job|naukri|career|roadmap|course|छात्रवृत्ति|स्कॉलरशिप|योजना|कॉलेज|रैंक|प्लान|तैयारी|वीज़ा|वीजा|विदेश|इंटर्नशिप|नौकरी|करियर|స్కాలర్|ఉపకార|పథకం|కాలేజ|ర్యాంక్|ప్లాన్|ప్రిపేర్|వీసా|విదేశ|ఇంటర్న్|ఉద్యోగ|కెరీర్|ఫీజు/i;
var bypass = false, busy = false;
function avatar() { var a = document.querySelector("#thread .answer .avatar"); if (a) return a.cloneNode(true); var s = el("span", "avatar"); s.appendChild(icon("cap")); return s; }
function chatCard(text, d) {
  var w = $("welcome"); if (w) w.hidden = true; var mn = $("main"); if (mn) mn.classList.remove("is-empty");
  $("thread").appendChild(el("div", "msg-user", text));
  var card = el("article", "answer"); card.setAttribute("aria-label", "Student Hub"); card.appendChild(avatar());
  var head = el("div", "a-head"); head.appendChild(el("span", "agent", "Student Hub")); card.appendChild(head);
  var box = el("div"); card.appendChild(box); var c = d.card;
  if (c.kind === "schemes") { if (c.needs_profile) box.appendChild(el("p", "sh-note", "Tip: fill in your Student Hub profile for personalised matches.")); schemeCards(box, c.results.slice(0, 6), c.disclaimer); }
  else if (c.kind === "college") { if (c.prediction && !c.prediction.error) predictCards(box, c.prediction); else if (c.prediction && c.prediction.code === "student_limit") box.appendChild(el("p", "sh-note", c.prediction.error)); else box.appendChild(el("p", "", "Tell me your rank (e.g. \"which college with rank 15000\") or open the predictor.")); }
  else if (c.kind === "plan") { box.appendChild(el("p", "", (c.exam ? c.exam.name + ": " : "") + "I'll build a day-by-day plan to your exam date.")); if (c.exam) { var a = el("a", "sh-src", "Official site: " + c.exam.url); a.href = c.exam.url; a.target = "_blank"; a.rel = "noopener noreferrer"; box.appendChild(a); } }
  else linkCard(box, c);
  var row = el("div", "sh-row"); var open = ib("cap", "Open Student Hub"); open.addEventListener("click", function () { openHub(c.kind === "college" ? "college" : c.kind); }); row.appendChild(open); box.appendChild(row);
  $("thread").appendChild(card); var s = $("scroll"); if (s) s.scrollTop = s.scrollHeight;
}
document.addEventListener("submit", function (e) {
  if (!e.target || e.target.id !== "composer") return;
  if (bypass) { bypass = false; return; }
  var q = $("q"); var text = (q.value || "").trim(); if (!text || !HINT.test(text) || busy) return;
  e.preventDefault(); e.stopImmediatePropagation(); busy = true;
  function pass() { busy = false; bypass = true; if (e.target.requestSubmit) e.target.requestSubmit(); }
  api("/api/student/ask", { text: text, profile: profile() }).then(function (d) {
    if (d && d.intent && d.card) { busy = false; q.value = ""; chatCard(text, d); } else pass();
  }).catch(pass);
}, true);
function addRail() {
  var nav = document.querySelector(".rail-nav"); if (!nav || nav.querySelector("[data-student]")) return;
  var b = el("button", "rail-item"); b.type = "button"; b.setAttribute("data-student", "1"); b.appendChild(icon("cap")); b.appendChild(el("span", "", "Student Hub"));
  b.addEventListener("click", function () { openHub(lsGet(CKEY, false) ? "schemes" : "profile"); }); nav.insertBefore(b, nav.firstChild);
}
addRail();
window.DocuMindStudent = { open: openHub };
})();
