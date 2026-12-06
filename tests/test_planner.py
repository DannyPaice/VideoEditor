import pytest
from pydantic import ValidationError

from pipeline import planner
from pipeline.edl import EDL, BRoll, FlowEdge, FlowNode, Segment, Word
from pipeline.library import Asset

ASSETS = [
    Asset(path="broll/server-rack.mp4", kind="broll", tags=["server", "rack", "datacenter"], duration=5),
    Asset(path="sfx/whoosh.wav", kind="sfx", tags=["whoosh"], duration=1),
]


@pytest.fixture(autouse=True)
def fake_library(monkeypatch):
    monkeypatch.setattr(planner.library, "load_index", lambda: ASSETS)


def words_from(text: str, step=0.4):
    return [Word(text=t, start=round(i * step, 3), end=round(i * step + 0.3, 3)) for i, t in enumerate(text.split())]


def segs(duration):
    return [Segment(src_start=0, src_end=duration)]


def test_rule_planner_matches_tags_and_numbers():
    ws = words_from("here is why your code breaks when the server is under load from 3 users at once")
    d = planner.rule_decisions(ws, ASSETS, None)
    assert [b.asset for b in d.broll] == ["broll/server-rack.mp4"]
    assert d.sfx and d.sfx[0].asset == "sfx/whoosh.wav"
    assert d.popups[0].content == "3"


def test_to_edl_drops_unknown_assets_and_overlaps():
    ws = words_from("one two three four five six seven eight nine ten")
    d = planner.Decisions(
        hook="hi", emphasis=[2, 99], graphics=[],
        broll=[planner.BRollPick(asset="broll/server-rack.mp4", from_word=1, to_word=4, mode="full"),
               planner.BRollPick(asset="broll/missing.mp4", from_word=6, to_word=7, mode="full")],
        popups=[planner.PopUpPick(kind="text", content="clash", from_word=2, to_word=3, position="top"),
                planner.PopUpPick(kind="text", content="ok", from_word=7, to_word=8, position="top")],
        sfx=[planner.SfxPick(asset="sfx/whoosh.wav", at_word=1), planner.SfxPick(asset="sfx/nope.wav", at_word=2)],
        music="music/none.mp3",
    )
    edl = planner.to_edl("t", "media/t.mp4", segs(4.0), ws, d)
    assert [b.asset for b in edl.broll] == ["broll/server-rack.mp4"]
    assert [p.content for p in edl.popups] == ["ok"]
    assert len(edl.sfx) == 1 and edl.music is None
    assert edl.words[2].emphasis and not edl.words[3].emphasis


def test_edl_rejects_out_of_bounds_overlay():
    with pytest.raises(ValidationError):
        EDL(video_id="x", source="s", format="f", fps=30, width=1080, height=1920, duration=2.0,
            segments=segs(2.0), words=[], broll=[BRoll(asset="a", start=1.5, end=3.0)])


def op(op, at_word, **kw):
    base = dict(value=None, i=None, j=None, label="", lines=[], ids=[])
    return planner.GraphicOpPick(op=op, at_word=at_word, **{**base, **kw})


def gpick(template, ops, from_word=0, to_word=5, **kw):
    base = dict(title="t", values=[], style="boxes", language="", code="", nodes=[], edges=[], description="")
    return planner.GraphicPick(template=template, from_word=from_word, to_word=to_word, ops=ops, **{**base, **kw})


def decisions(**kw):
    base = dict(hook="", emphasis=[], graphics=[], broll=[], popups=[], sfx=[], music="")
    return planner.Decisions(**{**base, **kw})


def test_graphic_ops_land_on_word_times_and_card_holds():
    ws = words_from("insert eight insert three then search for three ok done")
    g = planner.graphic_from_pick(
        gpick("bst", [op("insert", 1, value=8), op("insert", 3, value=3), op("search", 7, value=3)], to_word=7),
        ws, duration=10.0)
    assert [o.at for o in g.spec.ops] == [0.4, 1.2, 2.8]
    assert g.end == pytest.approx(2.8 + planner.HOLD_AFTER_LAST_OP)


def test_flow_direction_carries_through_and_defaults_to_lr():
    ws = words_from("you place the order then each cook gets a ticket")
    nodes = [FlowNode(id="u", label="You"), FlowNode(id="o", label="Orchestrator")]
    edges = [FlowEdge(source="u", target="o")]
    tb = planner.graphic_from_pick(
        gpick("flow", [op("reveal", 0, ids=["u"])], nodes=nodes, edges=edges, direction="tb"), ws, duration=10.0)
    assert tb.spec.direction == "tb"
    lr = planner.graphic_from_pick(gpick("flow", [op("reveal", 0, ids=["u"])], nodes=nodes, edges=edges), ws, 10.0)
    assert lr.spec.direction == "lr"


def test_stack_pick_becomes_stack_spec():
    ws = words_from("a car pulls in then another now the first car is stuck")
    g = planner.graphic_from_pick(
        gpick("stack", [op("push", 1, label="1"), op("push", 4, label="2"), op("blocked", 9, i=0), op("pop", 10)],
              style="cars", tokens=["(", ")"]), ws, duration=10.0)
    assert g.spec.template == "stack" and g.spec.style == "cars" and g.spec.input == ["(", ")"]
    assert [(o.op, o.label, o.i) for o in g.spec.ops] == [("push", "1", None), ("push", "2", None),
                                                          ("blocked", "", 0), ("pop", "", None)]
    bars = planner.graphic_from_pick(gpick("stack", [op("push", 1, label="x")], style="bars"), ws, 10.0)
    assert bars.spec.style == "boxes"  # array-only style falls back


def test_graphics_take_priority_over_broll():
    ws = words_from("one two three four five six seven eight nine ten", step=0.8)  # past the hook
    d = decisions(
        graphics=[gpick("array", [op("swap", 6, i=0, j=1)], values=[2, 1], from_word=5, to_word=8)],
        broll=[planner.BRollPick(asset="broll/server-rack.mp4", from_word=6, to_word=7, mode="full")])
    edl = planner.to_edl("t", "media/t.mp4", segs(10.0), ws, d)
    assert len(edl.graphics) == 1 and edl.broll == []


def test_invalid_or_unbuilt_graphics_are_dropped():
    ws = words_from("a b c d e f g h i j", step=0.8)
    bad_op = gpick("bst", [op("explode", 5, value=3)], from_word=4, to_word=9)
    custom_without_component = gpick("custom", [op("beat", 5)], from_word=4, to_word=9, description="x")
    d = decisions(graphics=[bad_op, custom_without_component])
    assert planner.to_edl("t", "m", segs(10.0), ws, d).graphics == []
    edl = planner.to_edl("t", "m", segs(10.0), ws, decisions(graphics=[custom_without_component]),
                         custom_components={0: "fixture/Thing"})
    assert edl.graphics[0].spec.component == "fixture/Thing"


def test_graphic_never_starts_under_the_hook():
    ws = words_from("a b c d e f g h i j k l m n o p q r s t", step=0.5)  # word k starts at k*0.5s
    early = gpick("array", [op("swap", 8, i=0, j=1)], values=[2, 1], from_word=2, to_word=12)
    edl = planner.to_edl("t", "m", segs(10.0), ws, decisions(graphics=[early]))
    assert edl.graphics[0].start == planner.HOOK_SECONDS
    too_short = gpick("array", [op("swap", 2, i=0, j=1)], values=[2, 1], from_word=0, to_word=3)
    assert planner.to_edl("t", "m", segs(10.0), ws, decisions(graphics=[too_short])).graphics == []


def test_screenshot_broll_is_forced_to_split(monkeypatch):
    shot = Asset(path="broll/fetched/screenshot/docs-x.png", kind="broll", tags=["docs"])
    monkeypatch.setattr(planner.library, "load_index", lambda: [*ASSETS, shot])
    ws = words_from("one two three four five six seven eight nine ten eleven twelve")
    d = decisions(broll=[planner.BRollPick(asset=shot.path, from_word=8, to_word=11, mode="full")])
    assert planner.to_edl("t", "m", segs(6.0), ws, d).broll[0].mode == "split"


def _long_recording(monkeypatch, path="broll/rec.mov", duration=100.0):
    rec = Asset(path=path, kind="broll", tags=["rec"], duration=duration)
    monkeypatch.setattr(planner.library, "load_index", lambda: [*ASSETS, rec])
    return rec


def _src_start_for(wanted, monkeypatch, path="broll/rec.mov", duration=100.0, **kw):
    rec = _long_recording(monkeypatch, path, duration)
    ws = words_from("one two three four five six seven eight nine ten")
    pick = planner.BRollPick(asset=rec.path, from_word=1, to_word=5, mode="full", src_start=wanted, **kw)
    return planner.to_edl("t", "m", segs(6.0), ws, decisions(broll=[pick])).broll[0]


def test_broll_starts_partway_into_a_long_recording(monkeypatch):
    assert _src_start_for(42.5, monkeypatch).src_start == 42.5


def test_broll_start_defaults_to_the_beginning(monkeypatch):
    ws = words_from("one two three four five six seven eight nine ten")
    d = decisions(broll=[planner.BRollPick(asset="broll/server-rack.mp4", from_word=1, to_word=4, mode="full")])
    assert planner.to_edl("t", "m", segs(6.0), ws, d).broll[0].src_start == 0.0
    assert BRoll(asset="a", start=0, end=1).src_start == 0.0  # an EDL written before src_start still loads


def test_broll_start_is_pulled_back_so_the_clip_does_not_run_out(monkeypatch):
    b = _src_start_for(99.0, monkeypatch)
    assert b.src_start == pytest.approx(100.0 - (b.end - b.start))


def test_broll_start_ignores_negative_and_stills(monkeypatch):
    assert _src_start_for(-5, monkeypatch).src_start == 0.0
    assert _src_start_for(30, monkeypatch, path="broll/shot.png").src_start == 0.0


def test_zooms_drop_overlaps_and_full_broll_and_clamp_scale():
    ws = words_from("one two three four five six seven eight nine ten")
    d = planner.Decisions(
        hook="hi", emphasis=[], graphics=[], popups=[], sfx=[], music="",
        broll=[planner.BRollPick(asset="broll/server-rack.mp4", from_word=1, to_word=3, mode="full")],
        zooms=[planner.ZoomPick(from_word=2, to_word=2, scale=1.1),   # under full b-roll: dropped
               planner.ZoomPick(from_word=5, to_word=6, scale=2.0),   # clamped
               planner.ZoomPick(from_word=6, to_word=7, scale=1.1)],  # overlaps previous: dropped
    )
    edl = planner.to_edl("t", "media/t.mp4", segs(4.0), ws, d)
    assert [(z.start, z.scale) for z in edl.zooms] == [(ws[5].start, 1.25)]


def test_decisions_without_zooms_or_pauses_still_parse():
    d = planner.Decisions.model_validate_json(
        '{"hook":"h","emphasis":[],"graphics":[],"broll":[],"popups":[],"sfx":[],"music":""}')
    assert d.zooms == [] and d.pauses == []


def item(label="", icon="", style="dark", row=0, highlight=False):
    return planner.ItemPick(label=label, icon=icon, style=style, row=row, highlight=highlight)


def test_chips_pick_groups_rows_and_renumbers_ops():
    ws = words_from("pinterest or the app store then a screenshot then your coding agent")
    items = [item(icon="si:Pinterest", style="logo", row=1), item(icon="si:nope-not-a-brand", style="logo", row=1),
             item("screenshot.png", "image", row=3), item("your coding agent", "Terminal", "accent", row=5)]
    g = planner.graphic_from_pick(
        gpick("chips", [op("reveal", 6, i=3), op("reveal", 9, i=5), op("pulse", 10, i=7)], to_word=11,
              items=items, joiner="or"), ws, duration=10.0)
    assert g.spec.template == "chips"
    assert [len(r.items) for r in g.spec.rows] == [2, 1, 1] and g.spec.rows[0].joiner == "or"
    assert g.spec.rows[0].items[0].icon == "si:pinterest"  # brand names are resolved to real slugs
    assert g.spec.rows[0].items[1].icon == ""  # unknown brands are blanked, not passed through
    assert g.spec.rows[2].items[0].icon == "terminal"
    assert [(o.op, o.i) for o in g.spec.ops] == [("reveal", 1), ("reveal", 2)]  # row 7 doesn't exist


def test_toggles_pick_keeps_items_and_drops_bad_ops():
    ws = words_from("features social feed ai chat and the core feature")
    items = [item("Social feed", "user"), item("AI chat", "message-square"), item("The core feature", highlight=True)]
    g = planner.graphic_from_pick(
        gpick("toggles", [op("on", 1, i=0), op("on", 3, i=1), op("on", 5, i=9), op("highlight", 7, i=2)],
              to_word=8, items=items, title="Features"), ws, duration=10.0)
    assert [i.label for i in g.spec.items] == ["Social feed", "AI chat", "The core feature"]
    assert g.spec.items[2].highlight
    assert [(o.op, o.i) for o in g.spec.ops] == [("on", 0), ("on", 1), ("highlight", 2)]


def test_logo_stickers_may_overlap_and_unknown_brands_drop():
    ws = words_from("one two three four five six seven eight nine ten")
    d = decisions(
        broll=[planner.BRollPick(asset="broll/server-rack.mp4", from_word=1, to_word=5, mode="split")],
        popups=[planner.PopUpPick(kind="logo", content="GitHub", from_word=2, to_word=3, position="top-right"),
                planner.PopUpPick(kind="logo", content="si:definitely-not-real", from_word=7, to_word=8,
                                  position="top-left"),
                planner.PopUpPick(kind="title", content="Start with a *pain point*", from_word=3, to_word=4,
                                  position="top"),
                planner.PopUpPick(kind="statement", content="big *line*", from_word=7, to_word=9, position="top")])
    edl = planner.to_edl("t", "media/t.mp4", segs(4.0), ws, d)
    kinds = [(p.kind, p.content) for p in edl.popups]
    assert ("logo", "si:github") in kinds  # overlaps the b-roll but stickers don't claim time
    assert all(c != "si:definitely-not-real" and c != "" for _, c in kinds)
    assert ("title", "Start with a *pain point*") not in kinds  # a title is a real overlay: b-roll got there first
    assert ("statement", "big *line*") in kinds


def test_phone_needs_a_known_broll_or_overlay_asset():
    ws = words_from("one two three four five six seven eight nine ten")
    d = decisions(popups=[
        planner.PopUpPick(kind="phone", content="broll/server-rack.mp4", from_word=1, to_word=3, position="top-right"),
        planner.PopUpPick(kind="phone", content="overlays/missing.png", from_word=6, to_word=8, position="top-left")])
    edl = planner.to_edl("t", "media/t.mp4", segs(4.0), ws, d)
    assert [p.content for p in edl.popups] == ["broll/server-rack.mp4"]


def test_format_override_and_prompt_hint():
    ws = words_from("one two three four")
    default = planner.config.load()["format"]
    assert planner.to_edl("t", "media/t.mp4", segs(2.0), words_from("a b"), decisions()).format == default
    other = "clean-bold-v2" if default != "clean-bold-v2" else "notebook-v1"
    assert planner.to_edl("t", "media/t.mp4", segs(2.0), ws, decisions(), fmt=other).format == other
    prompt = planner.build_prompt(ws, ASSETS, None, None, fmt="notebook-v1")
    assert "Visual format: notebook-v1" in prompt and "hand-drawn" in prompt
    assert "hand-drawn" not in planner.build_prompt(ws, ASSETS, None, None, fmt="clean-bold-v2")


def snap(start, end, cuts=(3.4, 6.0, 7.0, 15.0), duration=20.0):
    return planner.snap_zoom(start, end, list(cuts), duration, 0.75, 30)


def on_frame(cut):
    return (int(cut * 30 + 0.5) - 0.5) / 30


def test_zoom_just_after_a_cut_moves_onto_it_and_ends_on_a_cut():
    assert snap(3.52, 4.3) == (on_frame(3.4), on_frame(6.0))
    # frame arithmetic: the zoom is on from the cut's first frame and off from the next cut's first frame
    s, e = snap(3.52, 4.3)
    assert [s <= f / 30 < e for f in (101, 102, 179, 180)] == [False, True, True, False]


def test_zoom_with_no_cut_nearby_is_left_alone():
    assert snap(10.0, 12.0) == (10.0, 12.0)
    assert planner.snap_zoom(0.1, 1.0, [], 20.0, 0.75, 30) == (0.1, 1.0)
    assert planner.snap_zoom(3.5, 4.3, [3.4], 20.0, 0, 30) == (3.5, 4.3)


def test_zoom_is_not_stretched_too_far_and_may_end_with_the_video():
    assert snap(7.1, 8.0) == (on_frame(7.0), 8.0)  # the next cut is 8s later: too long to hold
    assert snap(15.1, 16.0, duration=17.2) == (on_frame(15.0), 17.2)
    assert snap(1.0, 3.2) == (1.0, on_frame(3.4))  # only the end is near a cut


# --- stickers: a brand icon or a transparent overlays/ asset (a mascot) -------------------------------------------

MASCOT = Asset(path="overlays/mascot.webm", kind="overlays", tags=["mascot"], duration=5.0, width=1080, height=1080)
LOGO_PNG = Asset(path="overlays/badge.png", kind="overlays", tags=["badge"], width=200, height=200)


def sticker_edl(monkeypatch, content, from_word=2, to_word=12, assets=(MASCOT, LOGO_PNG)):
    monkeypatch.setattr(planner.library, "load_index", lambda: [*ASSETS, *assets])
    ws = words_from("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen")
    d = decisions(popups=[planner.PopUpPick(kind="logo", content=content, from_word=from_word, to_word=to_word,
                                            position="top-right")])
    return planner.to_edl("t", "m", segs(8.0), ws, d)


def test_a_mascot_overlay_becomes_a_sticker_verbatim(monkeypatch):
    edl = sticker_edl(monkeypatch, "overlays/mascot.webm", 2, 5)
    assert [(p.kind, p.content) for p in edl.popups] == [("logo", "overlays/mascot.webm")]


def test_a_video_sticker_never_outlasts_its_file(monkeypatch):
    edl = sticker_edl(monkeypatch, "overlays/mascot.webm", 0, 15)  # the speech runs about 6 s, the mascot clip is 5 s
    p = edl.popups[0]
    assert p.end - p.start == pytest.approx(5.0)


def test_a_still_sticker_is_not_capped(monkeypatch):
    edl = sticker_edl(monkeypatch, "overlays/badge.png", 0, 15)
    assert edl.popups[0].end - edl.popups[0].start > 5.5


def test_an_unknown_sticker_asset_is_dropped(monkeypatch):
    assert sticker_edl(monkeypatch, "overlays/not-there.webm").popups == []
    assert sticker_edl(monkeypatch, "broll/server-rack.mp4").popups == []  # b-roll isn't a sticker either


def test_brand_stickers_work_as_before(monkeypatch):
    edl = sticker_edl(monkeypatch, "si:notion")
    assert [(p.kind, p.content) for p in edl.popups] == [("logo", "si:notion")]
    assert sticker_edl(monkeypatch, "notion").popups[0].content == "si:notion"  # a bare brand name still gets its prefix
    assert sticker_edl(monkeypatch, "si:definitely-not-a-brand-xyz").popups == []


def test_a_sticker_claims_no_time_so_it_may_sit_on_a_graphic_or_pop_up(monkeypatch):
    monkeypatch.setattr(planner.library, "load_index", lambda: [*ASSETS, MASCOT])
    ws = words_from("one two three four five six seven eight nine ten eleven twelve")
    d = decisions(popups=[planner.PopUpPick(kind="title", content="A *title*", from_word=2, to_word=8, position="top"),
                          planner.PopUpPick(kind="logo", content="overlays/mascot.webm", from_word=3, to_word=6,
                                            position="top-right")])
    assert sorted(p.kind for p in planner.to_edl("t", "m", segs(6.0), ws, d).popups) == ["logo", "title"]
