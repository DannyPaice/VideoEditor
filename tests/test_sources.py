import base64
import io
import json
import subprocess
import urllib.error

import pytest

from pipeline import briefs, config, library
from pipeline.sources import candidates, imagegen, logos, needs


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Point work/ and library/ at a temp dir so tests never touch real media."""
    monkeypatch.setattr(config, "WORK", tmp_path / "work")
    monkeypatch.setattr(config, "LIBRARY", tmp_path / "library")
    monkeypatch.setattr(library, "INDEX", tmp_path / "library" / "index.json")
    monkeypatch.setattr(library, "PROVENANCE", tmp_path / "library" / "provenance.json")
    monkeypatch.setattr(library, "publish_to_render", lambda *a, **k: None)
    (tmp_path / "library").mkdir()
    return tmp_path


@pytest.mark.parametrize("name,slug", [("PostgreSQL", "postgresql"), ("Postgres", "postgresql"),
                                       ("Node.js", "nodedotjs"), ("C++", "cplusplus"), ("Python", "python")])
def test_logo_resolution(name, slug):
    assert logos.resolve(name)["slug"] == slug


def test_unknown_logo_is_none():
    assert logos.resolve("definitely-not-a-brand-xyz") is None


def test_logo_renders_png(tmp_path):
    out = tmp_path / "pg.png"
    icon = logos.fetch("PostgreSQL", out)
    assert icon["hex"] and out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def _png(path):
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    return path


def test_approve_moves_chosen_records_provenance_and_deletes_rest(sandbox):
    c1 = candidates.add("vid", "logo", _png(sandbox / "a.png"), source="simple-icons", licence="L1",
                        origin="PostgreSQL", purpose="p")
    c2 = candidates.add("vid", "generated", _png(sandbox / "b.png"), source="gemini-image", licence="L2",
                        origin="prompt", purpose="p", full_frame=True)
    added = candidates.decide("vid", [c1.n], use_vision=False)
    assert added == ["overlays/fetched/logo/postgresql-vid-01.png"]
    assert not (candidates.cand_dir("vid") / c2.file).exists()
    prov = json.loads(library.PROVENANCE.read_text())
    assert prov[added[0]]["origin"] == "PostgreSQL" and prov[added[0]]["licence"] == "L1"
    assert candidates.pending("vid") == []
    # Without vision tagging the planner must still be able to tell what this file is.
    asset = next(a for a in library.load_index() if a.path == added[0])
    assert "postgresql" in asset.tags and asset.description == "p" and asset.origin == "PostgreSQL"
    assert "(of: PostgreSQL)" in library.compact_for_prompt([asset])


def test_full_frame_generated_goes_to_broll(sandbox):
    c = candidates.add("vid", "generated", _png(sandbox / "g.png"), source="gemini-image", licence="L",
                       origin="x", purpose="p", full_frame=True)
    assert candidates.decide("vid", [c.n], use_vision=False) == ["broll/fetched/generated/x-vid-01.png"]


def test_screenshots_become_broll(sandbox):
    c = candidates.add("vid", "screenshot", _png(sandbox / "s.png"), source="screenshot", licence="L",
                       origin="https://docs.python.org/3/library/bisect.html", purpose="p")
    [rel] = candidates.decide("vid", [c.n], use_vision=False)
    assert rel.startswith("broll/fetched/screenshot/docs-python-org-3-library-bisect")


def test_contact_sheet_renders(sandbox):
    out = sandbox / "logo.png"
    logos.fetch("Python", out)
    candidates.add("vid", "logo", out, source="simple-icons", licence="L", origin="Python", purpose="p")
    sheet = candidates.contact_sheet("vid")
    assert sheet and sheet.read_bytes()[:4] == b"\x89PNG"


def test_screenshot_url_must_be_in_brief(sandbox, monkeypatch):
    called = []
    monkeypatch.setattr(needs.screenshots, "screenshot", lambda url, out: called.append(url))
    brief = briefs.Brief(id="vid", urls=["https://docs.example.com/page"])
    n = needs.Need(kind="screenshot", query="https://evil.example.com", purpose="p", full_frame=False)
    logs = []
    assert needs.fetch_needs("vid", [n], brief, log=logs.append) == 0
    assert called == [] and "not in the brief" in logs[0]


def test_imagegen_skips_cleanly_without_key(sandbox, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    n = needs.Need(kind="generated", query="a server on fire", purpose="p", full_frame=True)
    logs = []
    assert needs.fetch_needs("vid", [n], None, log=logs.append) == 0
    assert "OPENROUTER_API_KEY" in logs[0]
    with pytest.raises(imagegen.ImageGenUnavailable):
        imagegen.generate("x", sandbox / "x.png")


def _fake_openrouter(monkeypatch, reply):
    """Stand in for the network (and the billing): record each request and return `reply`."""
    sent = []

    def urlopen(request, timeout, context):
        sent.append(request)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps({"data": [{"b64_json": base64.b64encode(reply).decode()}]}).encode())

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(imagegen.urllib.request, "urlopen", urlopen)
    return sent


def test_imagegen_openrouter_request_and_cache(sandbox, monkeypatch):
    png = imagegen.PNG_MAGIC + b"pixels"
    sent = _fake_openrouter(monkeypatch, png)
    imagegen.generate("a server on fire", sandbox / "a.png", "1:1")
    imagegen.generate("a server on fire", sandbox / "b.png", "1:1")
    assert len(sent) == 1  # the repeat came from the cache, so it isn't billed again
    assert (sandbox / "a.png").read_bytes() == (sandbox / "b.png").read_bytes() == png
    assert sent[0].full_url == imagegen.OPENROUTER_URL
    assert sent[0].get_header("Authorization") == "Bearer test-key"
    body = json.loads(sent[0].data)
    assert body["model"] == config.load()["image_gen"]["model"]
    assert body["aspect_ratio"] == "1:1" and body["resolution"] == "1K"
    assert body["prompt"].startswith("a server on fire. Style: ")


def test_imagegen_converts_jpeg_to_png(sandbox, monkeypatch):
    jpg = sandbox / "src.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=16x16", "-frames:v", "1", str(jpg)],
                   check=True)
    _fake_openrouter(monkeypatch, jpg.read_bytes())
    imagegen.generate("x", sandbox / "x.png")
    assert (sandbox / "x.png").read_bytes().startswith(imagegen.PNG_MAGIC)


def test_imagegen_reports_openrouter_error_without_caching(sandbox, monkeypatch):
    body = io.BytesIO(b'{"error": {"message": "Insufficient credits"}}')
    _fake_openrouter(monkeypatch, urllib.error.HTTPError(imagegen.OPENROUTER_URL, 402, "Payment Required", {}, body))
    with pytest.raises(imagegen.ImageGenUnavailable, match="402: Insufficient credits"):
        imagegen.generate("x", sandbox / "x.png")
    assert not list((config.WORK / ".imagegen-cache").glob("*"))


def test_landscape_brief_sets_wide_edl(tmp_path, monkeypatch):
    from pipeline import planner
    from pipeline.edl import Segment, Word
    seg = [Segment(src_start=0, src_end=2)]
    words = [Word(text="hi", start=0.1, end=0.5)]
    d = planner.Decisions.model_validate({"hook": "", "emphasis": [], "broll": [], "popups": [], "sfx": [],
                                          "graphics": [], "zooms": [], "pauses": [], "music": ""})
    edl = planner.to_edl("v", "media/v.mp4", seg, words, d, fmt="landscape-v1", size=(1920, 1080))
    assert (edl.width, edl.height, edl.format) == (1920, 1080, "landscape-v1")
    default = planner.to_edl("v", "media/v.mp4", seg, words, d)
    assert (default.width, default.height) == (1080, 1920)


def test_brief_orientation_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS", tmp_path)
    briefs.Brief(id="wide", orientation="landscape", body="## Script\n\nhi").save()
    assert briefs.load("wide").landscape and not briefs.Brief(id="x").landscape
