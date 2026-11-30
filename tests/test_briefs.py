from pipeline import briefs, config


def test_subfolder_brief_is_found_and_saved_in_place(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS", tmp_path)
    (tmp_path / "ugc").mkdir()
    (tmp_path / "ugc" / "demo.brief.md").write_text("---\nid: demo\nhook: Hi\nstatus: idea\n---\n\nBody\n")
    (tmp_path / "ugc" / "README.md").write_text("not a brief")

    briefs.set_status("demo", "planned")

    assert briefs.load("demo").status == "planned"
    assert [b.id for b in briefs.all_briefs()] == ["demo"]
    assert not (tmp_path / "demo.brief.md").exists()


def test_new_brief_goes_in_top_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS", tmp_path / "briefs")

    assert briefs.Brief(id="fresh").save() == tmp_path / "briefs" / "fresh.brief.md"
