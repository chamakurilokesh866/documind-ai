"""Web UI + JSON API, standard library only (``http.server``).

Run with ``python -m rag serve --port 8000``. The single-page chat UI is
embedded below (no CDN, fonts or external scripts), so it works fully
offline. All user/document text is rendered in the browser through
``textContent`` — never ``innerHTML`` — so corpus content cannot inject
markup into the page.
"""

from __future__ import annotations

import html
import json
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .answer import answer_question
from .ingest import ingest_many
from .retrieval import HybridRetriever

MAX_BODY_BYTES = 64 * 1024
MAX_QUESTION_CHARS = 1000


def escape_html(text: str) -> str:
    """Escape text for safe interpolation into HTML."""
    return html.escape(str(text), quote=True)


class RagWebApp:
    """Transport-independent API logic (unit-testable without sockets)."""

    def __init__(self, retriever: HybridRetriever):
        self.retriever = retriever
        self._sources = sorted({c.source for c in retriever.chunks})

    @classmethod
    def from_directories(
        cls, corpus: str | Path, datasets: str | Path | None = None
    ) -> "RagWebApp":
        sources: list[tuple[str | Path, str]] = [(corpus, "corpus")]
        if datasets:
            sources.append((datasets, "dataset"))
        chunks = ingest_many(sources)
        if not chunks:
            raise ValueError("No chunks produced from corpus/datasets")
        return cls(HybridRetriever(chunks))

    def health(self) -> dict:
        return {
            "status": "ok",
            "documents": len(self._sources),
            "chunks": len(self.retriever.chunks),
            "sources": self._sources,
        }

    def sources(self) -> dict:
        counts = Counter(c.source for c in self.retriever.chunks)
        titles: dict[str, str] = {}
        kinds: dict[str, str] = {}
        for chunk in self.retriever.chunks:
            titles.setdefault(chunk.source, chunk.title)
            kinds.setdefault(chunk.source, str(chunk.metadata.get("kind", "corpus")))
        return {
            "sources": [
                {
                    "source": source,
                    "title": titles[source],
                    "kind": kinds[source],
                    "chunks": counts[source],
                }
                for source in self._sources
            ]
        }

    def ask(self, payload) -> tuple[int, dict]:
        """Validate and answer one /api/ask payload. Returns (status, body)."""
        if not isinstance(payload, dict):
            return 400, {"error": "Request body must be a JSON object."}
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            return 400, {"error": "Field 'question' must be a non-empty string."}
        question = question.strip()
        if len(question) > MAX_QUESTION_CHARS:
            return 400, {
                "error": f"Question is too long (max {MAX_QUESTION_CHARS} characters)."
            }
        top_k = payload.get("top_k", 5)
        if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
            return 400, {"error": "Field 'top_k' must be an integer between 1 and 10."}
        source = payload.get("source") or None
        if source is not None and source not in self._sources:
            return 400, {
                "error": f"Unknown source '{source}'. See GET /api/sources."
            }
        answer = answer_question(
            self.retriever, question, top_k=top_k, use_llm=True, source=source
        )
        data = answer.to_dict()
        # The UI renders citations separately, so the answer field omits
        # the trailing "Sources:" block; answer_full keeps everything.
        body = data["answer"].split("\n\nSources:")[0].strip()
        return 200, {
            "question": question,
            "answer": body,
            "answer_full": data["answer"],
            "citations": data["citations"],
            "confidence": data["confidence"],
            "abstained": data["abstained"],
            "mode": data["mode"],
            "chunks": data["retrieved"],
        }


INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DocuMind AI</title>
<style>
  :root{--navy:#071a38;--navy2:#0b2a5b;--blue:#0759f5;--teal:#2ddcbe;--ink:#10233f;--muted:#5b6b82;--line:#dbe4f0;--bg:#eef3fa;--card:#fff}
  *{box-sizing:border-box} body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
  header{background:linear-gradient(120deg,var(--navy),var(--navy2) 55%,#0a4d8f);color:#fff;padding:28px 20px 22px}
  .wrap{max-width:880px;margin:0 auto}
  h1{margin:0 0 6px;font-size:clamp(24px,4vw,36px);letter-spacing:.2px}
  .sub{color:#bcd6f7;margin:0 0 16px;font-size:15px}
  .accent{width:64px;height:6px;border-radius:3px;background:var(--teal);margin-bottom:14px}
  .chips{display:flex;flex-wrap:wrap;gap:8px}
  .chip{border:1px solid rgba(255,255,255,.45);background:rgba(255,255,255,.08);color:#fff;border-radius:999px;padding:7px 13px;cursor:pointer;font-size:13px}
  .chip:hover{background:rgba(255,255,255,.2)}
  main{padding:20px}
  .controls{display:flex;flex-wrap:wrap;gap:12px;align-items:end;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:14px}
  label{font-size:12px;font-weight:600;color:var(--muted);display:block;margin-bottom:5px;text-transform:uppercase;letter-spacing:.04em}
  select{padding:8px 10px;border:1px solid var(--line);border-radius:9px;background:#fff;font-size:14px;max-width:260px}
  .toggle{display:flex;gap:7px;align-items:center;font-size:14px;padding-bottom:8px}
  #chat{display:flex;flex-direction:column;gap:14px;min-height:180px}
  .msg{border-radius:16px;padding:14px 16px;line-height:1.55;white-space:pre-wrap;word-wrap:break-word}
  .user{align-self:flex-end;background:var(--blue);color:#fff;max-width:82%}
  .bot{align-self:flex-start;background:var(--card);border:1px solid var(--line);max-width:94%;width:100%}
  .meta{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:12px;font-size:12px;color:var(--muted)}
  .badge{border-radius:999px;padding:3px 10px;font-weight:700;background:#e3fbf4;color:#067a63}
  .badge.abstained{background:#fdecec;color:#a33}
  .badge.llm{background:#e7efff;color:#0747c4}
  .meter{flex:1;min-width:130px;height:9px;background:#e6edf7;border-radius:99px;overflow:hidden}
  .meter>div{height:100%;background:linear-gradient(90deg,var(--blue),var(--teal));border-radius:99px;transition:width .4s}
  details{margin-top:10px;border-top:1px dashed var(--line);padding-top:9px}
  summary{cursor:pointer;font-weight:600;font-size:13px;color:var(--navy2)}
  .src,.chunk{font-size:13px;color:var(--muted);margin:7px 0}
  .chunk{background:#f6f9fd;border:1px solid var(--line);border-radius:10px;padding:10px 12px;color:var(--ink)}
  form{display:flex;gap:10px;margin-top:16px}
  #q{flex:1;padding:14px 16px;border:1px solid var(--line);border-radius:14px;font-size:16px;background:#fff}
  button.ask{background:var(--blue);color:#fff;border:0;border-radius:14px;padding:0 26px;font-size:16px;font-weight:700;cursor:pointer}
  button.ask:disabled{opacity:.55;cursor:wait}
  .hint{font-size:12px;color:var(--muted);margin-top:9px}
  .loading{color:var(--muted);font-style:italic}
  @media(max-width:640px){.user{max-width:94%}form{flex-direction:column}button.ask{padding:14px}select{max-width:100%}}
</style>
</head>
<body>
<header><div class="wrap">
  <div class="accent"></div>
  <h1>DocuMind AI</h1>
  <p class="sub">Ask in English or German. Answers are grounded in the documents &amp; datasets, with citations — and it abstains instead of guessing.</p>
  <div class="chips" id="chips"></div>
</div></header>
<main><div class="wrap">
  <div class="controls">
    <div><label for="source">Source filter</label><select id="source"><option value="">All sources</option></select></div>
    <div><label for="topk">Top-k chunks</label><select id="topk"><option>3</option><option selected>5</option><option>8</option></select></div>
    <label class="toggle"><input type="checkbox" id="debug"> Show retrieved chunks</label>
  </div>
  <div id="chat" aria-live="polite"></div>
  <form id="form">
    <input id="q" type="text" placeholder="Ask about Werkstudent rules, Anmeldung, CVs, Roledost…" autocomplete="off" maxlength="1000">
    <button class="ask" id="ask" type="submit">Ask</button>
  </form>
  <p class="hint">Enter to send · Runs fully offline · Sample/demo documents, not legal advice</p>
</div></main>
<script>
const EXAMPLES=[
 "How many hours per week can a Werkstudent work during the semester?",
 "Wie viele Stunden pro Woche darf ein Werkstudent in der Vorlesungszeit arbeiten?",
 "How do I do the Anmeldung in Berlin?",
 "What does Bewerbung mean in English?",
 "How does Roledost review applications?",
 "Welche Skills braucht ein Working Student Data Analyst?"
];
const chat=document.getElementById('chat'),q=document.getElementById('q'),
form=document.getElementById('form'),askBtn=document.getElementById('ask');
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;}
const chips=document.getElementById('chips');
EXAMPLES.forEach(t=>{const b=el('button','chip',t);b.type='button';b.onclick=()=>{q.value=t;form.requestSubmit();};chips.appendChild(b);});
fetch('/api/sources').then(r=>r.json()).then(d=>{
  const sel=document.getElementById('source');
  d.sources.forEach(s=>{const o=el('option','',s.source+' ('+s.kind+', '+s.chunks+')');o.value=s.source;sel.appendChild(o);});
}).catch(()=>{});
function addUser(t){chat.appendChild(el('div','msg user',t));window.scrollTo(0,document.body.scrollHeight);}
function addBot(data){
  const box=el('div','msg bot');
  box.appendChild(el('div','',data.answer));
  const meta=el('div','meta');
  const badge=el('span','badge'+(data.abstained?' abstained':data.mode==='llm'?' llm':''),
    data.abstained?'abstained':data.mode);
  meta.appendChild(badge);
  const pct=Math.round((data.confidence||0)*100);
  meta.appendChild(el('span','','Confidence '+pct+'%'));
  const meter=el('div','meter'),fill=el('div');fill.style.width=pct+'%';meter.appendChild(fill);meta.appendChild(meter);
  box.appendChild(meta);
  if(data.citations&&data.citations.length){
    const det=el('details');det.open=true;
    det.appendChild(el('summary','','Sources ('+data.citations.length+')'));
    data.citations.forEach(c=>{
      let label='['+c.number+'] '+c.source+(c.heading?' — '+c.heading:'');
      if(c.row_id!==null&&c.row_id!==undefined)label+=' (row '+c.row_id+')';
      det.appendChild(el('div','src',label));
    });
    box.appendChild(det);
  }
  if(document.getElementById('debug').checked&&data.chunks&&data.chunks.length){
    const det=el('details');
    det.appendChild(el('summary','','Retrieved chunks ('+data.chunks.length+')'));
    data.chunks.forEach((c,i)=>{
      const d=el('div','chunk');
      d.appendChild(el('strong','','#'+(i+1)+' '+c.source+' — '+c.heading+' · score '+c.score));
      d.appendChild(el('div','',c.text));
      d.appendChild(el('div','src','matched: '+(c.matched_terms||[]).join(', ')));
      det.appendChild(d);
    });
    box.appendChild(det);
  }
  chat.appendChild(box);window.scrollTo(0,document.body.scrollHeight);
}
form.addEventListener('submit',async e=>{
  e.preventDefault();
  const question=q.value.trim();if(!question)return;
  addUser(question);q.value='';askBtn.disabled=true;askBtn.textContent='Thinking…';
  const loading=el('div','msg bot loading','Retrieving documents…');chat.appendChild(loading);
  try{
    const res=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:question,top_k:parseInt(document.getElementById('topk').value,10),
        source:document.getElementById('source').value||null})});
    const data=await res.json();
    loading.remove();
    if(!res.ok)addBot({answer:data.error||'Something went wrong.',confidence:0,abstained:true,mode:'error',citations:[],chunks:[]});
    else addBot(data);
  }catch(err){
    loading.remove();
    addBot({answer:'Could not reach the local server. Is it still running?',confidence:0,abstained:true,mode:'error',citations:[],chunks:[]});
  }finally{askBtn.disabled=false;askBtn.textContent='Ask';q.focus();}
});
q.focus();
</script>
</body>
</html>
"""


def make_handler(app: RagWebApp):
    class Handler(BaseHTTPRequestHandler):
        server_version = "BerlinWerkstudentRAG/1.1"

        def log_message(self, format, *args):  # noqa: A002 - stdlib name
            pass  # keep the console clean; errors still return JSON

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802 - stdlib handler API
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                body = INDEX_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/health":
                self._send_json(200, app.health())
            elif path == "/api/sources":
                self._send_json(200, app.sources())
            else:
                self._send_json(404, {"error": f"Not found: {path}"})

        def do_POST(self):  # noqa: N802 - stdlib handler API
            path = urlparse(self.path).path
            if path != "/api/ask":
                self._send_json(404, {"error": f"Not found: {path}"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send_json(400, {"error": "Invalid or oversized request body."})
                return
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(400, {"error": "Request body must be valid JSON."})
                return
            try:
                status, body = app.ask(payload)
            except Exception:  # never leak stack traces to the client
                status, body = 500, {"error": "Internal error while answering."}
            self._send_json(status, body)

    return Handler


def serve(
    corpus: str | Path,
    datasets: str | Path | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> None:
    app = RagWebApp.from_directories(corpus, datasets)
    server = ThreadingHTTPServer((host, port), make_handler(app))
    health = app.health()
    print(
        f"DocuMind AI: http://{host}:{port} "
        f"({health['documents']} sources, {health['chunks']} chunks). Ctrl+C to stop."
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
