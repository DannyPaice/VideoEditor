import json

import pytest
from pydantic import ValidationError

from pipeline import config, planner, review
from pipeline.edl import EDL, BRoll, Cover, PopUp, Segment, Word


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    monkeypatch.setattr(config, "REVIEWS", tmp_path / "reviews")


def make_edl(**extra):
    said = "Stop doing this today. " * 7 + "Save this and comment your idea."
    words = [Word(text=t, start=i * 0.5, end=i * 0.5 + 0.4) for i, t in enumerate(said.split())]
    base = dict(video_id="v", source="media/v.mp4", format="notebook-v2", fps=30, width=1080, height=1920,
                duration=20.0, words=words,
                segments=[Segment(src_start=0, src_end=8), Segment(src_start=10, src_end=22)],
                broll=[BRoll(asset="broll/a.mp4", start=4.0, end=6.0)],
                popups=[PopUp(kind="title", content="x", start=15.0, end=16.0)])
    return EDL(**{**base, **extra})


def answer(**extra):
    base = dict(
        format_name="Stop doing X", verdict="fix-first", vs_usual="unknown", summary="ok",
        cold_watch=dict(first_3s_takeaway="a tip", would_keep_watching=True, why="clear", drop_off_risks=[]),
        sections=[dict(name=n, score=3, evidence="At 1.0s the card states the idea.") for n in review.SECTIONS],
        issues=[dict(time=2.0, section="hook", severity="medium", problem="slow", fix="cut")],
        watch_points=[], brief_check="matches",
        lessons=[dict(kind="edit", text="Show the result on screen in the first three seconds.")])
    return {**base, **extra}


def write_edit(edl, video_id="v"):
    wd = config.WORK / video_id
    (wd / "review").mkdir(parents=True, exist_ok=True)
    (wd / "edl.json").write_text(edl.model_dump_json())
    (wd / "review" / "request.json").write_text(json.dumps({"video_id": video_id, "edl_hash": review.edl_hash(edl)}))
    return wd


def test_longest_gap_includes_the_start_and_end():
    assert review.longest_gap([2.0, 3.0], 10.0) == (3.0, 7.0)
    assert review.longest_gap([8.0, 9.0], 10.0) == (0.0, 8.0)
    assert review.longest_gap([], 10.0) == (0.0, 10.0)


def test_metrics_count_changes_cuts_and_find_the_closing_ask():
    m = review.metrics(make_edl())
    assert m["first_change_after_start_s"] == 4.0
    assert m["longest_stretch_without_graphic_broll_popup_or_zoom"] == (6.0, 9.0)
    assert m["longest_stretch_without_any_change_including_cuts"] == (8.0, 7.0)  # the cut at 8s breaks it up
    assert m["cta_ask_words"] == ["save", "comment"] and m["cta_starts_at_s"] == 14.0


def test_cta_word_early_in_the_video_is_not_the_cta():
    words = [Word(text=t, start=i * 1.0, end=i + 0.5) for i, t in enumerate("save time with this one tip now".split())]
    assert review.find_cta(make_edl(words=words)) == (None, [])


def test_cover_change_keeps_the_review_but_an_edit_change_does_not():
    edl = make_edl()
    assert review.edl_hash(edl) == review.edl_hash(make_edl(cover=Cover(title="t", time=1.0)))
    assert review.edl_hash(edl) != review.edl_hash(make_edl(hook="New hook"))


def test_answer_needs_every_section_and_cannot_be_ready_with_a_high_issue():
    review.Review.model_validate(answer())
    with pytest.raises(ValidationError):
        review.Review.model_validate(answer(sections=answer()["sections"][:5]))
    high = [dict(time=None, section="cta", severity="high", problem="p", fix="f")]
    with pytest.raises(ValidationError):
        review.Review.model_validate(answer(verdict="ready", issues=high))


def test_check_writes_report_log_and_lessons_and_rereview_replaces_them():
    wd = write_edit(make_edl())
    (wd / "review.json").write_text(json.dumps(answer()))
    _, report = review.check("v")
    assert "nothing has been changed" in report.read_text()
    assert review.is_current("v") and len(review.read_lessons()) == 1
    second = answer(lessons=[dict(kind="script", text="Say what the viewer gets before any back-story.")])
    (wd / "review.json").write_text(json.dumps(second))
    review.check("v")
    assert [e["type"] for e in review.read_log()] == ["review"]
    assert [x[0] for x in review.read_lessons()] == ["script"]
    # A review of a changed edit adds to what was learned: fixing a problem mustn't erase its lesson.
    wd = write_edit(make_edl(hook="Fixed hook"))
    third = answer(lessons=[dict(kind="edit", text="Label before and after clips so viewers can tell them apart.")])
    (wd / "review.json").write_text(json.dumps(third))
    review.check("v")
    assert [x[0] for x in review.read_lessons()] == ["script", "edit"]
    assert len([e for e in review.read_log() if e["type"] == "review"]) == 2


def test_check_rejects_stale_edit_made_up_baseline_and_bad_time():
    wd = write_edit(make_edl())
    (wd / "review.json").write_text(json.dumps(answer(vs_usual="above")))
    with pytest.raises(review.ReviewError, match="unknown"):
        review.check("v")
    (wd / "review.json").write_text(json.dumps(answer(watch_points=[dict(time=99.0, check="x")])))
    with pytest.raises(review.ReviewError, match="past the end"):
        review.check("v")
    (wd / "edl.json").write_text(make_edl(hook="changed").model_dump_json())
    with pytest.raises(review.ReviewError, match="changed"):
        review.check("v")


def test_results_merge_and_baseline_needs_three_other_videos():
    review.add_results("a", {"views": 10, "saves": None})
    review.add_results("a", {"views": 25, "avg_watch_s": 9.5})
    assert review.latest_results(review.read_log())["a"] == {"views": 25, "avg_watch_s": 9.5}
    assert "no baseline" in review.history()
    review.add_results("b", {"views": 1})
    review.add_results("c", {"views": 1})
    assert "no baseline" not in review.history()
    assert "no baseline" in review.history(exclude="c")
    with pytest.raises(review.ReviewError):
        review.add_results("a", {"views": None})
    with pytest.raises(review.ReviewError):
        review.add_results("a", {"views": -1})


def test_only_edit_lessons_reach_the_planner_and_deleted_lines_stay_gone():
    words = make_edl().words
    assert "Lessons from reviews" not in planner.build_prompt(words, [], None, None)
    review.save_lessons("v", [review.Lesson(kind="edit", text="Put a visual change before second three."),
                              review.Lesson(kind="filming", text="Hold a relaxed smile after the last line.")])
    prompt = planner.build_prompt(words, [], None, None)
    assert "before second three" in prompt and "relaxed smile" not in prompt
    path = config.REVIEWS / "lessons.md"
    path.write_text("\n".join(l for l in path.read_text().splitlines() if "before second three" not in l))
    assert "Lessons from reviews" not in planner.build_prompt(words, [], None, None)


def test_preferences_are_read_from_reviews_and_have_a_safe_default():
    assert "None recorded" in review.preferences()
    config.REVIEWS.mkdir(exist_ok=True)
    (config.REVIEWS / "preferences.md").write_text("- Keep the bridge.\n")
    assert review.preferences() == "- Keep the bridge.\n"


def test_pack_refuses_a_preview_of_an_older_edit():
    wd = write_edit(make_edl())
    (wd / "preview.mp4").write_bytes(b"x")
    review.preview_stamp("v").write_text("someotheredit")
    with pytest.raises(review.ReviewError, match="preview"):
        review.build_pack("v")
