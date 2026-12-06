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
