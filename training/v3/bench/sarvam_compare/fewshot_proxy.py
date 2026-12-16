#!/usr/bin/env python3
"""OpenAI-chat -> llama.cpp /completion proxy for a BASE (non-instruct) model.
Flattens [system, user] into a few-shot '### User / ### Assistant' completion prompt and stops at the next '###'."""
import json, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
UP = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8092"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8093
FEWSHOT = """Below are questions from users and the answers of a helpful assistant. The assistant always answers in the same language and script the user writes in (English, Hindi, Telugu, Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Urdu, or romanized Hinglish/Tenglish/Tanglish), unless the user asks for another language. If the answer is not known or not in the given context, the assistant says it does not know.

### User:
What is the capital of France?

### Assistant:
The capital of France is Paris.

### User:
भारत की राजधानी क्या है?

### Assistant:
भारत की राजधानी नई दिल्ली है।

### User:
భారతదేశ రాజధాని ఏది?

### Assistant:
భారతదేశ రాజధాని న్యూఢిల్లీ.

### User:
Use only the context below to answer. If the answer is not in the context, say that you don't know.

Context:
Ravi's shop in Mysuru sells notebooks for Rs 40 each and pens for Rs 10 each.

Question: ఈ దుకాణం ఏ ఊరిలో ఉంది?

### Assistant:
ఈ దుకాణం మైసూరులో ఉంది.

### User:
Use only the context below to answer. If the answer is not in the context, say that you don't know.

Context:
Ravi's shop in Mysuru sells notebooks for Rs 40 each and pens for Rs 10 each.

Question: What is the shop owner's phone number?

### Assistant:
I don't know. The context does not mention the shop owner's phone number.

### User:
IPL 2035 final lo e team gelustundi?

### Assistant:
Idi bhavishyattulo jarige vishayam, kabatti naaku teliyadu.

"""
def build(messages):
    sysmsg = " ".join(m["content"] for m in messages if m["role"] == "system")
    user = "\n".join(m["content"] for m in messages if m["role"] == "user")
    head = ("Instructions: " + sysmsg + "\n\n") if sysmsg else ""
    return head + FEWSHOT + "### User:\n" + user.strip() + "\n\n### Assistant:\n"
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = build(req["messages"])
        body = json.dumps({"prompt": prompt, "n_predict": req.get("max_tokens", 200),
                           "temperature": req.get("temperature", 0.0), "stop": ["###", "\n### User", "### User:"],
                           "cache_prompt": True}).encode()
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(UP + "/completion", body, {"Content-Type": "application/json"}), timeout=900))
            out = {"choices": [{"message": {"role": "assistant", "content": d["content"].strip()}}], "timings": d.get("timings"),
                   "usage": {"completion_tokens": d.get("tokens_predicted"), "prompt_tokens": d.get("tokens_evaluated")}}
            code = 200
        except Exception as e:
            out, code = {"error": str(e)}, 500
        b = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
