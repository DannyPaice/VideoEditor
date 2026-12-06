import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from pipeline import config, matte, planner
from pipeline.edl import EDL, BRoll, Camera, CameraKey, Segment, Word
from pipeline.ingest import probe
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


# --- which frames, and what the plain render is ---------------------------------------------------------------


def make_edl(clips, segments=None, cold=None, duration=20.0, fps=30):
    from pipeline.edl import ColdOpen
    segments = segments or [Segment(src_start=0, src_end=duration - (cold or 0))]
    return EDL(video_id="v", source="media/v.mp4", format="notebook-v3", fps=fps, width=64, height=96, duration=duration,
               segments=segments, words=[Word(text="hi", start=0.0, end=0.3)], hook="a hook", music=None,
               broll=[BRoll(asset="broll/a.mov", start=a, end=b, mode=m) for a, b, m in clips],
               cutout="media/v.cutout.webm" if any(m == "behind" for *_, m in clips) else None,
               cold_open=ColdOpen(asset="broll/a.mov", duration=cold) if cold else None)


def test_frames_are_the_behind_clips_in_output_time_and_close_ones_are_joined():
    edl = make_edl([(2, 4, "behind"), (4.5, 6, "behind"), (12, 14, "behind"), (8, 9, "full")])
    assert matte.behind_ranges(edl) == [(60, 180), (360, 420)]  # 2-6 s joined (gap 0.5 s), 12-14 s apart, "full" ignored
    assert matte.behind_ranges(make_edl([(2, 4, "full")])) == []


def test_the_plain_render_is_only_the_speaker_on_the_same_timeline():
    edl = make_edl([(5, 8, "behind")], segments=[Segment(src_start=1, src_end=9, zoom=1.12)], cold=1.2, duration=9.2)
    plain = matte.plain_edl(edl)
    assert plain.format == "notebook-v1" and plain.duration == edl.duration and plain.cold_open.duration == 1.2
    assert plain.segments[0].src_start == 1 and plain.segments[0].zoom == 1.0
    assert plain.broll == [] and plain.words == [] and plain.cutout is None and plain.hook == ""
    assert edl.broll and edl.words and edl.cutout  # the plan itself is untouched


# --- a real green screen ----------------------------------------------------------------------------------------


def test_green_screen_is_keyed_out_and_the_subject_kept():
    pytest.importorskip("cv2")
    img = np.zeros((100, 100, 3), np.uint8)
    img[:] = (0, 255, 0)  # a pure green backdrop (BGR)
    img[30:70, 30:70] = (70, 130, 200)  # skin-ish subject
    img[30:70, 70:75] = (60, 215, 90)  # green spilling onto the subject's edge
    cleaned, alpha = matte.key_green(img)
    assert alpha[5, 5] == 0.0 and alpha[50, 50] == 1.0
    assert alpha[50, 72] < 1.0 or cleaned[50, 72, 1] < 215  # spill is either keyed or reduced
    assert cleaned[50, 50].tolist() == [70, 130, 200]  # the subject's own colours are untouched


def test_despill_only_touches_pixels_with_extra_green():
    pytest.importorskip("cv2")
    img = np.full((8, 8, 3), (80, 120, 160), np.uint8)  # no green excess: red above green
    cleaned, _ = matte.key_green(img)
    assert (cleaned == img).all()


# --- the file itself: colours, transparency and timeline survive the encode ---------------------------------------


def fake_remotion(monkeypatch, colour=(40, 120, 220)):
    """Stand in for Remotion: a flat colour frame per requested output frame, as PNGs. Records what was asked."""
    import cv2
    asked = []

    def render(edl, frames, out_dir, props, log=print):
        asked.append(frames)
        out_dir.mkdir(parents=True)
        paths = []
        for n in range(frames[1] - frames[0]):
            img = np.full((edl.height, edl.width, 3), colour, np.uint8)
            path = out_dir / f"element-{n:04d}.png"
            cv2.imwrite(str(path), img)
            paths.append(path)
        return paths

    monkeypatch.setattr(matte, "render_speaker", render)
    return asked


class LeftHalf:
    """Pretends the person fills the left half of the frame."""

    def __init__(self, quality):
        pass

    def mask(self, frame):
        m = np.zeros(frame.shape[:2], np.float32)
        m[:, : frame.shape[1] // 2] = 1.0
        return m


def decoded(webm, t):
    import cv2
    png = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-ss", f"{t:.3f}", "-i", str(webm), "-frames:v", "1",
                          "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)


def frame_alphas(webm):
    """The largest alpha in every frame of the file, in order (decoded frame by frame, no seeking)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(webm), "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-"], capture_output=True, check=True).stdout
    size = 64 * 96 * 4
    return [int(np.frombuffer(raw[i * size:(i + 1) * size], np.uint8).reshape(96, 64, 4)[..., 3].max())
            for i in range(len(raw) // size)]


def test_the_cutout_keeps_remotions_colours_is_transparent_elsewhere_and_lines_up_with_the_video(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    colour = (40, 120, 220)  # BGR: an orange
    asked = fake_remotion(monkeypatch, colour)
    monkeypatch.setattr(matte, "Segmenter", LeftHalf)
    edl = make_edl([(1.0, 2.0, "behind")], duration=3.0, fps=10)
    out = tmp_path / "cut.webm"
    matte._cut(edl, out, {"method": "vision", "edge": {"steady": 0, "feather_px": 0, "fill_holes": 0}}, lambda *_: None)
    assert asked == [(10, 20)]  # only the clip's frames were drawn
    before, inside, after = decoded(out, 0.5), decoded(out, 1.5), decoded(out, 2.5)
    assert before[..., 3].max() < 10 and after[..., 3].max() < 10  # transparent outside the clip: frame n is frame n
    # ... to the frame: at 10 fps the clip is frames 10-19 of 30, nothing before or after
    assert [int(a > 128) for a in frame_alphas(out)] == [0] * 10 + [1] * 10 + [0] * 10
    h, w = inside.shape[:2]
    assert inside[h // 2, w // 4, 3] > 245 and inside[h // 2, 3 * w // 4, 3] < 10  # the person, and not the rest
    assert np.abs(inside[h // 2, w // 4, :3].astype(int) - colour).max() <= 4  # Remotion's colour came through intact


def test_the_file_is_tagged_as_plain_sdr_so_remotion_keeps_its_alpha(tmp_path, monkeypatch):
    """Measured: any HDR transfer tag (HLG) makes Remotion tone-map the file and drop the transparency."""
    pytest.importorskip("cv2")
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    fake_remotion(monkeypatch)
    monkeypatch.setattr(matte, "Segmenter", LeftHalf)
    out = tmp_path / "cut.webm"
    matte._cut(make_edl([(1.0, 2.0, "behind")], duration=3.0, fps=10), out, {"edge": {}}, lambda *_: None)
    stream = next(s for s in probe(out)["streams"] if s["codec_type"] == "video")
    # (plain BT.709 is the default, so the container may leave the transfer and primaries out; what must never appear
    # is an HDR one)
    assert stream.get("color_transfer") in (None, "unknown", "bt709")
    assert stream.get("color_primaries") in (None, "unknown", "bt709")
    assert stream["color_space"] == "bt709" and stream["color_range"] == "tv"
    assert stream["pix_fmt"] == "yuv420p" and stream["tags"]["alpha_mode"] == "1"  # alpha rides alongside as VP9 side data


def test_the_whole_video_length_is_written(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    fake_remotion(monkeypatch)
    monkeypatch.setattr(matte, "Segmenter", LeftHalf)
    out = tmp_path / "cut.webm"
    matte._cut(make_edl([(1.0, 2.0, "behind")], duration=3.0, fps=10), out, {"edge": {}}, lambda *_: None)
    assert abs(float(probe(out)["format"]["duration"]) - 3.0) < 0.15


def test_a_green_screen_cutout_goes_through_the_same_path(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    import cv2

    def render(edl, frames, out_dir, props, log=print):
        out_dir.mkdir(parents=True)
        img = np.zeros((edl.height, edl.width, 3), np.uint8)
        img[:] = (0, 255, 0)
        img[30:70, 20:44] = (70, 130, 200)
        path = out_dir / "element-0000.png"
        cv2.imwrite(str(path), img)
        return [path] * (frames[1] - frames[0])

    monkeypatch.setattr(matte, "render_speaker", render)
    out = tmp_path / "cut.webm"
    matte._cut(make_edl([(0.5, 1.0, "behind")], duration=2.0, fps=10), out, {"method": "chromakey"}, lambda *_: None)
    frame = decoded(out, 0.7)
    assert frame[50, 30, 3] > 245 and frame[5, 5, 3] < 10


def test_remotion_drawing_the_wrong_number_of_frames_is_an_error(tmp_path, monkeypatch):
    def fake_run(cmd, **kw):
        out = Path(cmd[cmd.index("Reel") + 1])
        out.mkdir(parents=True, exist_ok=True)
        for n in range(2):
            (out / f"element-{n}.png").write_bytes(b"x")

    monkeypatch.setattr(matte.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="expected 5"):
        matte.render_speaker(make_edl([]), (0, 5), tmp_path / "r", tmp_path / "p.json")


# --- caching ---------------------------------------------------------------------------------------------------


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    monkeypatch.setattr(matte, "publish_to_render", lambda src, rel: rel)
    (tmp_path / "work" / "v").mkdir(parents=True)
    (tmp_path / "work" / "v" / "master.mp4").write_bytes(b"x")
    calls = []

    def fake(edl, out, c, log=print):
        calls.append(1)
        out.write_bytes(b"webm")

    monkeypatch.setattr(matte, "_cut", fake)
    return calls


def test_the_cutout_is_made_once_per_plan_and_settings(sandbox, monkeypatch):
    edl = make_edl([(2, 4, "behind")])
    assert matte.make("v", edl, lambda *_: None) == "media/v.cutout.webm"
    matte.make("v", edl, lambda *_: None)
    assert len(sandbox) == 1
    matte.make("v", make_edl([(2, 4.5, "behind")]), lambda *_: None)  # the clip was lengthened by hand
    assert len(sandbox) == 2
    cfg = config.load()
    monkeypatch.setattr(config, "load", lambda: {**cfg, "cutout": {**cfg["cutout"], "edge": {"feather_px": 9}}})
    matte.make("v", make_edl([(2, 4.5, "behind")]), lambda *_: None)  # edge settings changed
    assert len(sandbox) == 3


def test_a_moved_cut_in_the_speech_makes_a_new_cutout(sandbox):
    a = make_edl([(2, 4, "behind")], segments=[Segment(src_start=0, src_end=20)])
    b = make_edl([(2, 4, "behind")], segments=[Segment(src_start=0.5, src_end=20)])
    matte.make("v", a, lambda *_: None)
    matte.make("v", b, lambda *_: None)
    assert len(sandbox) == 2


def test_a_new_version_of_the_method_does_not_reuse_an_old_cutout(sandbox, monkeypatch):
    edl = make_edl([(2, 4, "behind")])
    matte.make("v", edl, lambda *_: None)
    monkeypatch.setattr(matte, "VERSION", matte.VERSION + 1)
    matte.make("v", edl, lambda *_: None)
    assert len(sandbox) == 2


def test_a_failed_cut_leaves_no_half_written_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    (tmp_path / "work" / "v").mkdir(parents=True)
    (tmp_path / "work" / "v" / "master.mp4").write_bytes(b"x")

    def boom(edl, out, c, log=print):
        out.write_bytes(b"half")
        raise RuntimeError("ffmpeg died")

    monkeypatch.setattr(matte, "_cut", boom)
    with pytest.raises(RuntimeError):
        matte.make("v", make_edl([(2, 4, "behind")]), lambda *_: None)
    assert not list((tmp_path / "work" / "v").glob("cutout*"))


def test_an_unknown_method_is_rejected(sandbox, monkeypatch):
    cfg = config.load()
    monkeypatch.setattr(config, "load", lambda: {**cfg, "cutout": {"method": "magic"}})
    with pytest.raises(ValueError, match="method"):
        matte.make("v", make_edl([(2, 4, "behind")]))


def test_check_sheet_samples_stay_inside_the_frames_that_have_a_cutout():
    times = matte.sample_times([(300, 330), (600, 660)], 30, 5)
    assert len(times) == 5 and all(10 <= t < 11 or 20 <= t < 22 for t in times)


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


# --- a screen recording behind the speaker is planned for the strip above their head --------------------------------


def behind_follows_cursor(monkeypatch, on=True):
    """config.yaml cutout.camera: whether a "behind" screen recording also gets the cursor-following camera."""
    cfg = config.load()
    monkeypatch.setattr(config, "load", lambda: {**cfg, "cutout": {**cfg["cutout"], "camera": on}})


def camera_box(monkeypatch, mode, size=None, follow=True):
    behind_follows_cursor(monkeypatch, follow)
    seen = []
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)
    monkeypatch.setattr(planner.camera_mod, "camera_for", lambda path, w, h, start, length, box, *a, **k: seen.append(box))
    d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                          broll=[planner.BRollPick(asset="broll/rec.mov", from_word=2, to_word=7, mode=mode)])
    planner.to_edl("vid", "media/vid.mp4", [Segment(src_start=0, src_end=16.0)], words(), d, fmt="notebook-v3", size=size)
    return seen[0] if seen else None


def test_behind_in_a_portrait_reel_plans_the_camera_for_the_strip_above_the_head(monkeypatch):
    view = config.load()["cutout"]["view"]
    box = camera_box(monkeypatch, "behind")
    assert box == pytest.approx(1080 / (1920 * view))
    assert 1080 / box < 1920 * 0.5  # a strip, well short of the whole frame


def test_behind_in_a_landscape_reel_and_other_modes_use_their_usual_box(monkeypatch):
    assert camera_box(monkeypatch, "behind", size=(1920, 1080)) == pytest.approx(16 / 9)
    assert camera_box(monkeypatch, "full") == pytest.approx(1080 / 1920)
    assert camera_box(monkeypatch, "split") == pytest.approx(config.load()["edit"]["camera"]["split_aspect"])


def test_green_screen_and_cursor_follow_never_run_together_by_default(monkeypatch):
    assert config.load()["cutout"]["camera"] is False  # the shipped setting
    assert camera_box(monkeypatch, "behind", follow=False) is None  # the camera was never even asked for
    # ... while the other modes keep their camera
    assert camera_box(monkeypatch, "full", follow=False) == pytest.approx(1080 / 1920)
    assert camera_box(monkeypatch, "split", follow=False) == pytest.approx(config.load()["edit"]["camera"]["split_aspect"])


def test_a_behind_clip_in_the_edl_has_no_camera_unless_the_setting_allows_it(monkeypatch):
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)
    ws = words()
    for follow, expect_camera in ((False, False), (True, True)):
        behind_follows_cursor(monkeypatch, follow)
        monkeypatch.setattr(planner.camera_mod, "camera_for", lambda path, w, h, start, length, box, *a, **k: Camera(
            width=w, height=h, aspect=box, keys=[CameraKey(t=0, x=0.5, y=0.5)]))
        d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                              broll=[planner.BRollPick(asset="broll/rec.mov", from_word=2, to_word=7, mode="behind")])
        edl = planner.to_edl("vid", "media/vid.mp4", [Segment(src_start=0, src_end=16.0)], ws, d, fmt="notebook-v3")
        assert edl.broll[0].mode == "behind" and (edl.broll[0].camera is not None) == expect_camera


def test_a_clip_can_opt_out_of_the_camera(monkeypatch):
    behind_follows_cursor(monkeypatch, True)
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)
    asked = []
    monkeypatch.setattr(planner.camera_mod, "camera_for", lambda *a, **k: asked.append(1) or None)
    for follow in (True, False):
        d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                              broll=[planner.BRollPick(asset="broll/rec.mov", from_word=2, to_word=7, mode="full",
                                                       camera=follow)])
        planner.to_edl("vid", "media/vid.mp4", [Segment(src_start=0, src_end=16.0)], words(), d, fmt="notebook-v3")
    assert asked == [1]  # asked once: for the clip that didn't opt out
