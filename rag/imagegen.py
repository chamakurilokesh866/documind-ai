"""AI image generation via an OpenAI-compatible images endpoint (v6).

Server environment only — the key is never asked for in the browser,
never stored client-side and never logged or echoed:

- ``IMAGE_API_KEY``   required to enable generation
- ``IMAGE_BASE_URL``  default ``https://api.openai.com/v1``
- ``IMAGE_MODEL``     default ``gpt-image-1``
- ``IMAGE_SIZE``      default ``1024x1024``

Any provider exposing ``POST /images/generations``
``{model, prompt, n: 1, size}`` and returning ``data[0].url`` or
``data[0].b64_json`` works, including a self-hosted diffusion
endpoint later (see ``training/IMAGE_MODEL.md``). When no key is
configured the caller must say so honestly and may show *retrieved*
pictures instead, labelled as retrieved — never as generated.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-image-1"
DEFAULT_SIZE = "1024x1024"
TIMEOUT_SECONDS = 60
MAX_PROMPT_CHARS = 1000
# A b64 image can be several MB; cap the response we are willing to
# turn into a data URI for the browser.
MAX_RESPONSE_BYTES = 16 * 1024 * 1024


class ImageGenError(Exception):
    """Generation failure reduced to a safe category (+ HTTP status).

    Categories mirror rag/answer.py AI errors: ``not_configured``,
    ``auth``, ``model_not_found``, ``rate_limited``, ``timeout``,
    ``network``, ``provider_error``, ``bad_response``,
    ``empty_response``, ``bad_request``. The provider body and the
    key are never stored on the exception.
    """

    def __init__(self, category: str, http_status: int | None = None):
        super().__init__(category)
        self.category = category
        self.http_status = http_status

    @property
    def detail(self) -> dict:
        return {"category": self.category, "http_status": self.http_status}


@dataclass(frozen=True)
class ImageConfig:
    base_url: str
    model: str
    api_key: str
    size: str = DEFAULT_SIZE


def env_image_config(env: dict | None = None) -> ImageConfig | None:
    """Image config from server environment variables only, if set."""
    env = os.environ if env is None else env
    api_key = (env.get("IMAGE_API_KEY") or "").strip()
    if not api_key or len(api_key) > 500:
        return None
    base_url = (env.get("IMAGE_BASE_URL") or "").strip().rstrip("/") \
        or DEFAULT_BASE_URL
    if base_url.endswith("/images/generations"):
        base_url = base_url[: -len("/images/generations")].rstrip("/")
    model = (env.get("IMAGE_MODEL") or "").strip() or DEFAULT_MODEL
    size = (env.get("IMAGE_SIZE") or "").strip() or DEFAULT_SIZE
    if len(model) > 200 or len(size) > 32:
        return None
    parsed = urllib.parse.urlparse(base_url)
    host = (parsed.hostname or "").lower()
    is_local = host in ("localhost", "127.0.0.1", "::1")
    if not host or parsed.username or parsed.password or not (
        parsed.scheme == "https" or (parsed.scheme == "http" and is_local)
    ):
        return None
    return ImageConfig(base_url=base_url, model=model,
                       api_key=api_key, size=size)


def image_generation_configured() -> bool:
    return env_image_config() is not None


def image_status() -> dict:
    """Safe status for health/answers — configured flag, never the key."""
    configured = image_generation_configured()
    return {
        "configured": configured,
        "status": "configured" if configured else "not_configured",
    }


def _categorise(status: int) -> str:
    if status in (401, 403):
        return "auth"
    if status == 404:
        return "model_not_found"
    if status == 429:
        return "rate_limited"
    if status == 400:
        return "bad_request"
    return "provider_error"


def generate_image(prompt: str, *, timeout: float = TIMEOUT_SECONDS,
                   config: ImageConfig | None = None) -> dict:
    """Generate one image. Returns {url, prompt, generated: True}.

    ``url`` is the provider URL, or a ``data:image/png;base64,...``
    URI when the provider returns ``b64_json``. Raises
    :class:`ImageGenError` with a safe category on any failure.
    """
    config = config or env_image_config()
    if config is None:
        raise ImageGenError("not_configured")
    prompt = (prompt or "").strip()[:MAX_PROMPT_CHARS]
    if not prompt:
        raise ImageGenError("bad_request")
    payload = {
        "model": config.model,
        "prompt": prompt,
        "n": 1,
        "size": config.size,
    }
    request = urllib.request.Request(
        f"{config.base_url}/images/generations",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "DocuMindAI/6.0",
            "Authorization": f"Bearer {config.api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise ImageGenError(_categorise(exc.code), exc.code) from None
    except (TimeoutError, urllib.error.URLError) as exc:
        reason = str(getattr(exc, "reason", exc)).lower()
        raise ImageGenError(
            "timeout" if "timed out" in reason
            or isinstance(exc, TimeoutError) else "network"
        ) from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ImageGenError("bad_response")
    try:
        data = json.loads(raw.decode("utf-8"))
        item = data["data"][0]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ImageGenError("bad_response") from None
    if not isinstance(item, dict):
        raise ImageGenError("bad_response")
    url = item.get("url")
    if isinstance(url, str) and url.strip():
        parsed = urllib.parse.urlparse(url.strip())
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise ImageGenError("bad_response")
        return {"url": url.strip(), "prompt": prompt, "generated": True}
    b64 = item.get("b64_json")
    if isinstance(b64, str) and b64.strip():
        return {
            "url": f"data:image/png;base64,{b64.strip()}",
            "prompt": prompt,
            "generated": True,
        }
    raise ImageGenError("empty_response")
