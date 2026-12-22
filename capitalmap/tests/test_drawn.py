import json
from pathlib import Path
from types import SimpleNamespace

from capmap import drawn

JOB = json.loads((Path(__file__).resolve().parents[1] / "animate" / "drawn-test" / "arondite.json").read_text())
SCENE = "function scene() {\n  paperSheet('pg', { ruled: false });\n  stamp('$30M', 470, 900, 52, C.green, TIMELINE.cues.money);\n}"


def _beat():
    return drawn.DrawnBeat(title="Contract, then a week, then the money",
                           cues=[drawn.Cue(name="week", at=2.27), drawn.Cue(name="money", at=6.8)],
                           scenes_js=SCENE, on_screen=[drawn.ShownText(text="$30M", source="thirty million dollars")])


def _fake(monkeypatch, beat, seen):
    def parse(**kw):
        seen.append(kw)
        return SimpleNamespace(parsed_output=beat, stop_reason="end_turn" if beat else "schema_enforcement_failed")
    monkeypatch.setattr(drawn, "_client", lambda: SimpleNamespace(messages=SimpleNamespace(parse=parse)))


def test_the_arondite_job_is_timed_to_its_sentence():
    assert JOB["sentence"].startswith("Sifted reports") and JOB["sentence"].endswith("contract.")
    assert JOB["words"][0]["start"] == 0.0 and JOB["words"][-1]["start"] < JOB["duration"]
    assert [w["text"] for w in JOB["words"]] == JOB["sentence"].split()


def test_opus_56_writes_the_beat_at_high_with_the_kit_in_the_prompt(monkeypatch, tmp_path):
    seen = []
    _fake(monkeypatch, _beat(), seen)
    drawn.draw(JOB, tmp_path / "piece", log=lambda *_: None)
    kw = seen[0]
    assert kw["model"] == "claude-opus-5-6" and kw["output_config"] == {"effort": "high"}
    assert "thinking" not in kw and "speed" not in kw
    ref, ask = kw["messages"][0]["content"]
    assert ref["cache_control"] == {"type": "ephemeral"}
    assert "function capText" in ref["text"] and "function paperSheet" in ref["text"]
    assert "pieces/arondite/" not in ref["text"]  # the hand-drawn Arondite beat is not shown to it
    assert "week@2.27" in ask["text"] and ask["text"].rstrip().endswith(drawn.POLISH)


def test_the_piece_builds_from_the_arondite_head(monkeypatch, tmp_path):
    _fake(monkeypatch, _beat(), [])
    out = tmp_path / "arondite-opus56"
    drawn.draw(JOB, out, log=lambda *_: None)
    head = (out / "src" / "head.html").read_text()
    assert "const DURATION = 7.78;" in head
    assert 'cues: {"week": 2.27, "money": 6.8}' in head
    assert "Contract, then a week, then the money" in head
    meta = json.loads((out / "piece.json").read_text())
    assert meta["format"]["frames"] == round(7.78 * 24) and meta["style"] == "capmap-beige"
    assert (out / "src" / "scenes.js").read_text().startswith("function scene()")
    assert json.loads((out / "on-screen.json").read_text())[0]["text"] == "$30M"


def test_the_fix_round_sends_the_last_scene_and_the_review(monkeypatch, tmp_path):
    seen = []
    _fake(monkeypatch, _beat(), seen)
    out = tmp_path / "p"
    drawn.draw(JOB, out, log=lambda *_: None)
    drawn.draw(JOB, out, fix="  FAIL  safe area: text at y 1620", log=lambda *_: None)
    msgs = seen[1]["messages"]
    assert seen[1]["purpose"] == "drawn beat fix"
    assert SCENE in msgs[1]["content"] and "FAIL  safe area" in msgs[2]["content"]


def test_no_answer_keeps_the_template_diagram(monkeypatch, tmp_path):
    _fake(monkeypatch, None, [])
    assert drawn.main([str(Path(__file__).resolve().parents[1] / "animate" / "drawn-test" / "arondite.json"),
                       str(tmp_path / "p")]) == 1
    assert not (tmp_path / "p").exists()
