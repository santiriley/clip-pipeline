"""Where the roundup inhales sit, and that we duck and trim them. No ElevenLabs, no ffmpeg."""
from capmap.tts import BREATH_GAIN, LEAD_KEEP, PAUSE_CAP, breath_spans, breath_volume_expr, excess_cuts, lead_in, shift_words_for_cuts


def words(*pairs):
    return [{"text": "w", "start": a, "end": b} for a, b in pairs]


def test_lead_in_cuts_the_inhale_and_keeps_a_short_attack():
    # ElevenLabs often starts the first word around 0.25s; the inhale is the silence before it.
    assert lead_in(words((0.25, 0.40), (0.48, 0.70))) == round(0.25 - LEAD_KEEP, 3)
    assert lead_in(words((0.01, 0.20))) == 0.0
    assert lead_in([]) == 0.0


def test_breath_spans_cover_the_clip_edge_and_a_between_word_gasp():
    spans = breath_spans(words((0.28, 0.50), (0.70, 0.90)))
    assert spans[0] == (0.0, 0.27)  # inhale before the first word
    assert any(abs(a - 0.52) < 0.001 and abs(b - 0.685) < 0.001 for a, b in spans)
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


def test_duck_fades_instead_of_muting_the_pause():
    expr = breath_volume_expr([(0.50, 0.80), (1.20, 9999)])
    assert f"1-{1 - BREATH_GAIN:.3f}*" in expr
    assert "\\," in expr  # ffmpeg volume expressions escape commas
    assert BREATH_GAIN >= 0.3  # 0.04 turned the pause into a hole
