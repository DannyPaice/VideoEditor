"""`reel` command line."""

from __future__ import annotations

import subprocess
from typing import Optional

import typer

from . import briefs, config, handoff, ideas as ideas_mod, library, steps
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
        typer.echo(f"{b.status:9} {b.id:40} {b.hook}")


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


@app.command()
def preview(video: str, open_: bool = typer.Option(True, "--open/--no-open")):
    """Fast half-res render for review."""
    path = steps.render(_vid(video), preview=True)
    typer.echo(f"Preview: {path}")
    if open_:
        subprocess.run(["open", str(path)])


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
