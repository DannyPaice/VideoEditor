import json

import pytest
from pydantic import ValidationError

from pipeline import brief_review, briefs, config, review

BRIEF = """---
id: a
hook: Stop asking AI for answers.
cta: Save this prompt.
status: idea
---

## Talking points
- one

## Script

Stop asking AI for answers. It took me [x] minutes and cost twenty dollars.

Save this prompt.

## Shot notes
Record `clip-one.mov` for split mode and use inbox/a.mp4. See [the rules](README.md).
Statement: "Stop *asking* AI"
Edit notes (notebook-v2, ugc-native-v1).
"""


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    for name in ("BRIEFS", "WORK", "REVIEWS", "LIBRARY"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
        (tmp_path / name.lower()).mkdir()
    (config.BRIEFS / "a.brief.md").write_text(BRIEF)


def answer(**extra):
    base = dict(
        format_name="Stop doing X", verdict="fix-first", summary="ok",
        cold_read=dict(takeaway="t", would_keep_watching=True, why="w", weakest_moment="m"),
        sections=[dict(name=n, score=3, evidence="The first line states the idea clearly.")
                  for n in brief_review.SECTIONS],
        issues=[], claims=[dict(claim="cost", status="creator-confirms", note="check")],
        must_say=["Stop asking AI for answers."], before_filming=["Fill [x]"])
    return {**base, **extra}


def test_marking_to_film_changes_one_line_and_nothing_else():
    path = config.BRIEFS / "a.brief.md"
    assert not briefs.load("a").film and brief_review.pending() == []
    briefs.set_film("a")
    assert path.read_text() == BRIEF.replace("status: idea\n", "status: idea\nfilm: true\n")
    assert [b.id for b in brief_review.pending()] == ["a"]
    briefs.set_film("a", False)
    assert path.read_text() == BRIEF


def test_film_marker_survives_status_changes_and_filmed_briefs_stop_being_pending():
    briefs.set_film("a")
    briefs.set_status("a", "filmed")
    assert briefs.load("a").film and brief_review.pending() == []


def test_hash_ignores_status_and_marker_but_not_the_script():
    before = brief_review.brief_hash(briefs.load("a"))
    briefs.set_film("a")
    briefs.set_status("a", "filmed")
    assert brief_review.brief_hash(briefs.load("a")) == before
    path = config.BRIEFS / "a.brief.md"
    path.write_text(path.read_text().replace("Save this prompt.\n\n## Shot", "Save it.\n\n## Shot"))
    assert brief_review.brief_hash(briefs.load("a")) != before


def test_measured_facts():
    (config.LIBRARY / "broll").mkdir()
    f = brief_review.facts(briefs.load("a"), is_ugc=False)
    assert f["script_words"] == 17 and f["estimated_finished_seconds"] == round(17 / 180 * 60)
    assert "assumed" in f["estimate_basis"]
    assert f["hook_field_in_script_opening"] and f["cta_field_in_script"]
    assert f["unfilled_placeholders"] == {"in_script": ["[x]"], "elsewhere": []}
    assert f["lines_with_numbers_to_verify"] == ["It took me [x] minutes and cost twenty dollars."]
    assert f["referenced_media"] == [{"file": "clip-one.mov", "in_library": False}]
    assert f["statement_lines"] == [{"line": "Stop *asking* AI", "words_all_in_script": True}]
    assert f["formats_named"] == {"notebook-v2": True, "ugc-native-v1": False}
    assert "ugc" not in f


def test_ugc_facts_flag_length_and_banned_phrases():
    path = config.BRIEFS / "a.brief.md"
    path.write_text(BRIEF.replace("Save this prompt.\n\n## Shot", "Follow me and comment.\n\n## Shot"))
    ugc = brief_review.facts(briefs.load("a"), is_ugc=True)["ugc"]
    assert ugc["banned_phrases_in_script"] == ["follow me", "comment"] and not ugc["estimate_in_range"]


def test_speaking_rate_comes_from_edited_videos():
    for name, words in (("x", 40), ("y", 50), ("z", 60)):
        (config.WORK / name).mkdir()
        (config.WORK / name / "edl.json").write_text(json.dumps({"duration": 15.0, "words": [{}] * words}))
    assert brief_review.speaking_rate() == (200, 3)


def test_cold_read_script_file_has_only_the_script():
    brief_review.build_pack("a", log=lambda *_: None)
    script = (brief_review.pack_dir("a") / "script.md").read_text()
    assert "Stop asking AI" in script and "Talking points" not in script and "Statement" not in script


def test_brief_pack_gives_preferences_after_the_cold_read():
    (config.REVIEWS / "preferences.md").write_text("- Keep the bridge.\n")
    out = brief_review.build_pack("a", log=lambda *_: None)
    assert "Keep the bridge." in (out / "context.md").read_text()
    assert "Keep the bridge." not in (out / "script.md").read_text()


def test_ready_verdict_is_blocked_by_unsupported_claim_or_high_issue():
    bad_claim = [dict(claim="c", status="unsupported", note="n")]
    high = [dict(section="hook", severity="high", where="w", problem="p", fix="f")]
    for extra in (dict(claims=bad_claim), dict(issues=high)):
        with pytest.raises(ValidationError):
            brief_review.BriefReview.model_validate(answer(verdict="ready-to-film", **extra))
    with pytest.raises(ValidationError):
        brief_review.BriefReview.model_validate(answer(sections=answer()["sections"][:3]))


def test_check_reports_clears_pending_and_rejects_a_changed_brief_without_touching_lessons():
    briefs.set_film("a")
    out = brief_review.build_pack("a", log=lambda *_: None)
    original = (config.BRIEFS / "a.brief.md").read_text()
    (out / "review.json").write_text(json.dumps(answer()))
    _, report = brief_review.check("a")
    assert "brief has not been changed" in report.read_text()
    assert (config.BRIEFS / "a.brief.md").read_text() == original
    assert brief_review.pending() == [] and review.read_lessons() == []
    assert [b.id for b in briefs.all_briefs()] == ["a"]  # the report is not mistaken for a brief
    (config.BRIEFS / "a.brief.md").write_text(original.replace("one", "two"))
    assert [b.id for b in brief_review.pending()] == ["a"]
    with pytest.raises(review.ReviewError, match="changed"):
        brief_review.check("a")


def test_brief_reviews_do_not_count_as_video_reviews_in_history():
    out = brief_review.build_pack("a", log=lambda *_: None)
    (out / "review.json").write_text(json.dumps(answer()))
    brief_review.check("a")
    review.add_results("a", {"views": 5})
    assert "no review" in review.history()
