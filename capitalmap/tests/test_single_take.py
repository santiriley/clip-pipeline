"""One-take alignment split. No network: the word list is a stand-in for ElevenLabs."""
from capmap.tts import split_alignment


def test_split_walks_scenes_in_order_and_starts_each_at_zero():
    words = [
        {"text": "People", "start": 0.10, "end": 0.40},
        {"text": "backed", "start": 0.40, "end": 0.70},
        {"text": "it", "start": 0.70, "end": 0.90},
        {"text": "Now", "start": 1.40, "end": 1.70},
        {"text": "it", "start": 1.70, "end": 1.90},
        {"text": "raised", "start": 1.90, "end": 2.30},
    ]
    scenes = split_alignment(words, ["People backed it.", "Now it raised."])
    assert [w["text"] for w in scenes[0]] == ["People", "backed", "it"]
    assert scenes[0][0]["start"] == 0
    assert abs(scenes[0][1]["start"] - 0.30) < 0.001
    assert [w["text"] for w in scenes[1]] == ["Now", "it", "raised"]
    assert scenes[1][0]["start"] == 0
    # The pause between scenes stays inside the second clip's first word, not as a hole before it.
    assert scenes[1][0]["end"] == 0.3


def test_a_scene_past_the_alignment_is_empty():
    words = [{"text": "Only", "start": 0.0, "end": 0.2}]
    scenes = split_alignment(words, ["Only", "Missing words here"])
    assert len(scenes[0]) == 1
    assert scenes[1] == []
