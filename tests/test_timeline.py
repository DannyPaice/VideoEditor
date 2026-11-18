import pytest

from pipeline.edl import Segment
from pipeline.timeline import RawWord, output_duration, remap_words, src_to_out

SEGS = [Segment(src_start=1.0, src_end=2.0), Segment(src_start=5.0, src_end=6.5)]


@pytest.mark.parametrize("src,out", [(1.0, 0.0), (1.5, 0.5), (5.0, 1.0), (6.5, 2.5), (3.0, None), (0.2, None)])
def test_src_to_out(src, out):
    assert src_to_out(src, SEGS) == out


def test_output_duration():
    assert output_duration(SEGS) == 2.5


def test_words_in_cuts_are_dropped_and_rest_shifted():
    words = [RawWord("keep", 1.2, 1.5), RawWord("gone", 3.0, 3.3), RawWord("later", 5.1, 5.4)]
    out = remap_words(words, SEGS)
    assert [(x.text, x.start, x.end) for x in out] == [("keep", 0.2, 0.5), ("later", 1.1, 1.4)]


def test_word_straddling_cut_is_clamped():
    out = remap_words([RawWord("edge", 1.8, 2.1)], SEGS)
    assert len(out) == 1 and out[0].end > out[0].start
