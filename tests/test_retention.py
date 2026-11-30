import subprocess

import pytest

from pipeline import audio, brief_review, briefs, config, ideas, jumps, library, planner, retention, review, sound
from pipeline.edl import EDL, BRoll, ColdOpen, Cover, Graphic, PopUp, Segment, SoundEffect, Word, Zoom
from pipeline.timeline import RawWord


def make_edl(**extra):
    base = dict(video_id="v", source="media/v.mp4", format="notebook-v3", fps=30, width=1080, height=1920,
                duration=20.0, words=[Word(text="a", start=0.1, end=0.4)],
                segments=[Segment(src_start=i * 10, src_end=i * 10 + 2) for i in range(10)])
    return EDL(**{**base, **extra})


def graphic(start=10.0, end=14.0):
    return Graphic(start=start, end=end, spec={"template": "code", "code": "a\nb", "ops": [
        {"op": "type", "lines": [1], "at": start + 1}, {"op": "highlight", "lines": [], "at": start + 2}]})


# ---- jumps already in the footage ----

def test_a_jump_is_one_frame_that_stands_out_from_its_neighbours():
    still = {f: 2.0 for f in range(1, 60)}
    assert jumps.find_spikes({**still, 20: 18.0}) == [20]
    assert jumps.find_spikes({**still, 20: 18.0, 21: 14.0, 22: 12.0}) == []  # fast movement lasts several frames
    assert jumps.find_spikes({**still, 20: 7.0}) == []  # too small to see


def words(*items):
    return [RawWord(t, a, b) for t, a, b in items]


def test_jump_at_a_silent_edge_is_trimmed_from_either_end():
    segs, notes = jumps.apply([Segment(src_start=1.0, src_end=5.0)], [33, 147], [(0.0, 1.5), (4.6, 6.0)],
                              words(("hi", 1.6, 4.4)), 30)
    assert [(s.src_start, round(s.src_end, 3)) for s in segs] == [(1.1, round(146 / 30, 3))]  # tail stops a frame early
    assert len(notes) == 2 and all("trimmed" in n for n in notes)


def test_jump_on_speech_becomes_a_cut_and_loses_nothing():
    original = [Segment(src_start=1.0, src_end=5.0)]
    segs, notes = jumps.apply(original, [90], [], words(("a", 1.1, 2.9), ("b", 3.1, 4.9)), 30)
    assert [(s.src_start, s.src_end) for s in segs] == [(1.0, 3.0), (3.0, 5.0)] and "treated as a cut" in notes[0]
    assert (original[0].src_start, original[0].src_end) == (1.0, 5.0)  # input untouched


def test_jump_is_never_trimmed_through_a_word_and_ones_outside_sections_are_ignored():
    # silence detection says the head is quiet, but a word's midpoint is in it: keep the footage
    segs, _ = jumps.apply([Segment(src_start=1.0, src_end=5.0)], [39], [(0.0, 5.0)], words(("a", 1.05, 1.15)), 30)
    assert len(segs) == 2 and segs[0].src_start == 1.0
    assert jumps.apply([Segment(src_start=1.0, src_end=5.0)], [10, 200], [], [], 30)[1] == []


def test_pause_stops_before_a_jump():
    from pipeline.deadspace import add_pauses, keep_ranges
    from pipeline.planner import PausePick
    from pipeline.timeline import remap_words
    raw = words(("one.", 0.5, 0.9), ("two", 3.0, 3.3))
    segs = keep_ranges(raw, 6.0, min_gap_ms=350, pad_ms=100)
    add_pauses(segs, raw, remap_words(raw, segs), [PausePick(after_word=0, seconds=1.0)], 6.0, [(0.9, 3.0)], [1.4])
    assert segs[0].src_end <= 1.35 + 1e-6


# ---- zooms on cuts, no static stretches ----

def changes(edl):
    return [t for t, _ in review.visual_events(edl)]


def test_static_stretches_get_punch_ins_that_start_and_end_on_cuts():
    edl = make_edl()  # a cut every 2s, nothing else on screen
    added = retention.fill_static(edl, changes, max_static=3.0, scale=1.08)
    edges = {round(retention.cut_edge(c, 30), 4) for c in retention.cut_points(edl.segments)} | {20.0}
    assert added and all(round(z.start, 4) in edges and round(z.end, 4) in edges for z in added)
    assert review.longest_gap(changes(edl), 20.0)[1] <= 4.1
    assert [z.start for z in edl.zooms] == sorted(z.start for z in edl.zooms)


def test_fill_leaves_existing_zooms_and_full_broll_alone_and_can_be_off():
    edl = make_edl(zooms=[Zoom(start=3.9, end=6.0, scale=1.1)],
                   broll=[BRoll(asset="broll/a.mp4", start=8.0, end=18.0)])
    for z in retention.fill_static(edl, changes, 3.0, 1.08):
        assert z.end <= 3.9 + 0.05 or z.start >= 6.0 - 0.05
        assert z.end <= 8.0 + 0.05 or z.start >= 18.0 - 0.05
    assert retention.fill_static(make_edl(), changes, 0, 1.08) == []
    assert retention.fill_static(make_edl(segments=[Segment(src_start=0, src_end=20)]), changes, 3.0, 1.08) == []


# ---- cold open ----

def test_cold_open_moves_every_output_time_but_not_the_source_ones():
    edl = make_edl(graphics=[graphic()], popups=[PopUp(content="x", start=4.0, end=5.0)],
                   sfx=[SoundEffect(asset="sfx/a.mp3", start=4.0)], cover=Cover(title="t", time=6.0))
    out = retention.add_cold_open(edl, ColdOpen(asset="broll/a.mp4", duration=1.2))
    assert out.duration == 21.2 and out.words[0].start == 1.3 and out.popups[0].start == 5.2
    assert out.graphics[0].start == 11.2 and [o.at for o in out.graphics[0].spec.ops] == [12.2, 13.2]
    assert out.cover.time == 7.2 and out.sfx[0].start == 5.2 and out.segments == edl.segments
    assert review.cut_times(out)[:2] == [1.2, 3.2]
    assert (1.2, "cold open ends") in review.visual_events(out)
    assert (4.2, "hook card leaves") in review.visual_events(retention.add_cold_open(
        make_edl(hook="h"), ColdOpen(asset="broll/a.mp4", duration=1.2)))


def asset(path, kind="broll", duration=6.0, width=1080, height=1920):
    return library.Asset(path=path, kind=kind, tags=[], duration=duration, width=width, height=height)


def test_cold_open_pick_is_validated_and_sized():
    assets = {a.path: a for a in [asset("broll/tall.mov"), asset("broll/wide.mov", width=1920, height=1080),
                                  asset("overlays/shot.jpg", "overlays", 0.04, 2000, 1200),
                                  asset("sfx/a.mp3", "sfx", width=0, height=0)]}
    pick = lambda a, s=0.0: planner.cold_open_from_pick(planner.ColdOpenPick(asset=a, start_from=s), assets, 1.2, 30)  # noqa: E731
    assert (pick("broll/tall.mov").fit, pick("broll/wide.mov").fit) == ("full", "card")
    assert pick("overlays/shot.jpg", 3).duration == 1.2 and pick("overlays/shot.jpg", 3).start_from == 0
    assert pick("broll/tall.mov", 5.2).duration == pytest.approx(0.8, abs=0.04)  # only what's left of the clip
    assert pick("broll/tall.mov", 5.8) is None and pick("broll/missing.mov") is None and pick("sfx/a.mp3") is None
    assert planner.cold_open_from_pick(None, assets, 1.2, 30) is None


def test_planned_edit_gets_cold_open_full_portrait_broll_and_a_card_held_to_the_end(monkeypatch):
    monkeypatch.setattr(planner.library, "load_index", lambda: [asset("broll/tall.mov")])
    ws = [Word(text=f"w{i}", start=i * 0.5, end=i * 0.5 + 0.4) for i in range(40)]
    d = planner.Decisions.model_validate(dict(
        hook="h", emphasis=[], music="", sfx=[], popups=[],
        broll=[dict(asset="broll/tall.mov", from_word=8, to_word=12, mode="split")],
        graphics=[dict(template="code", title="t", from_word=20, to_word=39, values=[], style="boxes", language="",
                       code="a", nodes=[], edges=[], ops=[], description="")],
        cold_open=dict(asset="broll/tall.mov", start_from=1.0)))
    edl = planner.to_edl("t", "media/t.mp4", [Segment(src_start=0, src_end=20.2)], ws, d)
    cold = edl.cold_open.duration
    assert edl.broll[0].mode == "full" and edl.broll[0].start == pytest.approx(4.0 + cold)
    assert edl.graphics[0].end == pytest.approx(edl.duration)  # last word ends 0.3s before the end


# ---- sound ----

PALETTE = {"auto": True, "min_gap_s": 0.6, "accent_volume": 0.5, "palette": {
    "section": {"asset": "sfx/whoosh.mp3", "volume": 0.2}, "popup": {"asset": "sfx/pop.mp3", "volume": 0.3},
    "step": {"asset": "sfx/tick.mp3", "volume": 0.35}}}
KNOWN = {"sfx/whoosh.mp3", "sfx/pop.mp3", "sfx/tick.mp3", "sfx/thud.mp3"}


def test_sounds_follow_the_event_and_silent_steps_stay_silent():
    edl = make_edl(graphics=[graphic()], popups=[PopUp(content="x", start=4.0, end=5.0),
                                                 PopUp(kind="logo", content="si:github", start=7.0, end=8.0)])
    got = [(s.asset, s.start, s.volume) for s in sound.design(edl, [], PALETTE, KNOWN)]
    assert got == [("sfx/pop.mp3", 4.0, 0.3), ("sfx/whoosh.mp3", 10.0, 0.2), ("sfx/tick.mp3", 11.0, 0.35)]


def test_accents_win_close_calls_and_planner_copies_of_palette_sounds_are_ignored():
    edl = make_edl(popups=[PopUp(content="x", start=4.0, end=5.0)])
    accents = [SoundEffect(asset="sfx/thud.mp3", start=4.2), SoundEffect(asset="sfx/pop.mp3", start=9.0)]
    got = [(s.asset, s.start, s.volume) for s in sound.design(edl, accents, PALETTE, KNOWN)]
    assert got == [("sfx/thud.mp3", 4.2, 0.5)]
    assert sound.design(edl, accents, {"auto": False}, KNOWN) == accents
    assert sound.design(edl, [], PALETTE, set()) == []  # missing files are skipped


def test_loudness_reaches_the_target_even_when_peaks_leave_no_headroom(tmp_path):
    source, out = tmp_path / "in.mp4", tmp_path / "out.mp4"
    # a quiet voice-like tone with loud short peaks: too peaky for plain gain
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=64x64:d=8", "-f", "lavfi",
                    "-i", "aevalsrc='0.05*sin(2*PI*220*t)+0.6*sin(2*PI*900*t)*lt(mod(t,1),0.004)':d=8:s=48000",
                    "-shortest", "-c:v", "libx264", "-c:a", "aac", str(source)], check=True)
    audio.normalise(source, out, -14)
    loudness, peak = audio.measure(out)
    assert abs(loudness - -14) <= 1.0 and peak <= 0.0


# ---- briefs ----

def idea():
    return ideas.Idea(
        slug="x", hook="Hook line.", talking_points=["a"], script="Hook line.\n\nSave this.", broll_tags=[],
        shot_notes="- slow down\n- smile", cta="Save this.", check_first="Test it", before_filming=["Record clips"],
        recordings=[ideas.Recording(name="result", record="The finished thing", shape="tall", cold_open=True),
                    ideas.Recording(name="step", record="Pasting | it", shape="wide", plays_on="Save this")],
        hook_card="A *card*", statement="One *line*", beats=[ideas.Beat(line="Hook line", on_screen="my-idea-step.mov")])


def test_generated_brief_follows_the_template_order_and_names_the_cold_open():
    body = ideas.render_body(idea(), "my-idea")
    template = (config.BRIEFS / "_TEMPLATE.md").read_text()
    headings = [line for line in body.splitlines() if line.startswith("## ")]
    assert headings == [line for line in template.splitlines() if line.startswith("## ")]
    assert "Cold open: `my-idea-result.mov`" in body and "Pasting / it" in body
    assert "slow down smile" in body and body.index("## Script") < body.index("## For the editor")


def test_template_carries_the_same_filming_and_recording_rules():
    template = (config.BRIEFS / "_TEMPLATE.md").read_text()
    for rule in [*ideas.FILMING_RULES, *ideas.RECORDING_RULES]:
        assert rule in template, rule


def test_template_is_not_mistaken_for_a_brief():
    assert "_TEMPLATE" not in " ".join(b.id for b in briefs.all_briefs())


def test_brief_facts_find_the_cold_open_and_ignore_checkboxes(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBRARY", tmp_path)
    monkeypatch.setattr(config, "WORK", tmp_path)
    b = briefs.Brief(id="my-idea", hook="Hook line.", cta="Save this.", body=ideas.render_body(idea(), "my-idea"))
    f = brief_review.facts(b, is_ugc=False)
    assert f["cold_open_clip"] == "my-idea-result.mov" and f["screen_recordings_planned"] == 2
    assert f["unfilled_placeholders"] == {"in_script": [], "elsewhere": []}
