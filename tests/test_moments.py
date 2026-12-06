import json
from pathlib import Path

import pytest

from pipeline import library, moments, planner
from pipeline.edl import Segment, Word
from pipeline.library import Asset
from pipeline.moments import Moment


@pytest.fixture(autouse=True)
def sandbox_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(moments, "MOMENTS", tmp_path / "moments.json")


def covers(spans, duration):
    assert spans[0][0] == 0 and spans[-1][1] == pytest.approx(duration, abs=0.01)
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))  # no gaps, no overlaps


def test_split_follows_screen_changes_and_covers_the_clip():
    spans = moments.split(60.0, [10.0, 25.0, 40.0], min_len=2.0, max_moments=40)
    covers(spans, 60.0)
    assert [a for a, _ in spans][:4] == [0, 10.0, 25.0, 40.0]


def test_split_ignores_changes_too_close_together_or_to_the_ends():
    spans = moments.split(60.0, [0.5, 10.0, 10.8, 59.0], min_len=2.0)
    starts = [a for a, _ in spans]
    assert 10.0 in starts  # 0.5, 10.8 and 59.0 are within 2s of a neighbour or the end, so they don't start a moment
    assert not {0.5, 10.8, 59.0} & set(starts)


def test_split_cuts_a_screen_that_never_changes_into_several_moments():
    spans = moments.split(600.0, [], max_moments=40)
    covers(spans, 600.0)
    assert len(spans) > 5 and max(b - a for a, b in spans) <= 30.1


def test_split_merges_down_when_the_screen_flickers_constantly():
    spans = moments.split(300.0, [i * 2.5 for i in range(1, 119)], min_len=2.0, max_moments=40)
    covers(spans, 300.0)
    assert len(spans) <= 40 * 1.5


def test_clean_text_drops_junk_and_repeats_and_caps_length():
    lines = ["Deadlines", "deadlines", "x", "  Paper  Review ", "···", "Course Week 1 notes " * 30]
    out = moments.clean_text(lines, 60)
    assert out.startswith("Deadlines | Paper Review | Course") and len(out) <= 62 and out.endswith("…")
    assert moments.clean_text(["ok"], 60) == ""  # too short to mean anything


def test_eligible_is_long_video_only():
    from pathlib import Path
    assert moments.eligible(Path("rec.mov"), 600.0)
    assert not moments.eligible(Path("rec.mov"), 8.0)
    assert not moments.eligible(Path("shot.png"), 600.0)


def test_apple_vision_really_reads_text_off_a_frame(tmp_path):
    """Not mocked: an earlier version passed every other test while reading nothing (Vision rejects `{}` options)."""
    pytest.importorskip("Vision")
    appkit = pytest.importorskip("AppKit")
    w, h = 1200, 300
    rep = appkit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(  # noqa: E501
        None, w, h, 8, 4, True, False, appkit.NSDeviceRGBColorSpace, 0, 0)
    appkit.NSGraphicsContext.saveGraphicsState()
    appkit.NSGraphicsContext.setCurrentContext_(appkit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
    appkit.NSColor.whiteColor().set()
    appkit.NSBezierPath.fillRect_(((0, 0), (w, h)))
    appkit.NSString.stringWithString_("Deadlines this week").drawAtPoint_withAttributes_(
        (60, 100), {appkit.NSFontAttributeName: appkit.NSFont.systemFontOfSize_(96),
                    appkit.NSForegroundColorAttributeName: appkit.NSColor.blackColor()})
    appkit.NSGraphicsContext.restoreGraphicsState()
    img = tmp_path / "t.png"
    rep.representationUsingType_properties_(appkit.NSPNGFileType, {}).writeToFile_atomically_(str(img), True)
    assert "deadlines" in " ".join(moments.read_text(img)).lower()


def test_fmt_time():
    assert moments.fmt_time(252) == "4:12" and moments.fmt_time(5.4) == "0:05"


def fake_analyse(monkeypatch, complete=True, calls=None):
    def analyse(path, duration, use_vision=True, log=print):
        if calls is not None:
            calls.append(path)
        return [Moment(start=0, end=duration, description="Notion page", text="Deadlines")], complete
    monkeypatch.setattr(moments, "analyse", analyse)


def test_moments_are_analysed_once_per_file_version(monkeypatch, tmp_path):
    calls = []
    fake_analyse(monkeypatch, calls=calls)
    p = tmp_path / "rec.mov"
    for _ in range(2):
        got = moments.for_asset("broll/rec.mov", p, mtime_ns=1, duration=30.0, log=lambda *_: None)
    assert len(calls) == 1 and got[0].text == "Deadlines"
    moments.for_asset("broll/rec.mov", p, mtime_ns=2, duration=30.0, log=lambda *_: None)  # file changed
    assert len(calls) == 2


def test_incomplete_results_are_retried_next_time(monkeypatch, tmp_path):
    calls = []
    fake_analyse(monkeypatch, complete=False, calls=calls)
    for _ in range(2):
        moments.for_asset("broll/rec.mov", tmp_path / "rec.mov", 1, 30.0, log=lambda *_: None)
    assert len(calls) == 2 and not moments.MOMENTS.exists()


def test_stale_moments_are_not_attached():
    moments.save_all({"broll/rec.mov": {"mtime_ns": 1, "vision": True,
                                         "moments": [Moment(start=0, end=9, description="x").model_dump()]}})
    fresh = Asset(path="broll/rec.mov", kind="broll", tags=[], mtime_ns=1)
    stale = Asset(path="broll/rec.mov", kind="broll", tags=[], mtime_ns=2)
    moments.attach([fresh, stale])
    assert len(fresh.moments) == 1 and stale.moments == []


def test_screen_text_never_goes_into_the_tracked_index():
    a = Asset(path="broll/rec.mov", kind="broll", tags=[], moments=[Moment(start=0, end=9, text="Acme Streaming $9.99")])
    assert "moments" not in a.model_dump() and "Acme" not in json.dumps(a.model_dump())


def test_library_prompt_lists_moments_by_number():
    a = Asset(path="broll/rec.mov", kind="broll", tags=["grok"], duration=300, moments=[
        Moment(start=0, end=31, description="Onboarding survey", text="How did you first hear"),
        Moment(start=252, end=290, description="Notion notes appear", text="Intro to Statistics")])
    out = library.compact_for_prompt([a])
    assert '#1 4:12-4:50 Notion notes appear | on screen: "Intro to Statistics"' in out
    assert "#0 0:00-0:31 Onboarding survey" in out


def test_reel_index_finds_moments_for_long_clips_only(tmp_path, monkeypatch):
    """build_index end to end on a throwaway library: moments go to the sidecar, never into index.json."""
    import shutil
    import subprocess

    from pipeline import config
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    lib = tmp_path / "library"
    (lib / "broll").mkdir(parents=True)
    monkeypatch.setattr(config, "LIBRARY", lib)
    monkeypatch.setattr(library, "INDEX", lib / "index.json")
    monkeypatch.setattr(library, "PROVENANCE", lib / "provenance.json")
    monkeypatch.setattr(library, "publish_to_render", lambda *a, **k: None)
    monkeypatch.setattr(moments, "describe", lambda frames: [f"scene {i}" for i in range(len(frames))])
    monkeypatch.setattr(moments, "MOMENTS", lib / "moments.json")
    for name, secs in (("long.mp4", 14), ("short.mp4", 4)):  # hard cut at the half: red then blue
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=red:s=320x240:d={secs / 2}",
                        "-f", "lavfi", "-i", f"color=blue:s=320x240:d={secs / 2}", "-filter_complex", "concat=n=2:v=1",
                        "-pix_fmt", "yuv420p", str(lib / "broll" / name)], check=True, capture_output=True)

    assets = {a.path: a for a in library.build_index(use_vision=True)}
    assert len(assets["broll/long.mp4"].moments) >= 2 and assets["broll/short.mp4"].moments == []
    assert [m.description for m in assets["broll/long.mp4"].moments][0] == "scene 0"
    assert "moments" not in (lib / "index.json").read_text()  # the tracked index stays free of screen text
    assert len(library.load_index()[0].moments) + len(library.load_index()[1].moments) >= 2  # reloaded from the sidecar


# --- the planner picks a moment ------------------------------------------------------------------------------


def words(n=10):
    return [Word(text=f"w{i}", start=round(i * 0.4, 3), end=round(i * 0.4 + 0.3, 3)) for i in range(n)]


def edl_with(monkeypatch, **pick):
    rec = Asset(path="broll/rec.mov", kind="broll", tags=[], duration=300.0, moments=[
        Moment(start=0, end=31, description="Survey"), Moment(start=252, end=290, description="Notes")])
    monkeypatch.setattr(planner.library, "load_index", lambda: [rec])
    d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                          broll=[planner.BRollPick(asset=rec.path, from_word=1, to_word=5, mode="full", **pick)])
    return planner.to_edl("t", "m", [Segment(src_start=0, src_end=6.0)], words(), d).broll[0]


def test_planner_picks_a_moment_by_number(monkeypatch):
    assert edl_with(monkeypatch, moment=1).src_start == 252.0


def test_an_explicit_time_from_the_brief_beats_the_moment(monkeypatch):
    assert edl_with(monkeypatch, moment=1, src_start=100.0).src_start == 100.0


def test_an_unknown_moment_is_ignored(monkeypatch):
    assert edl_with(monkeypatch, moment=7).src_start == 0.0
    assert edl_with(monkeypatch, moment=-1).src_start == 0.0
    assert edl_with(monkeypatch).src_start == 0.0
