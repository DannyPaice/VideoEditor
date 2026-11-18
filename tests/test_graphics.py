import pytest

from pipeline import graphics_agent as ga

GOOD = '''import React from "react";
import type { GeneratedGraphic } from "../index";
import { GraphicCard, Node, useTime } from "../../graphics/primitives";

export const Thing0: GeneratedGraphic = ({ spec, offset, len }) => {
  const { t } = useTime(offset);
  return <GraphicCard title={spec.title} len={len}><Node x={500} y={350} label={t > 1 ? "B" : "A"} /></GraphicCard>;
};
'''


def test_component_name_is_pascal_and_indexed():
    assert ga.component_name("avl rotation (left)", 2) == "AvlRotationLeft2"
    assert ga.component_name("3 tier arch", 0) == "G3TierArch0"


def test_good_component_passes_static_check():
    assert ga.static_check(GOOD, "Thing0") == []


@pytest.mark.parametrize("bad", [
    'import fs from "fs";',
    "fetch('https://x')",
    "const r = Math.random();",
    "setTimeout(() => {}, 10)",
    'const x = require("child_process")',
    "<img src='https://x/y.png' />",
    "const m = await import('x')",
])
def test_static_check_rejects_unsafe_or_nondeterministic_code(bad):
    assert ga.static_check(GOOD + "\n" + bad, "Thing0")


def test_static_check_requires_named_export():
    assert ga.static_check(GOOD.replace("Thing0", "Other"), "Thing0")


def test_write_typecheck_register_and_remove(monkeypatch, tmp_path):
    """Real tsc run against the render project: a valid component typechecks and is registered."""
    path = ga.write_component("pytest-fixture", "Thing0", GOOD)
    try:
        assert '"pytest-fixture/Thing0"' in (ga.GEN_DIR / "index.ts").read_text()
        assert ga.typecheck(path) == []
    finally:
        ga.remove_component(path)
    assert "pytest-fixture" not in (ga.GEN_DIR / "index.ts").read_text()


def test_agent_loop_end_to_end_with_scripted_api(monkeypatch):
    """Drive build() against a mock API: tool names dispatch, stills come back as images, errors are flagged."""
    import json as _json

    import anthropic
    import httpx2

    from pipeline.edl import CustomSpec

    name = ga.component_name("Agent Loop", 0)
    code = GOOD.replace("Thing0", name)
    script = [
        ("finish", {"summary": "too early"}),          # must be rejected with is_error
        ("write_component", {"code": code}),
        ("typecheck", {}),
        ("render_stills", {"times": [0.5, 2.0]}),
        ("finish", {"summary": "A then B"}),
    ]
    requests = []

    def handler(req):
        body = _json.loads(req.content)
        requests.append(body)
        k = len(requests) - 1
        if k < len(script):
            tool, args = script[k]
            content = [{"type": "tool_use", "id": f"tu{k}", "name": tool, "input": args}]
            stop = "tool_use"
        else:
            content, stop = [{"type": "text", "text": "done"}], "end_turn"
        return httpx2.Response(200, json={"id": f"m{k}", "type": "message", "role": "assistant", "model": "m",
                                          "content": content, "stop_reason": stop,
                                          "usage": {"input_tokens": 1, "output_tokens": 1}})

    real = anthropic.Anthropic
    monkeypatch.setattr(ga.anthropic, "Anthropic", lambda: real(
        api_key="x", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))))
    spec = CustomSpec(template="custom", title="Agent Loop", component="pending", beats=[1.0])
    key = ga.build("pytest-agent", 0, "two nodes", spec, 0.0, 3.0, log=lambda *_: None)
    try:
        assert key == f"pytest-agent/{name}"
        assert [t["name"] for t in requests[0]["tools"]] == ["write_component", "typecheck", "render_stills", "finish"]
        results = lambda k: [b for m in requests[k]["messages"] for b in (m["content"] if isinstance(m["content"], list) else [])
                             if isinstance(b, dict) and b.get("type") == "tool_result"]  # noqa: E731
        assert results(1)[-1]["is_error"] is True                       # premature finish rejected
        still_result = results(4)[-1]
        kinds = [b["type"] for b in still_result["content"]]
        assert kinds.count("image") == 2                                 # stills travel back as images
        assert requests[0].get("fallbacks") == "default"
        assert len(requests) <= len(script) + 1                          # loop stopped after finish
    finally:
        ga.remove_component(ga.GEN_DIR / "pytest-agent" / f"{name}.tsx")
        import shutil
        shutil.rmtree(ga.config.WORK / "pytest-agent", ignore_errors=True)


def test_agent_that_never_finishes_leaves_nothing_behind(monkeypatch):
    import json as _json

    import anthropic
    import httpx2

    from pipeline.edl import CustomSpec

    name = ga.component_name("Quitter", 1)
    calls = []

    def handler(req):
        calls.append(1)
        content, stop = ([{"type": "tool_use", "id": "t0", "name": "write_component",
                           "input": {"code": GOOD.replace("Thing0", name)}}], "tool_use") if len(calls) == 1 \
            else ([{"type": "text", "text": "giving up"}], "end_turn")
        return httpx2.Response(200, json={"id": "m", "type": "message", "role": "assistant", "model": "m",
                                          "content": content, "stop_reason": stop,
                                          "usage": {"input_tokens": 1, "output_tokens": 1}})

    real = anthropic.Anthropic
    monkeypatch.setattr(ga.anthropic, "Anthropic", lambda: real(
        api_key="x", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))))
    spec = CustomSpec(template="custom", title="Quitter", component="pending", beats=[])
    try:
        assert ga.build("pytest-quit", 1, "x", spec, 0.0, 3.0, log=lambda *_: None) is None
        assert not (ga.GEN_DIR / "pytest-quit").exists()
        assert "pytest-quit" not in (ga.GEN_DIR / "index.ts").read_text()
    finally:
        import shutil
        shutil.rmtree(ga.config.WORK / "pytest-quit", ignore_errors=True)
