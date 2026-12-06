from pipeline import sound
from pipeline.edl import EDL, BRoll, PopUp, Segment

CFG = {"auto": True, "palette": {"section": {"asset": "sfx/whoosh.mp3"}, "popup": {"asset": "sfx/pop.mp3"}},
       "formats": {"road-to-1k-v1": {"section": {"asset": "sfx/click.mp3"}}}}
KNOWN = {"sfx/whoosh.mp3", "sfx/pop.mp3", "sfx/click.mp3"}


def _edl(fmt):
    return EDL(video_id="v", source="media/v.mp4", format=fmt, fps=30, width=1920, height=1080, duration=10,
               segments=[Segment(src_start=0, src_end=10)], words=[],
               broll=[BRoll(asset="broll/a.mov", start=2, end=4)],
               popups=[PopUp(kind="title", content="x", start=6, end=8)])


def test_red_titles_can_be_silent_while_gold_and_white_ones_pop():
    cfg = {**CFG, "formats": {"road-to-1k-v1": {"silent_red_titles": True}}}
    edl = _edl("road-to-1k-v1")
    edl.broll = []
    edl.popups = [PopUp(kind="title", content=c, start=t, end=t + 1)
                  for t, c in ((1, "take the *next step*"), (3, "make *$1,000*"), (5, "Editing\nLighting"))]
    assert [s.start for s in sound.design(edl, [], cfg, KNOWN)] == [3, 5]


def test_format_swaps_only_the_sounds_it_names():
    assert [s.asset for s in sound.design(_edl("road-to-1k-v1"), [], CFG, KNOWN)] == ["sfx/click.mp3", "sfx/pop.mp3"]
    assert [s.asset for s in sound.design(_edl("notebook-v3"), [], CFG, KNOWN)] == ["sfx/whoosh.mp3", "sfx/pop.mp3"]


# --- bot characters pop, brand logos stay quiet, and b-roll no longer whooshes ----------------------------------------

CHAR_CFG = {"auto": True, "palette": {"section": {"asset": "sfx/click.mp3"}, "popup": {"asset": "sfx/pop.mp3"},
                                      "character": {"asset": "sfx/pop.mp3", "volume": 0.3}}}
CHAR_KNOWN = {"sfx/click.mp3", "sfx/pop.mp3"}


def _stickers(*contents):
    edl = EDL(video_id="v", source="media/v.mp4", format="notebook-v3", fps=30, width=1080, height=1920, duration=20,
              segments=[Segment(src_start=0, src_end=20)], words=[])
    edl.popups = [PopUp(kind="logo", content=c, start=2 + 3 * i, end=3.5 + 3 * i) for i, c in enumerate(contents)]
    return edl


def test_a_bot_character_sticker_pops():
    got = sound.design(_stickers("overlays/grok-bot-mascot-red-triangle.webm", "overlays/grok-bot-character-black.webm"),
                       [], CHAR_CFG, CHAR_KNOWN)
    assert [(s.start, s.asset) for s in got] == [(2.0, "sfx/pop.mp3"), (5.0, "sfx/pop.mp3")]


def test_brand_logo_stickers_stay_silent():
    edl = _stickers("si:notion", "overlays/notion-logo-sticker.png", "overlays/gmail-logo-sticker.png")
    assert sound.design(edl, [], CHAR_CFG, CHAR_KNOWN) == []


def test_what_counts_as_a_character_is_configurable():
    edl = _stickers("overlays/notion-logo-sticker.png")
    got = sound.design(edl, [], {**CHAR_CFG, "character_pattern": "notion"}, CHAR_KNOWN)
    assert [s.asset for s in got] == ["sfx/pop.mp3"]


def test_the_shipped_palette_clicks_on_b_roll_and_pops_on_characters():
    from pipeline import config
    palette = config.load()["sound"]["palette"]
    assert "click" in palette["section"]["asset"] and "whoosh" not in palette["section"]["asset"]
    assert palette["character"]["asset"] == "sfx/pop-popup-bubble.mp3"
