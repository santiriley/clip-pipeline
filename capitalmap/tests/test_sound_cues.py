"""Crew 4: the shot planner on Sonnet, its sound ideas, and the cues score.py makes from them."""
import importlib.util
import sys
from types import SimpleNamespace

import pytest

from capmap import broll, render, score


def _ep(tmp_path):
    scenes = [{"kind": "hook", "narration": "x"}, {"kind": "map", "narration": "x"},
              {"kind": "deal", "narration": "x"}, {"kind": "take", "narration": "x"}]
    return {"id": "2026-12-13-test", "scenes": scenes}


def test_shot_model_default_and_override():
    assert broll.shot_model({}) == ("claude-sonnet-5-5", "medium")
    cfg = {"crew": {"shot_planner": {"model": "claude-opus-5-5", "effort": "low"}}}
    assert broll.shot_model(cfg) == ("claude-opus-5-5", "low")


def test_plan_sounds_caps_and_resets():
    a, b = {"kind": "map", "sounds": [{"at": 9, "want": "old"}]}, {"kind": "deal"}
    flat = [{"start": 0.4, "_scene": a}, {"start": 1.2, "_scene": a}, {"start": 0.0, "_scene": b},
            {"start": 2.5, "_scene": b}, {"start": 3.0, "_scene": b}]
    shots = {0: SimpleNamespace(sound="short rocket launch"), 1: SimpleNamespace(sound=""),
             2: SimpleNamespace(sound="cash register ding"), 3: SimpleNamespace(sound="stamp on paper"),
             4: SimpleNamespace(sound="one too many")}
    assert broll.plan_sounds(flat, shots) == 3
    assert a["sounds"] == [{"at": 0.4, "want": "short rocket launch"}]
    assert [s["want"] for s in b["sounds"]] == ["cash register ding", "stamp on paper"]


def test_page_cut_is_the_deal_after_the_map(tmp_path):
    ep = _ep(tmp_path)
    assert score.page_cuts(ep) == [ep["scenes"][2]]


def test_cues_without_earshot_keep_the_page_whoosh(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "earshot.make", None)  # import fails
    ep = _ep(tmp_path)
    ep["scenes"][1]["sounds"] = [{"at": 1.0, "want": "short rocket launch"}]
    n = score.cues({}, ep, tmp_path, log=lambda *_: None)
    assert n == 1
    cue = ep["scenes"][2]["cues"][0]
    assert cue["at"] == 0.0 and (tmp_path / cue["src"]).exists()
    assert "cues" not in ep["scenes"][1]


def test_cues_off(tmp_path):
    ep = _ep(tmp_path)
    ep["scenes"][2]["cues"] = [{"at": 0, "src": "x"}]
    assert score.cues({"crew": {"sound_cues": False}}, ep, tmp_path) == 0
    assert "cues" not in ep["scenes"][2]


@pytest.mark.skipif(importlib.util.find_spec("earshot") is None, reason="earshot not installed")
def test_cues_with_earshot(tmp_path):
    ep = _ep(tmp_path)
    ep["scenes"][1]["sounds"] = [{"at": 1.25, "want": "short rocket launch"}]
    ep["scenes"][3]["sounds"] = [{"at": 0.5, "want": "a soft paper whoosh for a page turn transition"}]
    n = score.cues({"crew": {"cue_volume": 0.5}}, ep, tmp_path, log=lambda *_: None)
    assert n == 3
    rocket = ep["scenes"][1]["cues"][0]
    assert rocket["at"] == 1.25 and rocket["volume"] == 0.5 and (tmp_path / rocket["src"]).stat().st_size > 1000
    # the same words reuse one file
    assert ep["scenes"][3]["cues"][0]["src"] == ep["scenes"][2]["cues"][0]["src"]


def test_render_skips_cues_for_other_templates(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(score, "cues", lambda *a, **k: called.append(1))
    cfg = {"render": {"video_dir": str(tmp_path)}}
    render._cues(cfg, {"id": "r", "format": "roundup", "scenes": []})
    assert not called
    render._cues(cfg, {"id": "s", "scenes": []})
    assert called == [1]
