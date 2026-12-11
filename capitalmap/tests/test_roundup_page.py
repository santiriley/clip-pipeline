from capmap.broll import page_beat

FLOW = {"kind": "flow", "title": "NO INCISION", "blocked": -1,
        "items": [{"icon": "heart", "label": "Stones broken up", "value": "$76M"}, {"icon": "check", "label": "No incision"}]}


def scene(text, wps=2.5):
    toks = text.split()
    words = [{"text": t, "start": i / wps, "end": (i + 0.85) / wps} for i, t in enumerate(toks)]
    return {"words": words, "durationSec": len(toks) / wps + 0.35}


def test_page_runs_from_the_explanation_to_the_scene_end():
    sc = scene("SonoMotion. Seventy six million Series D, led by MVM. It breaks up kidney stones with no anesthesia and no incision.")
    b = page_beat(sc, "breaks up kidney stones with no anesthesia and no incision", FLOW)
    assert b and b["kind"] == "diagram"
    assert abs(b["from"] - (10 / 2.5 - 0.2)) < 0.01
    assert abs(b["to"] - (sc["durationSec"] - 0.1)) < 0.01
    assert all(it["value"] == "" for it in b["diagram"]["items"])  # money stays on the map


def test_page_opens_once_the_card_is_read_not_only_at_the_explanation():
    # Santi, Dec 11: pages were up only for the last 3 to 4 s; Rogo's four-word explanation got none.
    sc = scene("Rogo. Four hundred million Series E, Bessemer and General Catalyst co-led. "
               "Valued at three point seven five billion. AI for Wall Street.", wps=2.3)
    b = page_beat(sc, "AI for Wall Street", FLOW)
    assert b and abs(b["from"] - (11 / 2.3 - 0.1)) < 0.01  # opens at "Valued", the first break after the card
    assert b["to"] - b["from"] > 4


def test_page_opens_mid_line_when_no_break_comes_soon():
    sc = scene("Runlayer. Ninety million Series B, led by ICONIQ, with Satya Nadella and Mustafa Suleyman writing "
               "checks. It secures and governs the AI agents companies run.", wps=2.1)
    b = page_beat(sc, "secures and governs the AI agents companies run", FLOW)
    assert b and 4.3 <= b["from"] < 4.3 + 0.5
    assert b["text"].startswith("secures")


def test_money_after_the_explanation_gets_the_map_back():
    sc = scene("Rogo, AI for Wall Street. Four hundred million Series E, Bessemer and General Catalyst co-led.")
    b = page_beat(sc, "AI for Wall Street", FLOW)
    assert b and b["from"] >= 1.5 and b["to"] <= sc["durationSec"] - 1.6 + 1e-6


def test_no_page_without_a_drawing_or_the_words():
    sc = scene("Rogo. Four hundred million Series E. Its AI does the finance work of Wall Street analysts.")
    assert page_beat(sc, "does the finance work", None) is None
    assert page_beat(sc, "does the finance work", {**FLOW, "kind": "none"}) is None
    assert page_beat(sc, "builds rockets for the moon", FLOW) is None


def test_second_deal_scene_stays_on_the_page():
    from capmap.broll import _beats_for, sentences
    sc = scene("Lenora runs benefits for employers. It designs plans daily. It costs millions to switch.")
    sc["kind"] = "deal"
    sents = sentences(sc)
    beats = _beats_for(sc, sents, {}, 0, [], [], {0: FLOW}, settled=True)
    assert [b["kind"] for b in beats] == ["diagram", "quote", "quote"]
