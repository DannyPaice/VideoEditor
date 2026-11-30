"""Pre-publish video review: gather what a reviewer needs, check its answer, and remember what it learned.

The review itself is done by a fresh Claude Code subagent following `.claude/skills/reel-review/`; it only
suggests changes. This module builds its inputs (so they're the same every time), validates its output,
and keeps `reviews/` (a log of reviews and real post results, plus lessons fed into later planning).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from . import briefs, config
from .edl import EDL

SECTIONS = ("hook", "retention", "payoff", "follow", "cta", "readability")
CTA_WORDS = {"save", "comment", "follow", "share", "send", "subscribe", "dm", "link"}
CTA_WINDOW = 0.35  # asks are only looked for in the last part of the video
HOOK_FRAME_TIMES = (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0)
# Meta's Reels *ads* guidance (share of the frame kept free of text); organic Reels cover less.
SAFE_TOP, SAFE_BOTTOM, SAFE_SIDE = 0.14, 0.35, 0.06
MIN_RESULTS_FOR_BASELINE = 3
MAX_LESSONS = 30
LESSONS_IN_PROMPT = 8


class ReviewError(RuntimeError):
    pass


# ---- the reviewer's answer ----

class DropOff(BaseModel):
    time: float = Field(ge=0)
    reason: str


class ColdWatch(BaseModel):
    """First impression, written before reading the brief."""

    first_3s_takeaway: str = Field(description="What a stranger thinks this video is about after 3 seconds")
    would_keep_watching: bool
    why: str
    drop_off_risks: list[DropOff]


class Section(BaseModel):
    name: Literal["hook", "retention", "payoff", "follow", "cta", "readability"]
    score: int = Field(ge=1, le=5)
    evidence: str = Field(min_length=20, description="Specific moments (seconds) that justify the score")


class Issue(BaseModel):
    time: float | None = Field(None, ge=0, description="Second in the edited video, or null if not tied to one")
    section: Literal["hook", "retention", "payoff", "follow", "cta", "readability"]
    severity: Literal["high", "medium", "low"]
    problem: str
    fix: str
    edit_change: str = Field("", description="If fixable in the edit: the change in decisions.json terms")
    needs_refilm: bool = False


class WatchPoint(BaseModel):
    time: float = Field(ge=0)
    check: str


class Lesson(BaseModel):
    kind: Literal["edit", "script", "filming"]
    text: str = Field(min_length=10, max_length=240, description="Reusable on future videos, not about this one")


class Review(BaseModel):
    format_name: str = Field(description="The engagement format from the rubric this reel most resembles")
    verdict: Literal["ready", "fix-first", "rework"]
    vs_usual: Literal["below", "about", "above", "unknown"]
    summary: str
    cold_watch: ColdWatch
    sections: list[Section]
    issues: list[Issue]
    watch_points: list[WatchPoint] = Field(max_length=6, description="What only a human watching can judge")
    brief_check: str = Field(description="Did the video deliver what the brief planned? Written after cold watch")
    lessons: list[Lesson] = Field(max_length=3)

    @model_validator(mode="after")
    def _consistent(self) -> Review:
        names = sorted(s.name for s in self.sections)
        if names != sorted(SECTIONS):
            raise ValueError(f"sections must be exactly one each of {', '.join(SECTIONS)}")
        if self.verdict == "ready" and any(i.severity == "high" for i in self.issues):
            raise ValueError("verdict can't be 'ready' while there is a high-severity issue")
        return self


# ---- measurements ----

def edl_hash(edl: EDL) -> str:
    """Identifies the edit that was rendered. The cover is left out: changing it doesn't change the video."""
    data = edl.model_dump(mode="json", exclude={"cover"})
    return hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]


def cut_times(edl: EDL) -> list[float]:
    out, t = [], edl.cold_open.duration if edl.cold_open else 0.0
    if edl.cold_open:
        out.append(round(t, 2))
    for seg in edl.segments[:-1]:
        t += seg.src_end - seg.src_start
        out.append(round(t, 2))
    return out


def visual_events(edl: EDL) -> list[tuple[float, str]]:
    """Deliberate on-screen changes (jump cuts and one-word captions are not counted)."""
    events: list[tuple[float, str]] = []
    speech_from = edl.cold_open.duration if edl.cold_open else 0.0
    if edl.cold_open:
        events.append((speech_from, "cold open ends"))
    if edl.hook:
        events.append((speech_from + 3.0, "hook card leaves"))  # matches theme.hook.seconds
    for b in edl.broll:
        events += [(b.start, f"b-roll in: {b.asset}"), (b.end, "b-roll out")]
    for p in edl.popups:
        events += [(p.start, f"pop-up in: {p.content!r}"), (p.end, "pop-up out")]
    for g in edl.graphics:
        events += [(g.start, f"graphic in: {g.spec.template}"), (g.end, "graphic out")]
        for op in getattr(g.spec, "ops", []):
            events.append((op.at, f"graphic step: {op.op}"))
    for z in edl.zooms:
        events += [(z.start, "zoom in"), (z.end, "zoom out")]
    return sorted((round(t, 2), label) for t, label in events if 0 < t < edl.duration - 0.05)


def longest_gap(times: list[float], duration: float) -> tuple[float, float]:
    """(start, length) of the longest stretch with none of `times` in it."""
    points = [0.0, *sorted(t for t in times if 0 < t < duration), duration]
    start, end = max(zip(points, points[1:]), key=lambda p: p[1] - p[0])
    return round(start, 2), round(end - start, 2)


def _token(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def find_cta(edl: EDL) -> tuple[float | None, list[str]]:
    """When the closing ask starts, and the distinct ask words in it (keyword match, so only a hint)."""
    late = [w for w in edl.words if w.start >= edl.duration * (1 - CTA_WINDOW) and _token(w.text) in CTA_WORDS]
    if not late:
        return None, []
    return round(late[0].start, 2), list(dict.fromkeys(_token(w.text) for w in late))


def metrics(edl: EDL) -> dict:
    words = edl.words
    events = [t for t, _ in visual_events(edl)]
    cuts = cut_times(edl)
    speech = words[-1].end - words[0].start if words else 0
    gaps = [(round(a.end, 2), round(b.start - a.end, 2)) for a, b in zip(words, words[1:]) if b.start - a.end >= 0.5]
    cta_start, asks = find_cta(edl)
    windows = []
    for k in range(int(edl.duration // 10) + 1):
        lo, hi = k * 10, min((k + 1) * 10, edl.duration)
        if hi - lo >= 3:
            n = sum(lo <= w.start < hi for w in words)
            windows.append((f"{lo:.0f}-{hi:.0f}s", round(n / (hi - lo) * 60)))
    return {
        "duration_s": round(edl.duration, 1),
        "cold_open_s": edl.cold_open.duration if edl.cold_open else None,
        "words": len(words),
        "words_per_minute": round(len(words) / speech * 60) if speech > 0 else 0,
        "words_per_minute_by_window": windows,
        "first_word_at_s": round(words[0].start, 2) if words else None,
        "words_in_first_3s": " ".join(w.text for w in words if w.start < 3.0),
        "first_change_after_start_s": min([*events, *cuts], default=None),
        "longest_stretch_without_graphic_broll_popup_or_zoom": longest_gap(events, edl.duration),
        "longest_stretch_without_any_change_including_cuts": longest_gap([*events, *cuts], edl.duration),
        "pauses_over_0.5s": gaps,
        "cta_starts_at_s": cta_start,
        "cta_starts_at_percent": round(cta_start / edl.duration * 100) if cta_start is not None else None,
        "cta_ask_words": asks,
        "seconds_after_last_word": round(edl.duration - words[-1].end, 2) if words else None,
    }


def _overlay_lines(edl: EDL) -> list[str]:
    speech_from = edl.cold_open.duration if edl.cold_open else 0.0
    rows = [(0.0, speech_from + 3.0, f"hook card: {edl.hook!r}")] if edl.hook else []
    if edl.cold_open:
        rows.append((0.0, speech_from, f"cold open before any speech: {edl.cold_open.asset} ({edl.cold_open.fit})"))
    for g in edl.graphics:
        spec = g.spec.model_dump(mode="json")
        rows.append((g.start, g.end, f"graphic ({g.spec.template}): " + json.dumps(spec, ensure_ascii=False)[:600]))
    rows += [(b.start, b.end, f"b-roll ({b.mode}): {b.asset}") for b in edl.broll]
    rows += [(p.start, p.end, f"pop-up ({p.kind}): {p.content!r}") for p in edl.popups]
    rows += [(z.start, z.end, f"zoom x{z.scale}") for z in edl.zooms]
    rows += [(s.start, s.start, f"sound effect: {s.asset}") for s in edl.sfx]
    return [f"- {a:5.1f}–{b:5.1f}s  {text}" for a, b, text in sorted(rows, key=lambda r: (r[0], r[1]))]


# ---- paths and stamps ----

def _dir(video_id: str) -> Path:
    return config.WORK / video_id / "review"


def preview_stamp(video_id: str) -> Path:
    return config.WORK / video_id / "preview.edl-hash"


def _load_edl(video_id: str) -> EDL:
    path = config.WORK / video_id / "edl.json"
    if not path.exists():
        raise ReviewError(f"No plan for '{video_id}'. Run `reel plan` first.")
    return EDL.model_validate_json(path.read_text())


def is_current(video_id: str) -> bool:
    """True when a checked review exists for exactly this edit."""
    return any(e["type"] == "review" and e["video_id"] == video_id and e["edl_hash"] == edl_hash(_load_edl(video_id))
               for e in read_log()) and (config.WORK / video_id / "review.json").exists()


# ---- the pack ----

def _frames(video: Path, times: list[float], width: int, columns: int, out: Path, safe_zone: bool = False) -> None:
    """One contact sheet of frames at `times` (this ffmpeg has no drawtext, so pack.md carries the legend)."""
    tmp = out.parent / f".{out.stem}"
    tmp.mkdir(exist_ok=True)
    guides = (f",drawbox=x=iw*{SAFE_SIDE}:y=ih*{SAFE_TOP}:w=iw*{1 - 2 * SAFE_SIDE}:"
              f"h=ih*{1 - SAFE_TOP - SAFE_BOTTOM}:color=cyan@0.9:t=2") if safe_zone else ""
    for n, t in enumerate(times, 1):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={width}:-2{guides}", str(tmp / f"{n:03d}.png")], check=True)
    rows = -(-len(times) // columns)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "1", "-i", str(tmp / "%03d.png"),
                    "-vf", f"tile={columns}x{rows}:padding=8:color=red", "-frames:v", "1", str(out)], check=True)
    shutil.rmtree(tmp)


def _legend(times: list[float], columns: int) -> str:
    return "\n".join(f"  - row {r // columns + 1}: " + ", ".join(f"{t:.1f}s" for t in times[r:r + columns])
                     for r in range(0, len(times), columns))


def build_pack(video_id: str, log=print) -> Path:
    edl = _load_edl(video_id)
    video = config.WORK / video_id / "preview.mp4"
    stamp = preview_stamp(video_id)
    if not video.exists() or not stamp.exists() or stamp.read_text() != edl_hash(edl):
        raise ReviewError(f"The preview doesn't match the current edit. Run `reel preview {video_id}` first.")
    out = _dir(video_id)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    old = config.WORK / video_id / "review.json"
    if old.exists() and not is_current(video_id):
        old.replace(old.with_name("review.previous.json"))  # an older edit's review must not pass as this one's

    last = max(edl.duration - 0.1, 0)
    hook_times = [min(t, last) for t in HOOK_FRAME_TIMES]
    _frames(video, hook_times, 432, 4, out / "hook-frames.png", safe_zone=True)
    body = [t + 0.5 for t in range(int(edl.duration)) if t + 0.5 <= last]
    sheets = []
    for k in range(0, len(body), 18):
        path = out / f"frames-{k // 18 + 1}.png"
        _frames(video, body[k:k + 18], 270, 6, path)
        sheets.append((path.name, body[k:k + 18]))

    covers = []
    for name in ("cover.jpg", "cover.grid.jpg"):
        src = config.WORK / video_id / name
        if edl.cover and src.exists():
            shutil.copy2(src, out / name)
            covers.append(name)

    m = metrics(edl)
    transcript = " ".join(f"[{i}]{w.text}" for i, w in enumerate(edl.words))
    lines = []
    chunk: list = []
    for i, w in enumerate(edl.words):
        chunk.append((i, w))
        if re.search(r"[.?!]$", w.text) or i == len(edl.words) - 1:
            lines.append(f"- {chunk[0][1].start:5.1f}–{w.end:5.1f}s  " + " ".join(f"[{j}]{x.text}" for j, x in chunk))
            chunk = []
    emphasised = ", ".join(f"[{i}]{w.text}" for i, w in enumerate(edl.words) if w.emphasis)
    (out / "pack.md").write_text(f"""# Review pack: {video_id}

Everything here is what a viewer sees or hears (as text). Read it before brief.md.

## Frames (look at every image)
- hook-frames.png: the first 3 seconds. The cyan box is Meta's safe zone for Reels *ads* (14% top, 35% bottom,
  6% sides); organic Reels cover less, so treat text outside it as something to check, not an automatic fault.
{_legend(hook_times, 4)}
""" + "".join(f"- {name}: one frame per second\n{_legend(times, 6)}\n" for name, times in sheets)
        + (f"- {' and '.join(covers)}: the cover (grid = what the profile grid shows)\n" if covers else
           "- No cover image for this edit.\n")
        + f"""
## Measurements
```json
{json.dumps(m, indent=1)}
```
`cta_ask_words` is a keyword match: read the transcript to confirm what is actually asked.

## What's on screen and when
{chr(10).join(_overlay_lines(edl))}

Jump cuts at (s): {', '.join(f'{t:.1f}' for t in cut_times(edl)) or 'none'}

## Spoken words (captions show these, one at a time; [n] is the word index used by decisions.json)
{chr(10).join(lines) or transcript}

Words shown in the emphasis font: {emphasised or 'none'}
""")
    brief = briefs.load(video_id)
    (out / "brief.md").write_text(
        f"# The creator's brief (read only after the cold watch)\n\n{brief.as_prompt()}\n" if brief
        else "# No brief for this video. In brief_check, say so.\n")
    (out / "history.md").write_text(history(exclude=video_id))
    (out / "preferences.md").write_text(preferences())
    (out / "schema.json").write_text(json.dumps(Review.model_json_schema(), indent=1))
    (out / "request.json").write_text(json.dumps({"video_id": video_id, "edl_hash": edl_hash(edl)}))
    log(f"• review pack → {out.relative_to(config.ROOT)}")
    return out


# ---- log, results and lessons ----

def _log_path() -> Path:
    return config.REVIEWS / "log.jsonl"


def read_log() -> list[dict]:
    path = _log_path()
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def _write_log(entries: list[dict]) -> None:
    config.REVIEWS.mkdir(exist_ok=True)
    _log_path().write_text("".join(json.dumps(e) + "\n" for e in entries))


def latest_results(entries: list[dict]) -> dict[str, dict]:
    """Newest numbers per video; later entries add to or replace earlier ones."""
    out: dict[str, dict] = {}
    for e in entries:
        if e["type"] == "results":
            out.setdefault(e["video_id"], {}).update(e["metrics"])
    return out


def add_results(video_id: str, numbers: dict) -> dict:
    numbers = {k: v for k, v in numbers.items() if v is not None}
    if not numbers:
        raise ReviewError("Give at least one number, e.g. --views 1200 --avg-watch 14.5")
    if any(v < 0 for v in numbers.values()):
        raise ReviewError("Numbers can't be negative")
    _write_log([*read_log(), {"type": "results", "video_id": video_id, "date": dt.date.today().isoformat(),
                              "metrics": numbers}])
    return latest_results(read_log())[video_id]


def history(exclude: str = "") -> str:
    """Real results of earlier posts next to what the reviewer predicted for them."""
    entries = read_log()
    results = {k: v for k, v in latest_results(entries).items() if k != exclude}
    reviews = {e["video_id"]: e for e in entries if e["type"] == "review"}
    head = "# Past results (read after the cold watch)\n\n"
    if len(results) < MIN_RESULTS_FOR_BASELINE:
        head += (f"Only {len(results)} other posted video(s) have results, fewer than {MIN_RESULTS_FOR_BASELINE}: "
                 "there is no baseline, so vs_usual must be \"unknown\".\n\n")
    for video_id, numbers in results.items():
        r = reviews.get(video_id)
        predicted = (f"predicted {r['verdict']} ({r['vs_usual']}); scores "
                     + ", ".join(f"{k} {v}" for k, v in r["scores"].items())) if r else "no review"
        head += f"- {video_id}: {json.dumps(numbers)}; {predicted}\n"
    return head


def _lessons_path() -> Path:
    return config.REVIEWS / "lessons.md"


LESSON_LINE = re.compile(r"^- \[(edit|script|filming)\] (.+) \(from ([\w-]+)\)$")
LESSONS_HEADER = """# Lessons from video reviews

Added automatically by `reel review-check`. [edit] lines are given to the edit planner; [script] and [filming]
lines to the idea writer. Delete or rewrite any line you disagree with: only what's here is used.

"""


def read_lessons() -> list[tuple[str, str, str]]:
    path = _lessons_path()
    if not path.exists():
        return []
    return [m.groups() for line in path.read_text().splitlines() if (m := LESSON_LINE.match(line.strip()))]


def save_lessons(video_id: str, lessons: list[Lesson], replacing: list[str] = ()) -> None:
    """Add this review's lessons. `replacing` is what an earlier review of the same edit added; lessons from
    reviews of other edits stay, so a fixed problem isn't forgotten. Repeats of an existing lesson are dropped."""
    kept = [x for x in read_lessons() if not (x[2] == video_id and x[1] in replacing)]
    seen = {x[1].lower() for x in kept}
    for lesson in lessons:
        text = " ".join(lesson.text.split())
        if text.lower() not in seen:
            kept.append((lesson.kind, text, video_id))
            seen.add(text.lower())
    config.REVIEWS.mkdir(exist_ok=True)
    _lessons_path().write_text(
        LESSONS_HEADER + "".join(f"- [{k}] {t} (from {v})\n" for k, t, v in kept[-MAX_LESSONS:]))


def lessons_for_prompt(*kinds: str) -> str:
    """A prompt section with the newest lessons of these kinds, or "" when there are none."""
    picked = [text for kind, text, _ in read_lessons() if kind in kinds][-LESSONS_IN_PROMPT:]
    if not picked:
        return ""
    return ("\n\nLessons from reviews of earlier videos (guidance only: the editing rules, the brief and revision "
            "notes take priority):\n" + "\n".join(f"- {t}" for t in picked))


def preferences() -> str:
    """Decisions the creator has already made (reviews/preferences.md); reviewers read them after the cold watch."""
    path = config.REVIEWS / "preferences.md"
    return path.read_text() if path.exists() else "# Creator preferences\n\nNone recorded.\n"


# ---- checking the answer ----

def render_markdown(video_id: str, r: Review) -> str:
    scores = "\n".join(f"| {s.name.title()} | {s.score}/5 | {s.evidence.replace('|', '/')} |"
                       for s in sorted(r.sections, key=lambda s: SECTIONS.index(s.name)))
    order = {"high": 0, "medium": 1, "low": 2}
    issues = "\n".join(
        f"{n}. **{i.severity.upper()} · {i.section}"
        + (f" · {i.time:.1f}s" if i.time is not None else "") + f"**: {i.problem}\n   - Fix: {i.fix}"
        + (f"\n   - Edit change: `{i.edit_change}`" if i.edit_change else "")
        + ("\n   - Needs re-filming" if i.needs_refilm else "")
        for n, i in enumerate(sorted(r.issues, key=lambda i: order[i.severity]), 1)) or "None."
    return f"""# Review: {video_id}

**Verdict: {r.verdict}** · compared with your usual: {r.vs_usual} · closest format: {r.format_name}

{r.summary}

This is a judgement from frames, the transcript and measurements, not a view forecast. The reviewer can't hear
your delivery, music or sound effects.

## Cold watch (before reading the brief)
- After 3 seconds: {r.cold_watch.first_3s_takeaway}
- Would keep watching: {"yes" if r.cold_watch.would_keep_watching else "no"}. {r.cold_watch.why}
""" + "".join(f"- Drop-off risk at {d.time:.1f}s: {d.reason}\n" for d in r.cold_watch.drop_off_risks) + f"""
## Scores
| Section | Score | Evidence |
|---|---|---|
{scores}

## Suggested fixes (nothing has been changed)
{issues}

## Check these while watching
""" + ("".join(f"- {w.time:.1f}s: {w.check}\n" for w in r.watch_points) or "- Nothing specific.\n") + f"""
## Against the brief
{r.brief_check}

## Lessons saved for future videos
""" + ("".join(f"- [{x.kind}] {x.text}\n" for x in r.lessons) or "- None.\n")


def check(video_id: str) -> tuple[Review, Path]:
    """Validate work/<id>/review.json, write review.md, and record the review and its lessons."""
    wd = config.WORK / video_id
    request = _dir(video_id) / "request.json"
    if not request.exists():
        raise ReviewError(f"No review pack. Run `reel review-pack {video_id}`.")
    reviewed = json.loads(request.read_text())["edl_hash"]
    if reviewed != edl_hash(_load_edl(video_id)):
        raise ReviewError("The edit changed after the review pack was built. Preview again, then re-review.")
    try:
        review = Review.model_validate_json((wd / "review.json").read_text())
    except FileNotFoundError:
        raise ReviewError(f"Write {wd / 'review.json'} first.") from None
    except ValidationError as e:
        lines = [f"  {'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()[:12]]
        raise ReviewError("review.json doesn't match the schema:\n" + "\n".join(lines)) from None
    if len([v for v in latest_results(read_log()) if v != video_id]) < MIN_RESULTS_FOR_BASELINE:
        if review.vs_usual != "unknown":
            raise ReviewError(f"vs_usual must be \"unknown\": fewer than {MIN_RESULTS_FOR_BASELINE} past results.")
    duration = _load_edl(video_id).duration
    times = [i.time for i in review.issues if i.time is not None] + [w.time for w in review.watch_points]
    if any(t > duration + 0.1 for t in times):
        raise ReviewError(f"A time is past the end of the video ({duration:.1f}s).")
    report = wd / "review.md"
    report.write_text(render_markdown(video_id, review))
    log = read_log()
    same_edit = [e for e in log
                 if e["type"] == "review" and e["video_id"] == video_id and e["edl_hash"] == reviewed]
    entries = [e for e in log if e not in same_edit]
    _write_log([*entries, {"type": "review", "video_id": video_id, "date": dt.date.today().isoformat(),
                           "edl_hash": reviewed, "verdict": review.verdict, "vs_usual": review.vs_usual,
                           "format": review.format_name, "scores": {s.name: s.score for s in review.sections},
                           "lessons": [" ".join(x.text.split()) for x in review.lessons]}])
    save_lessons(video_id, review.lessons, [t for e in same_edit for t in e.get("lessons", [])])
    return review, report
