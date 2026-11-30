"""Pre-filming brief review: gather measurable facts about a script, check the reviewer's answer, report it.

The review itself is done by a fresh Claude Code subagent following `.claude/skills/brief-review/`; it only
suggests changes. Automatic reviews cover only briefs marked as planned to film (`reel film <id>`); any brief
can be reviewed by hand. It reads the video reviewer's lessons but never writes them.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import statistics
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from . import briefs, config, library, review
from .ingest import display_size
from .review import ReviewError

SECTIONS = ("hook", "structure", "payoff", "follow", "cta", "claims", "filmability")
FALLBACK_WPM = 180  # only used until an edited video exists to measure
UGC_SECONDS = (20, 45)  # briefs/ugc/README.md
UGC_BANNED = ("follow me", "follow for", "comment", "like and", "subscribe")
NUMBER_WORDS = ("one two three four five six seven eight nine ten eleven twelve twenty thirty forty fifty sixty "
                "seventy eighty ninety hundred thousand million percent half double").split()
SMALL_NUMBERS = {"one", "two", "three", "four", "five"}  # usually step counts, not factual claims
MEDIA = re.compile(r"[\w<>./-]+\.(?:mov|mp4|m4v|jpe?g|png|webp)\b", re.IGNORECASE)
PLACEHOLDER = re.compile(r"\[[^\[\]\n]{1,60}\](?!\()")  # [x], [mic line]; not markdown links
CHECKBOX = re.compile(r"^(\s*- )\[[ x]\] ", re.MULTILINE)  # a to-do list item, not a blank to fill in


# ---- the reviewer's answer ----

class ColdRead(BaseModel):
    """First impression from the spoken script alone."""

    takeaway: str = Field(description="What a stranger would think the video is about after the first line or two")
    would_keep_watching: bool
    why: str
    weakest_moment: str


class Section(BaseModel):
    name: Literal["hook", "structure", "payoff", "follow", "cta", "claims", "filmability"]
    score: int = Field(ge=1, le=5)
    evidence: str = Field(min_length=20, description="Quote the lines or notes that justify the score")


class Issue(BaseModel):
    section: Literal["hook", "structure", "payoff", "follow", "cta", "claims", "filmability"]
    severity: Literal["high", "medium", "low"]
    where: str = Field(description="The line or part of the brief, quoted")
    problem: str
    fix: str
    rewrite: str = Field("", description="Replacement wording, ready to paste, if the fix is a rewrite")


class Claim(BaseModel):
    claim: str
    status: Literal["sourced", "needs-source", "creator-confirms", "unsupported"]
    note: str = Field(description="The source checked, or what has to be true or confirmed")


class BriefReview(BaseModel):
    format_name: str
    verdict: Literal["ready-to-film", "fix-first", "rework"]
    summary: str
    cold_read: ColdRead
    sections: list[Section]
    issues: list[Issue]
    claims: list[Claim]
    must_say: list[str] = Field(max_length=4, description="Lines that must not be skipped or reworded while filming")
    before_filming: list[str] = Field(max_length=10, description="Checklist: record, build, confirm or fill in")

    @model_validator(mode="after")
    def _consistent(self) -> BriefReview:
        if sorted(s.name for s in self.sections) != sorted(SECTIONS):
            raise ValueError(f"sections must be exactly one each of {', '.join(SECTIONS)}")
        blocking = any(i.severity == "high" for i in self.issues) or any(c.status == "unsupported" for c in self.claims)
        if self.verdict == "ready-to-film" and blocking:
            raise ValueError("verdict can't be 'ready-to-film' with a high-severity issue or an unsupported claim")
        return self


# ---- which briefs ----

def brief_hash(b: briefs.Brief) -> str:
    """Changes when the content changes. Status and the film marker don't count."""
    data = [b.hook, b.cta, b.body, b.cover, b.broll_tags, b.urls]
    return hashlib.sha1(json.dumps(data).encode()).hexdigest()[:16]


def planned_to_film(b: briefs.Brief) -> bool:
    return b.film and b.status == "idea"


def latest(video_id: str) -> dict | None:
    found = [e for e in review.read_log() if e["type"] == "brief-review" and e["video_id"] == video_id]
    return found[-1] if found else None


def is_current(b: briefs.Brief) -> bool:
    entry = latest(b.id)
    return bool(entry and entry["brief_hash"] == brief_hash(b) and report_path(b.id).exists())


def pending() -> list[briefs.Brief]:
    return [b for b in briefs.all_briefs() if planned_to_film(b) and not is_current(b)]


# ---- facts ----

def section(body: str, title: str) -> str:
    m = re.search(rf"^##\s+{re.escape(title)}\s*$(.*?)(?=^##\s|\Z)", body, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else ""


def script_of(b: briefs.Brief) -> str:
    return section(b.body, "Script")


def _norm(text: str) -> str:
    text = text.replace("\\n", " ").replace("\\\"", " ")
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("’", "'")).split())


def speaking_rate() -> tuple[int, int]:
    """(words per minute of finished video, number of edited videos it's based on)."""
    rates = []
    for path in config.WORK.glob("*/edl.json"):
        try:
            data = json.loads(path.read_text())
            if data["duration"] > 5 and data["words"]:
                rates.append(len(data["words"]) / data["duration"] * 60)
        except (json.JSONDecodeError, KeyError):
            continue
    return (round(statistics.median(rates)), len(rates)) if rates else (FALLBACK_WPM, 0)


def referenced_media(body: str) -> list[dict]:
    """Library files the brief names, whether they exist and which way up they are."""
    out, seen = [], set()
    for match in MEDIA.findall(body):
        name = Path(match).name
        if match.startswith(("inbox/", "work/", "out/")) or "<" in match or name in seen or name == "preview.mp4":
            continue
        seen.add(name)
        found = next((p for p in config.LIBRARY.rglob("*") if p.name == name), None)
        entry: dict = {"file": name, "in_library": bool(found)}
        if found and (size := display_size(found)):
            entry["shape"] = f"{size[0]}x{size[1]} " + ("landscape" if size[0] > size[1] else "portrait")
        out.append(entry)
    return out


def facts(b: briefs.Brief, is_ugc: bool) -> dict:
    script = script_of(b)
    words = script.split()
    wpm, basis = speaking_rate()
    sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+|\n+", script) if s.strip()]

    def has_number(s: str) -> bool:
        tokens = set(re.findall(r"[a-z]+", s.lower()))
        return bool(re.search(r"\d|\$|%", s)) or bool(tokens & (set(NUMBER_WORDS) - SMALL_NUMBERS))

    spoken = _norm(script)
    statements = [{"line": m, "words_all_in_script": set(_norm(m).split()) <= set(spoken.split())}
                  for m in re.findall(r'Statement:\s*"((?:\\.|[^"\\])+)"', b.body)]
    formats_dir = config.RENDER / "src" / "formats"
    named = sorted(set(re.findall(r"\b[a-z]+(?:-[a-z]+)*-v\d+\b", b.body)))
    seconds = round(len(words) / wpm * 60) if words else 0
    out = {
        "script_words": len(words),
        "estimated_finished_seconds": seconds,
        "estimate_basis": (f"{wpm} words per minute of finished video, median of {basis} edited video(s)" if basis
                           else f"assumed {wpm} words per minute: no edited video to measure yet"),
        "first_line": sentences[0] if sentences else "",
        "hook_field_in_script_opening": bool(b.hook) and _norm(b.hook) in spoken[: len(_norm(b.hook)) + 40],
        "cta_field_in_script": bool(b.cta) and _norm(b.cta) in spoken,
        "unfilled_placeholders": {"in_script": sorted(set(PLACEHOLDER.findall(script))),
                                  "elsewhere": sorted(set(PLACEHOLDER.findall(CHECKBOX.sub(r"\1", b.body.replace(script, "")))))},
        "lines_with_numbers_to_verify": [s for s in sentences if has_number(s)],
        "source_links_in_brief": sorted(set(re.findall(r"https?://[^\s)\"'>]+[^\s)\"'>.,]", b.body))),
        "referenced_media": referenced_media(b.body),
        "screen_recordings_planned": sum(m["file"].lower().endswith((".mov", ".mp4", ".m4v"))
                                         for m in referenced_media(b.body)),
        "cold_open_clip": next(iter(re.findall(r"Cold open:\s*`([^`]+)`", b.body)), None),
        "statement_lines": statements,
        "formats_named": {name: (formats_dir / name).is_dir() for name in named},
    }
    if is_ugc:
        out["ugc"] = {"seconds_allowed": list(UGC_SECONDS),
                      "estimate_in_range": UGC_SECONDS[0] <= seconds <= UGC_SECONDS[1],
                      "banned_phrases_in_script": [p for p in UGC_BANNED if p in spoken]}
    return out


# ---- the pack ----

def pack_dir(video_id: str) -> Path:
    return config.WORK / "briefs" / video_id


def report_path(video_id: str) -> Path:
    return config.REVIEWS / "briefs" / f"{video_id}.md"


def _load(video_id: str) -> briefs.Brief:
    b = briefs.load(video_id)
    if not b:
        raise ReviewError(f"No brief called '{video_id}'.")
    return b


def build_pack(video_id: str, log=print) -> Path:
    b = _load(video_id)
    script = script_of(b)
    if not script:
        raise ReviewError(f"'{video_id}' has no '## Script' section to review.")
    path = briefs.find(video_id)
    is_ugc = "ugc" in path.parent.name
    out = pack_dir(video_id)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    (out / "script.md").write_text(f"# Spoken script (the cold read)\n\n{script}\n")

    cfg = config.load()
    rules = ""
    ugc_readme = path.parent / "README.md"
    if is_ugc and ugc_readme.exists():
        rules = f"\n## This is a UGC ad: these rules apply on top\n\n{ugc_readme.read_text()}\n"
    assets = [a for a in library.load_index() if a.kind in ("broll", "overlays")]
    lessons = review._lessons_path()
    (out / "context.md").write_text(f"""# Context for {video_id} (read after the cold read)

## Measured facts (from code; the heuristics can miss things, so read the brief too)
```json
{json.dumps(facts(b, is_ugc), indent=1, ensure_ascii=False)}
```

## The full brief
Frontmatter: hook = {b.hook!r}; cta = {b.cta!r}; cover = {b.cover or '(planner chooses)'}

{b.body}
{rules}
## What the editor can do
- Format for new plans: {cfg['format']}
- Per reel: at most {cfg['claude']['max_graphics']} graphics, {cfg['claude']['max_broll']} b-roll and {cfg['claude']['max_popups']} pop-ups; overlays can't overlap (logo stickers excepted)
- Automatic: a cold open (about {cfg.get('edit', {}).get('cold_open_s', 0)}s of the clip the brief names after "Cold open:", before any speech), the same sound effect for each kind of event, punch-ins on cuts in long static stretches, a slow push-in on long takes, and trimming of jumps in the footage
- Captions show 2-3 words with the spoken one highlighted. Code and chip graphics pick out the item being talked about. Prompt or code cards read best at 7 lines of 32 characters or fewer
- Graphics: chips (max 4 rows), toggles (3-6 items), code, flow, stack, array, bst. Pop-ups: title, text, emoji, logo, phone, image, video, and a dimmed statement only where the brief names the line
- B-roll in split mode is a wide card (about 1.8:1): portrait clips need full mode
- The edit cuts silences and filler words. It can't join separate takes or make hook variations by itself

## Library clips and overlays
{library.compact_for_prompt(assets)}

## Channel
{cfg['channel']['persona']}
Audience: {cfg['channel']['audience']}
Tone: {cfg['channel']['tone']}
Avoid: {cfg['channel']['avoid']}

{review.preferences()}
## Lessons from reviews of finished videos
{lessons.read_text() if lessons.exists() else '(none yet)'}

{review.history(exclude=video_id).replace('vs_usual must be "unknown"', "don't compare with past performance")}
""")
    (out / "schema.json").write_text(json.dumps(BriefReview.model_json_schema(), indent=1))
    (out / "request.json").write_text(json.dumps({"video_id": video_id, "brief_hash": brief_hash(b)}))
    log(f"• brief review pack → {out.relative_to(config.ROOT) if out.is_relative_to(config.ROOT) else out}")
    return out


# ---- checking the answer ----

def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def render_markdown(video_id: str, r: BriefReview) -> str:
    order = {"high": 0, "medium": 1, "low": 2}
    scores = "\n".join(f"| {s.name.title()} | {s.score}/5 | {_cell(s.evidence)} |"
                       for s in sorted(r.sections, key=lambda s: SECTIONS.index(s.name)))
    issues = "\n".join(
        f"{n}. **{i.severity.upper()} · {i.section}**: {i.problem}\n   - Where: {i.where}\n   - Fix: {i.fix}"
        + (f"\n   - Suggested wording: “{i.rewrite}”" if i.rewrite else "")
        for n, i in enumerate(sorted(r.issues, key=lambda i: order[i.severity]), 1)) or "None."
    claims = "\n".join(f"| {_cell(c.claim)} | {c.status} | {_cell(c.note)} |" for c in r.claims)
    return f"""# Brief review: {video_id}

**Verdict: {r.verdict}** · closest format: {r.format_name} · reviewed {dt.date.today().isoformat()}

{r.summary}

This judges the script and plan on paper. It can't judge delivery, and it isn't a view forecast.

## Cold read (script only)
- Takeaway: {r.cold_read.takeaway}
- Would keep watching: {"yes" if r.cold_read.would_keep_watching else "no"}. {r.cold_read.why}
- Weakest moment: {r.cold_read.weakest_moment}

## Scores
| Section | Score | Evidence |
|---|---|---|
{scores}

## Suggested changes (the brief has not been changed)
{issues}

## Claims
""" + (f"| Claim | Status | Note |\n|---|---|---|\n{claims}\n" if r.claims else "No factual claims found.\n") + """
## Lines you must not skip
""" + ("".join(f"- “{x}”\n" for x in r.must_say) or "- None.\n") + """
## Before filming
""" + ("".join(f"- [ ] {x}\n" for x in r.before_filming) or "- Nothing.\n")


def check(video_id: str) -> tuple[BriefReview, Path]:
    request = pack_dir(video_id) / "request.json"
    if not request.exists():
        raise ReviewError(f"No review pack. Run `reel brief-pack {video_id}`.")
    reviewed = json.loads(request.read_text())["brief_hash"]
    if reviewed != brief_hash(_load(video_id)):
        raise ReviewError("The brief changed after the review pack was built. Rebuild the pack and re-review.")
    try:
        result = BriefReview.model_validate_json((pack_dir(video_id) / "review.json").read_text())
    except FileNotFoundError:
        raise ReviewError(f"Write {pack_dir(video_id) / 'review.json'} first.") from None
    except ValidationError as e:
        lines = [f"  {'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()[:12]]
        raise ReviewError("review.json doesn't match the schema:\n" + "\n".join(lines)) from None
    report = report_path(video_id)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(video_id, result))
    entries = [e for e in review.read_log() if not (
        e["type"] == "brief-review" and e["video_id"] == video_id and e["brief_hash"] == reviewed)]
    review._write_log([*entries, {
        "type": "brief-review", "video_id": video_id, "date": dt.date.today().isoformat(), "brief_hash": reviewed,
        "verdict": result.verdict, "scores": {s.name: s.score for s in result.sections}}])
    return result, report
