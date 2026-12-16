"""Small UI/document labels in English and the Indian languages."""

from __future__ import annotations

LABELS: dict[str, dict[str, str]] = {
    "en": {"contents": "Contents", "page": "Page {n} of {total}",
           "prepared": "Prepared with DocuMind AI", "agenda": "Agenda",
           "thanks": "Thank you", "summary": "Summary", "table": "Table"},
    "hi": {"contents": "विषय-सूची", "page": "पृष्ठ {n} / {total}",
           "prepared": "DocuMind AI द्वारा तैयार", "agenda": "एजेंडा",
           "thanks": "धन्यवाद", "summary": "सारांश", "table": "तालिका"},
    "mr": {"contents": "अनुक्रमणिका", "page": "पृष्ठ {n} / {total}",
           "prepared": "DocuMind AI ने तयार केले", "agenda": "विषयसूची",
           "thanks": "धन्यवाद", "summary": "सारांश", "table": "तक्ता"},
    "te": {"contents": "విషయ సూచిక", "page": "పేజీ {n} / {total}",
           "prepared": "DocuMind AI ద్వారా తయారు చేయబడింది",
           "agenda": "అజెండా", "thanks": "ధన్యవాదాలు",
           "summary": "సారాంశం", "table": "పట్టిక"},
    "ta": {"contents": "பொருளடக்கம்", "page": "பக்கம் {n} / {total}",
           "prepared": "DocuMind AI மூலம் தயாரிக்கப்பட்டது",
           "agenda": "நிகழ்ச்சி நிரல்", "thanks": "நன்றி",
           "summary": "சுருக்கம்", "table": "அட்டவணை"},
    "kn": {"contents": "ಪರಿವಿಡಿ", "page": "ಪುಟ {n} / {total}",
           "prepared": "DocuMind AI ಮೂಲಕ ಸಿದ್ಧಪಡಿಸಲಾಗಿದೆ",
           "agenda": "ಕಾರ್ಯಸೂಚಿ", "thanks": "ಧನ್ಯವಾದಗಳು",
           "summary": "ಸಾರಾಂಶ", "table": "ಕೋಷ್ಟಕ"},
    "ml": {"contents": "ഉള്ളടക്കം", "page": "പേജ് {n} / {total}",
           "prepared": "DocuMind AI തയ്യാറാക്കിയത്", "agenda": "അജണ്ട",
           "thanks": "നന്ദി", "summary": "സംഗ്രഹം", "table": "പട്ടിക"},
    "bn": {"contents": "সূচিপত্র", "page": "পৃষ্ঠা {n} / {total}",
           "prepared": "DocuMind AI দ্বারা প্রস্তুত", "agenda": "আলোচ্যসূচি",
           "thanks": "ধন্যবাদ", "summary": "সারাংশ", "table": "সারণি"},
    "gu": {"contents": "અનુક્રમણિકા", "page": "પાનું {n} / {total}",
           "prepared": "DocuMind AI દ્વારા તૈયાર", "agenda": "કાર્યસૂચિ",
           "thanks": "આભાર", "summary": "સારાંશ", "table": "કોષ્ટક"},
    "pa": {"contents": "ਸੂਚੀ", "page": "ਪੰਨਾ {n} / {total}",
           "prepared": "DocuMind AI ਵੱਲੋਂ ਤਿਆਰ", "agenda": "ਏਜੰਡਾ",
           "thanks": "ਧੰਨਵਾਦ", "summary": "ਸਾਰ", "table": "ਸਾਰਣੀ"},
    "or": {"contents": "ସୂଚୀପତ୍ର", "page": "ପୃଷ୍ଠା {n} / {total}",
           "prepared": "DocuMind AI ଦ୍ୱାରା ପ୍ରସ୍ତୁତ", "agenda": "ଆଲୋଚ୍ୟସୂଚୀ",
           "thanks": "ଧନ୍ୟବାଦ", "summary": "ସାରାଂଶ", "table": "ସାରଣୀ"},
    "de": {"contents": "Inhalt", "page": "Seite {n} von {total}",
           "prepared": "Erstellt mit DocuMind AI", "agenda": "Agenda",
           "thanks": "Vielen Dank", "summary": "Zusammenfassung",
           "table": "Tabelle"},
}


def label(language: str, key: str, **fmt) -> str:
    table = LABELS.get(language) or LABELS["en"]
    text = table.get(key) or LABELS["en"][key]
    return text.format(**fmt) if fmt else text
