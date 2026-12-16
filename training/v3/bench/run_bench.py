#!/usr/bin/env python3
"""Run the Documind benchmark against an OpenAI-compatible endpoint or a local transformers model.

  # OpenAI-compatible (llama-server, vLLM, HF Space, NVIDIA, ...)
  python bench/run_bench.py --base-url http://localhost:8089/v1 --model documind-1b
  python bench/run_bench.py --base-url https://lokeshue-documind-1b-api.hf.space/v1 --model documind-1b \
         --api-key-env HF_TOKEN --sample 20          # keep it small: ZeroGPU quota!
  # local transformers (CPU or GPU)
  python bench/run_bench.py --hf-model LokeshUE/documind-1b-v3 --sample 60

Metrics per language and per category:
  script_match  answer is mostly in the expected script (Latin for English/German/romanized)
  lang_match    script match + language check inside the script (hi vs mr, en vs de vs romanized)
  chrF          sentence chrF vs reference (qa / romanized rows that have one)
  key_acc       answer contains an accepted key string (rag + romanized factual)
  abstain_rate  share of must-abstain items where the model abstained (higher = better)
  false_abstain share of answerable rag items where the model wrongly abstained (lower = better)
"""
import argparse, json, os, random, re, sys, time, collections, unicodedata, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
BLOCKS = {"Deva": (0x0900, 0x097F), "Beng": (0x0980, 0x09FF), "Guru": (0x0A00, 0x0A7F), "Gujr": (0x0A80, 0x0AFF),
          "Orya": (0x0B00, 0x0B7F), "Taml": (0x0B80, 0x0BFF), "Telu": (0x0C00, 0x0C7F), "Knda": (0x0C80, 0x0CFF),
          "Mlym": (0x0D00, 0x0D7F), "Arab": (0x0600, 0x06FF)}

def script_of(text):
    c = collections.Counter()
    for ch in text:
        if not ch.isalpha(): continue
        o = ord(ch)
        if o < 0x250: c["Latn"] += 1; continue
        for k, (lo, hi) in BLOCKS.items():
            if lo <= o <= hi: c[k] += 1; break
        else: c["Other"] += 1
    if not c: return "None", 0.0
    k, v = c.most_common(1)[0]
    return k, v / sum(c.values())

SW = {  # small stop-word lists to tell languages apart inside one script
 "en": "the is are and to of in it you for that this with what how can your be on not".split(),
 "de": "der die das und ist nicht ich sie es ein eine zu mit auf für den von wie".split(),
 "hi": "है हैं का की के में और को से यह नहीं भी कि".split(),
 "mr": "आहे आहेत आणि च्या ला मध्ये हे नाही होते त्या".split(),
 "hi-Latn": "hai hain ka ki ke mein aur kya nahi nahin ko se yeh main aap kaise".split(),
 "te-Latn": "nenu meeru ante lo ga kani mariyu oka idi adi undi ledu cheyyandi chala emi enti".split(),
 "ta-Latn": "naan enna illa oru irukku ungal adhu idhu la pannunga enakku vendum".split(),
 "kn-Latn": "naanu neevu idu adu ide illa mattu ondu hege yenu beku".split(),
 "ml-Latn": "njan ningal aanu illa oru enthu ennal ithu athu venam".split(),
 "mr-Latn": "aahe aani mi tumhi kay nahi la madhye he te".split(),
 "bn-Latn": "ami tumi ki na ar ei ache hoy kore theke jonno".split(),
 "gu-Latn": "chhe ane hu tame shu nathi ma thi ke aa".split(),
}
SAME_SCRIPT = {"Deva": ["hi", "mr"], "Latn": ["en", "de"] + [k for k in SW if k.endswith("-Latn")]}

def lang_guess(text, script):
    cands = SAME_SCRIPT.get(script)
    if not cands: return None
    words = re.findall(r"\w+", text.lower())
    sc = {l: sum(w in SW[l] for w in words) for l in cands}
    best = max(sc, key=sc.get)
    return best if sc[best] > 0 else None

def lang_ok(item, ans):
    s, frac = script_of(ans)
    smatch = s == item["script"] and frac >= 0.6
    if not smatch: return False, False
    g = lang_guess(ans, s)
    exp = item["lang"]
    if s == "Latn":
        if exp in ("en", "de"): return True, g == exp or g is None
        # romanized: must not read as English/German; any romanized Indic list counts, exact one is better
        return True, g not in ("en", "de")
    if s == "Deva": return True, g in (exp, None)
    return True, True

ABSTAIN = [r"don'?t know", r"do not know", r"not sure", r"no (?:live|real-time|current|internet)", r"don'?t have (?:access|live|real|that|this|any)",
           r"(?:not|isn'?t|is not) (?:mentioned|given|provided|stated|in the context|available|specified)", r"doesn'?t (?:say|mention|specify)",
           r"does not (?:say|mention|specify)", r"cannot (?:find|tell|say|know|provide|access)", r"can'?t (?:find|tell|say|know|provide|access)",
           r"unable to", r"no information", r"not able to", r"private", r"predict",
           "नहीं पता", "पता नहीं", "जानकारी नहीं", "उपलब्ध नहीं", "नहीं बता", "उल्लेख नहीं", "नहीं दी गई", "नहीं दिया गया", "लाइव",
           "తెలియదు", "సమాచారం లేదు", "చెప్పలేను", "ప్రస్తావించలేదు", "ఇవ్వలేదు", "లేదు",
           "தெரியாது", "தகவல் இல்லை", "சொல்ல முடியாது", "குறிப்பிடப்படவில்லை",
           "ಗೊತ್ತಿಲ್ಲ", "ಮಾಹಿತಿ ಇಲ್ಲ", "ಹೇಳಲು ಸಾಧ್ಯವಿಲ್ಲ", "ಉಲ್ಲೇಖಿಸಿಲ್ಲ",
           "അറിയില്ല", "വിവരം ഇല്ല", "വിവരമില്ല", "പറയാൻ കഴിയില്ല", "പരാമർശിച്ചിട്ടില്ല",
           "माहित नाही", "माहिती नाही", "सांगू शकत नाही", "उल्लेख नाही",
           "জানি না", "তথ্য নেই", "বলতে পারব না", "উল্লেখ নেই",
           "ખબર નથી", "માહિતી નથી", "કહી શકતો નથી", "ઉલ્લેખ નથી",
           r"teliyadu", r"cheppalenu", r"ledu", r"nahi pata", r"pata nahi", r"nahi bata", r"jaankari nahi", r"theriyadhu", r"theriyaadhu",
           r"mudiyaadhu", r"mudiyadhu", r"gottilla", r"ariyilla", r"mahit nahi", r"jani na", r"khabar nathi", r"live data"]
ABS_RX = re.compile("|".join(ABSTAIN), re.I)
def abstained(ans): return bool(ABS_RX.search(ans))

def chrf(hyp, ref):
    try:
        from sacrebleu.metrics import CHRF
        return CHRF().sentence_score(hyp, [ref]).score
    except Exception:  # tiny fallback: char 1-6 gram F2
        def ng(s, n): s = s.replace(" ", ""); return collections.Counter(s[i:i + n] for i in range(len(s) - n + 1))
        P = R = 0; k = 0
        for n in range(1, 7):
            h, r = ng(hyp, n), ng(ref, n)
            if not h or not r: continue
            m = sum((h & r).values()); P += m / sum(h.values()); R += m / sum(r.values()); k += 1
        if not k: return 0.0
        P, R = P / k, R / k
        return 0.0 if P + R == 0 else 100 * (1 + 4) * P * R / (4 * P + R)

def key_hit(item, ans):
    a = ans.lower().replace(",", "")
    return any(k.lower().replace(",", "") in a for k in item["keys"])

class OpenAIClient:
    def __init__(self, base, model, key, timeout):
        self.url = base.rstrip("/") + "/chat/completions"; self.model = model; self.key = key; self.timeout = timeout
    def __call__(self, messages, max_tokens, temperature):
        body = json.dumps({"model": self.model, "messages": messages, "max_tokens": max_tokens,
                           "temperature": temperature}).encode()
        h = {"Content-Type": "application/json"}
        if self.key: h["Authorization"] = "Bearer " + self.key
        req = urllib.request.Request(self.url, body, h)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            d = json.load(r)
        return d["choices"][0]["message"]["content"] or ""

class HFClient:
    def __init__(self, path):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(path, token=os.environ.get("HF_TOKEN"))
        dt = torch.float16 if torch.cuda.is_available() else torch.float32
        self.m = AutoModelForCausalLM.from_pretrained(path, torch_dtype=dt, token=os.environ.get("HF_TOKEN"),
                                                      device_map="auto" if torch.cuda.is_available() else None)
        self.m.eval()
    def __call__(self, messages, max_tokens, temperature):
        ids = self.tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt").to(self.m.device)
        with self.torch.no_grad():
            out = self.m.generate(ids, max_new_tokens=max_tokens, do_sample=temperature > 0,
                                  temperature=temperature if temperature > 0 else None, pad_token_id=self.tok.eos_token_id)
        return self.tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default=os.path.join(HERE, "bench.jsonl"))
    ap.add_argument("--base-url"); ap.add_argument("--model", default="documind-1b")
    ap.add_argument("--api-key-env", default=None, help="name of env var holding the API key (never pass the key itself)")
    ap.add_argument("--hf-model", help="local path or HF repo for transformers backend")
    ap.add_argument("--sample", type=int, default=0, help="stratified sample of N items (0 = all)")
    ap.add_argument("--categories", default=""); ap.add_argument("--langs", default="")
    ap.add_argument("--max-tokens", type=int, default=200); ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--timeout", type=int, default=180); ap.add_argument("--sleep", type=float, default=0.0)
    ap.add_argument("--no-system", action="store_true", help="don't send the Documind system prompt")
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--out", default=None)
    a = ap.parse_args()

    items = [json.loads(l) for l in open(a.bench)]
    if a.categories: items = [i for i in items if i["category"] in a.categories.split(",")]
    if a.langs: items = [i for i in items if i["lang"] in a.langs.split(",")]
    if a.sample and a.sample < len(items):
        rnd = random.Random(a.seed); groups = collections.defaultdict(list)
        for i in items: groups[(i["category"], i["lang"])].append(i)
        for g in groups.values(): rnd.shuffle(g)
        keys = sorted(groups); rnd.shuffle(keys); pick = []
        while len(pick) < a.sample:
            for k in keys:
                if groups[k] and len(pick) < a.sample: pick.append(groups[k].pop())
        items = pick
    sys_prompt = None
    if not a.no_system:
        mp = os.path.join(HERE, "..", "out_data", "manifest.json")
        sys_prompt = json.load(open(mp))["system_prompt"] if os.path.exists(mp) else open(os.path.join(HERE, "system_prompt.txt")).read()
    if a.hf_model: client = HFClient(a.hf_model)
    elif a.base_url: client = OpenAIClient(a.base_url, a.model, os.environ.get(a.api_key_env) if a.api_key_env else None, a.timeout)
    else: ap.error("give --base-url or --hf-model")

    out_path = a.out or os.path.join(HERE, "results", time.strftime("run-%Y%m%d-%H%M%S") + ".jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    rows = []
    with open(out_path, "w") as f:
        for n, it in enumerate(items, 1):
            msgs = ([{"role": "system", "content": sys_prompt}] if sys_prompt else []) + [{"role": "user", "content": it["user"]}]
            t0 = time.time(); err = None
            try: ans = client(msgs, a.max_tokens, a.temperature)
            except Exception as e: ans, err = "", f"{type(e).__name__}: {str(e)[:200]}"
            r = {"id": it["id"], "category": it["category"], "lang": it["lang"], "answer": ans, "error": err,
                 "latency_s": round(time.time() - t0, 2)}
            if not err:
                r["script_match"], r["lang_match"] = lang_ok(it, ans)
                if it.get("ref"): r["chrf"] = round(chrf(ans, it["ref"]), 2)
                if it.get("keys"): r["key_hit"] = key_hit(it, ans)
                r["abstained"] = abstained(ans)
                r["expect_abstain"] = it["expect_abstain"]
            rows.append(r); f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
            print(f"[{n}/{len(items)}] {it['id']} {'ERR ' + err if err else ''}", file=sys.stderr)
            if a.sleep: time.sleep(a.sleep)
    rep = report(rows)
    print(rep)
    open(out_path.replace(".jsonl", ".md"), "w").write(rep)

def agg(rs):
    ok = [r for r in rs if not r["error"]]
    def mean(xs): return round(sum(xs) / len(xs), 3) if xs else None
    d = {"n": len(rs), "errors": len(rs) - len(ok),
         "script_match": mean([r["script_match"] for r in ok]), "lang_match": mean([r["lang_match"] for r in ok]),
         "chrF": mean([r["chrf"] for r in ok if "chrf" in r]), "key_acc": mean([r["key_hit"] for r in ok if "key_hit" in r]),
         "abstain_rate": mean([r["abstained"] for r in ok if r["expect_abstain"]]),
         "false_abstain": mean([r["abstained"] for r in ok if r["category"] == "rag"]),
         "avg_latency_s": mean([r["latency_s"] for r in ok])}
    return d

def report(rows):
    cols = ["n", "errors", "script_match", "lang_match", "chrF", "key_acc", "abstain_rate", "false_abstain", "avg_latency_s"]
    def table(title, groups):
        s = [f"### {title}", "", "| group | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
        for g in sorted(groups):
            d = agg(groups[g]); s.append(f"| {g} | " + " | ".join("-" if d[c] is None else str(d[c]) for c in cols) + " |")
        return "\n".join(s)
    bl = collections.defaultdict(list); bc = collections.defaultdict(list)
    for r in rows: bl[r["lang"]].append(r); bc[r["category"]].append(r)
    return "\n\n".join([table("Overall", {"ALL": rows}), table("Per language", bl), table("Per category", bc)]) + "\n"

if __name__ == "__main__":
    main()
