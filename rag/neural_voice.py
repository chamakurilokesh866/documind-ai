"""Free neural voices for Documind voice calls.

Speaks with Microsoft Edge neural voices through the ``edge-tts``
package (no API key). If that package is missing, or the service is
busy, callers get a device-voice fallback and the cleaned text to
speak locally. Nothing here is required for the rest of the app.
"""

from __future__ import annotations

import asyncio
import re

# One default neural voice per language, India first, then widely
# spoken languages. ``short`` is the Edge voice id.
VOICES: tuple[dict, ...] = (
    {"id": "en-IN-NeerjaNeural", "language": "en", "locale": "en-IN", "name": "Neerja", "region": "India", "gender": "female"},
    {"id": "en-IN-PrabhatNeural", "language": "en", "locale": "en-IN", "name": "Prabhat", "region": "India", "gender": "male"},
    {"id": "hi-IN-SwaraNeural", "language": "hi", "locale": "hi-IN", "name": "Swara", "region": "Hindi", "gender": "female"},
    {"id": "hi-IN-MadhurNeural", "language": "hi", "locale": "hi-IN", "name": "Madhur", "region": "Hindi", "gender": "male"},
    {"id": "te-IN-ShrutiNeural", "language": "te", "locale": "te-IN", "name": "Shruti", "region": "Telugu", "gender": "female"},
    {"id": "te-IN-MohanNeural", "language": "te", "locale": "te-IN", "name": "Mohan", "region": "Telugu", "gender": "male"},
    {"id": "ta-IN-PallaviNeural", "language": "ta", "locale": "ta-IN", "name": "Pallavi", "region": "Tamil", "gender": "female"},
    {"id": "ta-IN-ValluvarNeural", "language": "ta", "locale": "ta-IN", "name": "Valluvar", "region": "Tamil", "gender": "male"},
    {"id": "kn-IN-SapnaNeural", "language": "kn", "locale": "kn-IN", "name": "Sapna", "region": "Kannada", "gender": "female"},
    {"id": "kn-IN-GaganNeural", "language": "kn", "locale": "kn-IN", "name": "Gagan", "region": "Kannada", "gender": "male"},
    {"id": "ml-IN-SobhanaNeural", "language": "ml", "locale": "ml-IN", "name": "Sobhana", "region": "Malayalam", "gender": "female"},
    {"id": "ml-IN-MidhunNeural", "language": "ml", "locale": "ml-IN", "name": "Midhun", "region": "Malayalam", "gender": "male"},
    {"id": "bn-IN-TanishaaNeural", "language": "bn", "locale": "bn-IN", "name": "Tanishaa", "region": "Bengali", "gender": "female"},
    {"id": "bn-IN-BashkarNeural", "language": "bn", "locale": "bn-IN", "name": "Bashkar", "region": "Bengali", "gender": "male"},
    {"id": "mr-IN-AarohiNeural", "language": "mr", "locale": "mr-IN", "name": "Aarohi", "region": "Marathi", "gender": "female"},
    {"id": "mr-IN-ManoharNeural", "language": "mr", "locale": "mr-IN", "name": "Manohar", "region": "Marathi", "gender": "male"},
    {"id": "gu-IN-DhwaniNeural", "language": "gu", "locale": "gu-IN", "name": "Dhwani", "region": "Gujarati", "gender": "female"},
    {"id": "gu-IN-NiranjanNeural", "language": "gu", "locale": "gu-IN", "name": "Niranjan", "region": "Gujarati", "gender": "male"},
    {"id": "pa-IN-VaaniNeural", "language": "pa", "locale": "pa-IN", "name": "Vaani", "region": "Punjabi", "gender": "female"},
    {"id": "pa-IN-OjasNeural", "language": "pa", "locale": "pa-IN", "name": "Ojas", "region": "Punjabi", "gender": "male"},
    {"id": "ur-PK-UzmaNeural", "language": "ur", "locale": "ur-PK", "name": "Uzma", "region": "Urdu", "gender": "female"},
    {"id": "ur-PK-AsadNeural", "language": "ur", "locale": "ur-PK", "name": "Asad", "region": "Urdu", "gender": "male"},
    {"id": "en-US-AriaNeural", "language": "en-US", "locale": "en-US", "name": "Aria", "region": "United States", "gender": "female"},
    {"id": "en-US-AndrewNeural", "language": "en-US", "locale": "en-US", "name": "Andrew", "region": "United States", "gender": "male"},
    {"id": "en-GB-SoniaNeural", "language": "en-GB", "locale": "en-GB", "name": "Sonia", "region": "United Kingdom", "gender": "female"},
    {"id": "en-GB-RyanNeural", "language": "en-GB", "locale": "en-GB", "name": "Ryan", "region": "United Kingdom", "gender": "male"},
    {"id": "de-DE-KatjaNeural", "language": "de", "locale": "de-DE", "name": "Katja", "region": "German", "gender": "female"},
    {"id": "de-DE-ConradNeural", "language": "de", "locale": "de-DE", "name": "Conrad", "region": "German", "gender": "male"},
    {"id": "es-ES-ElviraNeural", "language": "es", "locale": "es-ES", "name": "Elvira", "region": "Spanish", "gender": "female"},
    {"id": "es-ES-AlvaroNeural", "language": "es", "locale": "es-ES", "name": "Alvaro", "region": "Spanish", "gender": "male"},
    {"id": "fr-FR-DeniseNeural", "language": "fr", "locale": "fr-FR", "name": "Denise", "region": "French", "gender": "female"},
    {"id": "fr-FR-HenriNeural", "language": "fr", "locale": "fr-FR", "name": "Henri", "region": "French", "gender": "male"},
    {"id": "it-IT-ElsaNeural", "language": "it", "locale": "it-IT", "name": "Elsa", "region": "Italian", "gender": "female"},
    {"id": "it-IT-DiegoNeural", "language": "it", "locale": "it-IT", "name": "Diego", "region": "Italian", "gender": "male"},
    {"id": "pt-BR-FranciscaNeural", "language": "pt", "locale": "pt-BR", "name": "Francisca", "region": "Portuguese", "gender": "female"},
    {"id": "pt-BR-AntonioNeural", "language": "pt", "locale": "pt-BR", "name": "Antonio", "region": "Portuguese", "gender": "male"},
    {"id": "ar-SA-ZariyahNeural", "language": "ar", "locale": "ar-SA", "name": "Zariyah", "region": "Arabic", "gender": "female"},
    {"id": "ar-SA-HamedNeural", "language": "ar", "locale": "ar-SA", "name": "Hamed", "region": "Arabic", "gender": "male"},
    {"id": "ja-JP-NanamiNeural", "language": "ja", "locale": "ja-JP", "name": "Nanami", "region": "Japanese", "gender": "female"},
    {"id": "ja-JP-KeitaNeural", "language": "ja", "locale": "ja-JP", "name": "Keita", "region": "Japanese", "gender": "male"},
    {"id": "ko-KR-SunHiNeural", "language": "ko", "locale": "ko-KR", "name": "Sun-Hi", "region": "Korean", "gender": "female"},
    {"id": "ko-KR-InJoonNeural", "language": "ko", "locale": "ko-KR", "name": "InJoon", "region": "Korean", "gender": "male"},
    {"id": "zh-CN-XiaoxiaoNeural", "language": "zh", "locale": "zh-CN", "name": "Xiaoxiao", "region": "Mandarin", "gender": "female"},
    {"id": "zh-CN-YunxiNeural", "language": "zh", "locale": "zh-CN", "name": "Yunxi", "region": "Mandarin", "gender": "male"},
)

_BY_ID = {item["id"]: item for item in VOICES}
_DEFAULT = {item["language"]: item for item in VOICES if item["gender"] == "female"}
SPOKEN_LIMIT = 480

_HANGUL = re.compile(r"[가-힣]")
_KANA = re.compile(r"[ぁ-んァ-ン]")
_CJK = re.compile(r"[一-鿿]")
_ARABIC_WORDS = {"السلام", "مرحبا", "شكرا", "هذا", "في", "من"}
_EXTRA_WORDS = {
    "es": {"hola", "gracias", "por", "que", "una", "como", "está", "buenos"},
    "fr": {"bonjour", "merci", "vous", "je", "une", "est", "les", "pas"},
    "it": {"ciao", "grazie", "che", "non", "per", "una", "sono", "buongiorno"},
    "pt": {"olá", "obrigado", "você", "não", "uma", "para", "como", "bom"},
}


def edge_available() -> bool:
    try:
        import edge_tts  # noqa: F401
    except Exception:
        return False
    return True


def catalog() -> dict:
    """Voices the call screen can list. No network."""
    voices = [{
        "id": item["id"],
        "language": item["language"],
        "locale": item["locale"],
        "name": item["name"],
        "region": item["region"],
        "gender": item["gender"],
        "label": f"{item['region']} · {item['name']}",
    } for item in VOICES]
    return {
        "auto": True,
        "engine": "edge-tts" if edge_available() else "device",
        "voices": voices,
    }


def voice_by_id(voice_id: str) -> dict | None:
    item = _BY_ID.get((voice_id or "").strip())
    return dict(item) if item else None


def detect_voice_language(text: str) -> str:
    """Language code for Auto, including languages outside the chat picker."""
    raw = text or ""
    if _HANGUL.search(raw):
        return "ko"
    if _KANA.search(raw):
        return "ja"
    if _CJK.search(raw):
        return "zh"
    from .languages import detect_language
    if any(word in raw for word in _ARABIC_WORDS):
        return "ar"
    code = detect_language(raw)
    if code != "en":
        return code
    words = set(re.findall(r"[a-zà-ÿ]+", raw.lower()))
    best, hits = "en", 0
    for lang, vocab in _EXTRA_WORDS.items():
        count = len(words & vocab)
        if count > hits:
            best, hits = lang, count
    return best if hits >= 2 else "en"


def resolve_voice(text: str, choice: str | None = "auto") -> dict:
    """The neural voice for a picker value. ``auto`` follows the text."""
    picked = voice_by_id(choice or "")
    if picked:
        return picked
    language = "en" if not choice or choice == "auto" else choice
    if choice in (None, "", "auto"):
        language = detect_voice_language(text)
    voice = _DEFAULT.get(language) or _DEFAULT["en"]
    return dict(voice)


def speakable(markdown: str, *, limit: int = SPOKEN_LIMIT) -> str:
    """Turn an answer into short text a voice can say."""
    text = markdown or ""
    text = re.sub(r"```[\s\S]*?```", " ", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*\|.*\|\s*$", " ", text, flags=re.M)
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.M)
    text = text.replace("**", "").replace("__", "").replace("*", "").replace("_", " ")
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    stop = max(cut.rfind("."), cut.rfind("?"), cut.rfind("!"))
    if stop > limit // 2:
        return cut[:stop + 1].strip()
    return cut.rsplit(" ", 1)[0].strip() + "."


def _edge_speaker(text: str, voice_id: str) -> bytes:
    import edge_tts

    async def _run() -> bytes:
        communicate = edge_tts.Communicate(text, voice_id)
        chunks = bytearray()
        async for piece in communicate.stream():
            if piece.get("type") == "audio":
                chunks.extend(piece.get("data") or b"")
        return bytes(chunks)

    return asyncio.run(asyncio.wait_for(_run(), timeout=25))


def synthesize(text: str, choice: str | None = "auto", *, speaker=None) -> dict:
    """Speak ``text``. Audio bytes on success, otherwise a device fallback.

    ``speaker`` is injectable for tests: ``(spoken, voice_id) -> bytes``.
    """
    voice = resolve_voice(text or "", choice)
    spoken = speakable(text or "")
    base = {
        "voice": voice["id"],
        "language": voice["language"],
        "locale": voice["locale"],
        "label": f"{voice['region']} · {voice['name']}",
        "spoken": spoken,
    }
    if not spoken:
        return {**base, "ok": False, "audio": None, "fallback": "device",
                "error": "There is nothing to say."}
    speak = speaker or _edge_speaker
    try:
        audio = speak(spoken, voice["id"])
    except Exception:
        audio = None
    if not audio:
        return {**base, "ok": False, "audio": None, "fallback": "device",
                "error": "The neural voice service is unavailable right now. This device will speak instead."}
    return {**base, "ok": True, "audio": audio, "mime": "audio/mpeg", "fallback": None}
