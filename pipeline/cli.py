"""`reel` command line."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Optional

import typer

from . import brief_review, briefs, config, handoff, ideas as ideas_mod, library, review as review_mod, steps
from .sources import candidates as cands
from .ingest import video_id_for

app = typer.Typer(no_args_is_help=True, help="Automatic Reels editor")

VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


API = typer.Option(False, "--api", help="Claude API decides (automatic, uses credits)")
HANDOFF = typer.Option(False, "--handoff", help="Claude Code decides (uses your subscription)")
RULES = typer.Option(False, "--rules", "--no-claude", help="No AI: rule-based edit")


def _mode(api: bool, handoff_: bool, rules: bool) -> str:
    """Flag wins over config.yaml `planning_mode`; at most one flag."""
    chosen = [m for m, on in (("api", api), ("handoff", handoff_), ("rules", rules)) if on]
    if len(chosen) > 1:
        typer.echo("Choose one of --api, --handoff, --rules.")
        raise typer.Exit(1)
    return chosen[0] if chosen else config.load().get("planning_mode", "api")


def _plan(raw, notes=None, mode="api", fmt=None) -> bool:
    """Run steps.plan, turning the expected pauses into friendly messages. True if a plan was written."""
    try:
        steps.plan(raw, notes=notes, mode=mode, fmt=fmt)
        return True
    except steps.AwaitingApproval as e:
        typer.echo(f"⏸  {e}")
    except steps.AwaitingHandoff as e:
        typer.echo(f"⏸  {e}")
    except steps.HandoffInvalid as e:
        typer.echo(f"✗ {e}\nFix decisions.json (or ask Claude Code to), then re-run.")
    return False


def _vid(video: str) -> str:
    """Accept a video id or a path/filename in inbox/."""
    return video if (config.WORK / video / "edl.json").exists() else video_id_for(steps.find_raw(video))


@app.command()
def ideas(count: int = 5, topic: Optional[str] = None, api: bool = API, handoff_: bool = HANDOFF):
    """Generate reel concepts as briefs/<id>.brief.md. Film one and save it as inbox/<id>.mp4."""
    mode = _mode(api, handoff_, False)
    if mode == "rules":
        typer.echo("Ideas need --api or --handoff.")
        raise typer.Exit(1)
    if mode == "handoff":
        try:
            made = handoff.ideas_handoff(count, topic)
        except handoff.HandoffInvalid as e:
            typer.echo(f"✗ {e}")
            raise typer.Exit(1)
        if made is None:
            typer.echo(f"⏸  Request written to {handoff._rel(handoff.IDEAS_REQUEST)}. In Claude Code: "
                       "\"answer briefs/_ideas-request.md\", then re-run `reel ideas --handoff`.")
            raise typer.Exit(3)
    else:
        made = ideas_mod.generate(count, topic)
    for b in made:
        typer.echo(f"\n▶ {b.id}\n  hook: {b.hook}\n  film as: inbox/{b.id}.mp4")


@app.command("briefs")
def list_briefs():
    """List briefs and where each one is in the pipeline."""
    for b in briefs.all_briefs():
        mark = ""
        if brief_review.planned_to_film(b):
            mark = (f"[to film: {brief_review.latest(b.id)['verdict']}] " if brief_review.is_current(b)
                    else "[to film: review pending] ")
        typer.echo(f"{b.status:9} {b.id:40} {mark}{b.hook}")
    if config.load().get("review", {}).get("briefs_auto", False):
        for b in brief_review.pending():
            _ask_for_brief_review(b.id)


def _ask_for_brief_review(video_id: str) -> None:
    if not (brief_review.pack_dir(video_id) / "request.json").exists() or _brief_pack_stale(video_id):
        try:
            brief_review.build_pack(video_id, log=typer.echo)
        except review_mod.ReviewError as e:
            typer.echo(f"  ! {video_id}: {e}")
            return
    typer.echo(f"▶ BRIEF REVIEW PENDING for {video_id}: in Claude Code, run the brief-review skill in a fresh "
               f"subagent (/brief-review {video_id}) before it's filmed.")


def _brief_pack_stale(video_id: str) -> bool:
    request = brief_review.pack_dir(video_id) / "request.json"
    b = briefs.load(video_id)
    return bool(b) and json.loads(request.read_text())["brief_hash"] != brief_review.brief_hash(b)


@app.command()
def film(video: str, off: bool = typer.Option(False, "--off", help="No longer planning to film it")):
    """Mark a brief as planned to film: it's reviewed now and again whenever it changes."""
    try:
        b = briefs.set_film(video, not off)
    except (FileNotFoundError, ValueError) as e:
        typer.echo(f"✗ {e}")
        raise typer.Exit(1)
    if off:
        typer.echo(f"{b.id} is no longer marked to film.")
        return
    typer.echo(f"✓ {b.id} is planned to film.")
    if b.status != "idea":
        typer.echo(f"  It's already {b.status}, so no automatic review. Use `reel brief-pack {b.id}` if you want one.")
    elif brief_review.is_current(b):
        typer.echo(f"✓ Review already up to date: {brief_review.report_path(b.id).relative_to(config.ROOT)}")
    elif config.load().get("review", {}).get("briefs_auto", False):
        _ask_for_brief_review(b.id)


@app.command("brief-pack")
def brief_pack(video: str):
    """Manually (re)build a brief review, for any brief."""
    try:
        brief_review.build_pack(video, log=typer.echo)
    except review_mod.ReviewError as e:
        typer.echo(f"✗ {e}")
        raise typer.Exit(1)
    typer.echo(f"▶ BRIEF REVIEW PENDING for {video}: in Claude Code, run the brief-review skill in a fresh "
               f"subagent (/brief-review {video}) before it's filmed.")


@app.command("brief-check")
def brief_check(video: str):
    """Validate the reviewer's work/briefs/<id>/review.json and write reviews/briefs/<id>.md."""
    try:
        r, report = brief_review.check(video)
    except review_mod.ReviewError as e:
        typer.echo(f"✗ {e}")
        raise typer.Exit(1)
    scores = ", ".join(f"{s.name} {s.score}/5" for s in r.sections)
    typer.echo(f"OK: {r.verdict} ({scores}); {len(r.issues)} suggested change(s)\nReport: {report}")


@app.command()
def index(no_vision: bool = typer.Option(False, help="Skip Claude vision tagging of b-roll"),
          api: bool = API, handoff_: bool = HANDOFF, rules: bool = RULES):
    """Scan library/ and (re)build library/index.json. Vision tagging (paid API) runs only in api mode."""
    assets = library.build_index(use_vision=not no_vision and _mode(api, handoff_, rules) == "api")
    by_kind = {k: sum(a.kind == k for a in assets) for k in library.KINDS}
    typer.echo(f"Indexed {len(assets)} assets: {by_kind}")


@app.command()
def plan(video: str, notes: Optional[str] = None, api: bool = API, handoff_: bool = HANDOFF, rules: bool = RULES,
         fmt: Optional[str] = typer.Option(None, "--format", help="Visual format for this video (overrides config.yaml)")):
    """Ingest, transcribe, cut deadspace and write work/<id>/edl.json."""
    if fmt and not (config.RENDER / "src" / "formats" / fmt).is_dir():
        typer.echo(f"Unknown format '{fmt}' (no render/src/formats/{fmt}/).")
        raise typer.Exit(1)
    if not _plan(steps.find_raw(video), notes=notes, mode=_mode(api, handoff_, rules), fmt=fmt):
        raise typer.Exit(3)


def _parse_move(text: str) -> tuple[float, float, float]:
    """'36.2-37.7@0.775' -> (36.2, 37.7, 0.775)"""
    m = re.fullmatch(r"\s*([\d.]+)\s*-\s*([\d.]+)\s*@\s*([\d.]+)\s*", text)
    if not m or float(m[1]) >= float(m[2]) or not 0 <= float(m[3]) <= 0.95:
        raise typer.BadParameter(f"'{text}': use START-END@TOP in seconds and a fraction of the frame height, e.g. 36.2-37.7@0.775")
    return float(m[1]), float(m[2]), float(m[3])


@app.command("caption")
def caption_cmd(video: str, title: str = typer.Option("", "--title", help="Title card for the first seconds; *word* is highlighted"),
                fmt: str = typer.Option(steps.CAPTION_FORMAT, "--format", help="Look to draw the captions in"),
                move: list[str] = typer.Option([], "--move", help="START-END@TOP: captions starting in that window sit at TOP "
                                               "(fraction of the frame height) to clear text in your own cards. Repeatable")):
    """For a video you already edited: add subtitles (and a title card) only. Keeps the footage, cuts and audio as they are."""
    if not (config.RENDER / "src" / "formats" / fmt).is_dir():
        typer.echo(f"Unknown format '{fmt}' (no render/src/formats/{fmt}/).")
        raise typer.Exit(1)
    raw = steps.find_raw(video)
    steps.caption(raw, title, fmt, moves=[_parse_move(m) for m in move])
    typer.echo(f"Next: reel preview {video_id_for(raw)} --no-review, then reel render.")


@app.command("camera")
def camera_cmd(asset: str, at: str = typer.Option("0", "--at", help="Where to start, as seconds or m:ss"),
               length: float = typer.Option(6.0, "--len", help="Seconds to cover"),
               aspect: str = typer.Option("9:16", help="The box it will be shown in: 9:16, 16:9, split, or a number")):
    """Preview the camera for a screen recording: writes work/_camera/<asset>.mp4 (whole screen + what it shows)."""
    from . import camera as cam_mod
    from .ingest import display_size

    path = next((p for p in (Path(asset), config.LIBRARY / asset, config.LIBRARY / "broll" / asset) if p.is_file()), None)
    if not path:
        raise typer.BadParameter(f"{asset} isn't a file or a library clip")
    size = display_size(path)
    mins, _, secs = at.rpartition(":")
    start = float(secs) + (60 * float(mins) if mins else 0)
    shapes = {"9:16": 9 / 16, "16:9": 16 / 9, "split": cam_mod.cfg()["split_aspect"]}
    box = shapes.get(aspect) or float(aspect)
    samples = cam_mod.track(path, start, length)
    print(f"cursor found in {cam_mod.cursor_share(samples):.0%} of {len(samples)} frames")
    cam = cam_mod.camera_for(path, size[0], size[1], start, length, box)
    if not cam:
        print("not treated as a screen recording (no cursor, and little text): no camera")
        return
    out = cam_mod.preview(path, start, length, cam, config.WORK / "_camera" / f"{path.stem}-{aspect.replace(':', 'x')}.mp4", samples)
    print(f"✓ {out}")


@app.command("cutout")
def cutout_cmd(video: str, check: bool = typer.Option(True, "--check/--no-check", help="Also write a sheet of frames on green")):
    """Cut the speaker out for b-roll mode "behind": work/<id>/cutout.webm (plan, preview and render do this too)."""
    from . import matte

    vid = video_id_for(steps.find_raw(video)) if not (config.WORK / video).exists() else video
    path = config.WORK / vid / "edl.json"
    if not path.exists():
        raise typer.BadParameter(f"no plan for {vid}: run `reel plan` first")
    data = json.loads(path.read_text())
    if any(b.get("mode") == "behind" for b in data.get("broll", [])) and not data.get("cutout"):
        data["cutout"] = f"media/{vid}.cutout.webm"  # a hand-added "behind" clip: name the file, without full validation
        path.write_text(json.dumps(data, indent=1))
        print(f"• edl.json now names the cut-out ({data['cutout']})")
    edl = steps.load_edl(vid)
    if not matte.behind_ranges(edl):
        print("no \"behind\" b-roll in this plan, so there is nothing to cut out")
        return
    print(f"✓ {matte.make(vid, edl)}")
    if check:
        print(f"✓ check the edges: {matte.contact_sheet(vid, edl)}")


@app.command("sticker")
def sticker_cmd(image: Path, name: Optional[str] = typer.Option(None, help="Output file name (default: <image>-sticker.png)"),
                border: float = typer.Option(None, help="White border width as a share of the sticker (default 0.035)")):
    """Make a die-cut sticker (white border, soft shadow, background removed) from a logo into library/overlays/."""
    from . import stickers

    if not image.is_file():
        raise typer.BadParameter(f"{image} isn't a file")
    out = config.LIBRARY / "overlays" / (name or stickers.sticker_name(image))
    try:
        stickers.make_sticker(image, out, **({"border": border} if border else {}))
    except ValueError as e:
        raise typer.BadParameter(str(e))
    print(f"✓ {out.relative_to(config.ROOT)}  (use it as a logo sticker: overlays/{out.name})")


@app.command("graphic-check")
def graphic_check(video: str, index: int, times: Optional[list[float]] = typer.Option(None, "--time")):
    """Handoff mode: sandbox-check, typecheck and render stills of Claude Code's custom graphic #index."""
    from . import graphics_agent as ga

    vid = video if (config.WORK / video).exists() else video_id_for(steps.find_raw(video))
    d = handoff.parse((config.WORK / vid / "decisions.json").read_text())
    if not 0 <= index < len(d.graphics) or d.graphics[index].template != "custom":
        typer.echo(f"graphics[{index}] is not a custom graphic in decisions.json")
        raise typer.Exit(1)
    pick = d.graphics[index]
    name = ga.component_name(pick.title or "Graphic", index)
    key, path = f"{vid}/{name}", ga.GEN_DIR / vid / f"{name}.tsx"
    if not path.exists():
        typer.echo(f"Write the component first: {path.relative_to(config.ROOT)} (export const {name})")
        raise typer.Exit(1)
    problems = ga.static_check(path.read_text(), name)
    if not problems:
        ga.regenerate_registry()
        problems = ga.typecheck(path)
    if problems:
        typer.echo("✗ " + "\n✗ ".join(problems))
        raise typer.Exit(1)
    words = handoff.load_words(vid)
    g = steps.planner.graphic_from_pick(pick, words, words[-1].end + 2, component=key)
    if not g:
        typer.echo("Pick's word indices are out of range.")
        raise typer.Exit(1)
    if g.start < steps.planner.HOOK_SECONDS:  # same shift to_edl applies, so stills match the real render
        g = g.model_copy(update={"start": steps.planner.HOOK_SECONDS})
    fps = config.load()["output"]["fps"]
    wanted = times or [g.start + 0.3, *g.spec.beats, *(b + 0.6 for b in g.spec.beats), g.end - 0.3]
    # One still per distinct frame, in time order.
    by_frame = {round(min(max(t, g.start), g.end - 0.05) * fps): t for t in wanted}
    shots = [min(max(by_frame[f], g.start), g.end - 0.05) for f in sorted(by_frame)][:6]
    tmp = config.work_dir(vid) / "graphic-check" / name
    tmp.mkdir(parents=True, exist_ok=True)
    typer.echo(f"✓ sandbox + tsc ok ({g.start:.2f}s–{g.end:.2f}s). Stills:")
    for t, png in zip(shots, ga.render_stills(key, g.spec, g.start, g.end, shots, tmp)):
        typer.echo(f"  t={t:.2f}s  {png}")


@app.command()
def candidates(video: str, open_: bool = typer.Option(True, "--open/--no-open")):
    """Show fetched visuals waiting for approval as a numbered contact sheet."""
    vid = video_id_for(steps.find_raw(video)) if not (config.WORK / video).exists() else video
    for c in cands.pending(vid):
        typer.echo(f"{c.n:3}  {c.kind:10} {c.origin[:50]:50}  {c.purpose}\n     licence: {c.licence}")
    sheet = cands.contact_sheet(vid)
    if not sheet:
        typer.echo("Nothing waiting for approval.")
    elif open_:
        subprocess.run(["open", str(sheet)])


@app.command()
def approve(video: str, numbers: list[int] = typer.Argument(None), all_: bool = typer.Option(False, "--all"),
            none: bool = typer.Option(False, "--none"), no_vision: bool = False,
            api: bool = API, handoff_: bool = HANDOFF, rules: bool = RULES):
    """Approve candidates by number (the rest are rejected and deleted). Then re-run `reel plan`."""
    vid = video if (config.WORK / video).exists() else video_id_for(steps.find_raw(video))
    pending = cands.pending(vid)
    if not pending:
        typer.echo("Nothing waiting for approval.")
        return
    chosen = [c.n for c in pending] if all_ else [] if none else (numbers or [])
    if not (chosen or none):
        typer.echo("Pass candidate numbers, --all, or --none.")
        raise typer.Exit(1)
    mode = _mode(api, handoff_, rules)
    # Vision tagging is a paid API call, so only in api mode. Fetched assets are still identified by their origin.
    for rel in cands.decide(vid, chosen, use_vision=not no_vision and mode == "api"):
        typer.echo(f"✓ library/{rel}")
    typer.echo(f"Rejected {len(pending) - len(chosen)}. Now run: reel plan {vid} --{mode}")


def _auto_review(video_id: str, wanted: Optional[bool] = None) -> None:
    """After a preview: build the review pack and ask for a review. Never fails the preview."""
    if not (config.load().get("review", {}).get("auto", False) if wanted is None else wanted):
        return
    try:
        if review_mod.is_current(video_id):
            typer.echo(f"✓ Review already up to date: work/{video_id}/review.md")
            return
        review_mod.build_pack(video_id, log=typer.echo)
        _ask_for_review(video_id)
    except Exception as e:  # the preview itself succeeded
        typer.echo(f"  ! review pack failed: {e}")


def _ask_for_review(video_id: str) -> None:
    typer.echo(f"▶ REVIEW PENDING for {video_id}: in Claude Code, run the reel-review skill in a fresh subagent "
               f"(/reel-review {video_id}) before the creator watches the preview.")


@app.command()
def preview(video: str, open_: bool = typer.Option(True, "--open/--no-open"),
            review_: Optional[bool] = typer.Option(None, "--review/--no-review",
                                                   help="Override config.yaml `review.auto`")):
    """Fast half-res render for review."""
    vid = _vid(video)
    path = steps.render(vid, preview=True)
    typer.echo(f"Preview: {path}")
    _auto_review(vid, review_)
    if open_:
        subprocess.run(["open", str(path)])


@app.command()
def cover(video: str, title: Optional[str] = typer.Option(None, help="Headline; *word* is highlighted"),
          time: Optional[float] = typer.Option(None, help="Second of the edited video to take the frame from"),
          raw_time: Optional[float] = typer.Option(
              None, help="Second of the raw recording instead, including pauses that were cut"),
          card_bottom: Optional[int] = typer.Option(
              None, help="Move the title card: px above the frame's bottom (270-900; lower number = lower card)"),
          open_: bool = typer.Option(True, "--open/--no-open")):
    """Render the cover image to work/<id>/cover.jpg. Options are saved to edl.json (re-planning replaces them)."""
    vid = _vid(video)
    try:
        edl = steps.set_cover(vid, title, time, raw_time, card_bottom)
    except ValueError as e:
        typer.echo(f"✗ {e}")
        raise typer.Exit(1)
    path, grid = steps.render_cover(vid, edl, config.WORK / vid / "cover.jpg", log=typer.echo)
    typer.echo(f"Cover: {path}\nProfile grid crop: {grid}")
    if open_:
        subprocess.run(["open", str(path)])


@app.command("review-pack")
def review_pack(video: str):
    """Manually (re)build a review: renders the preview first if it's missing or out of date."""
    vid = _vid(video)
    try:
        review_mod.build_pack(vid, log=typer.echo)
    except review_mod.ReviewError:
        steps.render(vid, preview=True, log=typer.echo)
        review_mod.build_pack(vid, log=typer.echo)
    _ask_for_review(vid)


@app.command("review-check")
def review_check(video: str):
    """Validate the reviewer's work/<id>/review.json, write review.md and save its lessons."""
    try:
        r, report = review_mod.check(_vid(video))
    except review_mod.ReviewError as e:
        typer.echo(f"✗ {e}")
        raise typer.Exit(1)
    scores = ", ".join(f"{s.name} {s.score}/5" for s in r.sections)
    typer.echo(f"OK: {r.verdict} ({scores}); {len(r.issues)} suggested fix(es)\nReport: {report}")


@app.command()
def results(video: str, views: Optional[int] = None, reach: Optional[int] = None,
            avg_watch: Optional[float] = typer.Option(None, help="Average watch time, seconds"),
            watched_full: Optional[float] = typer.Option(None, help="% who watched to the end, if shown"),
            likes: Optional[int] = None, comments: Optional[int] = None, saves: Optional[int] = None,
            shares: Optional[int] = None, follows: Optional[int] = None,
            hours: Optional[int] = typer.Option(None, help="Hours since posting when you read the numbers")):
    """Record a post's real Instagram Insights, so later reviews have a baseline."""
    try:
        saved = review_mod.add_results(video, dict(
            views=views, reach=reach, avg_watch_s=avg_watch, watched_full_pct=watched_full, likes=likes,
            comments=comments, saves=saves, shares=shares, follows=follows, hours_since_post=hours))
    except review_mod.ReviewError as e:
        typer.echo(f"✗ {e}")
        raise typer.Exit(1)
    typer.echo(f"Saved for {video}: {saved}")


@app.command()
def render(video: str):
    """Final 1080x1920 render to out/<id>.mp4."""
    typer.echo(f"Done: {steps.render(_vid(video))}")


@app.command()
def run(open_: bool = typer.Option(False, "--open/--no-open"), api: bool = API, handoff_: bool = HANDOFF,
        rules: bool = RULES):
    """Plan + preview every video in inbox/ that hasn't been planned yet (paused ones are listed)."""
    mode = _mode(api, handoff_, rules)
    for raw in sorted(f for f in config.INBOX.iterdir() if f.suffix.lower() in VIDEO_EXTS):
        vid = video_id_for(raw)
        if (config.WORK / vid / "edl.json").exists():
            continue
        typer.echo(f"── {vid}")
        if not _plan(raw, mode=mode):
            continue
        p = steps.render(vid, preview=True)
        _auto_review(vid)
        if open_:
            subprocess.run(["open", str(p)])


@app.command()
def promote(key: str):
    """Copy a generated graphic (e.g. my-video/AvlRotation0) to render/src/graphics/candidates/ for review."""
    src = config.RENDER / "src" / "generated" / f"{key}.tsx"
    if not src.exists():
        typer.echo(f"No generated graphic {key}")
        raise typer.Exit(1)
    dst = config.RENDER / "src" / "graphics" / "candidates" / src.name
    dst.parent.mkdir(exist_ok=True)
    code = src.read_text().replace('from "../index"', 'from "../../generated"')
    dst.write_text("// Promoted from generated/" + key + ". To make it a catalog template: give it a typed spec\n"
                   "// in pipeline/edl.py, add a case in GraphicsLayer, and describe it in planner.SYSTEM.\n" + code)
    typer.echo(f"Copied to {dst.relative_to(config.ROOT)}")


@app.command()
def schema():
    """Regenerate render/src/edl.schema.json (then `npm run types` in render/)."""
    typer.echo(steps.export_schema())


if __name__ == "__main__":
    app()
