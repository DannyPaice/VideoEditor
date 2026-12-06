import json

import pytest

from pipeline import config, transcribe
from pipeline.timeline import RawWord


def w(text, start, end=None):
    return RawWord(text=text, start=start, end=start + 0.3 if end is None else end)


def speech(n=5, t0=0.0):
    return [w(f"word{i}", t0 + i * 0.4) for i in range(n)]


def test_a_run_of_zero_length_words_is_dropped():
    junk = [w("after", 9.0, 9.0), w("reading", 9.0, 9.0)] * 4
    got = transcribe.drop_hallucinations([*speech(), *junk])
    assert [x.text for x in got] == [f"word{i}" for i in range(5)]


def test_the_loop_in_the_real_take_is_removed_whole():
    """Shape of the real one: zero-length words, a few with a sliver of time, the clock creeping, one stretched word."""
    junk = [w("Nice", 85.62, 85.62), w("work", 85.62, 85.62)]
    for k in range(30):
        junk += [w("after", 85.62 + k * 0.001, 85.62 + k * 0.001), w("reading", 85.64, 85.66 if k % 10 == 9 else 85.64)]
    junk += [w("after", 85.72, 85.92), w("after", 85.92, 88.54)]
    speech_words = [w("you.", 85.42, 85.62)]
    got = transcribe.drop_hallucinations([*speech(), *speech_words, *junk])
    assert [x.text for x in got] == [f"word{i}" for i in range(5)] + ["you."]


def test_ordinary_speech_right_after_a_glitch_is_kept():
    glitch = [w("x", 3.0, 3.0)] * 4
    words = [*speech(3), *glitch, w("hello", 3.2, 3.55), w("there", 3.6, 3.9), w("friend", 4.0, 4.4)]
    got = [x.text for x in transcribe.drop_hallucinations(words)]
    assert got[-3:] == ["hello", "there", "friend"]  # normal lengths: these are words, even this close to the glitch


def test_the_stretched_word_that_ends_the_loop_goes_too():
    tail = [w("Nice", 9.0, 9.0), w("work", 9.0, 9.0), w("at", 9.0, 9.0), w("after", 9.3, 12.0)]
    assert [x.text for x in transcribe.drop_hallucinations([*speech(), *tail])] == [f"word{i}" for i in range(5)]


def test_a_long_real_word_after_ordinary_speech_is_kept():
    words = [*speech(), w("sooooo", 3.0, 4.5)]
    assert transcribe.drop_hallucinations(words) == words


def test_one_or_two_odd_timestamps_are_not_a_hallucination():
    words = [*speech(2), w("um", 1.0, 1.0), w("uh", 1.0, 1.0), *speech(2, 1.2)]
    assert transcribe.drop_hallucinations(words) == words  # fewer than three in a row: left alone


def test_a_hallucination_in_the_middle_is_cut_and_the_speech_either_side_stays():
    junk = [w("x", 2.0, 2.0)] * 4
    got = transcribe.drop_hallucinations([*speech(3), *junk, *speech(3, 5.0)])
    assert len(got) == 6 and all(not x.text == "x" for x in got)


def test_clean_text_with_nothing_wrong_is_unchanged():
    assert transcribe.drop_hallucinations(speech()) == speech()
    assert transcribe.drop_hallucinations([]) == []


def test_spelling_fixes_ignore_case_and_keep_punctuation():
    words = [w("GrofBot", 0), w("grofbot,", 1), w("(GROFBOT)", 2), w("Roller", 3), w("rollers", 4), w("Larry.", 5)]
    got = transcribe.apply_fixes(words, {"GrofBot": "Grok Bot", "Roller": "Rolo"})
    assert [x.text for x in got] == ["Grok Bot", "Grok Bot,", "(Grok Bot)", "Rolo", "rollers", "Larry."]
    assert [(x.start, x.end) for x in got] == [(x.start, x.end) for x in words]  # timings untouched


def test_the_cached_transcript_is_cleaned_every_time_without_rewriting_it(tmp_path, monkeypatch):
    raw = [*speech(3), w("GrofBot", 1.4), *[w("after", 5.0, 5.0)] * 5]
    wav = tmp_path / "audio.wav"
    wav.write_bytes(b"x")
    cache = tmp_path / "transcript.json"
    cache.write_text(json.dumps([x.__dict__ for x in raw]))
    got = transcribe.transcribe(wav)
    assert [x.text for x in got] == ["word0", "word1", "word2", "Grok Bot"]
    assert len(json.loads(cache.read_text())) == len(raw)  # the cache still has Whisper's own output


def test_the_real_config_has_the_grok_fixes():
    fixes = config.load()["transcription"]["fixes"]
    assert fixes["GrofBot"] == "Grok Bot" and fixes["Roller"] == "Rolo"
