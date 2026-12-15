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


def test_due_and_channels():
    from datetime import datetime
    from capmap import breakdown as bd
    assert not bd.due({"writer": {}}, datetime(2027, 1, 7))
    assert bd.due({"writer": {"breakdown": {"days": ["Thu"]}}}, datetime(2027, 1, 7))
    names = [c["name"] for c in bd.channels({"writer": {}})]
    assert "Stanford Graduate School of Business" not in names and "Y Combinator" in names
    assert [c["name"] for c in bd.channels({"writer": {"breakdown": {"channels": ["a16z"]}}})] == ["a16z"]


def test_done_ids(tmp_path):
    import json
    from capmap import breakdown as bd
    (tmp_path / "drafts").mkdir()
    (tmp_path / "drafts" / "x.json").write_text(json.dumps({"episode": {"breakdown": {"video": "oXqDllZfe5g"}}}))
    (tmp_path / "drafts" / "y.json").write_text(json.dumps({"episode": {"id": "deal"}}))
    assert bd.done_ids({"work_dir": tmp_path}) == {"oXqDllZfe5g"}


def test_kind_of_breakdown():
    from capmap.__main__ import kind_of
    assert kind_of("2027-01-07-breakdown-openai") == "breakdown"


def _video():
    ch = bd.CHANNELS[1]
    return {"id": "abcdefghijk", "title": "A talk", "url": "https://www.youtube.com/watch?v=abcdefghijk",
            "published": "2027-01-05T10:00:00+00:00", "views": 50000, "description": "desc", "channel": ch}


def test_pitch_fields_match_pitch_py_keys():
    s = bd.Subject(speaker="Sam Altman", speaker_company="OpenAI", worth_it=True, reason="")
    p = bd.BreakdownPitch(usable=True, angle="a", hook="h", key_facts=["1", "2", "3"], why_it_travels="w", appeal=7)
    f = bd.pitch_fields(_video(), s, p)
    assert f["company"] == "Sam Altman (OpenAI)" and f["round"] == "a16z talk"
    for k in ("company", "angle", "hook", "key_facts", "why_it_travels", "appeal"):
        assert k in f


def test_done_ids_counts_breakdown_pitches(tmp_path):
    import json
    (tmp_path / "drafts").mkdir()
    pitch = {"id": "2027-01-07-pitch-breakdown-x", "format": "pitch", "pitchKind": "breakdown",
             "payload": {"video": {"id": "vid00000001"}}}
    other = {"id": "2027-01-07-pitch-yc-y", "format": "pitch", "pitchKind": "yc", "payload": {"slug": "y"}}
    for i, ep in enumerate([pitch, other]):
        (tmp_path / "drafts" / f"{i}.json").write_text(json.dumps({"episode": ep, "review": {}}))
    assert bd.done_ids({"work_dir": tmp_path}) == {"vid00000001"}


def test_script_from_pitch_reuses_the_saved_transcript(monkeypatch):
    seen = {}
    monkeypatch.setattr(bd, "_prepare", lambda *a, **k: (_ for _ in ()).throw(AssertionError("transcribed again")))
    monkeypatch.setattr(bd, "_write", lambda cfg, v, prep, log, notes: seen.update(v=v, prep=prep, notes=notes) or {"id": "x"})
    v = _video()
    d = {"episode": {"id": "2027-01-07-pitch-breakdown-x", "pitch": {"angle": "ANG", "hook": "HK", "key_facts": ["K1"]},
                     "payload": {"video": {k: v[k] for k in ("id", "title", "url", "published", "views", "description")},
                                 "channel": v["channel"]["channel_id"], "transcript": "words " * 500, "how": "podcast",
                                 "cut": False, "subject": {"speaker": "S", "speaker_company": "", "worth_it": True,
                                                           "reason": ""}}}}
    assert bd.script_from_pitch({}, d, lambda *a: None) == {"id": "x"}
    assert seen["v"]["channel"]["name"] == "a16z" and seen["prep"]["subject"].speaker == "S"
    assert "ANG" in seen["notes"] and "K1" in seen["notes"]


def test_kind_of_scripted_breakdown():
    from capmap.__main__ import kind_of
    assert kind_of("2027-01-07-breakdown-sam-altman") == "breakdown"
