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
