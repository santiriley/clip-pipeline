from capmap import breakdown as bd


def test_vtt_text_drops_timings_tags_and_rolling_repeats():
    vtt = """WEBVTT
Kind: captions
Language: en

00:00:01.000 --> 00:00:02.000
so the <c>first</c> thing

00:00:02.000 --> 00:00:03.000
so the first thing

00:00:03.000 --> 00:00:04.000
is distribution
"""
    assert bd._vtt_text(vtt) == "so the first thing is distribution"


def test_norm_title_keeps_words_and_dollars():
    assert bd._norm_title("He Helped Build Grok. Now He’s Betting $1B!") == "he helped build grok now he s betting $1b"


def test_rules_forbid_an_amount_and_keep_quotes_short():
    assert 'amount_display ""' in bd.BREAKDOWN_RULES
    assert "under 15 words" in bd.BREAKDOWN_RULES


def test_every_channel_has_a_firm_home():
    for ch in bd.CHANNELS:
        assert ch["channel_id"].startswith("UC") and len(ch["channel_id"]) == 24
        assert ch["firm"] and ch["city"] and ch["country"]
