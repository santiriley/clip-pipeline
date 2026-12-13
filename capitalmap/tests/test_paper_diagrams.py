"""The deal scene's explanation is drawn on the paper page: diagram beats, no stock photos, no merging."""
from capmap.broll import ShotPlans, _beats_for

FLOW = {"kind": "flow", "title": "EVERY STEP CHECKED", "blocked": 2,
        "items": [{"icon": "agent", "label": "AI agent", "value": ""}, {"icon": "shield", "label": "Rules", "value": ""},
                  {"icon": "alert", "label": "Risky action", "value": ""}]}
METER = {"kind": "meter", "title": "THE LOAD", "blocked": -1,
         "items": [{"icon": "server", "label": "More requests", "value": "400x"}]}


def deal_scene():
    sents = [
        {"text": "So what does it do?", "start": 0.0, "end": 1.0},
        {"text": "It checks every step and stops risky actions.", "start": 1.2, "end": 4.0},
        {"text": "Watching an agent takes four hundred times the requests.", "start": 4.2, "end": 7.5},
    ]
    return {"kind": "deal", "durationSec": 8.0}, sents


def test_deal_sentences_with_a_plan_become_diagram_beats_and_never_merge():
    scene, sents = deal_scene()
    beats = _beats_for(scene, sents, {}, 0, [], [], {1: FLOW, 2: FLOW})
    kinds = [b["kind"] for b in beats]
    assert kinds.count("diagram") == 2  # two flows in a row stay two beats
    d = [b for b in beats if b["kind"] == "diagram"]
    assert d[0]["from"] == 1.2 and d[0]["to"] == 4.2 and d[1]["to"] == 8.0
    assert d[0]["diagram"]["blocked"] == 2 and d[0]["s0"] == 1.2


def test_without_a_plan_the_deal_scene_opens_on_the_card_then_sets_each_line_in_ink():
    # A bare receipt with nothing drawn held still for 7 seconds and the check before posting stopped it (Valkai,
    # Dec 13): after the receipt, a line with no drawing and no picture is set on the page as a quote.
    scene, sents = deal_scene()
    beats = _beats_for(scene, sents, {}, 0, [], [])
    assert [b["kind"] for b in beats] == ["card", "quote", "quote"]
    assert "globe" not in [b["kind"] for b in beats]
    assert beats[1]["text"] == sents[1]["text"] and beats[2]["to"] == 8.0


def test_a_deal_line_whose_pictures_run_out_is_one_quote_not_several():
    scene = {"kind": "deal", "durationSec": 20.0}
    sents = [{"text": "It raised $5M.", "start": 0.0, "end": 2.0},
             {"text": "It connects to a hundred data sources and runs agents on the paperwork.", "start": 2.0, "end": 19.0}]
    beats = _beats_for(scene, sents, {}, 0, [], [])
    assert [b["kind"] for b in beats] == ["card", "quote"]
    assert beats[1]["from"] == 2.0 and beats[1]["to"] == 20.0


def test_plan_schema_requires_a_diagram_on_every_shot():
    plans = ShotPlans.model_validate({"shots": [
        {"sentence": 2, "shows": "x", "commons_query": "", "diagram": METER},
        {"sentence": 3, "shows": "Nvidia H100", "commons_query": "Nvidia H100", "diagram": {"kind": "none"}},
    ]})
    assert plans.shots[0].diagram.items[0].value == "400x"
    assert plans.shots[1].diagram.kind == "none" and plans.shots[1].diagram.items == []
    assert "diagram" in ShotPlans.model_json_schema()["$defs"]["ShotPlan"]["required"]
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ShotPlans.model_validate({"shots": [{"sentence": 3, "shows": "x", "commons_query": ""}]})


def take_scene():
    sents = [
        {"text": "So why does a safety lab need GPUs?", "start": 0.0, "end": 2.0},
        {"text": "Each ruling has to land in under a hundred milliseconds.", "start": 2.2, "end": 5.0},
        {"text": "Safety used to be a policy memo.", "start": 5.2, "end": 7.0},
        {"text": "Why are angels backing the company that watches AI?", "start": 7.2, "end": 10.0},
    ]
    return {"kind": "take", "durationSec": 10.5}, sents


def test_take_stays_on_paper_until_the_question():
    scene, sents = take_scene()
    beats = _beats_for(scene, sents, {}, 10, [], [], {11: METER})
    assert [b["kind"] for b in beats] == ["quote", "diagram", "quote", "card"]
    assert beats[0]["text"].startswith("So why") and beats[1]["diagram"]["kind"] == "meter"
    assert beats[-1]["from"] == 7.2 and beats[-1]["to"] == 10.5  # the question goes back to the map


def test_take_never_draws_its_question():
    scene, sents = take_scene()
    beats = _beats_for(scene, sents, {}, 10, [], [], {13: METER})
    assert beats[-1]["kind"] == "card"


# Archive photos on the paper page (Santi, Dec 12: "Add both"): a drawn deal line about a real, photographed thing
# opens on a freely licensed Commons photo, then its drawing; with no such photo, the drawing alone, as before.

from capmap.broll import free_licence, paper_photo_picks  # noqa: E402

COMMONS = {"origin": "commons", "credit": "Photo: NASA, Public domain, Wikimedia Commons"}


def test_a_drawn_deal_line_with_a_photo_opens_on_it_then_draws():
    scene, sents = deal_scene()
    used = []
    beats = _beats_for(scene, sents, {}, 0, [COMMONS], used, {1: FLOW, 2: FLOW}, paper_photos={2: 0})
    assert [b["kind"] for b in beats[-2:]] == ["image", "diagram"]
    photo, drawing = beats[-2], beats[-1]
    assert photo["from"] == 4.2 and photo["paper"] and photo["sent"] == 2
    assert 1.6 <= photo["to"] - photo["from"] <= 2.6 and drawing["from"] == photo["to"] and drawing["to"] == 8.0
    assert used.count(0) == 1  # counted toward MAX_USES like any other picture


def test_a_short_line_shows_the_photo_in_place_of_its_drawing():
    scene, sents = deal_scene()
    # sentence 1 lasts 3.0 s, under the 3.2 s a photo and a drawing need
    beats = _beats_for(scene, sents, {}, 0, [COMMONS], [], {1: FLOW, 2: FLOW}, paper_photos={1: 0})
    photo = [b for b in beats if b["kind"] == "image"]
    assert len(photo) == 1 and photo[0]["from"] == 1.2 and photo[0]["to"] == 4.2
    assert [b["kind"] for b in beats if b["from"] >= 1.2] == ["image", "diagram"]  # sentence 2 keeps its drawing


def test_no_photo_keeps_the_page_as_it_was():
    scene, sents = deal_scene()
    assert _beats_for(scene, sents, {}, 0, [], [], {1: FLOW, 2: FLOW}) == _beats_for(
        scene, sents, {}, 0, [], [], {1: FLOW, 2: FLOW}, paper_photos={})


def test_the_take_never_gets_a_paper_photo():
    scene, sents = take_scene()
    beats = _beats_for(scene, sents, {}, 10, [COMMONS], [], {11: METER}, paper_photos={11: 0})
    assert "image" not in [b["kind"] for b in beats]


def test_paper_picks_take_only_free_still_commons_photos():
    cands = [
        {"origin": "company", "credit": "Image: blueorigin.com"},
        {"origin": "commons", "video": "x.mp4", "credit": "Video: NASA, Public domain, Wikimedia Commons"},
        {"origin": "commons", "credit": "Photo: Someone, CC BY-NC 2.0, Wikimedia Commons"},
        {"origin": "commons", "credit": "Photo: Blue Origin, CC BY 2.0, Wikimedia Commons"},
    ]
    assert paper_photo_picks({5: "New Glenn rocket", 6: "Blue Moon lander"}, {5: [0, 1, 2, 3], 6: [3]}, cands) == {5: 3}


def test_free_licence():
    for ok in ("Public domain", "CC0", "CC BY 4.0", "CC BY-SA 3.0", "CC-BY-SA-2.0", "GFDL", "PD-USGov"):
        assert free_licence(f"Photo: X, {ok}, Wikimedia Commons"), ok
    for bad in ("CC BY-NC 2.0", "CC BY-ND 4.0", "", "Image: blueorigin.com"):
        assert not free_licence(bad), bad
