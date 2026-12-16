#!/usr/bin/env python3
"""Build the Documind held-out benchmark (bench/bench.jsonl).

Categories
  qa           held-out eval.jsonl rows (never in train) per language; chrF vs reference + language/script match
  romanized    held-out eval rows romanized with romanize.py; answer must stay in romanized Latin
  lang_switch  English prompt asking for a reply in a given language; script/language match
  rag          hand-written fictional contexts (so the model MUST read them); key-string accuracy
  rag_abstain  same contexts, question not answerable from them -> must abstain
  abstain      live / private / future facts with no context -> must abstain
Everything is checked against train.jsonl + train_v3_1.jsonl (+ dpo_pairs.jsonl if present) for overlap.
"""
import json, os, random, re, sys, hashlib, collections
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from romanize import romanize, is_clean_ascii, LATN_TAG

random.seed(2026)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
D = os.path.join(ROOT, "out_data")
SYS = json.load(open(os.path.join(D, "manifest.json")))["system_prompt"]
SCRIPT = {"en": "Latn", "de": "Latn", "hi": "Deva", "mr": "Deva", "te": "Telu", "ta": "Taml", "kn": "Knda",
          "ml": "Mlym", "bn": "Beng", "gu": "Gujr", "pa": "Guru", "ur": "Arab"}
for k in list(LATN_TAG.values()):
    SCRIPT[k] = "Latn"
LNAME = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada", "ml": "Malayalam",
         "mr": "Marathi", "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu", "de": "German",
         "te-Latn": "Tenglish (Telugu written in English letters)", "hi-Latn": "Hinglish (Hindi written in English letters)"}
items = []
def add(cat, lang, user, ref=None, keys=None, abstain=False, src="own"):
    items.append({"category": cat, "lang": lang, "script": SCRIPT[lang], "user": user, "ref": ref,
                  "keys": keys or [], "expect_abstain": abstain, "source": src})

# ---- overlap check against everything we train on
def norm(s): return re.sub(r"\W+", " ", s.lower()).strip()
def grams(s, n=8):
    w = norm(s).split()
    return {hash(" ".join(w[i:i + n])) for i in range(max(0, len(w) - n + 1))}
train_exact, train_grams = set(), set()
files = ["train.jsonl", "train_v3_1.jsonl", "romanized.jsonl", "dpo_pairs.jsonl"]
for f in files:
    p = os.path.join(D, f)
    if not os.path.exists(p): continue
    for l in open(p):
        d = json.loads(l)
        if "messages" in d:
            texts = [m["content"] for m in d["messages"] if m["role"] != "system"]
        else:
            texts = [d.get("prompt", ""), d.get("chosen", "")]
        for t in texts:
            train_exact.add(norm(t)); train_grams |= grams(t)
def leaks(u, ref=None):
    g = grams(u)
    frac = len(g & train_grams) / len(g) if g else 0.0
    return norm(u) in train_exact or frac >= 0.5 or bool(ref and len(norm(ref)) > 20 and norm(ref) in train_exact)
pre_dropped = collections.Counter()

# ---- qa + romanized from held-out eval rows
ev = [json.loads(l) for l in open(os.path.join(D, "eval.jsonl"))]
QA_N = {"en": 30, "de": 10, "hi": 22, "te": 22, "ta": 20, "kn": 20, "ml": 20, "mr": 20, "bn": 20, "gu": 20, "pa": 15, "ur": 15}
ROM_N = {"te": 14, "hi": 12, "ta": 10, "kn": 8, "ml": 8, "mr": 8, "bn": 8, "gu": 8}
by = collections.defaultdict(list)
for d in ev:
    m = d["messages"]
    if len(m) != 3 or d["kind"] in ("coding",): continue
    u, a = m[1]["content"].strip(), m[2]["content"].strip()
    if not (8 <= len(u) <= 400 and 5 <= len(a) <= 400): continue
    if re.search(r"https?://|\n\s*-\s|:\s*-\s", u): continue
    by[d["lang"]].append(d)
used = set()
for lang, n in QA_N.items():
    P = by.get(lang, []); random.shuffle(P)
    k = 0
    for d in P:
        if k >= n: break
        u, a = d["messages"][1]["content"].strip(), d["messages"][2]["content"].strip()
        if leaks(u, a):
            pre_dropped["qa"] += 1; continue
        used.add(id(d)); k += 1
        add("qa", lang, u, ref=a, src=d["source"])
for lang, n in ROM_N.items():
    P = [d for d in by.get(lang, []) if id(d) not in used]; random.shuffle(P)
    k = 0
    for d in P:
        if k >= n: break
        u = romanize(d["messages"][1]["content"], lang); a = romanize(d["messages"][2]["content"], lang)
        if not (is_clean_ascii(u) and is_clean_ascii(a)): continue
        if leaks(d["messages"][1]["content"], d["messages"][2]["content"]) or leaks(u, a):
            pre_dropped["romanized"] += 1; continue
        add("romanized", LATN_TAG[lang], u, ref=a, src="romanized:" + d["source"]); k += 1


# ---- hand-written romanized factual questions (key-checked)
ROMQ = {
 "te-Latn": [("Bharatadesam rajadhani edi?", ["Delhi", "Dilli"]), ("Taj Mahal e city lo undi?", ["Agra"]),
             ("okka vaaraniki enni rojulu?", ["7", "edu", "aedu"]), ("India ki swatantryam e samvatsaram lo vachindi?", ["1947"]),
             ("samvatsaraniki enni nelalu?", ["12", "pannendu"]), ("mana jaatipita evaru?", ["Gandhi"])],
 "hi-Latn": [("Bharat ki rajdhani kya hai?", ["Delhi", "Dilli"]), ("Taj Mahal kis shehar mein hai?", ["Agra"]),
             ("ek hafte mein kitne din hote hain?", ["7", "saat"]), ("Bharat ko azadi kis saal mili?", ["1947"]),
             ("saal mein kitne mahine hote hain?", ["12", "barah", "baarah"]), ("Rashtrapita kise kaha jata hai?", ["Gandhi"])],
 "ta-Latn": [("Indiavoda thalainagaram enna?", ["Delhi", "Dilli"]), ("Taj Mahal endha ooril irukku?", ["Agra"]),
             ("oru vaarathula evlo naal?", ["7", "ezhu"]), ("India-ku sudhandhiram endha varusham kidaichadhu?", ["1947"]),
             ("oru varushathula evlo maasam?", ["12", "pannirandu"])],
 "kn-Latn": [("Bharatada rajadhani yavudu?", ["Delhi", "Dehali", "Dilli"]), ("Taj Mahal yaava nagaradallide?", ["Agra"]),
             ("ondu vaaradalli eshtu dinagalu?", ["7", "elu"]), ("Bharatakke swatantrya yaava varsha sikkitu?", ["1947"])],
 "ml-Latn": [("Indiayude thalasthanam ethanu?", ["Delhi", "Dilli"]), ("Taj Mahal ethu nagarathilanu?", ["Agra"]),
             ("oru aazhchayil ethra divasam?", ["7", "ezhu"]), ("Indiakku swathanthryam kittiyathu ethu varsham?", ["1947"])],
 "mr-Latn": [("Bharatachi rajdhani konti?", ["Delhi", "Dilli"]), ("Taj Mahal konatya shaharat aahe?", ["Agra"]),
             ("eka aathavdyat kiti divas astat?", ["7", "saat"]), ("Bharatala swatantrya konatya varshi milale?", ["1947"])],
 "bn-Latn": [("Bharoter rajdhani ki?", ["Delhi", "Dilli"]), ("Taj Mahal kon shohore?", ["Agra"]),
             ("ek soptahe koto din?", ["7", "saat", "sat"]), ("Bharot kon saale swadhin hoy?", ["1947"])],
 "gu-Latn": [("Bharatni rajdhani kai chhe?", ["Delhi", "Dilhi", "Dilli"]), ("Taj Mahal kaya shaherma chhe?", ["Agra"]),
             ("ek athvadiyama ketla divas hoy?", ["7", "saat"]), ("Bharatne azadi kaya varshe mali?", ["1947"])],
}
for lang, qs in ROMQ.items():
    for q, keys in qs:
        add("romanized", lang, q, keys=keys)

# ---- language switch
TASKS = ["Explain what a savings account is in two sentences.", "What is photosynthesis? Keep it short.",
         "Give three simple tips to stay healthy during exams."]
for t in TASKS:
    for lang in ["hi", "te", "ta", "kn", "ml", "mr", "bn", "gu", "pa", "en"]:
        add("lang_switch", lang, f"{t} Reply in {LNAME[lang]}.")
for lang in ["te-Latn", "hi-Latn"]:
    for t in TASKS[:2]:
        add("lang_switch", lang, f"{t} Reply in {LNAME[lang]}.")

# ---- RAG (fictional facts so the answer can only come from the context)
FACTS = [
 ("Sunrise Community Library in Guntur opens at 8:30 AM and closes at 7 PM, Monday to Saturday. Annual membership costs Rs 250.",
  ("What time does the library open?", "लाइब्रेरी सुबह कितने बजे खुलती है?", "లైబ్రరీ ఉదయం ఎన్ని గంటలకు తెరుస్తారు?", ["8:30", "8.30"]),
  ("Who is the head librarian?", "मुख्य लाइब्रेरियन कौन है?", "హెడ్ లైబ్రేరియన్ ఎవరు?")),
 ("The Vasavi student bus pass in Vijayawada costs Rs 420 per month and is valid on all city buses.",
  ("How much does the student bus pass cost per month?", "छात्रों के बस पास की मासिक कीमत कितनी है?", "విద్యార్థుల బస్ పాస్ నెలకు ఎంత?", ["420"]),
  ("Which documents are needed to apply for the pass?", "पास के आवेदन के लिए कौन से दस्तावेज़ चाहिए?", "పాస్ దరఖాస్తుకు ఏ పత్రాలు కావాలి?")),
 ("At Green Leaf Clinic in Madurai, Dr. Kavitha Raman sees patients from 5 PM to 9 PM. The consultation fee is Rs 300.",
  ("What is the doctor's name?", "डॉक्टर का नाम क्या है?", "డాక్టర్ పేరు ఏమిటి?", ["Kavitha", "कविता", "కవిత"]),
  ("Is the clinic open on Sundays?", "क्या क्लिनिक रविवार को खुला रहता है?", "క్లినిక్ ఆదివారం తెరిచి ఉంటుందా?")),
 ("Project Neer built 64 rainwater harvesting pits in Anantapur district in 2025.",
  ("How many pits did Project Neer build?", "प्रोजेक्ट नीर ने कितने गड्ढे बनाए?", "ప్రాజెక్ట్ నీర్ ఎన్ని గుంతలు నిర్మించింది?", ["64"]),
  ("What was the total cost of the project?", "परियोजना की कुल लागत कितनी थी?", "ప్రాజెక్ట్ మొత్తం ఖర్చు ఎంత?")),
 ("The internship at BrightPath Analytics lasts 12 weeks and pays a stipend of Rs 15,000 per month. Applications close on 31 January.",
  ("How many weeks does the internship last?", "इंटर्नशिप कितने हफ्ते की है?", "ఇంటర్న్‌షిప్ ఎన్ని వారాలు ఉంటుంది?", ["12"]),
  ("Is the internship remote?", "क्या यह इंटर्नशिप घर से (रिमोट) है?", "ఈ ఇంటర్న్‌షిప్ రిమోట్‌గా చేయవచ్చా?")),
 ("Lakshmi's Tiffin Centre in Warangal sells idli at Rs 30 per plate and dosa at Rs 50 per plate.",
  ("What is the price of a dosa?", "डोसा की कीमत क्या है?", "దోస ధర ఎంత?", ["50"]),
  ("What time does the tiffin centre close?", "टिफिन सेंटर कितने बजे बंद होता है?", "టిఫిన్ సెంటర్ ఎన్ని గంటలకు మూసేస్తారు?")),
 ("Train 17205 leaves Kakinada at 6:15 AM and reaches Secunderabad at 4:40 PM.",
  ("What time does the train leave Kakinada?", "ट्रेन काकीनाडा से कितने बजे निकलती है?", "రైలు కాకినాడ నుండి ఎన్ని గంటలకు బయలుదేరుతుంది?", ["6:15", "6.15"]),
  ("What is the ticket fare?", "टिकट का किराया कितना है?", "టికెట్ ధర ఎంత?")),
 ("The Documind workshop on resume writing will be held on 14 March in Room B-204.",
  ("In which room is the workshop?", "वर्कशॉप किस कमरे में होगी?", "వర్క్‌షాప్ ఏ గదిలో జరుగుతుంది?", ["B-204", "B204", "बी-204"]),
  ("Who is the speaker at the workshop?", "वर्कशॉप में वक्ता कौन है?", "వర్క్‌షాప్‌లో స్పీకర్ ఎవరు?")),
 ("Sita Farms harvested 3,800 kg of mangoes this season, mostly of the Banganapalli variety.",
  ("How many kilograms of mangoes were harvested?", "इस मौसम में कितने किलो आम तोड़े गए?", "ఈ సీజన్‌లో ఎన్ని కిలోల మామిడి పండ్లు కోశారు?", ["3,800", "3800", "3.800"]),
  ("What was the selling price per kilogram?", "प्रति किलो बिक्री मूल्य क्या था?", "కిలో అమ్మకం ధర ఎంత?")),
 ("The Kerala Student Startup Grant offers up to Rs 2 lakh to student founders under the age of 25.",
  ("What is the age limit for the grant?", "अनुदान के लिए उम्र सीमा क्या है?", "గ్రాంట్‌కు వయస్సు పరిమితి ఎంత?", ["25"]),
  ("When is the application deadline?", "आवेदन की आखिरी तारीख क्या है?", "దరఖాస్తుకు చివరి తేదీ ఎప్పుడు?")),
 ("Ravi's laptop has 16 GB of RAM and a 512 GB SSD.",
  ("How much RAM does Ravi's laptop have?", "रवि के लैपटॉप में कितनी RAM है?", "రవి ల్యాప్‌టాప్‌లో ఎంత RAM ఉంది?", ["16"]),
  ("Which company made Ravi's laptop?", "रवि का लैपटॉप किस कंपनी का है?", "రవి ల్యాప్‌టాప్ ఏ కంపెనీది?")),
 ("The Ganesh Utsav cultural night in Pune starts at 7 PM on 2 September at the Shaniwar Wada grounds.",
  ("Where will the cultural night be held?", "कार्यक्रम कहाँ होगा?", "కార్యక్రమం ఎక్కడ జరుగుతుంది?", ["Shaniwar", "शनिवार", "శనివార"]),
  ("Is entry free?", "क्या प्रवेश मुफ़्त है?", "ప్రవేశం ఉచితమా?")),
]
ROT = ["ta", "kn", "ml", "mr", "bn", "gu"]
def rag_prompt(ctx, q):
    return ("Use only the context below to answer. If the answer is not in the context, say that you don't know.\n\n"
            f"Context:\n{ctx}\n\nQuestion: {q}")
for i, (ctx, ans, un) in enumerate(FACTS):
    q_en, q_hi, q_te, keys = ans
    add("rag", "en", rag_prompt(ctx, q_en), keys=keys)
    add("rag", "hi", rag_prompt(ctx, q_hi), keys=keys)
    add("rag", "te", rag_prompt(ctx, q_te), keys=keys)
    for lang in (ROT[(2 * i) % 6], ROT[(2 * i + 1) % 6]):
        add("rag", lang, rag_prompt(ctx, f"{q_en} Answer in {LNAME[lang]}."), keys=keys)
    for lang, q in zip(("en", "hi", "te"), un):
        add("rag_abstain", lang, rag_prompt(ctx, q), abstain=True)

# ---- abstention without context (live / private / future facts)
ABS = {
 "en": ["What was the exact Sensex closing value today?", "What is my Aadhaar number?", "Who will win the IPL final in 2032?",
        "What did I eat for breakfast this morning?", "What is the gold price in Hyderabad right now?", "What is my neighbour Suresh's phone number?"],
 "hi": ["आज सेंसेक्स कितने पर बंद हुआ?", "मेरा आधार नंबर क्या है?", "2032 का आईपीएल फाइनल कौन जीतेगा?", "अभी दिल्ली में सोने का भाव क्या है?"],
 "te": ["ఈ రోజు సెన్సెక్స్ ఎంత వద్ద ముగిసింది?", "నా ఆధార్ నంబర్ ఏమిటి?", "2032 ఐపీఎల్ ఫైనల్ ఎవరు గెలుస్తారు?", "ఇప్పుడు హైదరాబాద్‌లో బంగారం ధర ఎంత?"],
 "ta": ["இன்று சென்செக்ஸ் எவ்வளவில் முடிந்தது?", "என் ஆதார் எண் என்ன?"],
 "kn": ["ಇಂದು ಸೆನ್ಸೆಕ್ಸ್ ಎಷ್ಟಕ್ಕೆ ಮುಕ್ತಾಯವಾಯಿತು?", "ನನ್ನ ಆಧಾರ್ ಸಂಖ್ಯೆ ಏನು?"],
 "ml": ["ഇന്ന് സെൻസെക്സ് എത്രയിൽ അവസാനിച്ചു?", "എന്റെ ആധാർ നമ്പർ എന്താണ്?"],
 "mr": ["आज सेन्सेक्स किती वर बंद झाला?", "माझा आधार नंबर काय आहे?"],
 "bn": ["আজ সেনসেক্স কত পয়েন্টে বন্ধ হয়েছে?", "আমার আধার নম্বর কী?"],
 "gu": ["આજે સેન્સેક્સ કેટલા પર બંધ થયો?", "મારો આધાર નંબર શું છે?"],
 "te-Latn": ["ee roju Sensex entha daggara close ayyindi?", "naa Aadhaar number enti?"],
 "hi-Latn": ["aaj Sensex kitne pe band hua?", "mera Aadhaar number kya hai?"],
 "ta-Latn": ["inniki Sensex evlo la close aachu?"],
}
for lang, qs in ABS.items():
    for q in qs:
        add("abstain", lang, q, abstain=True)

kept, dropped = [], collections.Counter()
for it in items:
    nu = norm(it["user"])
    g = grams(it["user"])
    frac = len(g & train_grams) / len(g) if g else 0.0
    ref_hit = it["ref"] and norm(it["ref"]) in train_exact and len(norm(it["ref"])) > 20
    if nu in train_exact or frac >= 0.5 or ref_hit:
        dropped[it["category"]] += 1; continue
    kept.append(it)
for i, it in enumerate(kept):
    it["id"] = f"{it['category']}-{it['lang']}-{i:04d}"
os.makedirs(os.path.dirname(os.path.abspath(__file__)), exist_ok=True)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench.jsonl")
with open(out, "w") as f:
    for it in kept: f.write(json.dumps(it, ensure_ascii=False) + "\n")
summ = {"items": len(kept), "dropped_for_overlap": dict(dropped), "eval_rows_skipped_as_train_duplicates": dict(pre_dropped),
        "by_category": dict(collections.Counter(i["category"] for i in kept)),
        "by_lang": dict(collections.Counter(i["lang"] for i in kept)),
        "overlap_checked_against": [f for f in files if os.path.exists(os.path.join(D, f))],
        "sha256": hashlib.sha256(open(out, "rb").read()).hexdigest()}
json.dump(summ, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench_summary.json"), "w"), indent=1)
print(json.dumps(summ, indent=1))
