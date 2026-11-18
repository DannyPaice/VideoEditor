"""Candidate store: fetched visuals wait in work/<id>/candidates/ until the creator approves them."""

from __future__ import annotations

import base64
import html
import json
import re
import shutil
from pathlib import Path

from pydantic import BaseModel

from .. import config, library


class Candidate(BaseModel):
    n: int
    kind: str  # logo | screenshot | generated
    file: str  # filename inside the candidates dir
    source: str
    licence: str
    origin: str  # brand name, URL or prompt
    purpose: str
    full_frame: bool = False  # generated full-screen images become b-roll, the rest overlays
    status: str = "pending"  # pending | approved | rejected


def cand_dir(video_id: str) -> Path:
    d = config.work_dir(video_id) / "candidates"
    d.mkdir(exist_ok=True)
    return d


def load(video_id: str) -> list[Candidate]:
    f = cand_dir(video_id) / "candidates.json"
    return [Candidate(**c) for c in json.loads(f.read_text())] if f.exists() else []


def save(video_id: str, cands: list[Candidate]) -> None:
    (cand_dir(video_id) / "candidates.json").write_text(json.dumps([c.model_dump() for c in cands], indent=1))


def add(video_id: str, kind: str, src: Path, *, source: str, licence: str, origin: str, purpose: str,
        full_frame: bool = False) -> Candidate:
    cands = load(video_id)
    n = max((c.n for c in cands), default=0) + 1
    dst = cand_dir(video_id) / f"{n:02d}-{kind}{src.suffix}"
    shutil.move(src, dst)
    c = Candidate(n=n, kind=kind, file=dst.name, source=source, licence=licence, origin=origin, purpose=purpose,
                  full_frame=full_frame)
    save(video_id, [*cands, c])
    return c


def pending(video_id: str) -> list[Candidate]:
    return [c for c in load(video_id) if c.status == "pending"]


def contact_sheet(video_id: str) -> Path | None:
    """Numbered grid of pending candidates for review."""
    from .screenshots import render_html

    items = pending(video_id)
    if not items:
        return None
    d = cand_dir(video_id)
    cells = "".join(
        f"""<figure><img src="data:image/png;base64,{base64.b64encode((d / c.file).read_bytes()).decode()}">
<figcaption><b>{c.n}</b> {html.escape(c.kind)} &middot; {html.escape(c.origin[:60])}<br>
<span>{html.escape(c.purpose[:90])}</span></figcaption></figure>"""
        for c in items
    )
    cols = min(4, len(items))
    width = cols * 420 + 40
    page = f"""<html><body style="margin:0"><div id="sheet" style="display:grid;grid-template-columns:repeat({cols},400px);
gap:20px;padding:20px;background:#181818;width:{width - 40}px;font-family:Helvetica;color:#eee">
<style>figure{{margin:0}} img{{width:400px;height:400px;object-fit:contain;background:#2a2a2a;border-radius:12px}}
b{{background:#FFE14D;color:#000;padding:2px 10px;border-radius:6px;font-size:22px}}
figcaption{{font-size:16px;margin-top:8px;line-height:1.5}} span{{color:#999}}</style>{cells}</div></body></html>"""
    out = d / "sheet.png"
    render_html(page, out, selector="#sheet", width=width, height=600)
    return out


def decide(video_id: str, approve: list[int], reject_rest: bool = True, use_vision: bool = True) -> list[str]:
    """Move approved candidates into the library (with provenance) and delete the rest. Returns library paths."""
    cands = load(video_id)
    d = cand_dir(video_id)
    prov = json.loads(library.PROVENANCE.read_text()) if library.PROVENANCE.exists() else {}
    added = []
    for c in cands:
        if c.status != "pending":
            continue
        if c.n in approve:
            # Screenshots are only legible in the split card, so they're b-roll (planner forces split mode).
            sub = f"broll/fetched/{c.kind}" if c.full_frame or c.kind == "screenshot" else f"overlays/fetched/{c.kind}"
            dst_dir = config.LIBRARY / sub
            dst_dir.mkdir(parents=True, exist_ok=True)
            slug = re.sub(r"[^a-z0-9]+", "-", c.origin.lower().split("://")[-1])[:40].strip("-") or c.kind
            dst = dst_dir / f"{slug}-{video_id}-{c.n:02d}{Path(c.file).suffix}"
            shutil.move(d / c.file, dst)
            rel = dst.relative_to(config.LIBRARY).as_posix()
            prov[rel] = {"source": c.source, "licence": c.licence, "origin": c.origin, "purpose": c.purpose}
            c.status = "approved"
            added.append(rel)
        elif reject_rest:
            (d / c.file).unlink(missing_ok=True)
            c.status = "rejected"
    library.PROVENANCE.write_text(json.dumps(prov, indent=1))
    save(video_id, cands)
    if added:
        library.build_index(use_vision=use_vision)
    return added
