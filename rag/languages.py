"""DocuMind v9 language system: English, German and India's major
languages (Hindi, Telugu, Tamil, Kannada, Malayalam, Marathi,
Bengali, Gujarati, Punjabi, Odia, Assamese, Urdu, Sanskrit).

Script-first detection (Unicode blocks), with keyword disambiguation
for shared scripts (Devanagari: Hindi/Marathi/Sanskrit; Bengali-
Assamese: Bengali/Assamese) and common Roman transliteration for
chat-style input ("ela unnaru", "kaise ho", "eppadi irukkinga").

Honest scope: detection + localised greeting/help/thanks/suggestion
templates + reply-language instruction to the AI engine + voice/TTS
locale codes.  Fluent answers in every language come from the
configured server AI model (or the fine-tuned Documind-1B once its
Indian-language training mix lands — see
training/INDIAN_LANGUAGES.md); offline extractive answers stay in
the document's language and are labelled as such by the caller.
"""

from __future__ import annotations

import re

# code -> metadata.  Order is the UI picker order: English/German,
# then Indian languages by speaker population (approx.).
LANGUAGES: dict[str, dict] = {
    "en": {"name": "English", "native": "English", "tts": "en-US",
           "script": "Latin"},
    "de": {"name": "German", "native": "Deutsch", "tts": "de-DE",
           "script": "Latin"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "tts": "hi-IN",
           "script": "Devanagari"},
    "te": {"name": "Telugu", "native": "తెలుగు", "tts": "te-IN",
           "script": "Telugu"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "tts": "ta-IN",
           "script": "Tamil"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "tts": "kn-IN",
           "script": "Kannada"},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "tts": "ml-IN",
           "script": "Malayalam"},
    "mr": {"name": "Marathi", "native": "मराठी", "tts": "mr-IN",
           "script": "Devanagari"},
    "bn": {"name": "Bengali", "native": "বাংলা", "tts": "bn-IN",
           "script": "Bengali-Assamese"},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "tts": "gu-IN",
           "script": "Gujarati"},
    "pa": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "tts": "pa-IN",
           "script": "Gurmukhi"},
    "or": {"name": "Odia", "native": "ଓଡ଼ିଆ", "tts": "or-IN",
           "script": "Odia"},
    "as": {"name": "Assamese", "native": "অসমীয়া", "tts": "as-IN",
           "script": "Bengali-Assamese"},
    "ur": {"name": "Urdu", "native": "اردو", "tts": "ur-PK",
           "script": "Arabic (Nastaliq)"},
    "sa": {"name": "Sanskrit", "native": "संस्कृतम्", "tts": "sa-IN",
           "script": "Devanagari"},
}

LANGUAGE_CODES = tuple(LANGUAGES)
INDIAN_LANGUAGE_CODES = tuple(
    c for c in LANGUAGES if c not in ("en", "de"))


def language_name(code: str) -> str:
    return LANGUAGES.get(code, LANGUAGES["en"])["name"]


def tts_locale(code: str) -> str:
    return LANGUAGES.get(code, LANGUAGES["en"])["tts"]


def public_languages() -> list[dict]:
    """Picker metadata for the UI (no backend internals)."""
    return [{"code": code, **meta} for code, meta in LANGUAGES.items()]


# ------------------------------------------------------------------
# Detection
# ------------------------------------------------------------------
_SCRIPT_RANGES = [
    ("pa", "਀-੿"), ("gu", "઀-૿"), ("or", "଀-୿"),
    ("ta", "஀-௿"), ("te", "ఀ-౿"), ("kn", "ಀ-೿"),
    ("ml", "ഀ-ൿ"),
]
_SCRIPT_RES = [(code, re.compile(f"[{rng}]"))
               for code, rng in _SCRIPT_RANGES]
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_BENGALI = re.compile(r"[ঀ-৿]")
_ARABIC = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")

# Shared-script disambiguation keywords (native script).
_MARATHI_WORDS = ("आहे", "नाही", "कसे", "काय", "मला", "तुम्ही",
                  "मराठी", "आणि", "होते")
_SANSKRIT_WORDS = ("संस्कृत", "भवति", "अस्ति", "कथम्",
                   "धन्यवादः", "श्लोक", "मन्त्र", "वेद", "योगः",
                   "अहम्", "त्वम्", "किम्")
_ASSAMESE_CHARS = "ৰৱ"
_ASSAMESE_WORDS = ("অসমীয়া", "কেনে", "আছে", "ধন্যবাদ", "নমস্কাৰ",
                   "মই", "আপুনি", "কি", "হয়")

# Roman transliteration (chat style) per language.  Distinctive
# words only; "namaste" alone is shared, so it is not decisive.
_TRANSLIT: dict[str, frozenset] = {
    "hi": frozenset({
        "kaise", "kaisa", "kaisi", "aap", "mera", "meri", "mujhe",
        "kya", "hai", "hain", "nahi", "nahin", "dhanyavaad",
        "shukriya", "batao", "bataiye", "kyun", "kyunki", "accha",
        "theek", "bahut", "chahiye", "karo", "karna", "hindi",
        "samajh", "aaya", "boliye", "kahan", "kab", "kaun"}),
    "te": frozenset({
        "nenu", "meeru", "ela", "undi", "unnaru", "cheppu",
        "cheppandi", "dhanyavadalu", "bagunnara", "emi", "enduku",
        "ekkada", "eppudu", "avunu", "kadu", "ledu", "chala",
        "konchem", "ippudu", "repu", "ninna", "ivvala", "naaku",
        "neeku", "maaku", "vaallu", "istunnaru", "chestunnaru",
        "vastunnaru", "telugu", "sare", "enti", "elaa"}),
    "ta": frozenset({
        "eppadi", "irukkinga", "irukkeenga", "nandri", "vanakkam",
        "enna", "eppo", "enga", "yaar", "sollunga", "puriyala",
        "tamil", "romba", "konjam", "naan", "neenga", "avan",
        "aval", "seyya", "venum", "illa", "aama", "epdi"}),
    "kn": frozenset({
        "hegiddira", "hege", "dhanyavadagalu", "namaskara", "enu",
        "yelli", "yaaru", "helu", "heli", "gottilla", "kannada",
        "tumba", "swalpa", "naanu", "neevu", "beku", "illa",
        "howdu", "yavaga", "yaake"}),
    "ml": frozenset({
        "sukhamano", "sughamano", "nandi", "namaskaram", "entha",
        "evide", "aara", "parayu", "ariyilla", "malayalam",
        "valare", "kurachu", "njan", "ningal", "venam", "illa",
        "athe", "eppol", "enthukondu"}),
    "mr": frozenset({
        "kasa", "kashi", "aahat", "dhanyavaad", "namaskar",
        "marathi", "mala", "tumhi", "kaay", "kuthe", "kevha",
        "sanga", "samjat", "nahi", "ahe", "khup", "thoda"}),
    "bn": frozenset({
        "kemon", "achen", "dhonnobad", "nomoskar", "bangla",
        "ami", "apni", "ki", "kothay", "kokhon", "bolun",
        "bujhte", "parchi", "na", "khub", "ektu", "keno"}),
    "gu": frozenset({
        "kem", "cho", "aabhar", "namaste", "gujarati", "hu",
        "tame", "shu", "kya", "kyare", "kaho", "samajatu",
        "nathi", "bau", "thodu", "kemcho", "majama"}),
    "pa": frozenset({
        "sat", "sri", "akaal", "dhannvaad", "punjabi", "main",
        "tusi", "ki", "kithe", "kado", "dasso", "samajh",
        "nahi", "bahut", "thoda", "kive", "haal"}),
    "or": frozenset({
        "kemiti", "achha", "dhanyabad", "namaskar", "odia",
        "mu", "apana", "kana", "kouthi", "kebe", "kuhantu",
        "bujhiparuni", "nahi", "bahut", "tike", "kahinki"}),
    "as": frozenset({
        "kenekua", "ase", "dhonyobad", "nomoskar", "axomiya",
        "assamese", "moi", "apuni", "ki", "kot", "ketia",
        "kouk", "buji", "powa", "nai", "bohut", "olop"}),
    "ur": frozenset({
        "kaise", "aap", "mera", "mujhe", "kya", "hai", "nahi",
        "shukriya", "bataiye", "kyun", "urdu", "samajh",
        "boliye", "kahan", "kab", "kaun", "theek", "bahut"}),
    "sa": frozenset({
        "samskritam", "sanskrit", "bhavati", "asti", "katham",
        "shloka", "mantra", "veda", "aham", "tvam", "kim"}),
}
_GERMAN_WORDS = frozenset({
    "und", "die", "der", "das", "ist", "ich", "nicht", "wie",
    "was", "warum", "wann", "wo", "wer", "kann", "mit", "für",
    "von", "zu", "den", "ein", "eine", "hallo", "danke", "bitte",
    "guten", "tschüss", "servus", "moin", "dir", "dich", "geht",
    "machst", "heute",
})


def detect_language(text: str) -> str:
    """Best language code for ``text`` (script first, then words)."""
    raw = text or ""
    if not raw.strip():
        return "en"
    for code, pattern in _SCRIPT_RES:
        if pattern.search(raw):
            return code
    if _DEVANAGARI.search(raw):
        if any(w in raw for w in _SANSKRIT_WORDS):
            return "sa"
        if any(w in raw for w in _MARATHI_WORDS):
            return "mr"
        return "hi"
    if _BENGALI.search(raw):
        if any(c in raw for c in _ASSAMESE_CHARS) or \
                any(w in raw for w in _ASSAMESE_WORDS):
            return "as"
        return "bn"
    if _ARABIC.search(raw):
        return "ur"
    words = re.findall(r"[a-zäöüß]+", raw.lower())
    if not words:
        return "en"
    if any(c in raw for c in "äöüßÄÖÜ") or \
            sum(w in _GERMAN_WORDS for w in words) >= 2:
        return "de"
    word_set = words
    best_code, best_hits = None, 0
    # Hindi/Urdu transliteration overlaps heavily; Hindi wins ties
    # (Urdu script input is detected above).  Order matters only
    # for equal hit counts.
    for code in ("te", "ta", "kn", "ml", "mr", "bn", "gu", "pa",
                 "or", "as", "sa", "hi"):
        hits = sum(w in _TRANSLIT[code] for w in word_set)
        if hits > best_hits:
            best_code, best_hits = code, hits
    if best_code and (best_hits >= 2
                      or (best_hits == 1 and len(words) <= 4)):
        return best_code
    return "en"


# ------------------------------------------------------------------
# Localised templates: greeting / thanks / help / suggestions
# ------------------------------------------------------------------
_TEMPLATES: dict[str, dict] = {
    "en": {
        "greeting": "Hi! I'm Documind-1B — I answer from documents "
                    "and the world with citations, in English, "
                    "German and Indian languages. Ask me anything, "
                    "or upload your CV or a PDF.",
        "thanks": "You're welcome! Anything else — a question, "
                  "your CV, or a document together?",
        "help": "I can answer with citations, read your CV/PDF, "
                "write and debug code, research topics, generate "
                "images, and chat — in English, German, Hindi, "
                "Telugu, Tamil, Kannada, Malayalam, Marathi, "
                "Bengali, Gujarati, Punjabi, Odia, Assamese, "
                "Urdu and Sanskrit. Try a suggestion below.",
        "suggestions": [
            "What is the capital of France?",
            "How many hours can a Werkstudent work?",
            "Write a Python function for prime numbers",
            "Generate an image of Berlin at sunset"],
    },
    "de": {
        "greeting": "Hallo! Ich bin Documind-1B — ich antworte aus "
                    "Dokumenten und über die Welt, mit Quellen, auf "
                    "Deutsch, Englisch und in indischen Sprachen. "
                    "Frag mich etwas oder lade ein PDF hoch.",
        "thanks": "Gern geschehen! Noch etwas — eine Frage, dein "
                  "Lebenslauf oder ein Dokument?",
        "help": "Ich beantworte Fragen mit Quellen, lese Lebenslauf/"
                "PDF, schreibe und debugge Code, recherchiere, "
                "generiere Bilder und chatte — auf Deutsch, "
                "Englisch und in indischen Sprachen.",
        "suggestions": [
            "Was ist die Hauptstadt von Frankreich?",
            "Wie viele Stunden darf ein Werkstudent arbeiten?",
            "Schreib eine Python-Funktion für Primzahlen",
            "Generiere ein Bild von Berlin bei Sonnenuntergang"],
    },
    "hi": {
        "greeting": "नमस्ते! मैं Documind-1B हूँ — मैं दस्तावेज़ों और "
                    "दुनिया के बारे में स्रोतों के साथ जवाब देता हूँ। "
                    "कुछ भी पूछिए, या अपना CV/PDF अपलोड कीजिए।",
        "thanks": "आपका स्वागत है! और कुछ — कोई सवाल, आपका CV, "
                  "या कोई दस्तावेज़ देखें?",
        "help": "मैं स्रोतों के साथ जवाब दे सकता हूँ, CV/PDF पढ़ "
                "सकता हूँ, कोड लिख और ठीक कर सकता हूँ, शोध कर "
                "सकता हूँ, तस्वीरें बना सकता हूँ और बातचीत कर "
                "सकता हूँ — हिन्दी समेत कई भाषाओं में।",
        "suggestions": [
            "फ्रांस की राजधानी क्या है?",
            "Werkstudent हफ्ते में कितने घंटे काम कर सकता है?",
            "Python में prime number का function लिखो",
            "Berlin की sunset वाली तस्वीर बनाओ"],
    },
    "te": {
        "greeting": "నమస్కారం! నేను Documind-1B — పత్రాల నుండి, "
                    "ప్రపంచం గురించి ఆధారాలతో సమాధానం ఇస్తాను. "
                    "ఏదైనా అడగండి, లేదా మీ CV/PDF అప్‌లోడ్ చేయండి.",
        "thanks": "స్వాగతం! ఇంకేమైనా — ప్రశ్న, మీ CV, లేదా "
                  "పత్రం చూద్దామా?",
        "help": "నేను ఆధారాలతో సమాధానం ఇవ్వగలను, CV/PDF "
                "చదవగలను, కోడ్ రాయగలను, పరిశోధన చేయగలను, "
                "చిత్రాలు తయారు చేయగలను, మాట్లాడగలను — "
                "తెలుగుతో సహా అనేక భాషల్లో.",
        "suggestions": [
            "ఫ్రాన్స్ రాజధాని ఏది?",
            "Werkstudent వారానికి ఎన్ని గంటలు పని చేయవచ్చు?",
            "Python లో prime number function రాయండి",
            "Berlin sunset చిత్రం తయారు చేయండి"],
    },
    "ta": {
        "greeting": "வணக்கம்! நான் Documind-1B — ஆவணங்களிலிருந்தும் "
                    "உலகைப் பற்றியும் ஆதாரங்களுடன் பதில் "
                    "அளிக்கிறேன். எதையும் கேளுங்கள், அல்லது "
                    "உங்கள் CV/PDF ஐ பதிவேற்றுங்கள்.",
        "thanks": "நன்றி! வேறு ஏதாவது — கேள்வி, உங்கள் CV, "
                  "அல்லது ஆவணம் பார்க்கலாமா?",
        "help": "நான் ஆதாரங்களுடன் பதில் அளிக்கலாம், CV/PDF "
                "படிக்கலாம், குறியீடு எழுதலாம், ஆராய்ச்சி "
                "செய்யலாம், படங்கள் உருவாக்கலாம், பேசலாம் — "
                "தமிழ் உட்பட பல மொழிகளில்.",
        "suggestions": [
            "பிரான்சின் தலைநகரம் எது?",
            "Werkstudent வாரத்திற்கு எத்தனை மணி நேரம் வேலை செய்யலாம்?",
            "Python இல் prime number function எழுதுங்கள்",
            "Berlin sunset படம் உருவாக்குங்கள்"],
    },
    "kn": {
        "greeting": "ನಮಸ್ಕಾರ! ನಾನು Documind-1B — ದಾಖಲೆಗಳಿಂದ ಮತ್ತು "
                    "ಪ್ರಪಂಚದ ಬಗ್ಗೆ ಆಧಾರಗಳೊಂದಿಗೆ ಉತ್ತರಿಸುತ್ತೇನೆ. "
                    "ಏನಾದರೂ ಕೇಳಿ, ಅಥವಾ ನಿಮ್ಮ CV/PDF ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.",
        "thanks": "ಸ್ವಾಗತ! ಇನ್ನೇನಾದರೂ — ಪ್ರಶ್ನೆ, ನಿಮ್ಮ CV, "
                  "ಅಥವಾ ದಾಖಲೆ ನೋಡೋಣವೇ?",
        "help": "ನಾನು ಆಧಾರಗಳೊಂದಿಗೆ ಉತ್ತರಿಸಬಹುದು, CV/PDF "
                "ಓದಬಹುದು, ಕೋಡ್ ಬರೆಯಬಹುದು, ಸಂಶೋಧನೆ ಮಾಡಬಹುದು, "
                "ಚಿತ್ರಗಳನ್ನು ರಚಿಸಬಹುದು, ಮಾತನಾಡಬಹುದು — "
                "ಕನ್ನಡ ಸೇರಿದಂತೆ ಹಲವು ಭಾಷೆಗಳಲ್ಲಿ.",
        "suggestions": [
            "ಫ್ರಾನ್ಸ್‌ನ ರಾಜಧಾನಿ ಯಾವುದು?",
            "Werkstudent ವಾರಕ್ಕೆ ಎಷ್ಟು ಗಂಟೆ ಕೆಲಸ ಮಾಡಬಹುದು?",
            "Python ನಲ್ಲಿ prime number function ಬರೆಯಿರಿ",
            "Berlin sunset ಚಿತ್ರ ರಚಿಸಿ"],
    },
    "ml": {
        "greeting": "നമസ്കാരം! ഞാൻ Documind-1B — രേഖകളിൽ നിന്നും "
                    "ലോകത്തെക്കുറിച്ചും തെളിവുകളോടെ ഉത്തരം "
                    "നൽകുന്നു. എന്തും ചോദിക്കൂ, അല്ലെങ്കിൽ "
                    "നിങ്ങളുടെ CV/PDF അപ്‌ലോഡ് ചെയ്യൂ.",
        "thanks": "സ്വാഗതം! വേറെ എന്തെങ്കിലും — ചോദ്യം, "
                  "നിങ്ങളുടെ CV, അല്ലെങ്കിൽ രേഖ നോക്കാമോ?",
        "help": "എനിക്ക് തെളിവുകളോടെ ഉത്തരം നൽകാം, CV/PDF "
                "വായിക്കാം, കോഡ് എഴുതാം, ഗവേഷണം ചെയ്യാം, "
                "ചിത്രങ്ങൾ ഉണ്ടാക്കാം, സംസാരിക്കാം — "
                "മലയാളം ഉൾപ്പെടെ പല ഭാഷകളിൽ.",
        "suggestions": [
            "ഫ്രാൻസിന്റെ തലസ്ഥാനം ഏതാണ്?",
            "Werkstudent ആഴ്ചയിൽ എത്ര മണിക്കൂർ ജോലി ചെയ്യാം?",
            "Python ൽ prime number function എഴുതൂ",
            "Berlin sunset ചിത്രം ഉണ്ടാക്കൂ"],
    },
    "mr": {
        "greeting": "नमस्कार! मी Documind-1B आहे — मी कागदपत्रांमधून "
                    "आणि जगाबद्दल पुराव्यांसह उत्तरे देतो. काहीही "
                    "विचारा, किंवा तुमचा CV/PDF अपलोड करा.",
        "thanks": "स्वागत आहे! आणखी काही — प्रश्न, तुमचा CV, "
                  "किंवा कागदपत्र पाहूया का?",
        "help": "मी पुराव्यांसह उत्तरे देऊ शकतो, CV/PDF वाचू "
                "शकतो, कोड लिहू शकतो, संशोधन करू शकतो, "
                "चित्रे बनवू शकतो आणि बोलू शकतो — मराठीसह "
                "अनेक भाषांमध्ये.",
        "suggestions": [
            "फ्रान्सची राजधानी कोणती?",
            "Werkstudent आठवड्यात किती तास काम करू शकतो?",
            "Python मध्ये prime number function लिहा",
            "Berlin sunset चे चित्र बनवा"],
    },
    "bn": {
        "greeting": "নমস্কার! আমি Documind-1B — আমি নথি থেকে এবং "
                    "বিশ্ব সম্পর্কে প্রমাণসহ উত্তর দিই। যেকোনো "
                    "কিছু জিজ্ঞাসা করুন, বা আপনার CV/PDF আপলোড করুন।",
        "thanks": "স্বাগতম! আর কিছু — প্রশ্ন, আপনার CV, বা "
                  "নথি দেখব?",
        "help": "আমি প্রমাণসহ উত্তর দিতে পারি, CV/PDF পড়তে "
                "পারি, কোড লিখতে পারি, গবেষণা করতে পারি, "
                "ছবি বানাতে পারি এবং কথা বলতে পারি — বাংলা "
                "সহ অনেক ভাষায়।",
        "suggestions": [
            "ফ্রান্সের রাজধানী কী?",
            "Werkstudent সপ্তাহে কত ঘণ্টা কাজ করতে পারে?",
            "Python-এ prime number function লিখুন",
            "Berlin sunset-এর ছবি বানান"],
    },
    "gu": {
        "greeting": "નમસ્તે! હું Documind-1B છું — હું દસ્તાવેજોમાંથી "
                    "અને દુનિયા વિશે પુરાવા સાથે જવાબ આપું છું. "
                    "કંઈપણ પૂછો, અથવા તમારું CV/PDF અપલોડ કરો.",
        "thanks": "સ્વાગત છે! બીજું કંઈ — પ્રશ્ન, તમારું CV, "
                  "કે દસ્તાવેજ જોઈએ?",
        "help": "હું પુરાવા સાથે જવાબ આપી શકું છું, CV/PDF "
                "વાંચી શકું છું, કોડ લખી શકું છું, સંશોધન "
                "કરી શકું છું, ચિત્રો બનાવી શકું છું અને "
                "વાત કરી શકું છું — ગુજરાતી સહિત ઘણી ભાષાઓમાં.",
        "suggestions": [
            "ફ્રાન્સની રાજધાની કઈ છે?",
            "Werkstudent અઠવાડિયામાં કેટલા કલાક કામ કરી શકે?",
            "Python માં prime number function લખો",
            "Berlin sunset નું ચિત્ર બનાવો"],
    },
    "pa": {
        "greeting": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ Documind-1B ਹਾਂ — ਮੈਂ "
                    "ਦਸਤਾਵੇਜ਼ਾਂ ਤੋਂ ਅਤੇ ਦੁਨੀਆ ਬਾਰੇ ਸਬੂਤਾਂ ਨਾਲ "
                    "ਜਵਾਬ ਦਿੰਦਾ ਹਾਂ। ਕੁਝ ਵੀ ਪੁੱਛੋ, ਜਾਂ ਆਪਣਾ "
                    "CV/PDF ਅਪਲੋਡ ਕਰੋ।",
        "thanks": "ਜੀ ਆਇਆਂ ਨੂੰ! ਹੋਰ ਕੁਝ — ਸਵਾਲ, ਤੁਹਾਡਾ CV, "
                  "ਜਾਂ ਦਸਤਾਵੇਜ਼ ਵੇਖੀਏ?",
        "help": "ਮੈਂ ਸਬੂਤਾਂ ਨਾਲ ਜਵਾਬ ਦੇ ਸਕਦਾ ਹਾਂ, CV/PDF ਪੜ੍ਹ "
                "ਸਕਦਾ ਹਾਂ, ਕੋਡ ਲਿਖ ਸਕਦਾ ਹਾਂ, ਖੋਜ ਕਰ ਸਕਦਾ ਹਾਂ, "
                "ਤਸਵੀਰਾਂ ਬਣਾ ਸਕਦਾ ਹਾਂ ਅਤੇ ਗੱਲ ਕਰ ਸਕਦਾ ਹਾਂ — "
                "ਪੰਜਾਬੀ ਸਮੇਤ ਕਈ ਭਾਸ਼ਾਵਾਂ ਵਿੱਚ।",
        "suggestions": [
            "ਫਰਾਂਸ ਦੀ ਰਾਜਧਾਨੀ ਕੀ ਹੈ?",
            "Werkstudent ਹਫ਼ਤੇ ਵਿੱਚ ਕਿੰਨੇ ਘੰਟੇ ਕੰਮ ਕਰ ਸਕਦਾ ਹੈ?",
            "Python ਵਿੱਚ prime number function ਲਿਖੋ",
            "Berlin sunset ਦੀ ਤਸਵੀਰ ਬਣਾਓ"],
    },
    "or": {
        "greeting": "ନମସ୍କାର! ମୁଁ Documind-1B — ମୁଁ ଦସ୍ତାବିଜରୁ "
                    "ଏବଂ ବିଶ୍ୱ ବିଷୟରେ ପ୍ରମାଣ ସହ ଉତ୍ତର ଦିଏ। "
                    "କିଛି ବି ପଚାରନ୍ତୁ, କିମ୍ବା ଆପଣଙ୍କ CV/PDF "
                    "ଅପଲୋଡ୍ କରନ୍ତୁ।",
        "thanks": "ସ୍ୱାଗତ! ଆଉ କିଛି — ପ୍ରଶ୍ନ, ଆପଣଙ୍କ CV, "
                  "କିମ୍ବା ଦସ୍ତାବିଜ ଦେଖିବା?",
        "help": "ମୁଁ ପ୍ରମାଣ ସହ ଉତ୍ତର ଦେଇପାରେ, CV/PDF "
                "ପଢ଼ିପାରେ, କୋଡ୍ ଲେଖିପାରେ, ଗବେଷଣା "
                "କରିପାରେ, ଚିତ୍ର ତିଆରି କରିପାରେ ଏବଂ "
                "କଥା ହୋଇପାରେ — ଓଡ଼ିଆ ସହ ଅନେକ ଭାଷାରେ।",
        "suggestions": [
            "ଫ୍ରାନ୍ସର ରାଜଧାନୀ କ’ଣ?",
            "Werkstudent ସପ୍ତାହରେ କେତେ ଘଣ୍ଟା କାମ କରିପାରେ?",
            "Python ରେ prime number function ଲେଖନ୍ତୁ",
            "Berlin sunset ଚିତ୍ର ତିଆରି କରନ୍ତୁ"],
    },
    "as": {
        "greeting": "নমস্কাৰ! মই Documind-1B — মই নথিৰ পৰা আৰু "
                    "বিশ্বৰ বিষয়ে প্ৰমাণসহ উত্তৰ দিওঁ। যিকোনো "
                    "সোধক, বা আপোনাৰ CV/PDF আপলোড কৰক।",
        "thanks": "স্বাগতম! আৰু কিবা — প্ৰশ্ন, আপোনাৰ CV, "
                  "বা নথি চাম?",
        "help": "মই প্ৰমাণসহ উত্তৰ দিব পাৰোঁ, CV/PDF পঢ়িব "
                "পাৰোঁ, ক’ড লিখিব পাৰোঁ, গৱেষণা কৰিব পাৰোঁ, "
                "ছবি বনাব পাৰোঁ আৰু কথা পাতিব পাৰোঁ — "
                "অসমীয়া সহ বহু ভাষাত।",
        "suggestions": [
            "ফ্ৰান্সৰ ৰাজধানী কি?",
            "Werkstudent সপ্তাহত কিমান ঘণ্টা কাম কৰিব পাৰে?",
            "Python-ত prime number function লিখক",
            "Berlin sunset-ৰ ছবি বনাওক"],
    },
    "ur": {
        "greeting": "السلام علیکم! میں Documind-1B ہوں — میں "
                    "دستاویزات سے اور دنیا کے بارے میں ثبوت کے "
                    "ساتھ جواب دیتا ہوں۔ کچھ بھی پوچھیں، یا اپنا "
                    "CV/PDF اپ لوڈ کریں۔",
        "thanks": "خوش آمدید! اور کچھ — سوال، آپ کا CV، یا "
                  "دستاویز دیکھیں؟",
        "help": "میں ثبوت کے ساتھ جواب دے سکتا ہوں، CV/PDF "
                "پڑھ سکتا ہوں، کوڈ لکھ سکتا ہوں، تحقیق کر "
                "سکتا ہوں، تصاویر بنا سکتا ہوں اور بات کر "
                "سکتا ہوں — اردو سمیت کئی زبانوں میں۔",
        "suggestions": [
            "فرانس کا دارالحکومت کیا ہے؟",
            "Werkstudent ہفتے میں کتنے گھنٹے کام کر سکتا ہے؟",
            "Python میں prime number function لکھیں",
            "Berlin sunset کی تصویر بنائیں"],
    },
    "sa": {
        "greeting": "नमस्ते! अहं Documind-1B अस्मि — अहं "
                    "दस्तावेजेभ्यः विश्वविषये च प्रमाणैः सह "
                    "उत्तरं ददामि। किमपि पृच्छतु, अथवा स्वस्य "
                    "CV/PDF अपलोडं करोतु।",
        "thanks": "स्वागतम्! अन्यत् किम् — प्रश्नः, भवतः CV, "
                  "अथवा दस्तावेजः पश्याम?",
        "help": "अहं प्रमाणैः सह उत्तरं दातुं शक्नोमि, CV/PDF "
                "पठितुं, कोडं लेखितुं, शोधं कर्तुं, चित्राणि "
                "निर्मातुं, वार्तां कर्तुं च शक्नोमि — "
                "संस्कृतेन सह अनेकासु भाषासु।",
        "suggestions": [
            "फ्रांसदेशस्य राजधानी का?",
            "Werkstudent सप्ताहे कति होराः कार्यं कर्तुं शक्नोति?",
            "Python भाषायां prime number function लिखतु",
            "Berlin सूर्यास्तस्य चित्रं निर्मातु"],
    },
}


def template(code: str, kind: str) -> str:
    """Localised greeting/thanks/help text (English fallback)."""
    entry = _TEMPLATES.get(code) or _TEMPLATES["en"]
    return entry.get(kind) or _TEMPLATES["en"][kind]


def suggestions_for(code: str) -> list[str]:
    entry = _TEMPLATES.get(code) or _TEMPLATES["en"]
    return list(entry["suggestions"])
