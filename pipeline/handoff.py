"""Handoff mode: Claude Code (the user's subscription) makes the edit decisions instead of the API.

`reel plan <id> --handoff` writes work/<id>/handoff.md (the exact request API mode would send, plus
schemas and file paths) and stops. In Claude Code, `/reel-handoff <id>` writes the answers back as
JSON; re-running `reel plan <id> --handoff` validates them and continues exactly like API mode.
"""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from . import briefs, config, graphics_agent, ideas, library, planner
from .edl import Word
from .sources import needs as needs_mod


class AwaitingHandoff(RuntimeError):
    """A request file is waiting for Claude Code to answer."""


class HandoffInvalid(RuntimeError):
    """Claude Code's answer doesn't match the schema."""


def _rel(path) -> str:
    """Repo-relative path for messages (absolute if outside the repo)."""
    try:
        return path.relative_to(config.ROOT).as_posix()
    except ValueError:
        return str(path)


def _paths(video_id: str) -> dict:
    wd = config.work_dir(video_id)
    return {"request": wd / "handoff.md", "meta": wd / "handoff.json", "decisions": wd / "decisions.json",
            "needs": wd / "needs.json", "words": wd / "words.json", "fetched": wd / "candidates" / "candidates.json"}


def words_hash(words: list[Word]) -> str:
    return hashlib.sha1(json.dumps([(w.text, w.start) for w in words]).encode()).hexdigest()[:16]


def save_words(video_id: str, words: list[Word]) -> None:
    """Persist the output-timeline words so `graphic-check` can turn word indices into times."""
    _paths(video_id)["words"].write_text(json.dumps([w.model_dump() for w in words]))


def load_words(video_id: str) -> list[Word]:
    return [Word(**w) for w in json.loads(_paths(video_id)["words"].read_text())]


def write_request(video_id: str, words: list[Word], assets: list[library.Asset], brief: briefs.Brief | None,
                  notes: str | None, fmt: str | None = None) -> None:
    p = _paths(video_id)
    visuals_done = p["needs"].exists() or p["fetched"].exists()
    if visuals_done:
        needs_section = "Visuals for this video have already been gathered. Do **not** write needs.json."
    else:
        needs_section = f"""Optional. If the reel would clearly benefit from visuals the library lacks, write
`{_rel(p['needs'])}` as `{{"needs": [...]}}` matching this schema, and **stop there**
(don't write decisions yet): the user re-runs the plan, approves the fetched visuals, and you are called
again with the bigger library. If nothing is needed, skip this and write decisions directly.

Rules:
{needs_mod.SYSTEM}

URLs allowed for screenshots: {', '.join(brief.urls) if brief and brief.urls else '(none)'}

Schema:
```json
{json.dumps(needs_mod.Needs.model_json_schema(), indent=1)}
```"""
    gen = _rel(graphics_agent.GEN_DIR)
    names = (f"`{gen}/{video_id}/<TitleInPascalCase><index in graphics>.tsx`, exporting a const of the same name; "
             f"e.g. title \"AVL rotation\" at graphics[1] → `{graphics_agent.component_name('AVL rotation', 1)}.tsx`.")
    p["request"].write_text(f"""# Reel handoff: {video_id}

You are making the edit decisions for this reel (normally done via the API). Work through the steps,
then tell the user to run `uv run reel plan {video_id} --handoff`.

## Step 1: visuals (optional)
{needs_section}

## Step 2: edit decisions
Write `{_rel(p['decisions'])}`: one JSON object matching the schema below. Follow the
editing rules exactly as the API planner would. Validate with
`uv run python -c "from pipeline import handoff; handoff.check('{video_id}')"`.

### Editing rules
{planner.SYSTEM}

### Request
{planner.build_prompt(words, assets, brief, notes, fmt)}

### Schema (`Decisions`)
```json
{json.dumps(planner.Decisions.model_json_schema(), indent=1)}
```

## Step 3: custom graphics (only if you used template "custom")
For each custom pick, write the component yourself instead of the API agent. File names:
{names}
Rules: {graphics_agent.SYSTEM.split('Workflow:')[0].format(name='<Name>', VIEW_W=1000, VIEW_H=700)}
Shared primitives: `render/src/graphics/primitives.tsx`; style reference: `render/src/graphics/BstGraphic.tsx`.
Check and preview with `uv run reel graphic-check {video_id} <graphic index>`. It runs the sandbox
check and tsc and renders stills at each beat; open the PNGs it prints and fix until they look right.
If you can't get one right, delete the file; it falls back to a text pop-up.
""")
    p["meta"].write_text(json.dumps({"words_hash": words_hash(words)}))


def read_decisions(video_id: str, words: list[Word]) -> planner.Decisions | None:
    """Claude Code's decisions, or None if there are none for the current transcript."""
    p = _paths(video_id)
    if not p["decisions"].exists():
        return None
    meta = json.loads(p["meta"].read_text()) if p["meta"].exists() else {}
    if meta.get("words_hash") != words_hash(words):
        # Word indices would point at different words now; never apply them silently.
        p["decisions"].rename(p["decisions"].with_suffix(".stale.json"))
        return None
    return parse(p["decisions"].read_text())


def parse(text: str) -> planner.Decisions:
    try:
        return planner.Decisions.model_validate_json(text)
    except ValidationError as e:
        lines = [f"  {'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()[:15]]
        raise HandoffInvalid("decisions.json doesn't match the schema:\n" + "\n".join(lines)) from e


def check(video_id: str) -> None:
    """Validate decisions.json and print a summary (for Claude Code to run after writing it)."""
    d = parse(_paths(video_id)["decisions"].read_text())
    words = load_words(video_id)
    bad = [i for i in d.emphasis if not 0 <= i < len(words)]
    print(f"OK: {len(d.graphics)} graphics, {len(d.broll)} b-roll, {len(d.popups)} pop-ups, {len(d.sfx)} sfx"
          + (f"; out-of-range emphasis indices {bad}" if bad else ""))


def custom_components(video_id: str, decisions: planner.Decisions, log=print) -> dict[int, str]:
    """Custom picks whose hand-written component exists and passes the sandbox check and tsc."""
    built = {}
    for idx, pick in enumerate(decisions.graphics):
        if pick.template != "custom":
            continue
        name = graphics_agent.component_name(pick.title or "Graphic", idx)
        path = graphics_agent.GEN_DIR / video_id / f"{name}.tsx"
        problems = graphics_agent.static_check(path.read_text(), name) if path.exists() else ["missing"]
        if not problems:
            graphics_agent.regenerate_registry()
            problems = graphics_agent.typecheck(path)
        if problems:
            log(f"  ! custom graphic {name} not usable ({problems[0][:80]}); using a text pop-up")
        else:
            built[idx] = f"{video_id}/{name}"
    return built


# ---- ideas ----

IDEAS_REQUEST = config.BRIEFS / "_ideas-request.md"
IDEAS_RESPONSE = config.BRIEFS / "_ideas-response.json"


def ideas_handoff(count: int, topic: str | None) -> list[briefs.Brief] | None:
    """First call writes the request; once Claude Code has written the response, turn it into briefs."""
    if IDEAS_RESPONSE.exists():
        try:
            batch = ideas.IdeaBatch.model_validate_json(IDEAS_RESPONSE.read_text())
        except ValidationError as e:
            raise HandoffInvalid(f"{IDEAS_RESPONSE.name} doesn't match the schema: {e.errors()[:3]}") from e
        out = ideas.save_ideas(batch)
        IDEAS_RESPONSE.unlink()
        IDEAS_REQUEST.unlink(missing_ok=True)
        return out
    IDEAS_REQUEST.write_text(f"""# Ideas handoff

{ideas.SYSTEM}

{ideas.build_prompt(count, topic)}

Write `{_rel(IDEAS_RESPONSE)}` matching this schema, then tell the user to run
`uv run reel ideas --handoff` again to turn it into briefs.

```json
{json.dumps(ideas.IdeaBatch.model_json_schema(), indent=1)}
```
""")
    return None
