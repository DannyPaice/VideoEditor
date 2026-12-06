import json

import pytest
from typer.testing import CliRunner

from pipeline import briefs, cli, config, graphics_agent as ga, handoff, planner, steps
from pipeline.edl import Word


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    monkeypatch.setattr(config, "BRIEFS", tmp_path / "briefs")
    monkeypatch.setattr(handoff, "IDEAS_REQUEST", tmp_path / "briefs" / "_ideas-request.md")
    monkeypatch.setattr(handoff, "IDEAS_RESPONSE", tmp_path / "briefs" / "_ideas-response.json")
    monkeypatch.setattr(planner.library, "load_index", lambda: [])
    (tmp_path / "briefs").mkdir()
    return tmp_path


def words(n=12, step=0.5):
    return [Word(text=f"w{i}", start=i * step, end=i * step + 0.4) for i in range(n)]


def decisions(**kw):
    base = dict(hook="h", emphasis=[], graphics=[], broll=[], popups=[], sfx=[], music="")
    return planner.Decisions(**{**base, **kw})


def custom_pick(title="Spin It", from_word=7, to_word=11):
    return planner.GraphicPick(template="custom", title=title, from_word=from_word, to_word=to_word, values=[],
                               style="boxes", language="", code="", nodes=[], edges=[], description="spin",
                               ops=[planner.GraphicOpPick(op="beat", at_word=8, value=None, i=None, j=None,
                                                          label="", lines=[], ids=[])])


def test_request_contains_everything_claude_code_needs(sandbox):
    ws = words()
    handoff.write_request("vid", ws, [], briefs.Brief(id="vid", urls=["https://docs.x.dev"]), "punchier")
    text = (config.WORK / "vid" / "handoff.md").read_text()
    for needle in ["[0]w0", "[11]w11", "work/vid/decisions.json", '"GraphicPick"', "work/vid/needs.json",
                   "https://docs.x.dev", "punchier", "Editing rules", "graphic-check vid"]:
        assert needle in text, needle


def test_needs_not_offered_once_visuals_gathered(sandbox):
    (config.work_dir("vid") / "needs.json").write_text('{"needs": []}')
    handoff.write_request("vid", words(), [], None, None)
    assert "already been gathered" in (config.WORK / "vid" / "handoff.md").read_text()


def test_decisions_round_trip_and_stale_transcript_is_rejected(sandbox):
    ws = words()
    handoff.write_request("vid", ws, [], None, None)
    path = config.WORK / "vid" / "decisions.json"
    assert handoff.read_decisions("vid", ws) is None
    path.write_text(decisions(emphasis=[3]).model_dump_json())
    assert handoff.read_decisions("vid", ws).emphasis == [3]
    changed = words(13)  # transcript changed (e.g. new deadspace settings): indices no longer line up
    assert handoff.read_decisions("vid", changed) is None
    assert not path.exists() and path.with_suffix(".stale.json").exists()


def test_invalid_decisions_give_readable_error(sandbox):
    ws = words()
    handoff.write_request("vid", ws, [], None, None)
    (config.WORK / "vid" / "decisions.json").write_text('{"hook": "x", "graphics": [{"template": "pie"}]}')
    with pytest.raises(handoff.HandoffInvalid, match="emphasis"):
        handoff.read_decisions("vid", ws)


def test_custom_pick_without_component_becomes_text_popup(sandbox):
    d = decisions(graphics=[custom_pick()])
    built = steps.build_custom_graphics("vid", words(), d, 10.0, mode="handoff", log=lambda *_: None)
    assert built == {} and [p.content for p in d.popups] == ["Spin It"]


def test_custom_pick_with_valid_component_is_used(sandbox):
    from tests.test_graphics import GOOD

    name = ga.component_name("Spin It", 0)
    path = ga.write_component("pytest-handoff", name, GOOD.replace("Thing0", name))
    try:
        d = decisions(graphics=[custom_pick()])
        built = steps.build_custom_graphics("pytest-handoff", words(), d, 10.0, mode="handoff", log=lambda *_: None)
        assert built == {0: f"pytest-handoff/{name}"} and d.popups == []
    finally:
        ga.remove_component(path)


def test_rules_mode_never_touches_claude_or_agent(sandbox, monkeypatch):
    monkeypatch.setattr(ga, "build", lambda *a, **k: pytest.fail("agent called in rules mode"))
    d = decisions(graphics=[custom_pick()])
    steps.build_custom_graphics("vid", words(), d, 10.0, mode="rules", log=lambda *_: None)


def test_ideas_handoff_round_trip(sandbox):
    assert handoff.ideas_handoff(2, "graphs") is None
    assert "graphs" in handoff.IDEAS_REQUEST.read_text()
    handoff.IDEAS_RESPONSE.write_text(json.dumps({"ideas": [{
        "slug": "bfs-vs-dfs", "hook": "BFS or DFS?", "talking_points": ["a"], "script": "s",
        "broll_tags": ["graph"], "shot_notes": "desk", "cta": "follow"}]}))
    made = handoff.ideas_handoff(2, "graphs")
    assert [b.id for b in made] == ["bfs-vs-dfs"]
    assert briefs.load("bfs-vs-dfs").hook == "BFS or DFS?"
    assert not handoff.IDEAS_RESPONSE.exists() and not handoff.IDEAS_REQUEST.exists()


@pytest.mark.parametrize("args,default,expected", [
    ([], "api", "api"), ([], "handoff", "handoff"), (["--handoff"], "api", "handoff"),
    (["--api"], "handoff", "api"), (["--no-claude"], "api", "rules"), (["--rules"], "handoff", "rules"),
])
def test_flags_override_config_default(monkeypatch, args, default, expected):
    seen = {}
    monkeypatch.setattr(cli.config, "load", lambda: {"planning_mode": default})
    monkeypatch.setattr(cli.steps, "find_raw", lambda v: v)
    monkeypatch.setattr(cli.steps, "plan", lambda raw, notes=None, mode=None, fmt=None: seen.update(mode=mode))
    result = CliRunner().invoke(cli.app, ["plan", "vid", *args])
    assert result.exit_code == 0 and seen["mode"] == expected


def test_conflicting_flags_rejected():
    assert CliRunner().invoke(cli.app, ["plan", "vid", "--api", "--handoff"]).exit_code == 1


@pytest.mark.parametrize("payload", [{"needs": [{"kind": "logo", "query": "Python", "purpose": "p", "full_frame": False}]},
                                     [{"kind": "logo", "query": "Python", "purpose": "p", "full_frame": False}]])
def test_needs_cache_accepts_handoff_and_api_shapes(sandbox, payload):
    from pipeline.sources import needs as needs_mod
    (config.work_dir("vid") / "needs.json").write_text(json.dumps(payload))
    assert [n.query for n in needs_mod.plan_needs("vid", words(), None)] == ["Python"]


def test_full_handoff_path_never_calls_anthropic(tmp_path, monkeypatch):
    """plan → needs fetch → approve → plan with decisions + custom graphic, with a key set: zero API clients."""
    from pipeline import claude as claude_mod, ingest as ingest_mod, library as lib
    from pipeline.timeline import RawWord
    from tests.test_graphics import GOOD

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-dummy")
    made = []

    def no_client(*a, **k):
        made.append(1)
        raise AssertionError("Anthropic client constructed in handoff mode")
    monkeypatch.setattr(claude_mod.anthropic, "Anthropic", no_client)
    monkeypatch.setattr(ga.anthropic, "Anthropic", no_client)

    monkeypatch.setattr(config, "ROOT", tmp_path)
    for name in ("WORK", "LIBRARY", "BRIEFS", "INBOX"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
    monkeypatch.setattr(lib, "INDEX", tmp_path / "library" / "index.json")
    monkeypatch.setattr(lib, "PROVENANCE", tmp_path / "library" / "provenance.json")
    monkeypatch.setattr(lib, "publish_to_render", lambda *a, **k: None)
    from pipeline import jumps
    monkeypatch.setattr(jumps, "detect", lambda master: [])  # the stand-in master is not a real video
    (tmp_path / "library").mkdir()

    vid = "pytest-nokey"
    spoken = "binary search trees insert eight then three then search in Python ok done".split()
    raw_words = [RawWord(w, 3.5 + i * 0.5, 3.9 + i * 0.5) for i, w in enumerate(spoken)]
    monkeypatch.setattr(steps, "ingest", lambda raw, size=None: ingest_mod.Ingested(vid, tmp_path / "m.mp4", tmp_path / "a.wav", 12.0))
    monkeypatch.setattr(steps, "transcribe", lambda wav: raw_words)
    monkeypatch.setattr(steps.deadspace, "detect_silences", lambda wav: [])
    run = lambda: steps.plan(tmp_path / f"{vid}.mp4", mode="handoff", log=lambda *_: None)  # noqa: E731

    with pytest.raises(handoff.AwaitingHandoff):
        run()                                                       # round 1: request written
    (config.WORK / vid / "needs.json").write_text(json.dumps(
        {"needs": [{"kind": "logo", "query": "Python", "purpose": "p", "full_frame": False}]}))
    with pytest.raises(steps.AwaitingApproval, match="--handoff"):
        run()                                                       # logo fetched, awaiting approval
    assert CliRunner().invoke(cli.app, ["approve", vid, "1", "--handoff"]).exit_code == 0
    with pytest.raises(handoff.AwaitingHandoff):
        run()                                                       # round 2: request with bigger library
    logo = next(a.path for a in lib.load_index() if a.origin == "Python")

    name = ga.component_name("Spin It", 0)
    comp = ga.write_component(vid, name, GOOD.replace("Thing0", name))
    try:
        (config.WORK / vid / "decisions.json").write_text(decisions(
            graphics=[custom_pick(from_word=0, to_word=6)],
            popups=[planner.PopUpPick(kind="image", content=logo, from_word=11, to_word=12, position="top")],
        ).model_dump_json())
        run()
        edl = steps.load_edl(vid)
        assert edl.graphics[0].spec.component == f"{vid}/{name}"
        assert edl.popups[0].content == logo
    finally:
        ga.remove_component(comp)
    assert made == []


def test_api_mode_without_any_credentials_falls_back(monkeypatch):
    """No key and no profile: the SDK raises TypeError, which must become ClaudeUnavailable, not a crash."""
    from pipeline import claude as claude_mod

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("HOME", "/nonexistent-home-for-test")
    with pytest.raises(claude_mod.ClaudeUnavailable, match="No Anthropic credentials"):
        claude_mod.ask("hi", planner.Decisions, system="s")
