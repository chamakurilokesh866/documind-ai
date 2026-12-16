#!/usr/bin/env python3
"""Build teacher-distillation prompts from clean train prompts, deduped against eval + bench.
Output: distill/kaggle_teacher_dataset/prompts.jsonl (+ summary)."""
import json, random, re, os, sys, collections, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from quality import norm_text, LANG_NAME

random.seed(1337)
OUT_DIR = os.path.join(HERE, "kaggle_teacher_dataset")
os.makedirs(OUT_DIR, exist_ok=True)

# per-language caps (Indic first, German last)
CAP_NATIVE = {"hi": 700, "te": 700, "ta": 600, "kn": 550, "ml": 550, "mr": 550, "bn": 550,
              "gu": 500, "pa": 450, "ur": 350, "or": 200, "as": 150}
CAP_ROMAN = 350          # per *-Latn language
CAP_EN = 900
CAP_CODE = 250
CAP_DE = 120
LANG_SWITCH_PER_LANG = 40
NOISY_SOURCES = ("aya_collection_mt", "romanized:")

def last_user(msgs):
    for m in reversed(msgs):
        if m["role"] == "user":
            return m["content"]
    return ""

def shingles(s, n=6):
    w = norm_text(s).split()
    if len(w) < n:
        return {" ".join(w)} if w else set()
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}

# ---- held-out texts (eval + bench)
held = []
for l in open(os.path.join(ROOT, "out_data", "eval.jsonl"), encoding="utf-8"):
    held.append(last_user(json.loads(l)["messages"]))
for l in open(os.path.join(ROOT, "bench", "bench.jsonl"), encoding="utf-8"):
    held.append(json.loads(l)["user"])
held_norm = {norm_text(h) for h in held if h}
index = collections.defaultdict(set)
held_sh = []
for i, h in enumerate(held):
    sh = shingles(h); held_sh.append(sh)
    for g in sh:
        index[g].add(i)

def near_dup(text):
    if norm_text(text) in held_norm:
        return True
    sh = shingles(text)
    if not sh:
        return False
    hits = collections.Counter()
    for g in sh:
        for i in index.get(g, ()):
            hits[i] += 1
    for i, k in hits.items():
        if k / max(1, min(len(sh), len(held_sh[i]))) >= 0.5:
            return True
    return False

# ---- candidates from train_v3_1
rows = [json.loads(l) for l in open(os.path.join(ROOT, "out_data", "train_v3_1.jsonl"), encoding="utf-8")]
by_bucket = collections.defaultdict(list)
dropped = collections.Counter()
seen = set()
for r in rows:
    msgs = r["messages"]
    if not msgs or msgs[-1]["role"] != "assistant":
        continue
    convo = [m for m in msgs[:-1] if m["role"] != "system"]
    u = last_user(convo)
    if not u or len(u) > 3000 or len(u) < 6:
        dropped["len"] += 1; continue
    key = norm_text(u)
    if key in seen:
        dropped["dup_in_train"] += 1; continue
    seen.add(key)
    if near_dup(u):
        dropped["near_eval_or_bench"] += 1; continue
    lang = r.get("lang", "en")
    src = r.get("source", "")
    if "code" in src:
        bucket = "code"
    elif lang.endswith("-Latn"):
        bucket = "roman:" + lang
    else:
        bucket = lang
    by_bucket[bucket].append({"messages": convo, "lang": lang, "orig_source": src,
                              "kind": r.get("kind", ""), "noisy_ref": src.startswith(NOISY_SOURCES)})

def take(bucket, cap):
    items = by_bucket.get(bucket, [])
    # noisy (machine-translated / auto-romanized) references first: they gain most from a teacher
    items.sort(key=lambda x: (not x["noisy_ref"], random.random()))
    return items[:cap]

prompts = []
for lang, cap in CAP_NATIVE.items():
    for x in take(lang, cap):
        x["priority"] = 0; x["task"] = "native"; prompts.append(x)
for b in sorted(k for k in by_bucket if k.startswith("roman:")):
    for x in take(b, CAP_ROMAN):
        x["priority"] = 0; x["task"] = "romanized"; prompts.append(x)
for x in take("en", CAP_EN):
    x["priority"] = 2; x["task"] = "english"; prompts.append(x)
for x in take("code", CAP_CODE):
    x["priority"] = 3; x["task"] = "code"; prompts.append(x)
for x in take("de", CAP_DE):
    x["priority"] = 4; x["task"] = "german"; prompts.append(x)

# ---- bench-style language-switch prompts (English question, answer requested in an Indic language)
en_pool = [x for x in by_bucket.get("en", []) if len(x["messages"]) == 1 and len(x["messages"][0]["content"]) < 400]
random.shuffle(en_pool)
pi = 0
SWITCH_TPL = ["{q}\n\nPlease answer in {L}.", "Answer in {L}: {q}", "{q} ({L} lo cheppu)", "{q} — reply in simple {L}."]
for lang in ["hi", "te", "ta", "kn", "ml", "mr", "bn", "gu", "pa"]:
    for j in range(LANG_SWITCH_PER_LANG):
        if pi >= len(en_pool):
            break
        q = en_pool[pi]["messages"][0]["content"]; pi += 1
        tpl = SWITCH_TPL[j % len(SWITCH_TPL)]
        if "lo cheppu" in tpl and lang != "te":
            tpl = SWITCH_TPL[0]
        txt = tpl.format(q=q, L=LANG_NAME[lang])
        if near_dup(txt):
            continue
        prompts.append({"messages": [{"role": "user", "content": txt}], "lang": lang, "orig_source": "documind-langswitch-synth",
                        "kind": "lang_switch", "noisy_ref": False, "priority": 1, "task": "lang_switch"})

for p in prompts:
    p["id"] = "p-" + hashlib.sha1(json.dumps(p["messages"], ensure_ascii=False).encode()).hexdigest()[:12]
prompts.sort(key=lambda p: (p["priority"], random.random()))
with open(os.path.join(OUT_DIR, "prompts.jsonl"), "w", encoding="utf-8") as f:
    for p in prompts:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
summary = {"prompts": len(prompts), "by_lang": dict(collections.Counter(p["lang"] for p in prompts)),
           "by_task": dict(collections.Counter(p["task"] for p in prompts)),
           "noisy_ref": sum(p["noisy_ref"] for p in prompts), "dropped": dict(dropped)}
json.dump(summary, open(os.path.join(OUT_DIR, "prompts_summary.json"), "w"), indent=1, ensure_ascii=False)
# system prompt used for the final SFT rows
sysmsg = rows[0]["messages"][0]["content"]
open(os.path.join(OUT_DIR, "documind_system_prompt.txt"), "w", encoding="utf-8").write(sysmsg)
print(json.dumps(summary, ensure_ascii=False))
