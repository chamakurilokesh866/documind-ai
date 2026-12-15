"""AI image generation (v6.1): NVIDIA NIM by default, OpenAI-compatible
as an explicit override.

Server environment only — keys are never asked for in the browser,
never stored client-side and never logged or echoed.

Provider selection (auto):

1. ``IMAGE_API_KEY`` set -> OpenAI-compatible provider:
   ``POST {IMAGE_BASE_URL}/images/generations`` (default base
   ``https://api.openai.com/v1``, default model ``gpt-image-1``),
   returning ``data[0].url`` or ``data[0].b64_json``. Any provider
   with that shape works, including a self-hosted diffusion
   endpoint later (see ``training/IMAGE_MODEL.md``).
2. Else ``NVIDIA_API_KEY`` set (the same key already used for chat)
   -> NVIDIA NIM hosted image models:
   ``POST https://ai.api.nvidia.com/v1/genai/{vendor}/{model}``
   with ``Authorization: Bearer NVIDIA_API_KEY``, returning
   ``{"artifacts": [{"base64": "...", "finishReason": ...}]}``.
   Default model ``black-forest-labs/flux.1-schnell`` (FLUX.1
   schnell, Apache-2.0); ``IMAGE_MODEL`` overrides the model slug
   (e.g. ``black-forest-labs/flux.1-dev``) and ``IMAGE_BASE_URL``
   overrides the genai base URL (self-hosted NIM).

   v7.1 slug chain: NVIDIA renames/retires hosted image slugs
   (live 404 ``model_not_found`` for ``flux.1-schnell``), so with
   the default model the endpoint slugs are tried in order
   ``flux.1-schnell`` -> ``flux1-schnell`` ->
   ``stable-diffusion-3.5-large`` -> ``stable-diffusion-xl`` ->
   ``flux.1-dev``, advancing on 404/410 (and other per-model
   failures, never on auth/rate-limit/timeout). The first slug
   that succeeds is remembered in-process and tried first on the
   next request; health reports attempted + working slugs. An
   explicit ``IMAGE_MODEL`` is still respected exactly. Note
   SD3.5 Large is non-commercial-ready on build.nvidia.com —
   commercial use needs a Stability AI licence; FLUX.1 schnell
   is the commercial-safe default.

NVIDIA payload schemas (build.nvidia.com API references):
- FLUX.1 schnell: ``{prompt, width: 1024, height: 1024,
  cfg_scale: 0, seed: 0, steps: 4}`` — cfg_scale must be 0 and
  steps 1-4 for the distilled schnell model.
- FLUX.1 dev: ``{prompt, width, height, cfg_scale: 5, seed,
  steps: 50}`` (cfg >1, steps 5-100).
- SD3.5 Large: ``{prompt, aspect_ratio: "1:1", cfg_scale: 4.5,
  seed: 0, steps: 30}``.
- SDXL: ``{text_prompts: [{text, weight: 1}], cfg_scale: 5,
  sampler: "K_EULER_ANCESTRAL", seed: 0, steps: 25}`` (SDXL NIM
  has no plain ``prompt`` field).
On HTTP 400 each model is retried once with a minimal payload
(``{prompt}``, or ``{text_prompts: [...]}`` for SDXL) before
moving down the chain.

Free use: NVIDIA's Developer Program offers free prototyping
access to hosted NIM APIs with rate limits and trial terms —
fine for development/demo, not a guaranteed free production
service. Production use needs NVIDIA AI Enterprise / NIM
licensing and the underlying model licence.

When no key is configured the caller must say so honestly and
may show *retrieved* pictures instead, labelled as retrieved —
never as generated.
"""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-image-1"
NVIDIA_GENAI_BASE_URL = "https://ai.api.nvidia.com/v1/genai"
NVIDIA_DEFAULT_MODEL = "black-forest-labs/flux.1-schnell"
NVIDIA_FALLBACK_MODEL = "stabilityai/stable-diffusion-3.5-large"
# v7.1: hosted-slug chain, tried in this order on 404/model_not_found.
NVIDIA_MODEL_CHAIN = (
    "black-forest-labs/flux.1-schnell",
    "black-forest-labs/flux1-schnell",
    "stabilityai/stable-diffusion-3.5-large",
    "stabilityai/stable-diffusion-xl",
    "black-forest-labs/flux.1-dev",
)
# In-process memory: slug that last succeeded (tried first next
# time) + every slug attempted since process start, in order.
_slug_lock = threading.Lock()
_working_slug: str | None = None
_attempted_slugs: list[str] = []


def reset_image_slug_state() -> None:
    """Clear remembered working/attempted slugs (tests, config change)."""
    global _working_slug
    with _slug_lock:
        _working_slug = None
        _attempted_slugs.clear()


def _record_attempt(model: str) -> None:
    with _slug_lock:
        if model not in _attempted_slugs:
            _attempted_slugs.append(model)


def _record_working(model: str) -> None:
    global _working_slug
    with _slug_lock:
        _working_slug = model


def _slug_state() -> tuple[str | None, list[str]]:
    with _slug_lock:
        return _working_slug, list(_attempted_slugs)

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
    provider: str = "openai-compatible"  # or "nvidia-nim"
    model_explicit: bool = False


def _valid_base_url(base_url: str) -> bool:
    parsed = urllib.parse.urlparse(base_url)
    host = (parsed.hostname or "").lower()
    is_local = host in ("localhost", "127.0.0.1", "::1")
    return bool(host) and not parsed.username and not parsed.password and (
        parsed.scheme == "https" or (parsed.scheme == "http" and is_local)
    )


def env_image_config(env: dict | None = None) -> ImageConfig | None:
    """Image config from server environment variables only, if set.

    IMAGE_API_KEY (OpenAI-compatible) wins; otherwise the existing
    NVIDIA_API_KEY enables NVIDIA NIM image models automatically.
    """
    env = os.environ if env is None else env
    size = (env.get("IMAGE_SIZE") or "").strip() or DEFAULT_SIZE
    if len(size) > 32:
        return None
    model_override = (env.get("IMAGE_MODEL") or "").strip()
    if len(model_override) > 200:
        return None
    base_override = (env.get("IMAGE_BASE_URL") or "").strip().rstrip("/")

    image_key = (env.get("IMAGE_API_KEY") or "").strip()
    if image_key and len(image_key) <= 500:
        base_url = base_override or DEFAULT_BASE_URL
        if base_url.endswith("/images/generations"):
            base_url = base_url[: -len("/images/generations")].rstrip("/")
        if not _valid_base_url(base_url):
            return None
        return ImageConfig(
            base_url=base_url,
            model=model_override or DEFAULT_MODEL,
            api_key=image_key, size=size,
            provider="openai-compatible",
            model_explicit=bool(model_override),
        )

    nvidia_key = (env.get("NVIDIA_API_KEY") or "").strip()
    if nvidia_key and len(nvidia_key) <= 500:
        base_url = base_override or NVIDIA_GENAI_BASE_URL
        if not _valid_base_url(base_url):
            return None
        model = model_override or NVIDIA_DEFAULT_MODEL
        # NIM slugs are vendor/model; anything else would build a
        # bogus endpoint, so fail closed to not_configured.
        if model.count("/") != 1 or ".." in model or " " in model:
            return None
        return ImageConfig(
            base_url=base_url, model=model, api_key=nvidia_key,
            size=size, provider="nvidia-nim",
            model_explicit=bool(model_override),
        )
    return None


def image_generation_configured() -> bool:
    return env_image_config() is not None


def image_status() -> dict:
    """Safe status for health/answers — provider/model, never the key."""
    config = env_image_config()
    working, attempted = _slug_state()
    if config is None:
        return {"configured": False, "status": "not_configured",
                "provider": None, "model": None,
                "working_model": working,
                "attempted_models": attempted,
                "candidate_models": []}
    candidates = list(NVIDIA_MODEL_CHAIN) \
        if config.provider == "nvidia-nim" \
        and not config.model_explicit else [config.model]
    return {"configured": True, "status": "configured",
            "provider": config.provider, "model": config.model,
            "working_model": working,
            "attempted_models": attempted,
            "candidate_models": candidates}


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


def _post_json(url: str, payload: dict, api_key: str,
               timeout: float) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "DocuMindAI/6.1",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        # 410 = retired model on NVIDIA NIM, same as chat models.
        category = "model_not_found" if exc.code == 410 \
            else _categorise(exc.code)
        raise ImageGenError(category, exc.code) from None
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
    except ValueError:
        raise ImageGenError("bad_response") from None
    if not isinstance(data, dict):
        raise ImageGenError("bad_response")
    return data


def _nvidia_payload(model: str, prompt: str) -> dict:
    """Per-model NIM payload (schemas in module docstring)."""
    name = model.lower()
    if "schnell" in name:  # flux.1-schnell and flux1-schnell
        return {"prompt": prompt, "width": 1024, "height": 1024,
                "cfg_scale": 0, "seed": 0, "steps": 4}
    if "stable-diffusion-xl" in name or name.endswith("/sdxl"):
        return {"text_prompts": [{"text": prompt, "weight": 1}],
                "cfg_scale": 5, "sampler": "K_EULER_ANCESTRAL",
                "seed": 0, "steps": 25}
    if "stable-diffusion-3" in name:
        return {"prompt": prompt, "aspect_ratio": "1:1",
                "cfg_scale": 4.5, "seed": 0, "steps": 30}
    if "flux" in name:  # flux.1-dev / flux1-dev
        return {"prompt": prompt, "width": 1024, "height": 1024,
                "cfg_scale": 5, "seed": 0, "steps": 50}
    return {"prompt": prompt, "width": 1024, "height": 1024,
            "seed": 0}


def _nvidia_minimal_payload(model: str, prompt: str) -> dict:
    if "stable-diffusion-xl" in model.lower():
        return {"text_prompts": [{"text": prompt, "weight": 1}]}
    return {"prompt": prompt}


# Per-model failures worth trying the next slug for. Auth,
# rate-limit, timeout and network errors would hit every slug
# (and timeouts would multiply latency), so they stop the chain.
_ADVANCE_CATEGORIES = frozenset({
    "model_not_found", "provider_error", "bad_request",
    "bad_response", "empty_response",
})


def _nvidia_models(config: ImageConfig) -> list[str]:
    """Slug order: remembered working slug first, then the chain."""
    if config.model_explicit:
        return [config.model]
    chain = list(NVIDIA_MODEL_CHAIN)
    if config.model not in chain:
        chain.insert(0, config.model)
    working, _ = _slug_state()
    if working in chain:
        chain.remove(working)
        chain.insert(0, working)
    return chain


def _generate_nvidia(prompt: str, config: ImageConfig,
                     timeout: float) -> dict:
    last_error: ImageGenError | None = None
    for model in _nvidia_models(config):
        _record_attempt(model)
        url = f"{config.base_url}/{model}"
        payloads = [_nvidia_payload(model, prompt),
                    _nvidia_minimal_payload(model, prompt)]
        for attempt, payload in enumerate(payloads):
            try:
                data = _post_json(url, payload, config.api_key, timeout)
            except ImageGenError as exc:
                last_error = exc
                # Minimal-payload retry only helps schema 400s.
                if exc.category == "bad_request" and attempt == 0:
                    continue
                break
            artifacts = data.get("artifacts")
            if not isinstance(artifacts, list) or not artifacts \
                    or not isinstance(artifacts[0], dict):
                last_error = ImageGenError("bad_response")
                break
            b64 = artifacts[0].get("base64")
            if isinstance(b64, str) and b64.strip():
                _record_working(model)
                _, attempted = _slug_state()
                return {
                    "url": f"data:image/png;base64,{b64.strip()}",
                    "prompt": prompt, "generated": True,
                    "provider": "nvidia-nim", "model": model,
                    "working_model": model,
                    "attempted_models": attempted,
                }
            last_error = ImageGenError("empty_response")
            break
        if last_error is not None \
                and last_error.category not in _ADVANCE_CATEGORIES:
            break
    raise last_error or ImageGenError("provider_error")


def _generate_openai_compatible(prompt: str, config: ImageConfig,
                                timeout: float) -> dict:
    payload = {
        "model": config.model,
        "prompt": prompt,
        "n": 1,
        "size": config.size,
    }
    data = _post_json(f"{config.base_url}/images/generations",
                      payload, config.api_key, timeout)
    try:
        item = data["data"][0]
    except (KeyError, IndexError, TypeError):
        raise ImageGenError("bad_response") from None
    if not isinstance(item, dict):
        raise ImageGenError("bad_response")
    url = item.get("url")
    if isinstance(url, str) and url.strip():
        parsed = urllib.parse.urlparse(url.strip())
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise ImageGenError("bad_response")
        return {"url": url.strip(), "prompt": prompt,
                "generated": True, "provider": config.provider,
                "model": config.model}
    b64 = item.get("b64_json")
    if isinstance(b64, str) and b64.strip():
        return {
            "url": f"data:image/png;base64,{b64.strip()}",
            "prompt": prompt, "generated": True,
            "provider": config.provider, "model": config.model,
        }
    raise ImageGenError("empty_response")


def generate_image(prompt: str, *, timeout: float = TIMEOUT_SECONDS,
                   config: ImageConfig | None = None) -> dict:
    """Generate one image. Returns {url, prompt, generated: True,
    provider, model}.

    ``url`` is the provider URL, or a ``data:image/png;base64,...``
    URI for base64 responses (NVIDIA NIM artifacts / b64_json).
    Raises :class:`ImageGenError` with a safe category on failure;
    the key and provider body are never exposed.
    """
    config = config or env_image_config()
    if config is None:
        raise ImageGenError("not_configured")
    prompt = (prompt or "").strip()[:MAX_PROMPT_CHARS]
    if not prompt:
        raise ImageGenError("bad_request")
    if config.provider == "nvidia-nim":
        return _generate_nvidia(prompt, config, timeout)
    return _generate_openai_compatible(prompt, config, timeout)
