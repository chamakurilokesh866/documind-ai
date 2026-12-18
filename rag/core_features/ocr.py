"""Photo and scanned-PDF reading (OCR), v16.

Engines, in order:
1. A Hugging Face vision model (DOCUMIND_OCR_MODEL, default
   Qwen/Qwen2.5-VL-7B-Instruct) via the HF router's OpenAI-compatible
   chat API. Reads Indic scripts well.
2. OCR.space, when OCR_SPACE_API_KEY is set (free tier key).
3. Otherwise the response says "fallback": "browser" and the UI runs
   tesseract.js in the browser with the matching Indic language pack.

Scanned PDFs: the browser renders each page (pdf.js) and posts the
page image here, so the server needs no PDF rasteriser.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from .hf import HFError, friendly, hf_json, hf_token, router_base

DEFAULT_OCR_MODEL = "Qwen/Qwen2.5-VL-7B-Instruct"
MAX_IMAGE_BYTES = 8 * 1024 * 1024
NO_TEXT = "NO_TEXT"

MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
    (b"II*\x00", "image/tiff"),
    (b"MM\x00*", "image/tiff"),
)

SCRIPT_NAMES = {
    "hi": "Hindi (Devanagari)", "mr": "Marathi (Devanagari)",
    "te": "Telugu", "ta": "Tamil", "kn": "Kannada", "ml": "Malayalam",
    "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi (Gurmukhi)",
    "or": "Odia", "ur": "Urdu", "en": "English", "de": "German",
}
# tesseract.js traineddata codes for the browser fallback.
TESSERACT_LANGS = {
    "en": "eng", "hi": "hin", "te": "tel", "ta": "tam", "kn": "kan",
    "ml": "mal", "bn": "ben", "mr": "mar", "gu": "guj", "pa": "pan",
    "or": "ori", "ur": "urd", "as": "asm", "sa": "san", "de": "deu",
}


def ocr_model() -> str:
    model = (os.environ.get("DOCUMIND_OCR_MODEL") or DEFAULT_OCR_MODEL).strip()
    return model if re.fullmatch(r"[\w.:-]+/[\w.:-]+", model) else DEFAULT_OCR_MODEL


def engines() -> list[str]:
    out = []
    if hf_token():
        out.append("hf-vision")
    if (os.environ.get("OCR_SPACE_API_KEY") or "").strip():
        out.append("ocr.space")
    return out


def status() -> dict:
    found = engines()
    return {"ocr": found[0] if found else "browser",
            "engines": found + ["browser"],
            "ocr_model": ocr_model() if "hf-vision" in found else None}


def sniff_image(data: bytes) -> str | None:
    for magic, mime in MAGIC:
        if data.startswith(magic):
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def decode_image(value) -> tuple[bytes | None, str | None]:
    if not isinstance(value, str) or not value:
        return None, None
    if value.startswith("data:"):
        value = value.split(",", 1)[-1]
    try:
        data = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return None, None
    return data, sniff_image(data)


def clean_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n")
    text = re.sub(r"^\s*\x60{3}[a-z]*\s*$", "", text, flags=re.M)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if text.upper().strip(" .") in (NO_TEXT, "EMPTY", "NONE"):
        return ""
    return text


def _hf_vision(data: bytes, mime: str, language: str) -> str:
    script = SCRIPT_NAMES.get(language)
    hint = (f" The text is probably in {script}."
            if script and language != "en" else "")
    prompt = (
        "Transcribe ALL text in this image exactly as written, in its "
        "original script (Devanagari, Telugu, Tamil, Kannada, Malayalam, "
        "Bengali, Gujarati, Gurmukhi, Odia, Urdu or Latin)." + hint +
        " Keep line breaks and table rows. Do not translate, summarise or "
        f"add comments. If there is no text, reply {NO_TEXT}."
    )
    url = f"{router_base()}/v1/chat/completions"
    image_url = "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")
    reply = hf_json(url, {
        "model": ocr_model(),
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": image_url}},
        ]}],
        "max_tokens": 2048, "temperature": 0,
    }, timeout=60)
    try:
        content = reply["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise HFError("provider_error") from None
    if isinstance(content, list):
        content = "".join(str(p.get("text") or "") for p in content
                          if isinstance(p, dict))
    return clean_text(str(content or ""))


def _ocr_space(data: bytes, mime: str, language: str) -> str:
    key = (os.environ.get("OCR_SPACE_API_KEY") or "").strip()
    form = urllib.parse.urlencode({
        "base64Image": "data:" + mime + ";base64,"
                       + base64.b64encode(data).decode("ascii"),
        "language": "auto", "OCREngine": "2", "scale": "true",
    }).encode()
    request = urllib.request.Request(
        "https://api.ocr.space/parse/image", data=form, method="POST",
        headers={"apikey": key,
                 "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(request, timeout=45) as resp:
            reply = json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise HFError("quota" if exc.code == 429 else "provider_error",
                      exc.code) from None
    except (TimeoutError, OSError, ValueError):
        raise HFError("timeout") from None
    if not isinstance(reply, dict) or reply.get("IsErroredOnProcessing"):
        raise HFError("provider_error")
    parts = [str(r.get("ParsedText") or "")
             for r in reply.get("ParsedResults") or [] if isinstance(r, dict)]
    return clean_text("\n".join(parts))


def browser_langs(language: str) -> str:
    code = TESSERACT_LANGS.get(language or "")
    if not code or code in ("eng", "hin"):
        return "eng+hin"
    return f"eng+{code}"


def extract(payload) -> tuple[int, dict]:
    """POST /api/ocr -> {"text", "engine"} or a browser fallback."""
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    data, mime = decode_image(payload.get("image_base64"))
    if data is None:
        return 400, {"error": "Field 'image_base64' is required (base64 image)."}
    if len(data) > MAX_IMAGE_BYTES:
        return 413, {"error": "Image is too large (max 8 MB)."}
    if mime is None:
        return 400, {"error": "That file is not a supported image "
                              "(PNG, JPEG, WebP, GIF, BMP, TIFF)."}
    language = str(payload.get("language") or "").strip().lower()[:5]
    found = engines()
    if mime == "image/png":
        from ..ocr_bitmap import read_image_text
        local = read_image_text(data)
        if local:
            return 200, {"text": local, "engine": "local-bitmap", "empty": False}
    if not found:
        return 503, {"error": friendly("no_token"), "code": "no_token",
                     "fallback": "browser",
                     "browser_langs": browser_langs(language)}
    last = "provider_error"
    for engine in found:
        try:
            text = (_hf_vision if engine == "hf-vision" else _ocr_space)(
                data, mime, language)
        except HFError as exc:
            last = exc.category
            continue
        return 200, {"text": text, "engine": engine, "empty": not bool(text)}
    return 502, {"error": friendly(last), "code": last, "fallback": "browser",
                 "browser_langs": browser_langs(language)}
