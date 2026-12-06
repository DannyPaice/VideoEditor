"""AI-generated images, through OpenRouter (default) or Google's Gemini API directly.

`image_gen` in config.yaml picks the provider, model and resolution. OpenRouter uses its Image API
(`POST /api/v1/images`); Google uses `client.interactions.create` (Imagen was shut down 2026-08-17).
Each call is billed, so results are cached by provider, model, settings and prompt, and nothing retries.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import ssl
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

import truststore

from .. import config

OPENROUTER_URL = "https://openrouter.ai/api/v1/images"
KEYS = {"openrouter": "OPENROUTER_API_KEY", "google": "GEMINI_API_KEY"}
TIMEOUT_S = 180
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class ImageGenUnavailable(RuntimeError):
    pass


def _cfg() -> dict:
    return config.load()["image_gen"]


def licence() -> str:
    """Provenance text for an image made with the current settings."""
    cfg = _cfg()
    text = f"AI-generated ({cfg['model']} via {cfg['provider']})"
    if cfg["model"].removeprefix("google/").startswith("gemini"):
        text += "; carries a SynthID watermark"
    return text


def _openrouter(key: str, cfg: dict, prompt: str, aspect_ratio: str) -> bytes:
    body = {"model": cfg["model"], "prompt": prompt, "aspect_ratio": aspect_ratio}
    if cfg.get("resolution"):
        body["resolution"] = cfg["resolution"]
    request = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    # Verify against the system certificate store: the python.org Python has no CA file of its own.
    tls = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S, context=tls) as response:
            result = json.load(response)
    except urllib.error.HTTPError as e:
        # OpenRouter explains failures (bad key, no credits, key spend limit) in the response body.
        try:
            detail = json.load(e)["error"]["message"]
        except Exception:  # noqa: BLE001 - body isn't the expected JSON
            detail = e.reason
        raise RuntimeError(f"OpenRouter {e.code}: {detail}") from e
    return base64.b64decode(result["data"][0]["b64_json"])


def _google(cfg: dict, prompt: str, aspect_ratio: str) -> bytes:
    from google import genai

    client = genai.Client()  # keep a reference: an inline temporary is closed before the request is sent
    interaction = client.interactions.create(
        model=cfg["model"],
        input=prompt,
        response_format={"type": "image", "aspect_ratio": aspect_ratio},
    )
    return base64.b64decode(interaction.output_image.data)


def _save_png(data: bytes, dst: Path) -> None:
    """Providers may answer with JPEG or WebP; the pipeline relies on a .png really being a PNG."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if data.startswith(PNG_MAGIC):
        dst.write_bytes(data)
        return
    raw = dst.with_suffix(".raw")
    raw.write_bytes(data)
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-frames:v", "1", str(dst)],
                       check=True, capture_output=True)
    except Exception:
        dst.unlink(missing_ok=True)
        # Keep the bytes: the image has already been paid for.
        raise RuntimeError(f"couldn't convert the returned image to PNG; it's saved at {raw}")
    raw.unlink()


def generate(prompt: str, out: Path, aspect_ratio: str = "9:16") -> None:
    cfg = _cfg()
    provider = cfg["provider"]
    if provider not in KEYS:
        raise ImageGenUnavailable(f"Unknown image_gen.provider '{provider}' in config.yaml (use {' or '.join(KEYS)})")
    key = os.environ.get(KEYS[provider], "").strip()
    if not key:
        raise ImageGenUnavailable(f"{KEYS[provider]} not set in .env; skipping generated images")

    full_prompt = f"{prompt}. Style: {cfg['style']}"
    settings = "|".join([provider, cfg["model"], str(cfg.get("resolution", "")), aspect_ratio, full_prompt])
    cache = config.WORK / ".imagegen-cache" / f"{hashlib.sha1(settings.encode()).hexdigest()}.png"
    if not cache.exists():
        try:
            if provider == "openrouter":
                data = _openrouter(key, cfg, full_prompt, aspect_ratio)
            else:
                data = _google(cfg, full_prompt, aspect_ratio)
            _save_png(data, cache)
        except Exception as e:  # noqa: BLE001 - surface any API failure as "unavailable", never crash planning
            raise ImageGenUnavailable(f"Image generation failed: {e}") from e
    out.write_bytes(cache.read_bytes())
