"""Android APK download popup and sidebar button for the web UI.

Injected into the served HTML pages (``/`` and ``/classic``) by
``rag/web.py``. Self-contained: one inline <style> and one inline
<script> (the CSP already allows inline style/script), no external
assets and no build step.

The APK link defaults to the rolling public GitHub Release asset
published by ``.github/workflows/flutter.yml`` and can be overridden
with the ``DOCUMIND_APK_URL`` environment variable (only http(s) URLs
are accepted; anything else falls back to the default).

The popup is dismissible ("Not now" / close), remembers dismissal in
``localStorage`` for 7 days, and never auto-opens inside a native
WebView (e.g. an embedded Android/Flutter app view). The sidebar
"Download Android APK" button re-opens it at any time.
"""

from __future__ import annotations

import html
import os
from urllib.parse import urlsplit

DEFAULT_APK_URL = (
    "https://github.com/chamakurilokesh866/documind-ai/releases/latest/download/documind-android.apk"
)
APK_URL_ENV = "DOCUMIND_APK_URL"
MARKER = 'id="apk-popup"'


def apk_url() -> str:
    """Configured APK URL, or the default when unset/invalid."""
    raw = os.environ.get(APK_URL_ENV, "").strip()
    if not raw:
        return DEFAULT_APK_URL
    try:
        parts = urlsplit(raw)
    except ValueError:
        return DEFAULT_APK_URL
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return DEFAULT_APK_URL
    bad = set("<>\"'`") | set(" \t\r\n")
    if any(c in bad for c in raw):
        return DEFAULT_APK_URL
    return raw


_CSS = """<style id="apk-popup-css">
.apk-sidebar-btn{display:flex;align-items:center;gap:10px;width:100%;background:none;border:0;border-radius:10px;padding:9px 10px;cursor:pointer;text-align:left;min-height:40px;color:var(--ink,#0d0d0d);font:inherit;font-size:.93rem}
.apk-sidebar-btn:hover{background:var(--hover,rgba(127,127,127,.12))}
.apk-sidebar-btn svg{flex:none}
.apk-popup{position:fixed;inset:0;z-index:140;display:flex;align-items:flex-end;justify-content:center;background:rgba(0,0,0,.42);padding:16px;animation:apk-fade .18s ease-out}
.apk-popup[hidden]{display:none!important}
@media (min-width:640px){.apk-popup{align-items:center}}
@keyframes apk-fade{from{opacity:0}to{opacity:1}}
.apk-card{position:relative;width:min(420px,100%);background:var(--bg,#fff);color:var(--ink,#0d0d0d);border:1px solid var(--line,#e5e5e5);border-radius:20px;padding:22px 20px 18px;box-shadow:0 18px 50px rgba(0,0,0,.28);font-family:inherit;animation:apk-rise .22s ease-out}
@keyframes apk-rise{from{transform:translateY(14px);opacity:.4}to{transform:none;opacity:1}}
@media (prefers-reduced-motion:reduce){.apk-popup,.apk-card{animation:none}}
.apk-close{position:absolute;top:10px;right:10px;width:34px;height:34px;border-radius:50%;border:0;background:none;color:var(--ink2,#5d5d5d);font-size:1.1rem;cursor:pointer;display:grid;place-items:center}
.apk-close:hover{background:var(--hover,rgba(127,127,127,.12))}
.apk-icon{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;background:var(--ink,#0d0d0d);color:var(--bg,#fff);margin-bottom:12px}
.apk-title{margin:0 0 6px;font-size:1.12rem;font-weight:600;letter-spacing:-.01em}
.apk-sub{margin:0 0 16px;color:var(--ink2,#5d5d5d);font-size:.93rem;line-height:1.45}
.apk-actions{display:flex;gap:10px;flex-wrap:wrap}
.apk-btn{flex:1 1 140px;white-space:nowrap;min-height:44px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;gap:8px;font:inherit;font-weight:600;font-size:.94rem;cursor:pointer;text-decoration:none;padding:0 16px}
.apk-btn.primary{background:var(--ink,#0d0d0d);color:var(--bg,#fff);border:1px solid var(--ink,#0d0d0d)}
.apk-btn.secondary{background:transparent;color:var(--ink,#0d0d0d);border:1px solid var(--line,#e5e5e5)}
.apk-btn.secondary:hover{background:var(--hover,rgba(127,127,127,.12))}
.apk-hint{margin:12px 0 0;font-size:.8rem;color:var(--muted,#6b6b6b);line-height:1.4}
</style>
"""

_ICON_DL = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/>'
            '<path d="M5 21h14"/></svg>')
_ICON_PHONE = ('<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
               'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="6" y="2.5" width="12" height="19" rx="2.5"/>'
               '<path d="M12 7v6"/><path d="m9.5 10.5 2.5 2.5 2.5-2.5"/><path d="M11 18.5h2"/></svg>')


def _markup(url: str) -> str:
    safe = html.escape(url, quote=True)
    return (
        _CSS
        + '<div class="apk-popup" id="apk-popup" hidden role="dialog" aria-modal="true" '
        'aria-labelledby="apk-title" aria-describedby="apk-sub">'
        '<div class="apk-card">'
        '<button type="button" class="apk-close" id="apk-close" aria-label="Close" title="Close">&#10005;</button>'
        f'<div class="apk-icon" aria-hidden="true">{_ICON_PHONE}</div>'
        '<h2 class="apk-title" id="apk-title">Get Documind for Android</h2>'
        '<p class="apk-sub" id="apk-sub">Faster voice calls, instant mic access, and document chat on your phone.</p>'
        '<div class="apk-actions">'
        f'<a class="apk-btn primary" id="apk-download" href="{safe}" download="documind-android.apk" rel="noopener">{_ICON_DL}<span>Download APK</span></a>'
        '<button type="button" class="apk-btn secondary" id="apk-later">Not now</button>'
        '</div>'
        '<p class="apk-hint">After downloading, tap the APK and allow installing from this source.</p>'
        '</div></div>\n'
    )


_JS = r"""<script id="apk-popup-js">
(function () {
  var KEY = "documind_apk_popup_dismissed_at";
  var WEEK = 7 * 24 * 60 * 60 * 1000;
  var popup = document.getElementById("apk-popup");
  if (!popup) return;
  var lastFocus = null;
  function inNativeApp() {
    try {
      var ua = navigator.userAgent || "";
      if (window.flutter_inappwebview || window.DocumindNative) return true;
      if (/DocumindApp|\bFlutter\b/i.test(ua)) return true;
      if (/;\s*wv\)/i.test(ua)) return true;             // Android WebView
      if (/(iPhone|iPod|iPad).*AppleWebKit(?!.*Safari)/i.test(ua)) return true; // iOS WKWebView
      var q = new URLSearchParams(location.search);
      if (q.get("app") === "1" || q.get("native") === "1") return true;
    } catch (e) {}
    return false;
  }
  function dismissedRecently() {
    try { var t = parseInt(localStorage.getItem(KEY) || "0", 10); return t > 0 && (Date.now() - t) < WEEK; } catch (e) { return false; }
  }
  function remember() { try { localStorage.setItem(KEY, String(Date.now())); } catch (e) {} }
  function open() {
    lastFocus = document.activeElement;
    popup.hidden = false;
    var b = document.getElementById("apk-download");
    if (b) try { b.focus({ preventScroll: true }); } catch (e) {}
  }
  function close(save) {
    if (popup.hidden) return;
    popup.hidden = true;
    if (save) remember();
    if (lastFocus && lastFocus.focus) try { lastFocus.focus({ preventScroll: true }); } catch (e) {}
  }
  function addSidebarButton() {
    if (document.getElementById("apk-sidebar-btn")) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.id = "apk-sidebar-btn";
    btn.className = "apk-sidebar-btn rail-item nav-btn";
    btn.title = "Download the Documind Android APK";
    btn.setAttribute("aria-label", "Download Android APK");
    // Static, trusted markup only (never user/document text).
    var tpl = document.createElement("template");
    tpl.innerHTML = '__ICON__';
    btn.appendChild(tpl.content.cloneNode(true));
    var label = document.createElement("span");
    label.textContent = "Download Android APK";
    btn.appendChild(label);
    btn.addEventListener("click", function () { open(); });
    var nav = document.querySelector(".rail-nav");
    if (nav) { nav.appendChild(btn); return; }
    var side = document.getElementById("sidebar");
    if (side) {
      var wrap = document.createElement("div");
      wrap.className = "side-section";
      wrap.appendChild(btn);
      side.appendChild(wrap);
      return;
    }
    btn.style.cssText = "position:fixed;left:12px;bottom:12px;width:auto;z-index:60;border:1px solid var(--line,#e5e5e5);background:var(--bg,#fff)";
    document.body.appendChild(btn);
  }
  addSidebarButton();
  ["apk-close", "apk-later"].forEach(function (id) {
    var el = document.getElementById(id);
    if (el) el.addEventListener("click", function () { close(true); });
  });
  var dl = document.getElementById("apk-download");
  if (dl) dl.addEventListener("click", function () { remember(); setTimeout(function () { close(false); }, 300); });
  popup.addEventListener("click", function (e) { if (e.target === popup) close(true); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !popup.hidden) close(true); });
  window.documindApkPopup = { open: function () { open(); }, close: function () { close(true); } };
  function maybeAutoShow() {
    if (inNativeApp() || dismissedRecently()) return;
    var call = document.getElementById("voice-call");
    if (call && !call.hidden) return;
    open();
  }
  setTimeout(maybeAutoShow, 1200);
})();
</script>
"""


def snippet() -> str:
    return _markup(apk_url()) + _JS.replace("__ICON__", _ICON_DL)


def inject(page: str) -> str:
    """Add the APK popup + sidebar button to an HTML page (idempotent)."""
    if MARKER in page or "</body>" not in page:
        return page
    head, sep, tail = page.rpartition("</body>")
    return head + snippet() + sep + tail
