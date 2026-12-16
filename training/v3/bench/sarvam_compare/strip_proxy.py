#!/usr/bin/env python3
"""Forward OpenAI chat requests to llama-server and strip literal special-token text (e.g. '</s>') from the answer."""
import json, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
UP = sys.argv[1]; PORT = int(sys.argv[2])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(UP + self.path, body, {"Content-Type": "application/json"}), timeout=900))
            c = d["choices"][0]["message"]["content"] or ""
            for t in ("</s>", "<s>", "[INST]", "[/INST]"):
                c = c.replace(t, "")
            d["choices"][0]["message"]["content"] = c.strip(); code = 200
        except Exception as e:
            d, code = {"error": str(e)}, 500
        b = json.dumps(d, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
