"""English image prompts for Indian-language requests (v14.4).

Diffusion image models (FLUX on NVIDIA NIM, Pollinations, HF) are
trained mostly on English captions. A Hindi / Telugu / ... prompt
such as "एक शेर की तस्वीर" produced unrelated pictures (people
instead of a lion) in testing. So before generation:

1. a built-in Indian-language -> English glossary (all major
   Indian scripts + Roman Hindi) rewrites known subjects,
   settings and styles, and drops the "make a picture" words;
2. if Indian-script words remain and the server AI is configured,
   the AI translates the prompt to English (short timeout);
3. otherwise the glossary result is used, with leftover Indic
   words romanised-free removed only if something English is left.

Pure stdlib, never raises.
"""

from __future__ import annotations

import re
import unicodedata

_INDIC_SCRIPT_RE = re.compile(r"[\u0600-\u06ff\u0900-\u0d7f]")

# Words that only say "make a picture/please" - dropped.
_DROP = {
    # Devanagari
    "तस्वीर", "तस्वीरें", "तस्विर", "चित्र", "चित्रं", "फ़ोटो", "फोटो",
    "इमेज", "छवि", "बनाओ", "बनाएं", "बनायें", "बनाइए", "बनाइये", "बना",
    "दो", "बनावा", "काढा", "काढ", "तयार", "जनरेट", "करो", "करें",
    "कीजिए", "कृपया", "मुझे", "एक", "को", "का", "की", "के", "में",
    "जिसमें", "हो", "वाला", "वाली", "और", "है", "सा", "सी", "चित्रः",
    "रचयतु", "कृपया।", "प्लीज", "चाहिए", "दीजिए",
    # Bengali / Assamese
    "ছবি", "চিত্র", "ফটো", "বানাও", "বানান", "আঁকো", "আঁকুন", "তৈরি",
    "করো", "করুন", "একটি", "একটা", "এক", "এর", "আমার", "দাও", "দিন",
    # Gurmukhi
    "ਤਸਵੀਰ", "ਚਿੱਤਰ", "ਫੋਟੋ", "ਬਣਾਓ", "ਬਣਾ", "ਦਿਓ", "ਦੀ", "ਦਾ", "ਦੇ",
    "ਇੱਕ", "ਇਕ",
    # Gujarati
    "ચિત્ર", "તસવીર", "ફોટો", "છબી", "બનાવો", "બનાવ", "દોરો", "નું",
    "ની", "ના", "નો", "એક", "માં",
    # Odia
    "ଛବି", "ଚିତ୍ର", "ଫଟୋ", "ବନାନ୍ତୁ", "ବନାଅ", "ଆଙ୍କ", "ଆଙ୍କନ୍ତୁ",
    "ର", "ଏକ", "ଟିଏ",
    # Tamil
    "படம்", "படத்தை", "ஓவியம்", "ஓவியத்தை", "புகைப்படம்", "வரை",
    "வரையவும்", "வரையுங்கள்", "உருவாக்கு", "உருவாக்கவும்",
    "உருவாக்குங்கள்", "ஒரு", "எனக்கு",
    # Telugu
    "చిత్రం", "చిత్రాన్ని", "బొమ్మ", "బొమ్మను", "ఫోటో", "గీయండి",
    "గీయి", "గీయు", "రూపొందించు", "రూపొందించండి", "తయారు", "చేయండి",
    "చేయి", "సృష్టించు", "సృష్టించండి", "ఒక", "నాకు", "యొక్క",
    # Kannada
    "ಚಿತ್ರ", "ಚಿತ್ರವನ್ನು", "ಫೋಟೋ", "ಬರೆಯಿರಿ", "ಬರೆ", "ರಚಿಸಿ", "ರಚಿಸು",
    "ಮಾಡಿ", "ಬಿಡಿಸಿ", "ಒಂದು", "ನನಗೆ",
    # Malayalam
    "ചിത്രം", "ഫോട്ടോ", "വരയ്ക്കുക", "വരയ്ക്കൂ", "ഉണ്ടാക്കുക",
    "ഉണ്ടാക്കൂ", "ഒരു", "എനിക്ക്",
    # Urdu
    "تصویر", "فوٹو", "بناؤ", "بنائیں", "بنا", "دو", "کی", "کا", "کے",
    "ایک", "مجھے", "میں",
    # Roman Hindi
    "tasveer", "tasvir", "tasweer", "chitra", "photo", "image",
    "picture", "pic", "banao", "bana", "banado", "banaye", "banaiye",
    "banaao", "karo", "generate", "please", "plz", "ek", "ki", "ka",
    "ke", "ko", "mujhe", "do", "mein", "me", "jisme", "jismein",
    "wali", "wala", "chahiye", "create", "make", "draw", "kijiye",
    "banaa", "banakar",
    # English instruction words (follow-ups keep content words)
    "a", "an", "the", "of",
}

_DROP_MULTI = ("बना दो", "कर दो", "তৈরি করো", "తయారు చేయండి",
               "bana do", "kar do", "generate karo")

# subject/setting/style glossary -> English
_GLOSSARY: dict[str, str] = {}


def _add(english: str, *words: str) -> None:
    for w in words:
        _GLOSSARY[w] = english


_add("lion", "शेर", "सिंह", "सिंहाचा", "সিংহ", "ਸ਼ੇਰ", "સિંહ", "ସିଂହ",
     "சிங்கம்", "సింహం", "సింహాన్ని", "ಸಿಂಹ", "സിംഹം", "شیر",
     "sher", "sinh", "singh")
_add("tiger", "वाघ", "वाघाचे", "बाघ", "बाघाचे", "বাঘ", "বাঘের", "ਬਾਘ", "વાઘ", "વાઘનું",
     "ବାଘ", "ବାଘର", "புலி", "புலியின்", "పులి", "ಹುಲಿ", "ಹುಲಿಯ",
     "കടുവ", "കടുവയുടെ", "بنگال ٹائیگر", "bagh", "baagh", "puli", "vagh")
_add("elephant", "हाथी", "हत्ती", "হাতি", "ਹਾਥੀ", "હાથી", "ହାତୀ",
     "யானை", "ఏనుగు", "ఏనుగును", "ಆನೆ", "ആന", "ہاتھی", "hathi",
     "haathi", "yenugu")
_add("peacock", "मोर", "मयूर", "ময়ূর", "ਮੋਰ", "મોર", "ମୟୂର", "மயில்",
     "నెమలి", "ನವಿಲು", "മയിൽ", "مور", "mor", "mayur")
_add("dog", "कुत्ता", "कुत्ते", "कुत्रा", "কুকুর", "ਕੁੱਤਾ", "કૂતરો",
     "କୁକୁର", "நாய்", "కుక్క", "ನಾಯಿ", "നായ", "کتا", "kutta", "kutte")
_add("cat", "बिल्ली", "बिल्लीची", "বিড়াল", "ਬਿੱਲੀ", "બિલાડી", "ବିଲେଇ",
     "பூனை", "పిల్లి", "ಬೆಕ್ಕು", "പൂച്ച", "بلی", "billi", "bili")
_add("horse", "घोड़ा", "घोडा", "ঘোড়া", "ਘੋੜਾ", "ઘોડો", "ଘୋଡା",
     "குதிரை", "గుర్రం", "ಕುದುರೆ", "കുതിര", "گھوڑا", "ghoda")
_add("cow", "गाय", "গরু", "ਗਾਂ", "ગાય", "ଗାଈ", "பசு", "ఆవు", "ಹಸು",
     "പശു", "گائے", "gaay", "gai")
_add("monkey", "बंदर", "माकड", "বানর", "ਬਾਂਦਰ", "વાંદરો", "ମାଙ୍କଡ଼",
     "குரங்கு", "కోతి", "ಕೋತಿ", "കുരങ്ങ്", "بندر", "bandar")
_add("bird", "पक्षी", "चिड़िया", "পাখি", "ਪੰਛੀ", "પક્ષી", "ପକ୍ଷୀ",
     "பறவை", "పక్షి", "ಪಕ್ಷಿ", "പക്ഷി", "پرندہ", "chidiya", "pakshi")
_add("fish", "मछली", "মাছ", "ਮੱਛੀ", "માછલી", "ମାଛ", "மீன்", "చేప",
     "ಮೀನು", "മീൻ", "مچھلی", "machli")
_add("butterfly", "तितली", "প্রজাপতি", "ਤਿਤਲੀ", "પતંગિયું", "ପ୍ରଜାପତି",
     "பட்டாம்பூச்சி", "సీతాకోకచిలుక", "ಚಿಟ್ಟೆ", "ചിത്രശലഭം", "تتلی",
     "titli")
_add("parrot", "तोता", "টিয়া", "ਤੋਤਾ", "પોપટ", "ଶୁଆ", "கிளி",
     "చిలుక", "ಗಿಳಿ", "തത്ത", "طوطا", "tota")
_add("deer", "हिरण", "হরিণ", "ਹਿਰਨ", "હરણ", "ହରିଣ", "மான்", "జింక",
     "ಜಿಂಕೆ", "മാൻ", "ہرن", "hiran")
_add("camel", "ऊंट", "উট", "ਊਠ", "ઊંટ", "ଓଟ", "ஒட்டகம்", "ఒంటె",
     "ಒಂಟೆ", "ഒട്ടകം", "اونٹ", "oont")
_add("snake", "सांप", "সাপ", "ਸੱਪ", "સાપ", "ସାପ", "பாம்பு", "పాము",
     "ಹಾವು", "പാമ്പ്", "سانپ", "saanp")
_add("rose", "गुलाब", "গোলাপ", "ਗੁਲਾਬ", "ગુલાબ", "ଗୋଲାପ", "ரோஜா",
     "గులాబీ", "ಗುಲಾಬಿ", "റോസ്", "gulab")
_add("lotus", "कमल", "পদ্ম", "ਕਮਲ", "કમળ", "ପଦ୍ମ", "தாமரை", "తామర",
     "ಕಮಲ", "താമര", "کنول", "kamal")
_add("flower", "फूल", "ফুল", "ਫੁੱਲ", "ફૂલ", "ଫୁଲ", "பூ", "పువ్వు",
     "ಹೂವು", "പൂവ്", "پھول", "phool")
_add("tree", "पेड़", "झाड़", "গাছ", "ਦਰੱਖਤ", "ઝાડ", "ଗଛ", "மரம்",
     "చెట్టు", "ಮರ", "മരം", "درخت", "ped", "pedh")
_add("forest", "जंगल", "वन", "বন", "জঙ্গল", "ਜੰਗਲ", "જંગલ", "ଜଙ୍ଗଲ",
     "காடு", "காட்டில்", "అడవి", "అడవిలో", "ಕಾಡು", "കാട്", "جنگل",
     "jangal", "jungle")
_add("mountain", "पहाड़", "पर्वत", "পাহাড়", "ਪਹਾੜ", "પર્વત", "ପାହାଡ଼",
     "மலை", "పర్వతం", "కొండ", "ಪರ್ವತ", "മല", "پہاڑ", "pahad", "pahaad")
_add("river", "नदी", "নদী", "ਦਰਿਆ", "નદી", "ନଦୀ", "ஆறு", "నది", "ನದಿ",
     "പുഴ", "دریا", "nadi")
_add("sea", "समुद्र", "সমুদ্র", "ਸਮੁੰਦਰ", "સમુદ્ર", "ସମୁଦ୍ର", "கடல்",
     "సముద్రం", "ಸಮುದ್ರ", "കടൽ", "سمندر", "samundar", "samudra")
_add("beach", "समुद्र तट", "बीच", "সৈকত", "கடற்கரை", "బీచ్", "ساحل")
_add("village", "गाँव", "गांव", "खेडे", "গ্রাম", "ਪਿੰਡ", "ગામ", "ଗାଁ",
     "கிராமம்", "గ్రామం", "ಗ್ರಾಮ", "ഗ്രാമം", "گاؤں", "gaon", "gaanv")
_add("city", "शहर", "शহর", "শহর", "ਸ਼ਹਿਰ", "શહેર", "ସହର", "நகரம்",
     "నగరం", "ನಗರ", "നഗരം", "شہر", "shehar", "shahar")
_add("Taj Mahal", "ताजमहल", "ताज महल", "তাজমহল", "ਤਾਜ ਮਹਿਲ", "તાજમહેલ",
     "ତାଜମହଲ", "தாஜ்மஹால்", "తాజ్ మహల్", "ತಾಜ್ ಮಹಲ್", "താജ് മഹൽ",
     "تاج محل", "tajmahal")
_add("temple", "मंदिर", "मन्दिर", "মন্দির", "ਮੰਦਰ", "મંદિર", "ମନ୍ଦିର",
     "கோவில்", "కోవెల", "గుడి", "దేవాలయం", "ದೇವಾಲಯ", "ക്ഷേത്രം",
     "مندر", "mandir")
_add("fort", "किला", "দুর্গ", "ਕਿਲ੍ਹਾ", "કિલ્લો", "ଦୁର୍ଗ", "கோட்டை",
     "కోట", "ಕೋಟೆ", "കോട്ട", "قلعہ", "kila")
_add("house", "घर", "বাড়ি", "ਘਰ", "ઘર", "ଘର", "வீடு", "ఇల్లు", "ಮನೆ",
     "വീട്", "گھر", "ghar")
_add("car", "कार", "गाड़ी", "গাড়ি", "ਕਾਰ", "કાર", "କାର", "கார்",
     "కారు", "ಕಾರು", "കാർ", "گاڑی")
_add("train", "ट्रेन", "रेलगाड़ी", "ট্রেন", "ਰੇਲ", "ટ્રેન", "ରେଳ",
     "ரயில்", "రైలు", "ರೈಲು", "ട്രെയിൻ", "ٹرین")
_add("aeroplane", "हवाई जहाज", "বিমান", "ਹਵਾਈ ਜਹਾਜ਼", "விமானம்",
     "విమానం", "ವಿಮಾನ", "വിമാനം")
_add("the Moon", "चाँद", "चांद", "চাঁদ", "ਚੰਨ", "ચંદ્ર", "ଚନ୍ଦ୍ର",
     "நிலா", "చంద్రుడు", "ಚಂದ್ರ", "ചന്ദ്രൻ", "چاند", "chand", "chaand")
_add("the Sun", "सूरज", "सूर्य", "সূর্য", "ਸੂਰਜ", "સૂર્ય", "ସୂର୍ଯ୍ୟ",
     "சூரியன்", "సూర్యుడు", "ಸೂರ್ಯ", "സൂര്യൻ", "سورج", "suraj")
_add("stars", "तारे", "তারা", "ਤਾਰੇ", "તારા", "ତାରା", "நட்சத்திரம்",
     "నక్షత్రాలు", "ನಕ್ಷತ್ರ", "നക്ഷത്രം", "ستارے", "tare")
_add("sky", "आसमान", "आकाश", "আকাশ", "ਅਸਮਾਨ", "આકાશ", "ଆକାଶ",
     "வானம்", "ఆకాశం", "ಆಕಾಶ", "ആകാശം", "آسمان", "aasman")
_add("rain", "बारिश", "বৃষ্টি", "ਮੀਂਹ", "વરસાદ", "ବର୍ଷା", "மழை",
     "వర్షం", "ಮಳೆ", "മഴ", "بارش", "baarish", "barish")
_add("snow", "बर्फ", "বরফ", "ਬਰਫ਼", "બરફ", "ବରଫ", "பனி", "మంచు",
     "ಹಿಮ", "മഞ്ഞ്", "برف", "barf")
_add("sunrise", "सूर्योदय", "সূর্যোদয়", "ਸੂਰਜ ਚੜ੍ਹਨਾ", "સૂર્યોદય",
     "ସୂର୍ଯ୍ୟୋଦୟ", "சூரிய உதயம்", "సూర్యోదయం", "ಸೂರ್ಯೋದಯ",
     "സൂര്യോദയം")
_add("sunset", "सूर्यास्त", "সূর্যাস্ত", "ਸੂਰਜ ਡੁੱਬਣਾ", "સૂર્યાસ્ત",
     "ସୂର୍ଯ୍ୟାସ୍ତ", "சூரிய அஸ்தமனம்", "సూర్యాస్తమయం", "ಸೂರ್ಯಾಸ್ತ",
     "സൂര്യാസ്തമയം")
_add("night", "रात", "রাত", "ਰਾਤ", "રાત", "ରାତି", "இரவு", "రాత్రి",
     "ರಾತ್ರಿ", "രാത്രി", "رات", "raat")
_add("child", "बच्चा", "बच्चे", "শিশু", "ਬੱਚਾ", "બાળક", "ପିଲା",
     "குழந்தை", "పిల్లవాడు", "ಮಗು", "കുട്ടി", "بچہ", "bachcha",
     "baccha")
_add("girl", "लड़की", "মেয়ে", "ਕੁੜੀ", "છોકરી", "ଝିଅ", "பெண்",
     "అమ్మాయి", "ಹುಡುಗಿ", "പെൺകുട്ടി", "لڑکی", "ladki")
_add("boy", "लड़का", "ছেলে", "ਮੁੰਡਾ", "છોકરો", "ପୁଅ", "பையன்",
     "అబ్బాయి", "ಹುಡುಗ", "ആൺകുട്ടി", "لڑکا", "ladka")
_add("woman", "महिला", "औरत", "নারী", "ਔਰਤ", "મહિલા", "ମହିଳା", "பெண்",
     "స్త్రీ", "ಮಹಿಳೆ", "സ്ത്രീ", "عورت")
_add("man", "आदमी", "पुरुष", "পুরুষ", "ਆਦਮੀ", "પુરુષ", "ପୁରୁଷ", "ஆண்",
     "పురుషుడు", "ಪುರುಷ", "പുരുഷൻ", "آدمی", "aadmi")
_add("farmer", "किसान", "কৃষক", "ਕਿਸਾਨ", "ખેડૂત", "କୃଷକ", "விவசாயி",
     "రైతు", "ರೈತ", "കർഷകൻ", "کسان", "kisan")
_add("teacher", "शिक्षक", "अध्यापक", "শিক্ষক", "ਅਧਿਆਪਕ", "શિક્ષક",
     "ଶିକ୍ଷକ", "ஆசிரியர்", "ఉపాధ్యాయుడు", "ಶಿಕ್ಷಕ", "അധ്യാപകൻ", "استاد")
_add("family", "परिवार", "পরিবার", "ਪਰਿਵਾਰ", "પરિવાર", "ପରିବାର",
     "குடும்பம்", "కుటుంబం", "ಕುಟುಂಬ", "കുടുംബം", "خاندان", "parivar")
_add("festival", "त्योहार", "উৎসব", "ਤਿਉਹਾਰ", "તહેવાર", "ପର୍ବ",
     "திருவிழா", "పండుగ", "ಹಬ್ಬ", "ഉത്സവം", "تہوار", "tyohar", "panduga")
_add("Diwali", "दिवाली", "दीवाली", "দীপাবলি", "ਦੀਵਾਲੀ", "દિવાળી",
     "ଦୀପାବଳି", "தீபாவளி", "దీపావళి", "ದೀಪಾವಳಿ", "ദീപാവലി", "دیوالی")
_add("Holi", "होली", "হোলি", "ਹੋਲੀ", "હોળી", "ହୋଲି", "ஹோலி", "హోళీ",
     "ಹೋಳಿ", "ഹോളി", "ہولی")
_add("India", "भारत", "इंडिया", "ভারত", "ਭਾਰਤ", "ભારત", "ଭାରତ",
     "இந்தியா", "భారతదేశం", "భారత", "ಭಾರತ", "ഇന്ത്യ", "بھارت", "bharat")
_add("Indian", "भारतीय", "দেশীয় ভারতীয়", "ਭਾਰਤੀ", "ભારતીય", "ଭାରତୀୟ",
     "இந்திய", "భారతీయ", "ಭಾರತೀಯ", "ഇന്ത്യൻ", "بھارتی", "bhartiya",
     "bharatiya")
_add("beautiful", "सुंदर", "सुन्दर", "সুন্দর", "ਸੁੰਦਰ", "સુંદર",
     "ସୁନ୍ଦର", "அழகான", "అందమైన", "ಸುಂದರ", "മനോഹരമായ", "خوبصورت",
     "sundar", "andamaina")
_add("big", "बड़ा", "बड़ी", "বড়", "ਵੱਡਾ", "મોટું", "ବଡ଼", "பெரிய",
     "పెద్ద", "ದೊಡ್ಡ", "വലിയ", "بڑا", "bada", "badi")
_add("small", "छोटा", "छोटी", "ছোট", "ਛੋਟਾ", "નાનું", "ଛୋଟ", "சிறிய",
     "చిన్న", "ಸಣ್ಣ", "ചെറിയ", "چھوٹا", "chota", "choti")
_add("red", "लाल", "লাল", "ਲਾਲ", "લાલ", "ଲାଲ", "சிவப்பு", "ఎరుపు",
     "ಎರಡು ಕೆಂಪು", "കെಂಪ്", "लाल رنگ", "laal")
_add("blue", "नीला", "নীল", "ਨੀਲਾ", "વાદળી", "ନୀଳ", "நீலம்", "నీలం",
     "ನೀಲಿ", "നീല", "نیلا", "neela")
_add("green", "हरा", "সবুজ", "ਹਰਾ", "લીલો", "ସବୁଜ", "பச்சை", "ఆకుపచ్చ",
     "ಹಸಿರು", "പച്ച", "سبز", "hara")
_add("white", "सफेद", "সাদা", "ਚਿੱਟਾ", "સફેદ", "ଧଳା", "வெள்ளை",
     "తెలుపు", "ಬಿಳಿ", "വെള്ള", "سفید", "safed")
_add("black", "काला", "কালো", "ਕਾਲਾ", "કાળો", "କଳା", "கருப்பு",
     "నలుపు", "ಕಪ್ಪು", "കറുപ്പ്", "کالا", "kala")
_add("golden", "सुनहरा", "সোনালী", "ਸੁਨਹਿਰੀ", "સોનેરી", "ସୁନେଲି",
     "தங்க", "బంగారు", "ಚಿನ್ನದ", "സ്വർണ", "سنہری")
_add("poster", "पोस्टर", "পোস্টার", "ਪੋਸਟਰ", "પોસ્ટર", "ପୋଷ୍ଟର",
     "போஸ்டர்", "పోస్టర్", "ಪೋಸ್ಟರ್", "പോസ്റ്റർ", "پوسٹر")
_add("book", "किताब", "বই", "ਕਿਤਾਬ", "પુસ્તક", "ବହି", "புத்தகம்",
     "పుస్తకం", "ಪುಸ್ತಕ", "പുസ്തകം", "کتاب", "kitab")
_add("food", "खाना", "খাবার", "ਖਾਣਾ", "ખોરાક", "ଖାଦ୍ୟ", "உணவு",
     "ఆహారం", "ಆಹಾರ", "ഭക്ഷണം", "کھانا", "khana")
_add("tea", "चाय", "চা", "ਚਾਹ", "ચા", "ଚା", "தேநீர்", "టీ", "ಚಹಾ",
     "ചായ", "چائے", "chai")
_add("cricket", "क्रिकेट", "ক্রিকেট", "ਕ੍ਰਿਕਟ", "ક્રિકેટ", "କ୍ରିକେଟ",
     "கிரிக்கெட்", "క్రికెట్", "ಕ್ರಿಕೆಟ್", "ക്രിക്കറ്റ്", "کرکٹ")
_add("robot", "रोबोट", "রোবট", "ਰੋਬੋਟ", "રોબોટ", "ରୋବୋଟ", "ரோபோ",
     "రోబోట్", "ರೋಬೋಟ್", "റോബോട്ട്", "روبوٹ")
_add("space", "अंतरिक्ष", "মহাকাশ", "ਪੁਲਾੜ", "અવકાશ", "ମହାକାଶ",
     "விண்வெளி", "అంతరిక్షం", "ಬಾಹ್ಯಾಕಾಶ", "ബഹിരാകാശം", "خلا")
_add("garden", "बगीचा", "বাগান", "ਬਗੀਚਾ", "બગીચો", "ବଗିଚା", "தோட்டம்",
     "తోట", "ತೋಟ", "പൂന്തോട്ടം", "باغ", "bagicha")
_add("lake", "झील", "হ্রদ", "ਝੀਲ", "તળાવ", "ହ୍ରଦ", "ஏரி", "సరస్సు",
     "ಕೆರೆ", "തടാകം", "جھیل", "jheel")
_add("waterfall", "झरना", "জলপ্রপাত", "ਝਰਨਾ", "ધોધ", "ଜଳପ୍ରପାତ",
     "அருவி", "జలపాతం", "ಜಲಪಾತ", "വെള്ളച്ചാട്ടം", "آبشار", "jharna")
_add("desert", "रेगिस्तान", "মরুভূমি", "ਰੇਗਿਸਤਾਨ", "રણ", "ମରୁଭୂମି",
     "பாலைவனம்", "ఎడారి", "ಮರುಭೂಮಿ", "മരുഭൂമി", "صحرا")
_add("realistic", "यथार्थवादी", "वास्तविक", "বাস্তবসম্মত", "రియలిస్టిక్")
_add("cartoon", "कार्टून", "কার্টুন", "కార్టూన్", "கார்ட்டூன்")

_SUFFIX_STRIP = "।.?!,;:\"'()[]{}…"


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def has_indic_script(text: str) -> bool:
    return bool(_INDIC_SCRIPT_RE.search(text or ""))


def _is_roman_hindi_request(text: str) -> bool:
    low = (text or "").lower()
    return bool(re.search(
        r"\b(banao|bana do|banado|banaye|banaiye|banaao|tasveer|"
        r"tasvir|tasweer|chitra)\b", low)) or (
        "generate karo" in low)


def needs_english_prompt(text: str) -> bool:
    return has_indic_script(text) or _is_roman_hindi_request(text)


def _norm_token(tok: str) -> str:
    tok = unicodedata.normalize("NFC", tok)
    return tok.strip(_SUFFIX_STRIP).lower()


def glossary_translate(text: str) -> tuple[str, list[str]]:
    """(english-ish prompt, leftover Indic-script tokens)."""
    raw = unicodedata.normalize("NFC", text or "")
    for phrase in _DROP_MULTI:
        raw = raw.replace(phrase, " ")
    # Multi-word glossary entries first (e.g. "ताज महल").
    for key in sorted((k for k in _GLOSSARY if " " in k),
                      key=len, reverse=True):
        if key in raw:
            raw = raw.replace(key, " " + _GLOSSARY[key] + " ")
    out: list[str] = []
    leftover: list[str] = []
    for tok in re.split(r"\s+", raw):
        t = _norm_token(tok)
        if not t:
            continue
        if t in _GLOSSARY:
            out.append(_GLOSSARY[t])
            continue
        # Inflected forms: possessive suffixes glued to the noun
        # ("বাঘের", "புலியின்", "హుళియ", "হুলিয়"): try prefixes.
        matched = None
        if has_indic_script(t) and len(t) > 3:
            for cut in range(1, 6):
                stem = t[:-cut]
                if len(stem) < 2:
                    break
                if stem in _GLOSSARY:
                    matched = _GLOSSARY[stem]
                    break
                if stem in _DROP:
                    matched = ""
                    break
            if matched is None:
                # Stem changes its final vowel when inflected
                # (கிராமம் -> கிராமத்தின்): longest glossary key
                # that is a prefix of the token.
                best = ""
                for key in _GLOSSARY:
                    if (len(key) >= 3 and len(key) > len(best)
                            and " " not in key
                            and has_indic_script(key)
                            and t.startswith(key[:3])
                            and _common_prefix(t, key) >= max(
                                3, len(key) - 2)
                            and len(t) - len(key) <= 5):
                        best = key
                if best:
                    matched = _GLOSSARY[best]
        if matched is not None:
            if matched:
                out.append(matched)
            continue
        if t in _DROP:
            continue
        if has_indic_script(t):
            leftover.append(t)
        out.append(tok.strip(_SUFFIX_STRIP))
    prompt = " ".join(x for x in out if x).strip()
    prompt = re.sub(r"\s+", " ", prompt)
    return prompt, leftover


def _ai_translate(text: str, timeout: float) -> str | None:
    try:
        from .answer import call_ai, env_llm_config
        config = env_llm_config()
        if config is None:
            return None
        reply = call_ai(config, [
            {"role": "system", "content": (
                "Translate the user's image-generation request into a "
                "short English image prompt. Output only the English "
                "prompt describing what to draw, without instructions "
                "like 'generate' or 'make a picture', without quotes "
                "or explanation.")},
            {"role": "user", "content": text[:500]},
        ], timeout=timeout)
    except Exception:
        return None
    reply = (reply or "").strip().strip('"\'').splitlines()
    reply = reply[0].strip() if reply else ""
    if not reply or len(reply) > 400 or has_indic_script(reply):
        return None
    if not re.search(r"[A-Za-z]", reply):
        return None
    return reply


def english_image_prompt(text: str, *, use_ai: bool = True,
                         timeout: float = 12.0) -> tuple[str, str]:
    """Return (prompt_for_model, method).

    method: "original" (already English), "ai", "glossary",
    "glossary_partial" (some Indian-script words could not be
    translated).
    """
    text = (text or "").strip()
    if not text or not needs_english_prompt(text):
        return text, "original"
    gloss, leftover = glossary_translate(text)
    if use_ai and (leftover or has_indic_script(text)):
        ai = _ai_translate(text, timeout)
        if ai:
            return ai, "ai"
    if not gloss:
        return text, "original"
    if leftover:
        # Keep untranslated words only when nothing else is known;
        # otherwise drop them so they don't derail the picture.
        kept = " ".join(w for w in gloss.split()
                        if not has_indic_script(w))
        if kept.strip():
            return kept.strip(), "glossary_partial"
        return gloss, "glossary_partial"
    return gloss, "glossary"
