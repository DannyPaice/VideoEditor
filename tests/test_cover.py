import pytest
from pydantic import ValidationError

from pipeline import briefs, config, planner, steps
from pipeline.edl import EDL, Cover, Segment, Word


def words():
    return [Word(text=t, start=float(i), end=i + 0.5) for i, t in enumerate("I picked speed over perfection".split())]


def pick(title="Speed beats *perfect*", at_word=2):
    return planner.CoverPick(title=title, at_word=at_word)


def test_cover_frame_is_the_middle_of_the_picked_word():
    cover = planner.cover_from_pick(pick(), "Hook", words(), 5.0)
    assert (cover.title, cover.time) == ("Speed beats *perfect*", 2.25)


def test_brief_title_wins_over_planner():
    assert planner.cover_from_pick(pick(), "Hook", words(), 5.0, "From the *brief*").title == "From the *brief*"


def test_no_pick_falls_back_to_hook_and_emphasised_word():
    ws = words()
    ws[4].emphasis = True
    cover = planner.cover_from_pick(None, "My *hook*", ws, 5.0)
    assert (cover.title, cover.time) == ("My *hook*", 4.25)


def test_bad_word_index_and_blank_title_are_handled():
    assert planner.cover_from_pick(pick(at_word=99), "Hook", words(), 5.0).time == 1.0
    assert planner.cover_from_pick(pick(title="  "), "", words(), 5.0) is None
    assert planner.cover_from_pick(pick(at_word=-1), "Hook", words(), 5.0).time == 1.0


def test_to_edl_adds_cover_and_old_decisions_still_parse():
    old = planner.Decisions.model_validate(
        {"hook": "My *hook*", "emphasis": [], "graphics": [], "broll": [], "popups": [], "sfx": [], "music": ""})
    edl = planner.to_edl("t", "media/t.mp4", [Segment(src_start=0, src_end=5)], words(), old)
    assert edl.cover.title == "My *hook*"


def test_edl_without_cover_is_valid_and_late_frame_is_rejected():
    base = dict(video_id="t", source="media/t.mp4", format="notebook-v2", fps=30, width=1080, height=1920,
                duration=5.0, segments=[], words=[])
    assert EDL(**base).cover is None
    with pytest.raises(ValidationError):
        EDL(**base, cover=Cover(title="x", time=9.0))


def test_brief_cover_line_is_read_kept_and_prompted(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS", tmp_path)
    (tmp_path / "a.brief.md").write_text("---\nid: a\ncover: My *cover*\n---\nbody\n")
    (tmp_path / "b.brief.md").write_text("---\nid: b\n---\nbody\n")
    a, b = briefs.load("a"), briefs.load("b")
    a.save()
    b.save()
    assert briefs.load("a").cover == "My *cover*"
    assert "Cover title (use verbatim): My *cover*" in a.as_prompt()
    assert "cover" not in (tmp_path / "b.brief.md").read_text()


def test_raw_time_reaches_cut_footage_and_time_switches_back(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORK", tmp_path)
    monkeypatch.setattr(steps, "probe", lambda path: {"format": {"duration": "20.0"}})
    edl = EDL(video_id="t", source="media/t.mp4", format="notebook-v2", fps=30, width=1080, height=1920,
              duration=5.0, segments=[], words=[], cover=Cover(title="x", time=2.0))
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "edl.json").write_text(edl.model_dump_json())
    assert steps.set_cover("t", raw_time=18.5).cover.source_time == 18.5
    assert steps.set_cover("t", title="New").cover.source_time == 18.5  # a title change keeps the frame
    assert steps.set_cover("t", time=1.0).cover.source_time is None
    assert steps.set_cover("t", card_bottom=270).cover.card_bottom == 270
    assert steps.set_cover("t", title="Again").cover.card_bottom == 270
    with pytest.raises(ValueError):
        steps.set_cover("t", card_bottom=200)  # would fall outside the profile grid crop
    for bad in ({"raw_time": 25.0}, {"raw_time": -1.0}, {"time": 1.0, "raw_time": 2.0}):
        with pytest.raises(ValueError):
            steps.set_cover("t", **bad)
