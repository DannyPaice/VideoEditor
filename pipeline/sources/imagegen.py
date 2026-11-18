"""AI-generated images via Google's Gemini image models ("Nano Banana").

Imagen was shut down in the Gemini API on 2026-08-17; its replacement is the Nano Banana family,
called through `client.interactions.create`. Model id lives in config.yaml (`image_gen.model`).
"""

from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path

from .. import config

LICENCE = "AI-generated (Google Gemini image model); carries a SynthID watermark"


class ImageGenUnavailable(RuntimeError):
    pass


def generate(prompt: str, out: Path, aspect_ratio: str = "9:16") -> None:
    if not os.environ.get("GEMINI_API_KEY"):
        raise ImageGenUnavailable("GEMINI_API_KEY not set in .env; skipping generated images")
    from google import genai

    cfg = config.load()["image_gen"]
    full_prompt = f"{prompt}. Style: {cfg['style']}"
    cache = config.WORK / ".imagegen-cache" / f"{hashlib.sha1(f'{full_prompt}|{aspect_ratio}'.encode()).hexdigest()}.png"
    if not cache.exists():
        try:
            client = genai.Client()  # keep a reference: an inline temporary is closed before the request is sent
            interaction = client.interactions.create(
                model=cfg["model"],
                input=full_prompt,
                response_format={"type": "image", "aspect_ratio": aspect_ratio},
            )
            data = base64.b64decode(interaction.output_image.data)
        except Exception as e:  # noqa: BLE001 - surface any SDK/API failure as "unavailable", never crash planning
            raise ImageGenUnavailable(f"Image generation failed: {e}") from e
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    out.write_bytes(cache.read_bytes())
