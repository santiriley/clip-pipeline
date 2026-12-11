"""Where the roundup inhales sit, and that we duck and trim them. No ElevenLabs, no ffmpeg."""
import numpy as np

from capmap.tts import BREATH_GAIN, FADE_UP, LEAD_KEEP, PAUSE_CAP, breath_spans, breath_volume_expr, excess_cuts, lead_in, shift_words_for_cuts, voiced_onsets


def words(*pairs):
    return [{"text": "w", "start": a, "end": b} for a, b in pairs]


def test_lead_in_cuts_the_inhale_and_keeps_a_short_attack():
    # ElevenLabs often starts the first word around 0.25s; the inhale is the silence before it.
    assert lead_in(words((0.25, 0.40), (0.48, 0.70))) == round(0.25 - LEAD_KEEP, 3)
    assert lead_in(words((0.01, 0.20))) == 0.0
    assert lead_in([]) == 0.0


def test_breath_spans_cover_the_clip_edge_and_a_between_word_gasp():
    spans = breath_spans(words((0.28, 0.50), (0.70, 0.90)))
    assert spans[0] == (0.0, 0.28)  # inhale before the first word
    assert any(abs(a - 0.52) < 0.001 and abs(b - 0.70) < 0.001 for a, b in spans)
    assert abs(spans[-1][0] - 0.94) < 0.001  # tail after the last word
    # a 50ms gap is a consonant, not a breath
    tight = breath_spans(words((0.05, 0.20), (0.24, 0.40)))
    assert all(a > 0.2 or b > 5 for a, b in tight[1:-1]) or len(tight) <= 2


def test_ordinary_gap_under_the_threshold_is_left_alone():
    spans = breath_spans(words((0.0, 0.30), (0.35, 0.60)))
    # first word starts at 0, so no leading span; 50ms is a consonant, not a breath
    assert spans == [(0.64, 9999)]
    # 100ms is still under the 120ms bar. Ducking it is what made the cuts gasp.
    assert breath_spans(words((0.20, 0.40), (0.50, 0.70)))[0][0] == 0.0
    assert len(breath_spans(words((0.20, 0.40), (0.50, 0.70)))) == 2


def test_a_long_midline_pause_is_capped_and_the_words_shift_with_it():
    words = [
        {"text": "circle.", "start": 2.18, "end": 2.58},
        {"text": "Now", "start": 3.08, "end": 3.30},
        {"text": "it's", "start": 3.30, "end": 3.52},
    ]
    cuts = excess_cuts(words)
    assert len(cuts) == 1
    removed = cuts[0][1] - cuts[0][0]
    assert abs((3.08 - 2.58) - PAUSE_CAP - removed) < 0.02
    shifted = shift_words_for_cuts(words, cuts)
    assert abs((shifted[1]["start"] - shifted[0]["end"]) - PAUSE_CAP) < 0.02
    # The word after the pause moves by the same amount as the pause itself.
    assert abs((words[2]["start"] - shifted[2]["start"]) - removed) < 0.001
    # A short gap is not a cut.
    assert excess_cuts([{"text": "a", "start": 0, "end": 0.2}, {"text": "b", "start": 0.4, "end": 0.6}]) == []


def test_duck_fades_down_slowly_and_comes_back_fast():
    expr = breath_volume_expr([(0.50, 0.80), (1.20, 9999)])
    assert f"1-{1 - BREATH_GAIN:.3f}*" in expr
    assert "\\," in expr  # ffmpeg volume expressions escape commas
    assert f"(0.800-t)/{FADE_UP:.3f}" in expr  # the restore ends at the span edge, in 12ms
    assert BREATH_GAIN <= 0.1  # 0.35 let the inhale through: the gasp on every pause


RATE = 16000


def clip(*parts):
    """(seconds, amplitude, kind) pieces: "tone" is a voiced word, "hiss" an inhale, "rest" silence."""
    rng = np.random.default_rng(1)
    out = []
    for sec, amp, kind in parts:
        n = int(sec * RATE)
        t = np.arange(n) / RATE
        if kind == "tone":
            out.append(amp * np.sin(2 * np.pi * 180 * t))
        elif kind == "hiss":
            out.append(amp * rng.standard_normal(n))
        else:
            out.append(np.zeros(n))
    return np.concatenate(out)


def test_the_inhale_before_a_word_stays_ducked_and_the_word_does_not():
    # As measured on cached takes: the inhale (a hiss ~28 dB under the voice) ends a little before the aligned start,
    # then a short silence, then the word, which the aligner puts 20ms early.
    pcm = clip((0.5, 0.5, "tone"), (0.3, 0, "rest"), (0.15, 0.02, "hiss"), (0.05, 0, "rest"), (0.4, 0.5, "tone"))
    ws = [{"text": "a", "start": 0.0, "end": 0.5}, {"text": "b", "start": 0.98, "end": 1.4}]
    on = voiced_onsets(pcm, RATE, ws)
    assert abs(on[1] - 1.00) <= 0.006
    end = breath_spans(ws, on)[0][1]
    assert end - FADE_UP >= 0.95  # the hiss (0.80 to 0.95) is fully down
    assert end <= 1.0  # and the word is at full volume from its first sound


def test_onset_is_clamped_moves_early_for_loud_speech_and_skips_words_without_a_pause():
    pcm = clip((0.5, 0.5, "tone"), (0.6, 0, "rest"), (0.4, 0.5, "tone"))
    late = [{"text": "a", "start": 0.0, "end": 0.5}, {"text": "b", "start": 0.98, "end": 1.4}]
    assert voiced_onsets(pcm, RATE, late)[1] == round(0.98 + 0.04, 3)  # real onset 1.10, clamped to +40ms
    early = [{"text": "a", "start": 0.0, "end": 0.5}, {"text": "b", "start": 1.14, "end": 1.4}]
    assert abs(voiced_onsets(pcm, RATE, early)[1] - 1.10) <= 0.006  # loud speech before the aligned start
    close = [{"text": "a", "start": 0.0, "end": 0.5}, {"text": "b", "start": 0.55, "end": 1.0}]
    assert 1 not in voiced_onsets(pcm, RATE, close)
    assert voiced_onsets(np.zeros(RATE * 2), RATE, late) == {}


def test_volume_expression_only_uses_two_argument_max():
    # ffmpeg's max() takes two arguments; a flat max(a,b,c) made every duck fail silently until Dec 11.
    import re as _re
    expr = breath_volume_expr([(0.1, 0.3), (0.5, 0.8), (1.0, 1.4), (2.0, 9999)])
    depth, i = 0, 0
    stack = []
    for m in _re.finditer(r"max\(|min\(|\(|\)|\\,", expr):
        tok = m.group()
        if tok in ("max(", "min(", "("):
            stack.append([tok, 0])
        elif tok == ")":
            name, commas = stack.pop()
            if name == "max(":
                assert commas == 1
        else:
            stack[-1][1] += 1


def test_volume_expression_parses_in_ffmpeg(tmp_path):
    import shutil
    import subprocess

    import pytest

    ff = shutil.which("ffmpeg")
    if not ff:
        pytest.skip("no ffmpeg")
    expr = breath_volume_expr([(0.0, 0.2), (0.5, 0.8), (1.0, 1.4), (1.9, 9999)])
    out = tmp_path / "o.wav"
    r = subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=200:d=2", "-af", f"volume=volume='{expr}':eval=frame",
                        str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
