"""End-to-end steps the CLI exposes: plan (raw -> edl.json) and render (edl.json -> mp4)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import audio, briefs, claude, config, deadspace, handoff, jumps as jumps_mod, library, matte, planner, review
from .handoff import AwaitingHandoff, HandoffInvalid  # noqa: F401  (re-exported for the CLI)
from .sources import candidates, needs as needs_mod
from .edl import EDL
from .ingest import display_size, ingest, probe, video_id_for
from .timeline import remap_words
from .transcribe import transcribe


def find_raw(name: str) -> Path:
    p = Path(name)
    if p.exists():
        return p
    hits = [f for f in config.INBOX.iterdir() if video_id_for(f) == name or f.name == name]
    if not hits:
        raise FileNotFoundError(f"No video '{name}' in {config.INBOX}")
    return hits[0]


class AwaitingApproval(RuntimeError):
    """Fetched visuals are waiting for `reel approve` before the edit can be planned."""


MODES = ("api", "handoff", "rules")


def gather_visuals(video_id: str, words, brief, mode: str = "api", log=print) -> None:
    """Fetch candidates once per video, then block planning until every candidate is decided.

    API mode asks Claude what's needed; handoff mode only uses a needs.json Claude Code wrote.
    """
    if not (config.WORK / video_id / "candidates" / "candidates.json").exists():
        if mode == "handoff" and not (config.WORK / video_id / "needs.json").exists():
            return  # nothing requested (yet); the handoff request offers it
        try:
            wanted = needs_mod.plan_needs(video_id, words, brief)  # reads needs.json when present
        except claude.ClaudeUnavailable as e:
            log(f"  ! visual needs skipped: {e}")
            return
        if wanted:
            log(f"• fetching {len(wanted)} visual(s): " + ", ".join(f"{n.kind}:{n.query[:30]}" for n in wanted))
            needs_mod.fetch_needs(video_id, wanted, brief, log=log)
        candidates.save(video_id, candidates.load(video_id))  # marks this video as fetched, even if empty
    waiting = candidates.pending(video_id)
    if waiting:
        raise AwaitingApproval(
            f"{len(waiting)} fetched visual(s) need review: `reel candidates {video_id}`, then "
            f"`reel approve {video_id} <numbers> --{mode}` (or `--none`), then `reel plan {video_id} --{mode}`.")


def build_custom_graphics(video_id: str, words, decisions: planner.Decisions, duration: float,
                          mode: str = "api", log=print) -> dict[int, str]:
    """Custom picks → components: the API agent builds them, or in handoff mode Claude Code already wrote them.

    Any pick left without a usable component becomes a text pop-up of its card title.
    """
    from . import graphics_agent

    built = handoff.custom_components(video_id, decisions, log=log) if mode == "handoff" else {}
    for idx, pick in enumerate(decisions.graphics):
        if pick.template != "custom" or idx in built:
            continue
        if mode == "api":
            provisional = planner.graphic_from_pick(pick, words, duration, component="pending")
            if not provisional:
                continue
            log(f"• graphics agent: {pick.title or pick.description[:40]}")
            key = graphics_agent.build(video_id, idx, pick.description, provisional.spec,
                                       provisional.start, provisional.end, log=log)
            if key:
                built[idx] = key
                continue
        if pick.title:
            decisions.popups.append(planner.PopUpPick(kind="text", content=pick.title, from_word=pick.from_word,
                                                      to_word=pick.to_word, position="top"))
    return built


def apply_pauses(video_id: str, segments, raw_words, words, decisions: planner.Decisions, duration: float,
                 silences=None, jumps=(), log=print):
    """Restore the requested beats of cut silence. Returns the re-timed words and new output duration.

    Word indices are unchanged, so every decision still points at the same words; only their times move.
    """
    before = [s.model_copy() for s in segments]
    added = deadspace.add_pauses(segments, raw_words, words, decisions.pauses, duration, silences, jumps)
    retimed = remap_words(raw_words, segments)
    if len(retimed) != len(words):  # can't happen by construction; never misapply indices if it does
        segments[:] = before
        log("  ! pauses skipped: they would change the word list")
        return words, sum(s.src_end - s.src_start for s in segments)
    for i, w in enumerate(words):
        retimed[i].emphasis = w.emphasis
    handoff.save_words(video_id, retimed)  # graphic-check should see the final timing
    if added:
        log("• pauses: " + ", ".join(f"+{s:.2f}s after [{i}] {words[i].text}" for i, s in added))
    skipped = len(decisions.pauses) - len(added)
    if skipped:
        log(f"  ! {skipped} pause(s) skipped (no cut after that word, or no silence to restore)")
    return retimed, sum(s.src_end - s.src_start for s in segments)


def plan(raw: Path, notes: str | None = None, mode: str | None = None, fmt: str | None = None, log=print) -> Path:
    """mode: "api" (Claude API decides), "handoff" (Claude Code decides), "rules" (no AI).

    Defaults to config.yaml `planning_mode`. `fmt` overrides config.yaml `format` for this video.
    """
    cfg = config.load()
    pre = briefs.load(video_id_for(raw))
    size = None
    if pre and pre.landscape:
        land = cfg["output"]["landscape"]
        size = (land["width"], land["height"])
        fmt = fmt or land["format"]
    fmt = fmt or cfg["format"]
    mode = mode or cfg.get("planning_mode", "api")
    if mode not in MODES:
        raise ValueError(f"planning mode must be one of {MODES}, got {mode!r}")
    log(f"• ingest {raw.name}")
    ing = ingest(raw, size)
    briefs.set_status(ing.video_id, "filmed")
    brief = briefs.load(ing.video_id)
    if brief:
        log(f"• paired with brief: {brief.path.name}")

    log("• transcribe")
    silences = deadspace.detect_silences(ing.wav)
    raw_words = deadspace.clamp_to_silences(transcribe(ing.wav), silences)
    segments = deadspace.keep_ranges(raw_words, ing.duration, **cfg["deadspace"])
    jump_times: list[float] = []
    jump_cfg = cfg.get("edit", {}).get("jumps", {})
    if jump_cfg.get("enabled"):
        log("• checking the footage for jumps")
        fps = cfg["output"]["fps"]
        frames = jumps_mod.detect(ing.master)
        jump_times = [f / fps for f in frames]
        segments, notes_found = jumps_mod.apply(segments, frames, silences, raw_words, fps, jump_cfg.get("edge_s", 0.5))
        for line in notes_found:
            log(f"  {line}")
    # Alternate punch-in on every cut so jump cuts read as intentional (off when zooms are placed deliberately).
    if cfg.get("edit", {}).get("alternate_cut_zoom", True):
        for i, s in enumerate(segments):
            s.zoom = 1.0 if i % 2 == 0 else 1.12
    words = remap_words(raw_words, segments)
    kept = sum(s.src_end - s.src_start for s in segments)
    log(f"• deadspace: {ing.duration:.1f}s → {kept:.1f}s across {len(segments)} segments")
    if not words:
        raise RuntimeError("No speech detected; nothing to plan")

    handoff.save_words(ing.video_id, words)
    if mode != "rules":
        gather_visuals(ing.video_id, words, brief, mode=mode, log=log)

    assets = library.load_index()
    decisions = None
    if mode == "handoff":
        decisions = handoff.read_decisions(ing.video_id, words)
        if decisions is None:
            handoff.write_request(ing.video_id, words, assets, brief, notes, fmt)
            raise AwaitingHandoff(
                f"Request written to work/{ing.video_id}/handoff.md. In Claude Code run `/reel-handoff "
                f"{ing.video_id}`, then re-run `reel plan {ing.video_id} --handoff`.")
        log("• using Claude Code's decisions (handoff)")
    elif mode == "api":
        log("• planning edit with Claude")
        try:
            decisions = planner.claude_decisions(words, assets, brief, notes, fmt)
        except claude.ClaudeUnavailable as e:
            log(f"  ! {e}; using rule-based planner")
    if decisions is None:
        decisions = planner.rule_decisions(words, assets, brief)

    if decisions.pauses:
        words, kept = apply_pauses(ing.video_id, segments, raw_words, words, decisions, ing.duration, silences,
                                   jump_times, log=log)

    custom = build_custom_graphics(ing.video_id, words, decisions, kept, mode=mode, log=log)
    edl = planner.to_edl(ing.video_id, f"media/{ing.video_id}.mp4", segments, words, decisions, custom, fmt,
                         cover_title=brief.cover if brief else "", size=size)
    if edl.cutout:  # b-roll with the speaker cut out in front of it: make the cut-out now, so preview is quick
        matte.make(ing.video_id, edl, log)
    path = config.work_dir(ing.video_id) / "edl.json"
    path.write_text(edl.model_dump_json(indent=1))
    gap_at, gap = review.longest_gap([t for t, _ in review.visual_events(edl)], edl.duration)
    log(f"• longest stretch with nothing new on screen (cuts and slow push-in aside): {gap:.1f}s from {gap_at:.1f}s")
    briefs.set_status(ing.video_id, "planned")
    log(f"• {len(edl.graphics)} graphics, {len(edl.broll)} b-roll, {len(edl.popups)} pop-ups, {len(edl.sfx)} sfx, "
        f"{len(edl.zooms)} zooms ({edl.duration:.1f}s) → {path.relative_to(config.ROOT)}")
    return path


CAPTION_FORMAT = "captions-only-v1"


def caption(raw: Path, title: str = "", fmt: str = CAPTION_FORMAT, moves=(), log=print) -> Path:
    """Plan a video that is already edited: subtitles and an optional title card, nothing else.

    The footage is kept whole (one segment: no silence removal, jump detection or punch-ins) and nothing is
    added: no b-roll, pop-ups, graphics, sound effects, cover or cold open. `moves` are (start, end, top) windows where
    captions sit elsewhere, to clear text in the creator's own cards. Word times are source times because
    nothing is cut. The loudness step at render time still applies.
    """
    from .edl import CaptionMove, Segment, Word

    cfg = config.load()["output"]
    log(f"• ingest {raw.name}")
    ing = ingest(raw)
    log("• transcribe")
    words = [Word(text=w.text, start=w.start, end=w.end) for w in transcribe(ing.wav)]
    if not words:
        raise RuntimeError("No speech detected; nothing to caption")
    edl = EDL(video_id=ing.video_id, source=f"media/{ing.video_id}.mp4", format=fmt, fps=cfg["fps"],
              width=cfg["width"], height=cfg["height"], duration=round(ing.duration, 3), hook=title,
              segments=[Segment(src_start=0.0, src_end=ing.duration)], words=words,
              caption_moves=[CaptionMove(start=a, end=b, top=t) for a, b, t in moves])
    handoff.save_words(ing.video_id, words)
    path = config.work_dir(ing.video_id) / "edl.json"
    path.write_text(edl.model_dump_json(indent=1))
    log(f"• {len(words)} words captioned, {'title card' if title else 'no title'} ({edl.duration:.1f}s) → "
        f"{path.relative_to(config.ROOT)}")
    return path


def load_edl(video_id: str) -> EDL:
    path = config.WORK / video_id / "edl.json"
    if not path.exists():
        raise FileNotFoundError(f"No plan for '{video_id}'. Run `reel plan` first.")
    return EDL.model_validate_json(path.read_text())  # re-validates hand edits


def render(video_id: str, preview: bool = False, log=print) -> Path:
    edl = load_edl(video_id)
    wd = config.work_dir(video_id)
    if edl.cutout:  # also covers a plan edited by hand to add a "behind" clip
        matte.make(video_id, edl, log)
    props = wd / "props.json"
    props.write_text(json.dumps({"edl": edl.model_dump(mode="json")}))
    raw_out = wd / ("preview.mp4" if preview else "render.mp4")

    cmd = ["npx", "remotion", "render", "src/index.ts", "Reel", str(raw_out), f"--props={props}",
           "--codec=h264", "--log=error"]
    if preview:
        cmd += [f"--scale={config.load()['output']['preview_scale']}", "--crf=28"]
    else:
        cmd += ["--crf=16", "--audio-bitrate=256k"]
    log(f"• rendering {'preview' if preview else 'final'} with Remotion")
    subprocess.run(cmd, cwd=config.RENDER, check=True)

    if preview:
        review.preview_stamp(video_id).write_text(review.edl_hash(edl))  # which edit this preview shows
        if edl.cover:  # plans made before covers existed render exactly as before
            render_cover(video_id, edl, wd / "cover.jpg", log=log)
        return raw_out

    # Platforms normalise loudness anyway; hitting their target ourselves avoids them squashing it.
    lufs = config.load()["output"]["loudness_lufs"]
    config.OUT.mkdir(exist_ok=True)
    final = config.OUT / f"{video_id}.mp4"
    log(f"• loudness normalise to {lufs} LUFS")
    audio.normalise(raw_out, final, lufs)
    if edl.cover:
        render_cover(video_id, edl, config.OUT / f"{video_id}.cover.jpg", log=log)
    briefs.set_status(video_id, "rendered")
    return final


# Instagram's profile grid shows only the centred 3:4 area of a 9:16 cover.
GRID_RATIO = 3 / 4


def render_cover(video_id: str, edl: EDL, out: Path, log=print) -> tuple[Path, Path]:
    """The cover JPEG, plus a copy cropped to what the profile grid shows (saved in work/ for checking)."""
    if not edl.cover:
        raise ValueError(f"'{video_id}' has no cover in its edit plan")
    wd = config.work_dir(video_id)
    props = wd / "cover-props.json"
    props.write_text(json.dumps({"edl": edl.model_dump(mode="json")}))
    out.parent.mkdir(parents=True, exist_ok=True)
    log(f"• rendering cover → {out.relative_to(config.ROOT)}")
    subprocess.run(["npx", "remotion", "still", "src/index.ts", "Cover", str(out.resolve()), f"--props={props}",
                    "--image-format=jpeg", "--jpeg-quality=95", "--log=error"], cwd=config.RENDER, check=True)
    grid = wd / "cover.grid.jpg"
    # The profile grid shows a centred 3:4 area: a band of a tall frame, or the middle of a wide one.
    size = display_size(out) or (edl.width, edl.height)  # a format may draw its cover in another shape
    w, h = size[0], round(size[0] / GRID_RATIO)
    if h > size[1]:
        w, h = round(size[1] * GRID_RATIO), size[1]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out),
                    "-vf", f"crop={w}:{h}:{(size[0] - w) // 2}:{(size[1] - h) // 2}", "-q:v", "2", str(grid)],
                   check=True)
    return out, grid


def set_cover(video_id: str, title: str | None = None, time: float | None = None,
              raw_time: float | None = None, card_bottom: int | None = None) -> EDL:
    """Change the cover's title or frame in edl.json without re-planning.

    `time` is a second of the edited video; `raw_time` is a second of the raw recording, which also reaches
    pauses the edit cut out. With neither, the current frame is kept.
    """
    if time is not None and raw_time is not None:
        raise ValueError("Use --time or --raw-time, not both")
    edl = load_edl(video_id)
    if raw_time is not None:
        length = float(probe(config.RENDER / "public" / edl.source)["format"]["duration"])
        if not 0 <= raw_time <= length - 1 / edl.fps:
            raise ValueError(f"--raw-time must be between 0 and {length - 1 / edl.fps:.2f}")
    current = edl.cover or planner.cover_from_pick(None, edl.hook, edl.words, edl.duration)
    new_title = title if title is not None else (current.title if current else "")
    if not new_title.strip():
        raise ValueError("The cover needs a title (--title)")
    new_time = time if time is not None else (current.time if current else 1.0)
    data = edl.model_dump(mode="json")
    source_time = raw_time if raw_time is not None else None if time is not None else (
        current.source_time if current else None)
    bottom = card_bottom if card_bottom is not None else (current.card_bottom if current else None)
    data["cover"] = {"title": new_title.replace("\\n", "\n"), "time": new_time, "source_time": source_time,
                     "card_bottom": bottom}
    updated = EDL.model_validate(data)
    (config.WORK / video_id / "edl.json").write_text(updated.model_dump_json(indent=1))
    return updated


def export_schema() -> Path:
    """Write the EDL JSON Schema for TypeScript type generation."""
    path = config.RENDER / "src" / "edl.schema.json"
    path.write_text(json.dumps(EDL.model_json_schema(), indent=1))
    return path
