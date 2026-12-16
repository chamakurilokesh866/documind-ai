#!/usr/bin/env python3
"""Build out_data/romanized.jsonl (+ merged train_v3_1.jsonl) for Documind v3.1.

Sources (all commercially clean):
  1. Clean native-script Indic rows already in out_data/train.jsonl (Aya dataset / Aya collection,
     Apache-2.0) -> romanized with romanize.py (indic-transliteration, MIT; own casual-romanization rules).
     Both the user turn and the assistant turn are romanized, so the model learns: romanized in -> same
     romanized style out. Only train rows are used (eval rows are never touched).
  2. Hand-written code-mixed templates (romanized_templates.py, own work) with light prefix/case variants.
"""
import json, random, re, hashlib, collections, datetime, os
from romanize import romanize, is_clean_ascii, LATN_TAG, NAME, SCRIPTS
from romanized_templates import T, PREFIX, SUFFIX

random.seed(42)
OUT = "out_data"
man = json.load(open(f"{OUT}/manifest.json"))
SYS = man["system_prompt"]
QUOTA = {"te": 1400, "hi": 1000, "ta": 700, "kn": 380, "ml": 380, "mr": 380, "bn": 380, "gu": 380}

def norm(s):
    return re.sub(r"[^a-z0-9\u0900-\u0D7F]+", " ", s.lower()).strip()

def script_ratio(s, lang):
    lo, hi = SCRIPTS[lang][1]
    letters = [c for c in s if c.isalpha()]
    return sum(lo <= ord(c) <= hi for c in letters) / max(1, len(letters))

eval_users = {norm(json.loads(l)["messages"][1]["content"]) for l in open(f"{OUT}/eval.jsonl")}
pools = collections.defaultdict(list)
for l in open(f"{OUT}/train.jsonl"):
    d = json.loads(l)
    lang, m = d["lang"], d["messages"]
    if lang not in QUOTA or len(m) != 3 or d["kind"] == "coding":
        continue
    u, a = m[1]["content"].strip(), m[2]["content"].strip()
    maxa = 500 if d["kind"] == "story" else 700
    if not (8 <= len(u) <= 350 and 20 <= len(a) <= maxa):
        continue
    if re.search(r"https?://|www\.|[{}<>=_\\|#@]", u + a):
        continue
    if script_ratio(u, lang) < 0.85 or script_ratio(a, lang) < 0.85:
        continue
    if norm(u) in eval_users:
        continue
    # skip multiple-choice / "complete the sentence" MT items: awkward when romanized
    if re.search(r"\n\s*-\s|:\s*-\s", u):
        continue
    pools[lang].append(d)

def ok(s):
    if not is_clean_ascii(s): return False
    w = re.findall(r"[A-Za-z]+", s)
    if not w: return False
    if max(len(x) for x in w) > 28: return False
    avg = sum(map(len, w)) / len(w)
    return 2.0 <= avg <= 11.0

rows, seen, rej = [], set(), collections.Counter()
per = collections.Counter()
for lang, q in QUOTA.items():
    P = pools[lang]; random.shuffle(P)
    # prefer everyday chat/reasoning; stories last
    P.sort(key=lambda d: (d["source"] != "aya_dataset", d["kind"] == "everyday_reasoning"))
    tag = LATN_TAG[lang]
    for d in P:
        if per[tag] >= q: break
        u = romanize(d["messages"][1]["content"], lang)
        a = romanize(d["messages"][2]["content"], lang)
        if not (ok(u) and ok(a)):
            rej[tag] += 1; continue
        k = norm(u)
        if k in seen:
            rej[tag + ":dup"] += 1; continue
        seen.add(k)
        rows.append({"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": u},
                                  {"role": "assistant", "content": a}],
                     "lang": tag, "source": "romanized:" + d["source"], "kind": "romanized_" + d["kind"]})
        per[tag] += 1

tpl_n = collections.Counter()
for lang, u, a in T:
    variants = [u]
    pf = [p for p in PREFIX.get(lang, [""]) if p]
    if pf: variants.append(random.choice(pf) + u[0].lower() + u[1:])
    v3 = re.sub(r"[?!.,]+$", "", u.lower())
    sf = [s for s in SUFFIX.get(lang, [""]) if s]
    if u.endswith("?") and sf: v3 = v3 + random.choice(sf)
    variants.append(v3)
    for v in dict.fromkeys(variants):
        k = norm(v)
        if k in seen: continue
        seen.add(k)
        rows.append({"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": v},
                                  {"role": "assistant", "content": a}],
                     "lang": lang, "source": "documind-romanized-templates", "kind": "romanized_chat"})
        tpl_n[lang] += 1

random.shuffle(rows)
with open(f"{OUT}/romanized.jsonl", "w") as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")

train = [json.loads(l) for l in open(f"{OUT}/train.jsonl")]
merged = train + rows
random.shuffle(merged)
with open(f"{OUT}/train_v3_1.jsonl", "w") as f:
    for r in merged: f.write(json.dumps(r, ensure_ascii=False) + "\n")

by_lang = collections.Counter(r["lang"] for r in rows)
summary = {
    "built": datetime.datetime.now().strftime("%Y-%m-%d %H:%M CET"),
    "romanized_rows": len(rows), "from_transliteration": dict(per), "from_templates": dict(tpl_n),
    "by_lang": dict(by_lang), "rejected_by_quality_or_dup": dict(rej),
    "train_v3_1_rows": len(merged),
    "sha256_romanized": hashlib.sha256(open(f"{OUT}/romanized.jsonl", "rb").read()).hexdigest(),
    "method": "native-script clean train rows (user+assistant) -> romanize.py casual romanization; plus own templates",
    "licences": {
        "indic-transliteration (library)": "MIT",
        "romanized rows from Aya dataset / Aya collection": "Apache-2.0 (same as their source rows; derived works)",
        "documind-romanized-templates": "own work (Documind / Lokesh Chamakuri); no model outputs",
    },
}
print(json.dumps(summary, indent=1, ensure_ascii=False))
json.dump(summary, open(f"{OUT}/romanized_summary.json", "w"), indent=1, ensure_ascii=False)
