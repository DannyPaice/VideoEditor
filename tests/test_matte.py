import shutil
import subprocess

import numpy as np
import pytest

from pipeline import config, matte, planner
from pipeline.edl import EDL, BRoll, Segment, Word
from pipeline.library import Asset

# --- the mask clean-up ------------------------------------------------------------------------------------------


def person(h=200, w=100):
    m = np.zeros((h, w), np.float32)
    m[40:180, 20:80] = 1.0
    return m


def test_a_gap_wrapped_by_the_person_is_closed():
    pytest.importorskip("cv2")
    m = person()
    m[90:110, 40:60] = 0.0  # a held prop the model left out
    assert matte.fill_holes(m)[100, 50] == 1.0


def test_a_small_gap_that_reaches_the_frame_edge_stays_open():
    """Small enough to be filled by size alone, so only the edge rule keeps it open (a hand on the hip, say)."""
    pytest.importorskip("cv2")
    m = np.ones((200, 100), np.float32)
    m[185:200, 40:55] = 0.0  # a pocket of background running out of the bottom of the frame
    assert m[185:200, 40:55].size < m.size * 0.08
    assert matte.fill_holes(m)[195, 47] == 0.0
    m[90:100, 10:20] = 0.0  # ... while the same size pocket fully inside the person is closed
    assert matte.fill_holes(m)[95, 15] == 1.0


def test_plain_background_is_left_alone():
    pytest.importorskip("cv2")
    assert matte.fill_holes(person())[0, 0] == 0.0


def test_a_big_enclosed_gap_stays_open():
    pytest.importorskip("cv2")
    m = np.zeros((200, 200), np.float32)
    m[10:190, 10:190] = 1.0
    m[40:160, 40:160] = 0.0  # 36% of the frame: not a prop, a real opening
    assert matte.fill_holes(m, max_share=0.08)[100, 100] == 0.0
    assert matte.fill_holes(m, max_share=0.5)[100, 100] == 1.0


def test_refine_gives_a_soft_but_decided_edge_and_damps_flicker():
    pytest.importorskip("cv2")
    edge = {"feather_px": 3, "contrast": 0.25, "steady": 0.0, "fill_holes": 0}
    a = matte.refine(person(), None, edge)
    assert a.dtype == np.float32 and a[100, 50] == 1.0 and a[5, 5] == 0.0
    row = a[100, 10:30]
    assert 0.0 < row[row < 1].max() < 1.0  # there is a ramp, not a hard step
    steady = matte.refine(np.zeros((200, 100), np.float32), a, {**edge, "steady": 0.25})
    assert steady[100, 50] == pytest.approx(0.25)  # a blink to nothing is only part-way there on the next frame


# --- the Apple Vision call path (the init/new/pixel-buffer details only a real call exercises) ----------------------


def test_apple_vision_segmentation_runs_and_returns_a_frame_sized_mask():
    pytest.importorskip("Vision")
    pytest.importorskip("cv2")
    frame = np.full((480, 270, 3), 127, np.uint8)
    mask = matte.Segmenter("fast").mask(frame)
    assert mask.shape == (480, 270) and mask.dtype == np.float32 and 0.0 <= mask.min() and mask.max() <= 1.0


# --- a real green screen ----------------------------------------------------------------------------------------


def green_screen_clip(path):
    """1 s of a green backdrop with a red square in the middle."""
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x00ff00:s=320x240:d=1:r=10",
                    "-vf", "drawbox=x=110:y=70:w=100:h=100:color=red:t=fill", "-pix_fmt", "yuv420p", str(path)],
                   check=True, capture_output=True)


def test_chromakey_removes_the_green_and_keeps_the_subject(tmp_path):
    pytest.importorskip("cv2")
    import cv2
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    src, out = tmp_path / "in.mp4", tmp_path / "out.webm"
    green_screen_clip(src)
    matte._cut_with_chromakey(src, out, {})
    png = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(out), "-frames:v", "1", "-f",
                          "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    assert img.shape[2] == 4
    assert img[120, 160, 3] > 240  # inside the red square: opaque
    assert img[10, 10, 3] < 15  # the green backdrop: transparent


# --- caching ---------------------------------------------------------------------------------------------------


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    monkeypatch.setattr(matte, "publish_to_render", lambda src, rel: rel)
    (tmp_path / "work" / "vid").mkdir(parents=True)
    master = tmp_path / "work" / "vid" / "master.mp4"
    master.write_bytes(b"x")
    return master


def test_the_cutout_is_made_once_per_master_and_settings(sandbox, monkeypatch):
    calls = []

    def fake(master, out, c, log=print, ranges=None):
        calls.append(1)
        out.write_bytes(b"webm")

    monkeypatch.setattr(matte, "_cut_with_vision", fake)
    quiet = lambda *_: None  # noqa: E731
    assert matte.make("vid", sandbox, quiet) == "media/vid.cutout.webm"
    matte.make("vid", sandbox, quiet)
    assert len(calls) == 1
    cfg = config.load()
    monkeypatch.setattr(config, "load", lambda: {**cfg, "cutout": {**cfg["cutout"], "edge": {"feather_px": 9}}})
    matte.make("vid", sandbox, quiet)  # edge settings changed: the old cut-out no longer matches
    assert len(calls) == 2


def test_a_failed_cut_leaves_no_half_written_file(sandbox, monkeypatch):
    def boom(master, out, c, log=print, ranges=None):
        out.write_bytes(b"half")
        raise RuntimeError("ffmpeg died")

    monkeypatch.setattr(matte, "_cut_with_vision", boom)
    with pytest.raises(RuntimeError):
        matte.make("vid", sandbox, lambda *_: None)
    assert not list(sandbox.parent.glob("cutout*"))


def test_an_unknown_method_is_rejected(sandbox, monkeypatch):
    cfg = config.load()
    monkeypatch.setattr(config, "load", lambda: {**cfg, "cutout": {"method": "magic"}})
    with pytest.raises(ValueError, match="method"):
        matte.make("vid", sandbox)


# --- what the planner and the EDL do with "behind" ---------------------------------------------------------------

ASSETS = [Asset(path="broll/rec.mov", kind="broll", tags=[], duration=60, width=1920, height=1080),
          Asset(path="broll/phone.mov", kind="broll", tags=[], duration=60, width=1080, height=1920),
          Asset(path="broll/fetched/screenshot/docs.png", kind="broll", tags=[], width=800, height=600)]


def words(n=40):
    return [Word(text=f"w{i}", start=round(i * 0.4, 3), end=round(i * 0.4 + 0.3, 3)) for i in range(n)]


def edl_with(monkeypatch, picks, fmt="notebook-v3", size=None):
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)
    monkeypatch.setattr(planner.camera_mod, "camera_for", lambda *a, **k: None)
    d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                          broll=[planner.BRollPick(asset=a, from_word=i, to_word=j, mode=m)
                                 for a, i, j, m in picks])
    return planner.to_edl("vid", "media/vid.mp4", [Segment(src_start=0, src_end=16.0)], words(), d, fmt=fmt, size=size)


def test_behind_is_kept_in_a_format_that_draws_it_and_names_the_cutout(monkeypatch):
    edl = edl_with(monkeypatch, [("broll/rec.mov", 2, 7, "behind")])
    assert [b.mode for b in edl.broll] == ["behind"] and edl.cutout == "media/vid.cutout.webm"


def test_a_format_that_cannot_draw_it_gets_split_or_full_instead(monkeypatch):
    edl = edl_with(monkeypatch, [("broll/rec.mov", 2, 7, "behind"), ("broll/phone.mov", 12, 17, "behind")],
                   fmt="clean-bold-v2")
    assert [b.mode for b in edl.broll] == ["split", "full"] and edl.cutout is None


def test_at_most_max_behind_clips_and_the_rest_fall_back(monkeypatch):
    picks = [("broll/rec.mov", 2, 6, "behind"), ("broll/rec.mov", 10, 14, "behind"), ("broll/rec.mov", 18, 22, "behind")]
    modes = [b.mode for b in edl_with(monkeypatch, picks).broll]
    assert modes.count("behind") == config.load()["cutout"]["max_behind"] == 2 and modes[2] == "split"


def test_a_screenshot_is_never_put_behind(monkeypatch):
    edl = edl_with(monkeypatch, [("broll/fetched/screenshot/docs.png", 2, 8, "behind")])
    assert edl.broll[0].mode == "split" and edl.cutout is None


def test_behind_works_in_a_landscape_plan_and_with_a_portrait_clip(monkeypatch):
    edl = edl_with(monkeypatch, [("broll/phone.mov", 2, 7, "behind")], fmt="landscape-v1", size=(1920, 1080))
    assert edl.broll[0].mode == "behind"


def test_plain_plans_have_no_cutout(monkeypatch):
    edl = edl_with(monkeypatch, [("broll/rec.mov", 2, 7, "full")])
    assert edl.cutout is None


def test_the_edl_refuses_behind_without_a_cutout():
    base = dict(video_id="v", source="media/v.mp4", format="notebook-v3", fps=30, width=1080, height=1920,
                duration=10.0, segments=[Segment(src_start=0, src_end=10.0)], words=[])
    clip = BRoll(asset="broll/a.mov", start=1, end=3, mode="behind")
    with pytest.raises(ValueError, match="cutout"):
        EDL(**base, broll=[clip])
    assert EDL(**base, broll=[clip], cutout="media/v.cutout.webm").cutout


def test_a_zoom_never_lands_under_a_behind_clip(monkeypatch):
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)
    monkeypatch.setattr(planner.camera_mod, "camera_for", lambda *a, **k: None)
    d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                          broll=[planner.BRollPick(asset="broll/rec.mov", from_word=2, to_word=8, mode="behind")],
                          zooms=[planner.ZoomPick(from_word=3, to_word=6, scale=1.15)])
    edl = planner.to_edl("vid", "media/vid.mp4", [Segment(src_start=0, src_end=16.0)], words(), d, fmt="notebook-v3")
    assert edl.broll[0].mode == "behind" and edl.zooms == []


# --- only cutting out what is shown ----------------------------------------------------------------------------


def make_edl(segments, clips, cold=None):
    from pipeline.edl import ColdOpen
    dur = round(sum(s.src_end - s.src_start for s in segments) + (cold or 0), 3)
    return EDL(video_id="v", source="media/v.mp4", format="notebook-v3", fps=30, width=1080, height=1920,
               duration=dur, segments=segments, words=[], cutout="media/v.cutout.webm",
               broll=[BRoll(asset="broll/a.mov", start=a, end=b, mode="behind") for a, b in clips],
               cold_open=ColdOpen(asset="broll/a.mov", duration=cold) if cold else None)


def test_source_ranges_follow_the_kept_segments():
    # Output 0-4 is source 1-5; output 4-6 is source 8-10. A clip over output 3-5 spans the cut.
    edl = make_edl([Segment(src_start=1, src_end=5), Segment(src_start=8, src_end=10)], [(3, 5)])
    assert matte.source_ranges(edl, pad=0) == [(4.0, 5.0), (8.0, 9.0)]
    assert matte.source_ranges(edl, pad=0.5) == [(3.5, 5.5), (7.5, 9.5)]


def test_source_ranges_start_after_the_cold_open_and_merge_neighbours():
    edl = make_edl([Segment(src_start=2, src_end=12)], [(2, 4), (4.2, 6)], cold=1.0)
    assert matte.source_ranges(edl, pad=0.15) == [(2.85, 7.15)]  # output 2-6 is source 3-7; the gap is under the padding


def test_no_behind_clips_means_no_ranges():
    edl = make_edl([Segment(src_start=0, src_end=5)], [])
    assert matte.source_ranges(edl) == []


def test_samples_for_the_check_sheet_stay_inside_the_ranges():
    times = matte.sample_times(100.0, 4, [(10.0, 12.0), (50.0, 54.0)])
    assert len(times) == 4 and all(10 <= t < 12 or 50 <= t < 54 for t in times)
    assert matte.sample_times(10.0, 2) == [2.5, 7.5]


def test_frames_outside_the_ranges_are_transparent_and_are_not_segmented(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    import cv2
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    src, out = tmp_path / "in.mp4", tmp_path / "out.webm"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=64x96:d=3:r=10", "-pix_fmt",
                    "yuv420p", str(src)], check=True, capture_output=True)
    segmented = []

    class Everything:
        def __init__(self, quality):
            pass

        def mask(self, frame):
            segmented.append(1)
            return np.ones(frame.shape[:2], np.float32)

    monkeypatch.setattr(matte, "Segmenter", Everything)
    matte._cut_with_vision(src, out, {"edge": {"steady": 0, "feather_px": 0, "fill_holes": 0}}, lambda *_: None,
                           ranges=[(1.0, 2.0)])
    assert len(segmented) == 10  # one second of a 10 fps clip, not three
    alpha = []
    for t in (0.5, 1.5, 2.5):
        png = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-ss", str(t), "-i", str(out), "-frames:v",
                              "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
        alpha.append(int(cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)[48, 32, 3]))
    assert alpha[0] < 10 and alpha[1] > 245 and alpha[2] < 10


def test_different_ranges_are_a_different_cutout(sandbox, monkeypatch):
    calls = []

    def fake(master, out, c, log=print, ranges=None):
        calls.append(ranges)
        out.write_bytes(b"webm")

    monkeypatch.setattr(matte, "_cut_with_vision", fake)
    quiet = lambda *_: None  # noqa: E731
    matte.make("vid", sandbox, quiet, ranges=[(1.0, 2.0)])
    matte.make("vid", sandbox, quiet, ranges=[(1.0, 2.0)])
    matte.make("vid", sandbox, quiet, ranges=[(1.0, 3.0)])
    assert calls == [[(1.0, 2.0)], [(1.0, 3.0)]]


# --- a screen recording behind the speaker is planned for the strip above their head --------------------------------


def camera_box(monkeypatch, mode, size=None):
    seen = []
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)
    monkeypatch.setattr(planner.camera_mod, "camera_for", lambda path, w, h, start, length, box, *a, **k: seen.append(box))
    d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                          broll=[planner.BRollPick(asset="broll/rec.mov", from_word=2, to_word=7, mode=mode)])
    planner.to_edl("vid", "media/vid.mp4", [Segment(src_start=0, src_end=16.0)], words(), d, fmt="notebook-v3", size=size)
    return seen[0]


def test_behind_in_a_portrait_reel_plans_the_camera_for_the_strip_above_the_head(monkeypatch):
    view = config.load()["cutout"]["view"]
    box = camera_box(monkeypatch, "behind")
    assert box == pytest.approx(1080 / (1920 * view))
    assert 1080 / box < 1920 * 0.5  # a strip, well short of the whole frame


def test_behind_in_a_landscape_reel_and_other_modes_use_their_usual_box(monkeypatch):
    assert camera_box(monkeypatch, "behind", size=(1920, 1080)) == pytest.approx(16 / 9)
    assert camera_box(monkeypatch, "full") == pytest.approx(1080 / 1920)
    assert camera_box(monkeypatch, "split") == pytest.approx(config.load()["edit"]["camera"]["split_aspect"])
