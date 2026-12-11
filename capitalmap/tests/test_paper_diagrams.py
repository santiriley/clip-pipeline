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


def test_without_a_plan_the_deal_scene_falls_back_to_the_card():
    scene, sents = deal_scene()
    beats = _beats_for(scene, sents, {}, 0, [], [])
    assert all(b["kind"] in ("card", "globe") for b in beats)


def test_plan_schema_takes_a_diagram_and_defaults_to_none():
    plans = ShotPlans.model_validate({"shots": [
        {"sentence": 2, "shows": "x", "commons_query": "", "diagram": METER},
        {"sentence": 3, "shows": "Nvidia H100", "commons_query": "Nvidia H100"},
    ]})
    assert plans.shots[0].diagram.items[0].value == "400x"
    assert plans.shots[1].diagram is None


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
