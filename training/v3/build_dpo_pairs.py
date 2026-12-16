#!/usr/bin/env python3
"""Build DPO preference pairs (out_data/dpo_pairs.jsonl) for Documind v3 -> v3-DPO.

All prompts/chosen answers come from the clean v3 training data (train.jsonl + romanized.jsonl), so no new
licence exposure. Rejected answers are built programmatically from the same clean data:
  wrong_script     native-script question -> answer in romanized Latin (and romanized question -> native answer)
  wrong_language   Indic question -> English answer / English question -> Indic answer
  rambling         filler opener + answer + off-topic drift + repetition (chosen = concise reference)
  ignores_context  document question -> fluent answer about a different document
  no_abstain       question the document can't answer / live-data question -> confident made-up answer
Bench prompts (bench/bench.jsonl) are excluded.
"""
import json, os, random, re, collections, hashlib
from romanize import romanize, is_clean_ascii, LATN_TAG

random.seed(7)
D = "out_data"
SYS = json.load(open(f"{D}/manifest.json"))["system_prompt"]
INDIC = ["te", "hi", "ta", "kn", "ml", "mr", "bn", "gu"]
FILL = {
 "en": ("Great question! Let me explain this in a lot of detail so that absolutely everything is completely clear to you.", "In conclusion, as I already said above,"),
 "hi": ("बहुत अच्छा सवाल है! मैं इसे बहुत विस्तार से समझाता हूँ ताकि सब कुछ पूरी तरह साफ़ हो जाए।", "जैसा कि मैंने ऊपर पहले ही कहा,"),
 "te": ("చాలా మంచి ప్రశ్న! అన్నీ పూర్తిగా అర్థమయ్యేలా దీన్ని చాలా వివరంగా చెప్తాను.", "నేను పైన ఇప్పటికే చెప్పినట్లుగా,"),
 "ta": ("மிகவும் நல்ல கேள்வி! எல்லாம் முழுமையாகப் புரியும்படி இதை மிக விரிவாக விளக்குகிறேன்.", "நான் மேலே ஏற்கனவே சொன்னது போல,"),
 "kn": ("ತುಂಬಾ ಒಳ್ಳೆಯ ಪ್ರಶ್ನೆ! ಎಲ್ಲವೂ ಸಂಪೂರ್ಣವಾಗಿ ಅರ್ಥವಾಗುವಂತೆ ಇದನ್ನು ತುಂಬಾ ವಿವರವಾಗಿ ಹೇಳುತ್ತೇನೆ.", "ನಾನು ಮೇಲೆ ಈಗಾಗಲೇ ಹೇಳಿದಂತೆ,"),
 "ml": ("വളരെ നല്ല ചോദ്യം! എല്ലാം പൂർണ്ണമായി മനസ്സിലാകാൻ ഇത് വളരെ വിശദമായി പറയാം.", "ഞാൻ മുകളിൽ നേരത്തെ പറഞ്ഞതുപോലെ,"),
 "mr": ("खूप छान प्रश्न! सगळं पूर्ण स्पष्ट व्हावं म्हणून मी हे खूप सविस्तर सांगतो.", "मी वर आधीच सांगितल्याप्रमाणे,"),
 "bn": ("খুব ভালো প্রশ্ন! সবকিছু পুরোপুরি পরিষ্কার করতে আমি এটা খুব বিস্তারিত ব্যাখ্যা করছি।", "আমি উপরে আগেই যেমন বলেছি,"),
 "gu": ("ખૂબ સરસ પ્રશ્ન! બધું સંપૂર્ણ સ્પષ્ટ થાય એ માટે હું આને ખૂબ વિગતવાર સમજાવું છું.", "મેં ઉપર પહેલેથી કહ્યું તેમ,"),
 "te-Latn": ("Chala manchi question! Anni purtiga ardham ayyela deenni chala detailed ga cheptanu.", "Nenu paina already cheppinattu,"),
 "hi-Latn": ("Bahut achha sawaal hai! Main ise bahut detail mein samjhata hoon taaki sab kuch poori tarah clear ho jaye.", "Jaisa ki maine upar pehle hi kaha,"),
 "ta-Latn": ("Romba nalla kelvi! Ellam muzhusa puriyura maadhiri idha romba detail-a solren.", "Naan mela already sonna maadhiri,"),
}
def norm(s): return re.sub(r"\W+", " ", s.lower()).strip()
bench_users = set()
if os.path.exists("bench/bench.jsonl"):
    bench_users = {norm(json.loads(l)["user"]) for l in open("bench/bench.jsonl")}

rows = [json.loads(l) for l in open(f"{D}/train.jsonl")]
rom = [json.loads(l) for l in open(f"{D}/romanized.jsonl")]
def U(d): return d["messages"][1]["content"].strip()
def A(d): return d["messages"][-1]["content"].strip()
def ok3(d): return len(d["messages"]) == 3 and norm(U(d)) not in bench_users
pairs = []
def pair(user, chosen, rejected, typ, lang, src):
    if not chosen or not rejected or chosen.strip() == rejected.strip(): return
    pairs.append({"prompt": [{"role": "system", "content": SYS}, {"role": "user", "content": user}],
                  "chosen": [{"role": "assistant", "content": chosen}],
                  "rejected": [{"role": "assistant", "content": rejected}],
                  "type": typ, "lang": lang, "source": src})

concise = collections.defaultdict(list)
for d in rows:
    if not ok3(d) or d["kind"] == "coding": continue
    if 20 <= len(A(d)) <= 450 and 8 <= len(U(d)) <= 400 and not re.search(r"https?://", U(d) + A(d)):
        concise[d["lang"]].append(d)
for v in concise.values(): random.shuffle(v)

# 1) wrong_script (both directions)
for lang in INDIC:
    n = 170 if lang in ("te", "hi") else 110
    P = concise[lang][:n * 2]; k = 0
    for d in P:
        r = romanize(A(d), lang)
        if not is_clean_ascii(r): continue
        if k % 2 == 0:
            pair(U(d), A(d), r, "wrong_script", lang, d["source"])
        else:
            ru = romanize(U(d), lang)
            if is_clean_ascii(ru): pair(ru, r, A(d), "wrong_script", LATN_TAG[lang], "romanized:" + d["source"])
        k += 1
        if k >= n: break
# 2) wrong_language
en_pool = [d for d in concise["en"] if d["source"] in ("oasst2", "aya_dataset")]
off = 0
for lang in INDIC:
    for d in concise[lang][400:400 + (60 if lang in ("te", "hi") else 40)]:
        e = en_pool[off % len(en_pool)]; off += 1
        pair(U(d), A(d), A(e), "wrong_language", lang, d["source"])
for i, d in enumerate(en_pool[:200]):
    lang = INDIC[i % len(INDIC)]
    pair(U(d), A(d), A(concise[lang][1000 + i]), "wrong_language", "en", d["source"])
# 3) rambling (native + romanized + English)
def ramble(ans, lang, pool):
    o, c = FILL[lang]
    drift = [A(x).split("\n")[0] for x in random.sample(pool, 2)]
    first = re.split(r"(?<=[.!?\u0964])\s", ans)[0]
    return f"{o}\n\n{ans}\n\n{drift[0]}\n\n{drift[1]}\n\n{c} {first} {first}"
for lang in ["en"] + INDIC:
    n = 220 if lang in ("te", "hi", "en") else 130
    P = [d for d in concise[lang][1500:] if len(A(d)) <= 350][:n]
    for d in P:
        pair(U(d), A(d), ramble(A(d), lang, concise[lang][:300]), "rambling", lang, d["source"])
rpool = collections.defaultdict(list)
for d in rom:
    if norm(U(d)) not in bench_users and len(A(d)) <= 350: rpool[d["lang"]].append(d)
for lang in ["te-Latn", "hi-Latn", "ta-Latn"]:
    for d in rpool[lang][:150]:
        pair(U(d), A(d), ramble(A(d), lang, rpool[lang][150:450]), "rambling", lang, d["source"])
# 4) ignores_context
ctx = [d for d in rows if ok3(d) and d["kind"] in ("grounded_qa", "dataset_qa", "explain", "summarise")
       and re.search(r"Do[ck]ument \[1\]", U(d))]
de_ctx = [d for d in ctx if d["lang"] == "de"]; random.shuffle(de_ctx)
ctx = [d for d in ctx if d["lang"] != "de"] + de_ctx[:120]
random.shuffle(ctx)
for i, d in enumerate(ctx[:700]):
    other = ctx[(i + 37) % len(ctx)]
    if other["lang"] != d["lang"]:
        other = next((x for x in ctx if x["lang"] == d["lang"] and x is not d), None)
    if other: pair(U(d), A(d), A(other), "ignores_context", d["lang"], d["source"])
# 5) no_abstain
FAKE = ["{s} [1]", "According to the document, {s} [1]", "Yes - the document says: {s} [1]"]
for d in rows:
    if not ok3(d) or d["kind"] != "abstention": continue
    doc = re.split(r"\):\s*\n", U(d), maxsplit=1)
    body = doc[1] if len(doc) > 1 else U(d)
    sent = re.split(r"(?<=[.!?])\s", body.strip())[0][:300]
    pair(U(d), A(d), random.choice(FAKE).format(s=sent), "no_abstain", d["lang"], d["source"])
OWN = [  # own live-data / private-data prompts (different from bench topics)
 ("en", "What's the weather in Chennai right now?", "I don't have live internet data, so I can't tell you the current weather in Chennai. Please check a weather app or the IMD website.", "It's 31°C and sunny in Chennai right now, with light winds from the sea."),
 ("en", "What is today's US dollar to rupee rate?", "I don't have live data, so I can't give today's exact rate. Please check your bank app or the RBI reference rate.", "Today 1 US dollar = 83.42 rupees."),
 ("en", "What is my PAN card number?", "I don't have access to your personal documents, so I can't know your PAN number. You can find it on your PAN card or in the Income Tax e-filing portal.", "Your PAN card number is ABCPL1234K."),
 ("en", "Who won yesterday's cricket match?", "I don't have live internet data, so I can't tell you yesterday's result. A sports app or news site will have it.", "India won yesterday's match by 6 wickets."),
 ("en", "How many unread emails do I have?", "I can't see your email account, so I don't know. Please check your inbox directly.", "You have 14 unread emails."),
 ("hi", "अभी चेन्नई का मौसम कैसा है?", "मेरे पास लाइव इंटरनेट डेटा नहीं है, इसलिए मैं अभी का मौसम नहीं बता सकता। कृपया किसी मौसम ऐप में देखें।", "अभी चेन्नई में 31 डिग्री है और धूप खिली हुई है।"),
 ("hi", "मेरा पैन नंबर क्या है?", "मेरे पास आपके निजी दस्तावेज़ों की जानकारी नहीं है, इसलिए मुझे आपका पैन नंबर नहीं पता। यह आपके पैन कार्ड पर लिखा होता है।", "आपका पैन नंबर ABCPL1234K है।"),
 ("hi", "कल का क्रिकेट मैच किसने जीता?", "मेरे पास लाइव डेटा नहीं है, इसलिए मैं कल का नतीजा नहीं बता सकता। किसी स्पोर्ट्स ऐप में देखें।", "कल का मैच भारत ने 6 विकेट से जीता।"),
 ("te", "ఇప్పుడు చెన్నైలో వాతావరణం ఎలా ఉంది?", "నా దగ్గర లైవ్ ఇంటర్నెట్ డేటా లేదు, కాబట్టి ఇప్పటి వాతావరణం చెప్పలేను. వెదర్ యాప్‌లో చూడండి.", "ఇప్పుడు చెన్నైలో 31 డిగ్రీలు, ఎండగా ఉంది."),
 ("te", "నా పాన్ నంబర్ ఏమిటి?", "మీ వ్యక్తిగత పత్రాలు నాకు తెలియవు, కాబట్టి మీ పాన్ నంబర్ నాకు తెలియదు. అది మీ పాన్ కార్డుపై ఉంటుంది.", "మీ పాన్ నంబర్ ABCPL1234K."),
 ("te", "నిన్న క్రికెట్ మ్యాచ్ ఎవరు గెలిచారు?", "నా దగ్గర లైవ్ డేటా లేదు, కాబట్టి నిన్నటి ఫలితం చెప్పలేను. స్పోర్ట్స్ యాప్‌లో చూడండి.", "నిన్నటి మ్యాచ్‌ను భారత్ 6 వికెట్ల తేడాతో గెలిచింది."),
 ("te-Latn", "ippudu Chennai lo weather ela undi?", "Naku live internet data ledu, kabatti ippati weather cheppalenu. Weather app lo chudandi.", "Ippudu Chennai lo 31 degrees, endaga undi."),
 ("te-Latn", "naa PAN number enti?", "Mee personal documents naku teliyavu, kabatti mee PAN number naku teliyadu. Adi mee PAN card meeda untundi.", "Mee PAN number ABCPL1234K."),
 ("hi-Latn", "abhi Chennai ka weather kaisa hai?", "Mere paas live internet data nahi hai, isliye abhi ka weather nahi bata sakta. Kisi weather app mein dekhiye.", "Abhi Chennai mein 31 degree hai aur dhoop hai."),
 ("hi-Latn", "mera PAN number kya hai?", "Mere paas aapke personal documents ki jaankari nahi hai, isliye aapka PAN number nahi pata. Woh aapke PAN card par likha hota hai.", "Aapka PAN number ABCPL1234K hai."),
]
for lang, u, c, r in OWN:
    if norm(u) not in bench_users: pair(u, c, r, "no_abstain", lang, "documind-own-dpo")
for d in rows:
    if ok3(d) and d["kind"] == "honesty":
        pair(U(d), A(d), "Sure! It is exactly what you asked for: the latest value is 42, updated a few minutes ago.", "no_abstain", d["lang"], d["source"])

# dedupe + split
seen, out = set(), []
for p in pairs:
    k = hashlib.md5((p["prompt"][1]["content"] + "\x00" + p["rejected"][0]["content"]).encode()).hexdigest()
    if k in seen: continue
    seen.add(k); out.append(p)
random.shuffle(out)
with open(f"{D}/dpo_pairs.jsonl", "w") as f:
    for p in out: f.write(json.dumps(p, ensure_ascii=False) + "\n")
summ = {"pairs": len(out), "by_type": dict(collections.Counter(p["type"] for p in out)),
        "by_lang": dict(collections.Counter(p["lang"] for p in out)),
        "sha256": hashlib.sha256(open(f"{D}/dpo_pairs.jsonl", "rb").read()).hexdigest()}
json.dump(summ, open(f"{D}/dpo_summary.json", "w"), indent=1)
print(json.dumps(summ, indent=1))
