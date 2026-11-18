"""Tech/brand logos from the Simple Icons set (bundled offline in render/node_modules/simple-icons)."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .. import config

ICONS = config.RENDER / "node_modules" / "simple-icons"
LICENCE = "Simple Icons (CC0 SVG); brand is a trademark: editorial use, no implied endorsement"


def slugify(title: str) -> str:
    # Mirrors simple-icons' titleToSlug for the common cases.
    t = title.lower().replace("+", "plus").replace(".", "dot").replace("&", "and")
    return re.sub(r"[^a-z0-9]", "", t)


@lru_cache
def _index() -> dict[str, dict]:
    data = json.loads((ICONS / "data" / "simple-icons.json").read_text())
    icons = data if isinstance(data, list) else data["icons"]
    out = {}
    for i in icons:
        slug = i.get("slug") or slugify(i["title"])
        out[slug] = {**i, "slug": slug}
    return out


def resolve(name: str) -> dict | None:
    """Brand name as spoken/written ("Postgres", "Node.js", "AWS") -> icon entry."""
    idx = _index()
    s = slugify(name)
    aliases = {"postgres": "postgresql", "node": "nodedotjs", "nodejs": "nodedotjs", "js": "javascript",
               "ts": "typescript", "k8s": "kubernetes", "aws": "amazonwebservices", "gcp": "googlecloud",
               "react": "react", "vue": "vuedotjs", "golang": "go", "next": "nextdotjs", "nextjs": "nextdotjs"}
    s = aliases.get(s, s)
    if s in idx:
        return idx[s]
    starts = sorted((k for k in idx if k.startswith(s)), key=len)
    return idx[starts[0]] if starts else None


def logo_html(icon: dict) -> str:
    svg = (ICONS / "icons" / f"{icon['slug']}.svg").read_text()
    svg = svg.replace("<svg ", '<svg fill="#FFFFFF" width="560" height="560" ', 1)
    return f"""<html><body style="margin:0;background:transparent">
<div id="card" style="width:800px;height:800px;border-radius:120px;background:#{icon['hex']};
display:flex;align-items:center;justify-content:center">{svg}</div></body></html>"""


def fetch(name: str, out: Path) -> dict | None:
    """Render the logo as a PNG card. Returns the icon entry, or None if the brand isn't in Simple Icons."""
    from .screenshots import render_html  # Playwright is the rasteriser; avoids a native SVG dependency

    icon = resolve(name)
    if not icon:
        return None
    render_html(logo_html(icon), out, selector="#card", width=800, height=800, transparent=True)
    return icon
