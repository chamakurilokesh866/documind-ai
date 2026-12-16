"""Small Hugging Face Inference client (stdlib urllib only).

Used by voice (Whisper speech-to-text, optional MMS text-to-speech)
and OCR (a vision chat model). The token comes from the server
environment only and is never logged or returned to the browser:
HF_TOKEN, then HUGGINGFACE_API_KEY, then DOCUMIND_API_KEY when it is
an HF token (starts with 'hf_'). The token needs the "Make calls to
Inference Providers" permission.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

HF_ROUTER = "https://router.huggingface.co"


class HFError(Exception):
    """Provider failure reduced to a safe category (never the body)."""

    def __init__(self, category: str, http_status: int | None = None):
        super().__init__(category)
        self.category = category
        self.http_status = http_status


def hf_token() -> str:
    for name in ("HF_TOKEN", "HUGGINGFACE_API_KEY", "HUGGING_FACE_HUB_TOKEN"):
        value = (os.environ.get(name) or "").strip()
        if value:
            return value
    value = (os.environ.get("DOCUMIND_API_KEY") or "").strip()
    return value if value.startswith("hf_") else ""


def router_base() -> str:
    return (os.environ.get("HF_ROUTER_URL") or HF_ROUTER).rstrip("/")


def _category(status: int) -> str:
    if status in (401, 403):
        return "auth"
    if status in (402, 429):
        return "quota"
    if status == 404:
        return "model_not_found"
    if status == 503:
        return "loading"
    if 400 <= status < 500:
        return "bad_request"
    return "provider_error"


def hf_post(url: str, data: bytes, content_type: str, *,
            timeout: float = 45.0, accept: str = "application/json"
            ) -> tuple[bytes, str]:
    """POST to an HF endpoint. Returns (body, content-type)."""
    token = hf_token()
    if not token:
        raise HFError("no_token")
    request = urllib.request.Request(url, data=data, method="POST", headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": content_type,
        "Accept": accept,
        "User-Agent": "DocuMindAI/16",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = resp.read(20 * 1024 * 1024)
            ctype = ""
            headers = getattr(resp, "headers", None)
            if headers is not None:
                ctype = headers.get("Content-Type") or ""
            return body, ctype
    except urllib.error.HTTPError as exc:
        raise HFError(_category(exc.code), exc.code) from None
    except (TimeoutError, OSError, urllib.error.URLError):
        raise HFError("timeout") from None


def hf_json(url: str, payload: dict, *, timeout: float = 45.0):
    body, _ = hf_post(url, json.dumps(payload).encode("utf-8"),
                      "application/json", timeout=timeout)
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise HFError("provider_error") from None


def friendly(category: str) -> str:
    return {
        "no_token": "No Hugging Face token is configured on the server.",
        "auth": "The server's Hugging Face token was refused (it needs "
                "Inference Providers permission).",
        "quota": "The free Hugging Face quota is used up for now.",
        "loading": "The model is starting up. Try again in a minute.",
        "timeout": "The model took too long to answer.",
        "model_not_found": "That model is not available on Hugging Face.",
    }.get(category, "The hosted model could not process this request.")
