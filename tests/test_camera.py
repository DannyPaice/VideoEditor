import numpy as np
import pytest
from pydantic import ValidationError

from pipeline import camera, planner
from pipeline.camera import Sample, Target
from pipeline.edl import Camera, CameraKey, Segment, Word
from pipeline.library import Asset

S_WIDE = 3024 / 1964  # a Retina laptop screen
B_TALL = 9 / 16  # a 9:16 reel
B_SPLIT = 1.75  # the card above the speaker
C = {**camera.DEFAULTS}


def within(keys, S, B):
    for k in keys:
        w, h = camera.window_size(S, B, k.zoom)
        assert w / 2 - 1e-3 <= k.x <= 1 - w / 2 + 1e-3 or w >= 1  # keys are rounded; the renderer re-clamps
        assert h / 2 - 1e-3 <= k.y <= 1 - h / 2 + 1e-3 or h >= 1


# --- geometry: the same golden numbers as motion.test.ts -----------------------------------------------------


def test_window_and_clamp_match_the_renderer():
    assert camera.window_size(S_WIDE, B_TALL, 1)[0] == pytest.approx(0.3653, abs=1e-3)
    assert camera.window_size(S_WIDE, B_TALL, 2)[1] == pytest.approx(0.5)
    assert camera.window_size(1.0, 1.75, 1) == (1, pytest.approx(1 / 1.75))
    x, y = camera.clamp_view(0.0, 0.9, 1, S_WIDE, B_TALL)
    assert x == pytest.approx(camera.window_size(S_WIDE, B_TALL, 1)[0] / 2) and y == 0.5
    assert camera.clamp_view(1.0, 0.0, 2, S_WIDE, B_TALL)[1] == pytest.approx(0.25)
    assert camera.clamp_view(0.2, 0.2, 1, 1.0, 1.0) == (0.5, 0.5)


def test_view_at_interpolates_and_holds():
    cam = Camera(width=1000, height=500, aspect=1.0,
                 keys=[CameraKey(t=1, x=0.3, y=0.5), CameraKey(t=3, x=0.7, y=0.5, zoom=1.4)])
    assert camera.view_at(cam, 0) == camera.view_at(cam, 1)
    assert camera.view_at(cam, 99) == camera.view_at(cam, 3)
    x, _, z = camera.view_at(cam, 2)
    assert x == pytest.approx(0.5) and z == pytest.approx(1.2)


# --- finding the cursor -------------------------------------------------------------------------------------


def arrow(size=14):
    """A synthetic pointer: white outline, black fill, so it matches the way macOS draws one."""
    g = np.zeros((size, size), np.float32)
    mask = np.zeros_like(g)
    for r in range(size):
        mask[r, : max(1, (r * 2) // 3 + 1)] = 1
    g[mask > 0] = 1.0
    for r in range(2, size - 2):
        g[r, 1: max(1, (r * 2) // 3 - 1)] = 0.0
    return camera._Template("arrow", g, mask, (0.0, 0.0))


def frame_with(tpl, x, y, bg=0.45, size=(300, 400), seed=3):
    rng = np.random.default_rng(seed)
    img = np.clip(rng.normal(bg, 0.04, size), 0, 1).astype(np.float32)
    h, w = tpl.gray.shape
    patch = img[y:y + h, x:x + w]
    patch[tpl.mask > 0] = tpl.gray[tpl.mask > 0]
    return (img * 255).astype(np.uint8)


def test_finds_a_cursor_where_it_was_drawn():
    pytest.importorskip("cv2")
    tpl = arrow()
    found = camera.find_cursor(frame_with(tpl, 210, 120), [tpl], [1.0], threshold=0.02)
    assert found and abs(found.x - 210) <= 1 and abs(found.y - 120) <= 1 and found.score < 0.005


def test_a_frame_without_a_cursor_finds_none():
    pytest.importorskip("cv2")
    tpl = arrow()
    plain = (np.clip(np.random.default_rng(1).normal(0.45, 0.04, (300, 400)), 0, 1) * 255).astype(np.uint8)
    assert camera.find_cursor(plain, [tpl], [1.0], threshold=0.02) is None


def test_lone_detections_are_dropped_but_runs_are_kept():
    s = [Sample(t=i / 10, cx=0.5, cy=0.5) for i in range(4)]
    s += [Sample(t=0.4), Sample(t=0.5, cx=0.9, cy=0.1), Sample(t=0.6), Sample(t=0.7, cx=0.2, cy=0.2),
          Sample(t=0.8, cx=0.21, cy=0.2)]
    got = camera.drop_isolated_cursors(s)
    assert [x.cx is not None for x in got] == [True] * 4 + [False, False, False, True, True]


def test_screen_change_finds_typing_and_ignores_the_pointer():
    pytest.importorskip("cv2")
    a = np.full((300, 400), 90, np.uint8)
    b = a.copy()
    b[140:160, 200:320] = 230  # a line of text appears right of centre
    x, y, area = camera.screen_change(a, b, [])
    assert x == pytest.approx(0.65, abs=0.05) and y == pytest.approx(0.5, abs=0.05) and 0 < area < 0.05
    pointer = a.copy()
    pointer[140:160, 250:262] = 230  # something pointer-sized changed where the pointer is: not typing
    assert camera.screen_change(a, pointer, [(256, 150)]) is None
    assert camera.screen_change(a, pointer, [])[0] == pytest.approx(0.64, abs=0.03)
    assert camera.screen_change(a, a, []) is None


# --- planning -----------------------------------------------------------------------------------------------


def still_cursor(n, x, y):
    return [Sample(t=i / 10, cx=x, cy=y) for i in range(n)]


def test_camera_moves_toward_the_cursor_and_stays_inside_the_recording():
    samples = still_cursor(15, 0.2, 0.5) + still_cursor(25, 0.8, 0.5)
    keys = camera.plan(samples, S_WIDE, B_TALL, settings=C)
    assert keys[5].x < 0.35 and keys[-1].x > 0.6  # started on the left, ended on the right
    within(keys, S_WIDE, B_TALL)


def test_camera_is_smooth():
    samples = still_cursor(10, 0.1, 0.2) + still_cursor(30, 0.9, 0.8)
    keys = camera.plan(samples, S_WIDE, B_SPLIT, settings=C)
    steps = [abs(b.x - a.x) + abs(b.y - a.y) for a, b in zip(keys, keys[1:])]
    peak = max(steps)
    onset = steps[10]  # the first step after the cursor jumps: the shot eases into the move, it doesn't lurch
    assert onset < 0.5 * peak and steps[-1] < 0.1 * peak  # ... and settles at the end
    assert max(k.x for k in keys) <= 0.9 + 1e-3 and min(k.x for k in keys) >= 0.1 - 1e-3  # never overshoots
    assert all(b.zoom - a.zoom < 0.15 for a, b in zip(keys, keys[1:]))


def test_it_zooms_in_when_the_cursor_settles():
    keys = camera.plan(still_cursor(40, 0.5, 0.5), S_WIDE, B_SPLIT, settings=C)
    assert keys[0].zoom < keys[-1].zoom <= C["max_zoom"] + 1e-6
    assert keys[-1].zoom == pytest.approx(camera.window_size(S_WIDE, B_SPLIT, 1)[0] / C["focus_width"], rel=0.03)


def test_a_tall_reel_already_shows_a_narrow_slice_so_it_barely_zooms():
    keys = camera.plan(still_cursor(40, 0.5, 0.5), S_WIDE, B_TALL, settings=C)
    assert max(k.zoom for k in keys) < 1.01  # the slice is already narrower than the focus width


def test_small_wiggles_do_not_move_the_shot():
    wiggle = [Sample(t=i / 10, cx=0.5 + (0.01 if i % 2 else -0.01), cy=0.5) for i in range(40)]
    keys = camera.plan(wiggle, S_WIDE, B_SPLIT, settings=C)
    settled = keys[20:]
    assert max(k.x for k in settled) - min(k.x for k in settled) < 0.01


def test_a_spoken_target_pulls_the_camera_and_zooms():
    samples = still_cursor(40, 0.2, 0.5)
    keys = camera.plan(samples, S_WIDE, B_SPLIT, [Target(t=1.0, x=0.85, y=0.2)], C)
    k = keys[22]  # about a second after the word
    assert k.x > 0.5 and k.y < 0.5 and k.zoom > 1.5
    within(keys, S_WIDE, B_SPLIT)


def test_typing_draws_the_camera_to_where_the_text_appears():
    samples = [Sample(t=i / 10, ax=0.7, ay=0.3, area=0.01) for i in range(30)]
    keys = camera.plan(samples, S_WIDE, B_SPLIT, settings=C)
    assert keys[-1].x > 0.6 and keys[-1].y < 0.45


def test_a_page_turn_zooms_back_out():
    samples = still_cursor(25, 0.5, 0.5) + [Sample(t=2.5 + i / 10, area=0.7) for i in range(25)]
    keys = camera.plan(samples, S_WIDE, B_SPLIT, settings=C)
    assert keys[24].zoom > 1.5 and keys[-1].zoom < 1.15


def test_nothing_to_follow_holds_the_shot_and_does_not_crash():
    keys = camera.plan([Sample(t=i / 10) for i in range(20)], S_WIDE, B_TALL, settings=C)
    assert len(keys) == 20 and max(k.x for k in keys) - min(k.x for k in keys) < 1e-6
    assert camera.plan([], S_WIDE, B_TALL, settings=C) == []


# --- what the speaker says is on screen ------------------------------------------------------------------------

BOXES = [("Deadlines", 0.1, 0.1, 0.2, 0.06), ("Your deadlines are listed below", 0.1, 0.5, 0.6, 0.02),
         ("Calendar", 0.8, 0.9, 0.1, 0.03), ("Reply...", 0.3, 0.95, 0.2, 0.02)]


def test_find_text_prefers_the_tightest_exact_match_then_shared_words():
    assert camera.find_text(BOXES, "deadlines")[0] == "Deadlines"
    assert camera.find_text(BOXES, "my calendar events")[0] == "Calendar"  # shares "calendar"
    assert camera.find_text(BOXES, "nothing like this") is None


def test_spoken_words_that_are_written_on_screen_become_targets():
    frames = [(0.0, BOXES), (2.0, BOXES)]
    got = camera.match_words([("every", 0.2), ("deadline", 1.0), ("saved", 1.5), ("calendar", 3.0)], frames, 3)
    assert [round(g.t, 1) for g in got] == [1.0, 3.0]
    assert got[0].x == pytest.approx(0.2) and got[0].y == pytest.approx(0.13)  # the big heading, not the paragraph
    assert camera.match_words([("deadlines", 0.5)], [], 3) == []


def test_plurals_and_endings_still_match():
    same = [("deadline", "deadlines"), ("summary", "summaries"), ("note", "notes"), ("calendar", "calendars"),
            ("date", "dates"), ("email", "emails")]
    assert all(camera._stem(a) == camera._stem(b) for a, b in same)
    assert camera._stem("lecture") != camera._stem("lectern")


def test_common_words_never_pull_the_camera():
    frames = [(0.0, [("This is what you need", 0.1, 0.1, 0.5, 0.05)])]
    assert camera.match_words([("this", 0.1), ("what", 0.4), ("need", 0.8)], frames, 3) == []


def test_targets_are_limited_and_spaced_out():
    boxes = [(w, 0.1 * i, 0.5, 0.1, 0.02 + i / 100) for i, w in enumerate(["alpha", "bravo", "charlie", "delta"], 1)]
    words = [("alpha", 1.0), ("bravo", 1.3), ("charlie", 4.0), ("delta", 6.0)]
    got = camera.match_words(words, [(0.0, boxes)], max_targets=2)
    assert len(got) == 2 and abs(got[0].t - got[1].t) >= 1.0


# --- putting it together ---------------------------------------------------------------------------------------


def stub_tracking(monkeypatch, samples, frames=None):
    monkeypatch.setattr(camera, "track", lambda *a, **k: samples)
    monkeypatch.setattr(camera, "ocr_frames", lambda *a, **k: frames if frames is not None else [])


def test_a_clip_with_a_cursor_gets_a_camera(monkeypatch, tmp_path):
    clip = tmp_path / "rec.mov"
    clip.write_bytes(b"x")
    stub_tracking(monkeypatch, still_cursor(40, 0.3, 0.4))
    cam = camera.camera_for(clip, 3024, 1964, 10.0, 4.0, B_SPLIT)
    assert cam and cam.aspect == B_SPLIT and (cam.width, cam.height) == (3024, 1964) and len(cam.keys) == 40


def test_footage_without_a_cursor_or_text_is_not_a_screen_recording(monkeypatch, tmp_path):
    clip = tmp_path / "walk.mov"
    clip.write_bytes(b"x")
    stub_tracking(monkeypatch, [Sample(t=i / 10) for i in range(40)], frames=[(0.0, []), (2.0, [])])
    assert camera.camera_for(clip, 1920, 1080, 0, 4.0, B_TALL) is None


def test_a_page_of_text_counts_even_when_typing_hides_the_pointer(monkeypatch, tmp_path):
    clip = tmp_path / "typing.mov"
    clip.write_bytes(b"x")
    page = [("A long line of text on the page " * 3, 0.1, 0.1 * i, 0.8, 0.03) for i in range(1, 6)]
    stub_tracking(monkeypatch, [Sample(t=i / 10) for i in range(40)], frames=[(0.0, page), (2.0, page)])
    assert camera.camera_for(clip, 1920, 1080, 0, 4.0, B_TALL) is not None


def test_a_planner_hint_points_the_camera_at_that_text(monkeypatch, tmp_path):
    clip = tmp_path / "rec.mov"
    clip.write_bytes(b"x")
    stub_tracking(monkeypatch, still_cursor(40, 0.2, 0.5), frames=[(0.0, BOXES), (2.0, BOXES)])
    cam = camera.camera_for(clip, 3024, 1964, 0, 4.0, B_SPLIT, hints=[(0.5, "Calendar")])
    there = cam.keys[13]  # a little after it was named
    assert there.x > 0.5 and there.y > 0.5  # the Calendar box is in the bottom-right
    assert cam.keys[-1].x < 0.35  # then it goes back to following the cursor, on the left


def test_missing_files_and_disabled_camera_give_none(monkeypatch, tmp_path):
    assert camera.camera_for(tmp_path / "nope.mov", 100, 100, 0, 4.0, 1.0) is None
    clip = tmp_path / "rec.mov"
    clip.write_bytes(b"x")
    stub_tracking(monkeypatch, still_cursor(40, 0.3, 0.4))
    assert camera.camera_for(clip, 3024, 1964, 0, 4.0, 1.0, settings={**C, "enabled": False}) is None


# --- the EDL and the planner --------------------------------------------------------------------------------


def test_edl_validates_camera_and_round_trips():
    cam = Camera(width=1920, height=1080, aspect=0.5625, keys=[CameraKey(t=0, x=0.5, y=0.5)])
    assert Camera.model_validate_json(cam.model_dump_json()) == cam
    with pytest.raises(ValidationError):
        Camera(width=1920, height=1080, aspect=0.5625, keys=[])
    with pytest.raises(ValidationError):
        CameraKey(t=0, x=1.5, y=0.5)
    with pytest.raises(ValidationError):
        CameraKey(t=0, x=0.5, y=0.5, zoom=0.5)  # can't be further out than the recording


def words(n=12):
    return [Word(text=f"w{i}", start=round(i * 0.4, 3), end=round(i * 0.4 + 0.3, 3)) for i in range(n)]


def edl_for(monkeypatch, asset, camera_for, mode="full", size=None, **pick):
    monkeypatch.setattr(planner.library, "load_index", lambda: [asset])
    monkeypatch.setattr(planner.camera_mod, "camera_for", camera_for)
    d = planner.Decisions(hook="", emphasis=[], graphics=[], popups=[], sfx=[], music="",
                          broll=[planner.BRollPick(asset=asset.path, from_word=2, to_word=7, mode=mode, **pick)])
    return planner.to_edl("t", "m", [Segment(src_start=0, src_end=6.0)], words(), d, size=size).broll[0]


REC = Asset(path="broll/rec.mov", kind="broll", tags=[], duration=60.0, width=3024, height=1964)


def test_screen_recordings_get_the_camera_from_the_planner(monkeypatch):
    seen = {}

    def fake(path, w, h, start, length, box, spoken, hints, **k):
        seen.update(path=path, size=(w, h), start=start, length=length, box=box, spoken=spoken, hints=hints)
        return Camera(width=w, height=h, aspect=box, keys=[CameraKey(t=0, x=0.5, y=0.5)])

    b = edl_for(monkeypatch, REC, fake, focus=[planner.FocusPick(at_word=4, text="Deadlines")], src_start=20.0)
    assert b.camera and b.camera.aspect == pytest.approx(1080 / 1920, abs=1e-3)
    assert seen["size"] == (3024, 1964) and seen["start"] == 20.0 and seen["path"].name == "rec.mov"
    assert [w for w, _ in seen["spoken"]][:3] == ["w2", "w3", "w4"] and seen["spoken"][0][1] == 0.0
    assert seen["hints"] == [(pytest.approx(0.8), "Deadlines")]  # word 4 starts 0.8s after word 2


def test_the_split_card_and_landscape_frames_get_their_own_box_shape(monkeypatch):
    boxes = []
    fake = lambda path, w, h, start, length, box, *a, **k: boxes.append(box)  # noqa: E731
    edl_for(monkeypatch, REC, fake, mode="split")
    edl_for(monkeypatch, REC, fake, size=(1920, 1080))
    assert boxes[0] == camera.cfg()["split_aspect"] and boxes[1] == pytest.approx(16 / 9)


def test_stills_and_unmeasured_clips_get_no_camera(monkeypatch):
    called = []
    fake = lambda *a, **k: called.append(1)  # noqa: E731
    edl_for(monkeypatch, Asset(path="broll/shot.png", kind="broll", tags=[], width=1000, height=800), fake)
    edl_for(monkeypatch, Asset(path="broll/x.mov", kind="broll", tags=[], duration=9), fake)
    assert called == []


def test_a_camera_that_blows_up_never_breaks_the_plan(monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("ffmpeg went away")

    b = edl_for(monkeypatch, REC, boom)
    assert b.camera is None and "no camera for broll/rec.mov" in capsys.readouterr().out
