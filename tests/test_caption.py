from pathlib import Path
from types import SimpleNamespace

from pipeline import config, steps
from pipeline.edl import EDL
from pipeline.transcribe import RawWord


def run_caption(monkeypatch, tmp_path, title="Hello *world*", moves=()):
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    ing = SimpleNamespace(video_id="vid", wav=tmp_path / "a.wav", duration=12.5)
    monkeypatch.setattr(steps, "ingest", lambda raw: ing)
    words = [RawWord("If", 0.0, 0.3), RawWord("you're", 0.34, 0.5), RawWord("a", 4.0, 4.1), RawWord("student.", 9.0, 9.8)]
    monkeypatch.setattr(steps, "transcribe", lambda wav: words)
    path = steps.caption(Path("inbox/vid.mp4"), title, moves=moves, log=lambda *_: None)
    return EDL.model_validate_json(path.read_text())


def test_the_footage_is_kept_whole_with_only_captions_and_a_title(monkeypatch, tmp_path):
    edl = run_caption(monkeypatch, tmp_path)
    assert [(s.src_start, s.src_end, s.zoom) for s in edl.segments] == [(0.0, 12.5, 1.0)]  # no cuts, no punch-in
    assert edl.duration == 12.5 and edl.hook == "Hello *world*" and edl.format == "captions-only-v1"
    assert [(w.text, w.start, w.end) for w in edl.words] == [("If", 0.0, 0.3), ("you're", 0.34, 0.5), ("a", 4.0, 4.1), ("student.", 9.0, 9.8)]
    # nothing else is added: the edit is the creator's own
    assert not (edl.broll or edl.popups or edl.graphics or edl.sfx or edl.zooms or edl.music or edl.cover or edl.cold_open)


def test_a_title_is_optional(monkeypatch, tmp_path):
    assert run_caption(monkeypatch, tmp_path, title="").hook == ""


def test_the_name_fixes_cover_this_creators_bots():
    from pipeline.transcribe import apply_fixes
    fixes = config.load()["transcription"]["fixes"]
    got = apply_fixes([RawWord(t, 0, 0) for t in ("Rollo", "is", "my", "Plano.", "GrofBot")], fixes)
    assert [w.text for w in got] == ["Rolo", "is", "my", "planner.", "Grok Bot"]


def test_caption_moves_are_recorded_and_checked(monkeypatch, tmp_path):
    import pytest
    edl = run_caption(monkeypatch, tmp_path, moves=[(2.0, 4.5, 0.8)])
    assert [(m.start, m.end, m.top) for m in edl.caption_moves] == [(2.0, 4.5, 0.8)]
    with pytest.raises(ValueError):  # past the end of the video
        run_caption(monkeypatch, tmp_path, moves=[(11.0, 13.0, 0.8)])


def test_the_move_option_parses_and_refuses_nonsense():
    import typer
    import pytest
    from pipeline.cli import _parse_move
    assert _parse_move("36.2-37.7@0.775") == (36.2, 37.7, 0.775)
    for bad in ("36.2-37.7", "5-3@0.5", "1-2@1.4", "a-b@c"):
        with pytest.raises(typer.BadParameter):
            _parse_move(bad)
