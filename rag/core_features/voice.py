"""Voice in and out (v16).

Speech-to-text: Whisper (openai/whisper-large-v3-turbo by default,
DOCUMIND_STT_MODEL to change) on the Hugging Face Inference API. When
no token is configured, or the call fails, the response says
"fallback": "browser" and the UI uses the browser's Web Speech API.

Text-to-speech is done by the browser (speechSynthesis, Indian voices
first). An optional server fallback uses Meta MMS-TTS models when
DOCUMIND_SERVER_TTS=1 (MMS weights are CC-BY-NC 4.0, so it is off by
default).
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re

from .hf import HFError, friendly, hf_json, hf_post, hf_token, router_base

DEFAULT_STT_MODEL = "openai/whisper-large-v3-turbo"
MAX_AUDIO_BYTES = 6 * 1024 * 1024
MAX_TTS_CHARS = 600

# ISO 639-1 -> Whisper language name. India first, German last.
STT_LANGUAGES = {
    "en": "english", "hi": "hindi", "te": "telugu", "ta": "tamil",
    "kn": "kannada", "ml": "malayalam", "bn": "bengali", "mr": "marathi",
    "gu": "gujarati", "pa": "punjabi", "ur": "urdu", "as": "assamese",
    "sa": "sanskrit", "de": "german",
}
# ISO 639-1 -> MMS-TTS model suffix (ISO 639-3).
TTS_MODELS = {
    "en": "eng", "hi": "hin", "te": "tel", "ta": "tam", "kn": "kan",
    "ml": "mal", "bn": "ben", "mr": "mar", "gu": "guj", "pa": "pan",
    "ur": "urd", "or": "ory", "as": "asm", "de": "deu",
}
AUDIO_MIMES = {
    "audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/wave",
    "audio/mpeg", "audio/mp3", "audio/mp4", "audio/m4a", "audio/x-m4a",
    "audio/aac", "audio/flac",
}


def stt_model() -> str:
    model = (os.environ.get("DOCUMIND_STT_MODEL") or DEFAULT_STT_MODEL).strip()
    return model if re.fullmatch(r"[\w.-]+/[\w.-]+", model) else DEFAULT_STT_MODEL


def server_tts_enabled() -> bool:
    return (os.environ.get("DOCUMIND_SERVER_TTS") or "").strip().lower() in (
        "1", "true", "yes", "on") and bool(hf_token())


def status() -> dict:
    return {
        "stt": "server" if hf_token() else "browser",
        "stt_model": stt_model() if hf_token() else None,
        "tts": "browser+server" if server_tts_enabled() else "browser",
        "languages": list(STT_LANGUAGES),
    }


def _decode_b64(value) -> bytes | None:
    if not isinstance(value, str) or not value:
        return None
    if value.startswith("data:"):
        value = value.split(",", 1)[-1]
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return None


def _fallback(status_code: int, category: str) -> tuple[int, dict]:
    return status_code, {"error": friendly(category), "code": category,
                         "fallback": "browser"}


def _parse_text(data) -> str:
    text = ""
    if isinstance(data, dict):
        text = str(data.get("text") or "")
    elif isinstance(data, list) and data and isinstance(data[0], dict):
        text = str(data[0].get("text") or "")
    return re.sub(r"\s+", " ", text).strip()


def transcribe(payload) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    mime = str(payload.get("mime") or "audio/webm").split(";")[0].strip().lower()
    if mime not in AUDIO_MIMES:
        return 400, {"error": "Unsupported audio type."}
    audio = _decode_b64(payload.get("audio_base64"))
    if not audio:
        return 400, {"error": "Field 'audio_base64' is required (base64 audio)."}
    if len(audio) > MAX_AUDIO_BYTES:
        return 413, {"error": "Recording is too long (max about 3 minutes)."}
    if not hf_token():
        return _fallback(503, "no_token")
    language = str(payload.get("language") or "").strip().lower()[:5]
    url = f"{router_base()}/hf-inference/models/{stt_model()}"
    data = None
    try:
        if language in STT_LANGUAGES:
            # A language hint stops Whisper from transliterating Telugu
            # or Tamil speech into Hindi/English. Retried without the
            # hint if the endpoint rejects the parameters.
            try:
                data = hf_json(url, {
                    "inputs": base64.b64encode(audio).decode("ascii"),
                    "parameters": {"generate_kwargs": {
                        "language": STT_LANGUAGES[language],
                        "task": "transcribe"}},
                }, timeout=60)
            except HFError as exc:
                if exc.category != "bad_request":
                    raise
                language = ""
        if data is None:
            body, _ = hf_post(url, audio, mime, timeout=60)
            try:
                data = json.loads(body.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise HFError("provider_error") from None
    except HFError as exc:
        return _fallback(502, exc.category)
    return 200, {"text": _parse_text(data), "engine": "whisper",
                 "model": stt_model(), "language": language or "auto"}


def speak(payload) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    text = str(payload.get("text") or "").strip()
    if not text:
        return 400, {"error": "Field 'text' is required."}
    language = str(payload.get("language") or "en").strip().lower()[:5]
    if language not in TTS_MODELS:
        return 400, {"error": "That language has no server voice.",
                     "fallback": "browser"}
    if not server_tts_enabled():
        return 503, {"error": "Server voices are turned off; your browser "
                              "voice is used instead.",
                     "code": "tts_disabled", "fallback": "browser"}
    url = f"{router_base()}/hf-inference/models/facebook/mms-tts-{TTS_MODELS[language]}"
    try:
        audio, ctype = hf_post(
            url, json.dumps({"inputs": text[:MAX_TTS_CHARS]}).encode("utf-8"),
            "application/json", timeout=45, accept="audio/*")
    except HFError as exc:
        return _fallback(502, exc.category)
    if not audio or ctype.startswith("application/json"):
        return _fallback(502, "provider_error")
    mime = ctype.split(";")[0].strip() or "audio/flac"
    if not mime.startswith("audio/"):
        mime = "audio/flac"
    return 200, {"audio_base64": base64.b64encode(audio).decode("ascii"),
                 "mime": mime, "language": language}
