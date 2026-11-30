import pytest

from pipeline.deadspace import keep_ranges, speech_words
from pipeline.timeline import RawWord


def w(text, start, end):
    return RawWord(text, start, end)


def test_long_silence_is_cut_with_padding():
    words = [w("hello", 0.5, 0.9), w("world", 0.95, 1.3), w("again", 3.0, 3.4)]
    segs = keep_ranges(words, 5.0, min_gap_ms=350, pad_ms=100)
    assert [(s.src_start, s.src_end) for s in segs] == [(0.4, 1.4), (2.9, 3.5)]


def test_short_gap_is_kept():
    words = [w("a", 1.0, 1.2), w("b", 1.4, 1.6)]
    assert len(keep_ranges(words, 3.0, min_gap_ms=350, pad_ms=0)) == 1


def test_fillers_removed_and_create_cut():
    words = [w("so", 0.0, 0.3), w("um,", 0.5, 1.4), w("yes", 1.6, 1.9)]
    segs = keep_ranges(words, 2.0, min_gap_ms=350, pad_ms=0, filler_words=["um"])
    assert [(s.src_start, s.src_end) for s in segs] == [(0.0, 0.3), (1.6, 1.9)]


def test_repeated_word_keeps_second_take():
    words = [w("the", 0.0, 0.2), w("the", 0.5, 0.7), w("plan", 0.75, 1.0)]
    kept = speech_words(words, [], drop_repeats=True)
    assert [(k.text, k.start) for k in kept] == [("the", 0.5), ("plan", 0.75)]


def test_padding_clamped_to_bounds_and_merged():
    words = [w("a", 0.05, 0.3), w("b", 0.8, 1.95)]
    segs = keep_ranges(words, 2.0, min_gap_ms=350, pad_ms=300)
    assert [(s.src_start, s.src_end) for s in segs] == [(0.0, 2.0)]


def test_no_speech_keeps_everything():
    segs = keep_ranges([w("um", 0, 1)], 4.0, filler_words=["um"])
    assert [(s.src_start, s.src_end) for s in segs] == [(0.0, 4.0)]


def test_numbers_are_speech():
    words = [w("from", 0.0, 0.2), w("3000", 0.25, 0.8), w("users", 0.85, 1.1)]
    assert [k.text for k in speech_words(words, ["um"], drop_repeats=True)] == ["from", "3000", "users"]


def test_word_end_clamped_to_following_silence():
    from pipeline.deadspace import clamp_to_silences
    out = clamp_to_silences([w("production", 1.0, 2.6), w("next", 3.0, 3.3)], [(1.8, 2.9)])
    assert (out[0].start, out[0].end) == (1.0, 1.8)
    assert (out[1].start, out[1].end) == (3.0, 3.3)


def test_word_start_inside_silence_moves_to_speech():
    from pipeline.deadspace import clamp_to_silences
    out = clamp_to_silences([w("so", 0.5, 1.6)], [(0.0, 1.2)])
    assert (out[0].start, out[0].end) == (1.2, 1.6)


# ---- pauses ----

from pipeline.deadspace import add_pauses  # noqa: E402
from pipeline.planner import PausePick  # noqa: E402
from pipeline.timeline import remap_words  # noqa: E402


def _cut(raw, duration=6.0, fillers=()):
    segs = keep_ranges(raw, duration, min_gap_ms=350, pad_ms=100, filler_words=list(fillers))
    return segs, remap_words(raw, segs)


def test_pause_restores_cut_silence_and_keeps_words():
    raw = [w("ten", 0.5, 0.9), w("minutes.", 0.95, 1.3), w("tip", 3.0, 3.3), w("one", 3.35, 3.6)]
    segs, words = _cut(raw)
    added = add_pauses(segs, raw, words, [PausePick(after_word=1, seconds=0.5)], 6.0)
    assert added == [(1, 0.5)]
    assert segs[0].src_end == 1.9  # 1.4 (padded) + 0.5
    after = remap_words(raw, segs)
    assert [x.text for x in after] == [x.text for x in words]
    assert after[2].start - after[1].end == pytest.approx(words[2].start - words[1].end + 0.5)


def test_pause_never_reaches_the_next_word_or_a_filler():
    raw = [w("done.", 0.5, 0.9), w("um", 1.6, 1.8), w("next", 3.0, 3.3)]
    segs, words = _cut(raw, fillers=["um"])
    add_pauses(segs, raw, words, [PausePick(after_word=0, seconds=1.0)], 6.0)
    assert segs[0].src_end <= 1.6 - 0.05 + 1e-9  # stops before the cut filler
    assert [x.text for x in remap_words(raw, segs)] == ["done.", "next"]


def test_pause_never_adds_sound_that_is_no_longer_in_the_transcript():
    # A sentence cut from the transcript starts at 1.72s, but no word is left to stop the pause before it.
    raw = [w("format.", 0.5, 0.9), w("Save", 5.0, 5.4)]
    segs, words = _cut(raw)
    silences = [(0.9, 1.25), (4.0, 5.0)]
    add_pauses(segs, raw, words, [PausePick(after_word=0, seconds=0.8)], 6.0, silences)
    assert segs[0].src_end == pytest.approx(1.2)  # stops inside the silence
    segs, words = _cut(raw)
    assert add_pauses(segs, raw, words, [PausePick(after_word=0, seconds=0.8)], 6.0, [(4.0, 5.0)]) == []


def test_pause_without_a_cut_is_skipped():
    raw = [w("a", 1.0, 1.2), w("b", 1.4, 1.6)]
    segs, words = _cut(raw, duration=3.0)
    assert add_pauses(segs, raw, words, [PausePick(after_word=0, seconds=0.5)], 3.0) == []


def test_multiple_pauses_apply_to_the_right_cuts():
    raw = [w("a", 0.5, 0.8), w("b", 2.0, 2.3), w("c", 4.0, 4.3)]
    segs, words = _cut(raw)
    added = add_pauses(segs, raw, words, [PausePick(after_word=0, seconds=0.4), PausePick(after_word=1, seconds=0.3)], 6.0)
    assert added == [(0, 0.4), (1, 0.3)]
    assert (segs[0].src_end, segs[1].src_end) == (1.3, 2.7)
