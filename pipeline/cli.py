"""`reel` command line."""

from __future__ import annotations

import subprocess
from typing import Optional

import typer

from . import briefs, config, ideas as ideas_mod, library, steps
from .sources import candidates as cands
from .ingest import video_id_for

app = typer.Typer(no_args_is_help=True, help="Automatic Reels editor")

VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


def _vid(video: str) -> str:
    """Accept a video id or a path/filename in inbox/."""
    return video if (config.WORK / video / "edl.json").exists() else video_id_for(steps.find_raw(video))


@app.command()
def ideas(count: int = 5, topic: Optional[str] = None):
    """Generate reel concepts as briefs/<id>.brief.md. Film one and save it as inbox/<id>.mp4."""
    for b in ideas_mod.generate(count, topic):
        typer.echo(f"\n▶ {b.id}\n  hook: {b.hook}\n  film as: inbox/{b.id}.mp4")


@app.command("briefs")
def list_briefs():
    """List briefs and where each one is in the pipeline."""
    for b in briefs.all_briefs():
        typer.echo(f"{b.status:9} {b.id:40} {b.hook}")


@app.command()
def index(no_vision: bool = typer.Option(False, help="Skip Claude vision tagging of b-roll")):
    """Scan library/ and (re)build library/index.json."""
    assets = library.build_index(use_vision=not no_vision)
    by_kind = {k: sum(a.kind == k for a in assets) for k in library.KINDS}
    typer.echo(f"Indexed {len(assets)} assets: {by_kind}")


@app.command()
def plan(video: str, notes: Optional[str] = None, no_claude: bool = False):
    """Ingest, transcribe, cut deadspace and write work/<id>/edl.json."""
    try:
        steps.plan(steps.find_raw(video), notes=notes, use_claude=not no_claude)
    except steps.AwaitingApproval as e:
        typer.echo(f"⏸  {e}")
        raise typer.Exit(2)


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
            none: bool = typer.Option(False, "--none"), no_vision: bool = False):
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
    for rel in cands.decide(vid, chosen, use_vision=not no_vision):
        typer.echo(f"✓ library/{rel}")
    typer.echo(f"Rejected {len(pending) - len(chosen)}. Now run: reel plan {vid}")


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
def run(no_claude: bool = False, open_: bool = typer.Option(False, "--open/--no-open")):
    """Plan + preview every video in inbox/ that hasn't been planned yet."""
    for raw in sorted(f for f in config.INBOX.iterdir() if f.suffix.lower() in VIDEO_EXTS):
        vid = video_id_for(raw)
        if (config.WORK / vid / "edl.json").exists():
            continue
        try:
            steps.plan(raw, use_claude=not no_claude)
        except steps.AwaitingApproval as e:
            typer.echo(f"⏸  {vid}: {e}")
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
