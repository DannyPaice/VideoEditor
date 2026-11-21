"""Visual-needs pass: Claude lists visuals the library lacks; fetchers turn them into candidates."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field

from .. import briefs, claude, config, library
from ..edl import Word
from . import candidates, imagegen, logos, screenshots


class Need(BaseModel):
    kind: Literal["logo", "screenshot", "generated"]
    query: str = Field(description="logo: brand name; screenshot: a URL from the brief's list; generated: image prompt")
    purpose: str = Field(description="What it illustrates, e.g. 'pop-up when PostgreSQL is named'")
    full_frame: bool = Field(description="generated only: true for a full-screen b-roll image, false for a pop-up card")


class Needs(BaseModel):
    needs: list[Need]


SYSTEM = """You plan visuals for a tech/coding short. Given the transcript and the existing asset library, list \
ONLY visuals that would clearly improve the reel and that the library does not already cover:
- logo: when a specific product/language/company is named and its logo would help recognition.
- screenshot: only for URLs in the provided list (docs page, repo, post being discussed). Never invent URLs.
- generated: an illustration for an abstract idea with no good library asset. Describe subject and composition \
concretely; no text in the image; no real people or brand logos.
Fewer is better: at most 4 total."""


def plan_needs(video_id: str, words: list[Word], brief: briefs.Brief | None) -> list[Need]:
    cache = config.work_dir(video_id) / "needs.json"
    if cache.exists():
        # API mode caches a bare list; handoff mode (Claude Code) writes the {"needs": [...]} schema.
        data = json.loads(cache.read_text())
        return Needs.model_validate(data if isinstance(data, dict) else {"needs": data}).needs
    urls = brief.urls if brief else []
    prompt = f"""Transcript: {' '.join(w.text for w in words)}

Library:
{library.compact_for_prompt(library.load_index())}

URLs the creator supplied for screenshots: {', '.join(urls) or '(none)'}"""
    if brief:
        prompt += f"\n\nBrief:\n{brief.as_prompt()}"
    needs = claude.ask(prompt, Needs, system=SYSTEM, effort="medium").needs
    cache.write_text(json.dumps([n.model_dump() for n in needs], indent=1))
    return needs


def fetch_needs(video_id: str, needs: list[Need], brief: briefs.Brief | None, log=print) -> int:
    """Fetch each need into the candidate store. Returns how many candidates were added."""
    allowed_urls = set(brief.urls if brief else [])
    tmp = candidates.cand_dir(video_id)
    added = 0
    for k, n in enumerate(needs):
        out = tmp / f"_tmp{k}.png"
        try:
            if n.kind == "logo":
                icon = logos.fetch(n.query, out)
                if not icon:
                    log(f"  ! no Simple Icons logo for '{n.query}'")
                    continue
                candidates.add(video_id, "logo", out, source="simple-icons", licence=logos.LICENCE,
                               origin=icon["title"], purpose=n.purpose)
            elif n.kind == "screenshot":
                if n.query not in allowed_urls:
                    log(f"  ! skipped screenshot of {n.query}: not in the brief's urls")
                    continue
                screenshots.screenshot(n.query, out)
                candidates.add(video_id, "screenshot", out, source="screenshot", licence=screenshots.LICENCE,
                               origin=n.query, purpose=n.purpose)
            else:
                imagegen.generate(n.query, out, "9:16" if n.full_frame else "1:1")
                candidates.add(video_id, "generated", out, source="gemini-image", licence=imagegen.LICENCE,
                               origin=n.query, purpose=n.purpose, full_frame=n.full_frame)
            added += 1
        except imagegen.ImageGenUnavailable as e:
            log(f"  ! {e}")
        except Exception as e:  # noqa: BLE001 - one bad fetch (timeout, 404) shouldn't stop the others
            log(f"  ! failed to fetch {n.kind} '{n.query}': {e}")
        finally:
            out.unlink(missing_ok=True)
    return added
