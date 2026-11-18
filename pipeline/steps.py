"""End-to-end steps the CLI exposes: plan (raw -> edl.json) and render (edl.json -> mp4)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import briefs, claude, config, deadspace, library, planner
from .sources import candidates, needs as needs_mod
from .edl import EDL
from .ingest import ingest, video_id_for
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


def gather_visuals(video_id: str, words, brief, log=print) -> None:
    """Fetch candidates once per video, then block planning until every candidate is decided."""
    if not (config.WORK / video_id / "candidates" / "candidates.json").exists():
        try:
            wanted = needs_mod.plan_needs(video_id, words, brief)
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
            f"{len(waiting)} fetched visual(s) need review: `reel candidates {video_id}`, "
            f"then `reel approve {video_id} <numbers>` (or `--none`), then re-run `reel plan {video_id}`.")


def build_custom_graphics(video_id: str, words, decisions: planner.Decisions, duration: float,
                          log=print) -> dict[int, str]:
    """Run the graphics agent for each custom pick. Failures become a text pop-up of the card title."""
    from . import graphics_agent

    built: dict[int, str] = {}
    for idx, pick in enumerate(decisions.graphics):
        if pick.template != "custom":
            continue
        provisional = planner.graphic_from_pick(pick, words, duration, component="pending")
        if not provisional:
            continue
        log(f"• graphics agent: {pick.title or pick.description[:40]}")
        key = graphics_agent.build(video_id, idx, pick.description, provisional.spec,
                                   provisional.start, provisional.end, log=log)
        if key:
            built[idx] = key
        elif pick.title:
            decisions.popups.append(planner.PopUpPick(kind="text", content=pick.title, from_word=pick.from_word,
                                                      to_word=pick.to_word, position="top"))
    return built


def plan(raw: Path, notes: str | None = None, use_claude: bool = True, log=print) -> Path:
    cfg = config.load()
    log(f"• ingest {raw.name}")
    ing = ingest(raw)
    briefs.set_status(ing.video_id, "filmed")
    brief = briefs.load(ing.video_id)
    if brief:
        log(f"• paired with brief: {brief.path.name}")

    log("• transcribe")
    raw_words = deadspace.clamp_to_silences(transcribe(ing.wav), deadspace.detect_silences(ing.wav))
    segments = deadspace.keep_ranges(raw_words, ing.duration, **cfg["deadspace"])
    # Alternate punch-in on every cut so jump cuts read as intentional.
    for i, s in enumerate(segments):
        s.zoom = 1.0 if i % 2 == 0 else 1.12
    words = remap_words(raw_words, segments)
    kept = sum(s.src_end - s.src_start for s in segments)
    log(f"• deadspace: {ing.duration:.1f}s → {kept:.1f}s across {len(segments)} segments")
    if not words:
        raise RuntimeError("No speech detected; nothing to plan")

    if use_claude:
        gather_visuals(ing.video_id, words, brief, log=log)

    assets = library.load_index()
    decisions = None
    if use_claude:
        log("• planning edit with Claude")
        try:
            decisions = planner.claude_decisions(words, assets, brief, notes)
        except claude.ClaudeUnavailable as e:
            log(f"  ! {e}; using rule-based planner")
    if decisions is None:
        decisions = planner.rule_decisions(words, assets, brief)

    custom = build_custom_graphics(ing.video_id, words, decisions, kept, log=log)
    edl = planner.to_edl(ing.video_id, f"media/{ing.video_id}.mp4", segments, words, decisions, custom)
    path = config.work_dir(ing.video_id) / "edl.json"
    path.write_text(edl.model_dump_json(indent=1))
    briefs.set_status(ing.video_id, "planned")
    log(f"• {len(edl.broll)} b-roll, {len(edl.popups)} pop-ups, {len(edl.sfx)} sfx → {path.relative_to(config.ROOT)}")
    return path


def load_edl(video_id: str) -> EDL:
    path = config.WORK / video_id / "edl.json"
    if not path.exists():
        raise FileNotFoundError(f"No plan for '{video_id}'. Run `reel plan` first.")
    return EDL.model_validate_json(path.read_text())  # re-validates hand edits


def render(video_id: str, preview: bool = False, log=print) -> Path:
    edl = load_edl(video_id)
    wd = config.work_dir(video_id)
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
        return raw_out

    # Platforms normalise loudness anyway; hitting their target ourselves avoids them squashing it.
    lufs = config.load()["output"]["loudness_lufs"]
    config.OUT.mkdir(exist_ok=True)
    final = config.OUT / f"{video_id}.mp4"
    log(f"• loudness normalise to {lufs} LUFS")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_out), "-c:v", "copy",
                    "-af", f"loudnorm=I={lufs}:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "256k",
                    "-movflags", "+faststart", str(final)], check=True)
    briefs.set_status(video_id, "rendered")
    return final


def export_schema() -> Path:
    """Write the EDL JSON Schema for TypeScript type generation."""
    path = config.RENDER / "src" / "edl.schema.json"
    path.write_text(json.dumps(EDL.model_json_schema(), indent=1))
    return path
