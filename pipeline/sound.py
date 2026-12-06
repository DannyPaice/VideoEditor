"""One consistent sound design: each kind of on-screen event always gets the same sound at the same level.

The planner only picks occasional "accent" sounds (anything outside the palette), for a joke or a payoff.
"""

from __future__ import annotations

import re

from .edl import EDL, SoundEffect

# Graphic steps that put something new on screen. highlight/pulse only move attention, so they stay silent.
STEP_OPS = {"type", "reveal", "push", "pop", "on", "insert", "remove", "swap"}
ACCENT, SECTION, POPUP, STEP = 4, 3, 2, 1  # priority when two would land together
CHARACTER_PATTERN = "mascot|character"  # a sticker whose file name matches is a bot character, not a brand logo


def _red_title(p) -> bool:
    """A kinetic title with a red accent (accents with money or numbers are drawn gold instead)."""
    accents = re.findall(r"\*([^*]+)\*", p.content) if p.kind == "title" else []
    return bool(accents) and not any(re.search(r"[\d$]", a) for a in accents)


def events(edl: EDL, character_pattern: str = CHARACTER_PATTERN) -> list[tuple[float, int, str]]:
    """(time, priority, palette role) for everything that should make a sound.

    Brand logo stickers stay silent. A sticker that is one of the bot characters (see `character_pattern`) pops."""
    out: list[tuple[float, int, str]] = []
    if edl.cold_open:
        out += [(0.0, SECTION, "section"), (edl.cold_open.duration, SECTION, "section")]
    out += [(b.start, SECTION, "section") for b in edl.broll]
    out += [(g.start, SECTION, "section") for g in edl.graphics]
    out += [(p.start, POPUP, "popup") for p in edl.popups if p.kind != "logo"]
    out += [(p.start, POPUP, "character") for p in edl.popups
            if p.kind == "logo" and re.search(character_pattern, p.content, re.I)]
    for g in edl.graphics:
        out += [(op.at, STEP, "step") for op in getattr(g.spec, "ops", []) if op.op in STEP_OPS]
    return out


def design(edl: EDL, accents: list[SoundEffect], cfg: dict, known: set[str]) -> list[SoundEffect]:
    """The reel's sound effects. `cfg` is config.yaml `sound`; with `auto` off, the planner's picks are kept as they are.

    Sounds closer than `min_gap_s` are thinned, keeping the more important one.
    """
    if not cfg.get("auto"):
        return accents
    # A format may swap the sound used for a kind of event (config.yaml sound.formats.<format>).
    overrides = dict(cfg.get("formats", {}).get(edl.format, {}))
    silent_red = overrides.pop("silent_red_titles", False)
    palette = {**cfg.get("palette", {}), **overrides}
    palette_assets = {p["asset"] for p in palette.values()}
    wanted = [(a.start, ACCENT, a.asset, cfg.get("accent_volume", 0.4))
              for a in accents if a.asset not in palette_assets]
    muted = {p.start for p in edl.popups if silent_red and _red_title(p)}
    for time, priority, role in events(edl, cfg.get("character_pattern", CHARACTER_PATTERN)):
        if role == "popup" and time in muted:
            continue
        sound = palette.get(role)
        if sound and sound["asset"] in known:
            wanted.append((time, priority, sound["asset"], sound.get("volume", 0.3)))
    gap = cfg.get("min_gap_s", 0.6)
    chosen: list[tuple[float, str, float]] = []
    for time, _, asset, volume in sorted(wanted, key=lambda w: (-w[1], w[0])):
        if 0 <= time <= edl.duration and all(abs(time - other) >= gap for other, _, _ in chosen):
            chosen.append((time, asset, volume))
    return [SoundEffect(asset=a, start=round(t, 3), volume=v) for t, a, v in sorted(chosen)]
