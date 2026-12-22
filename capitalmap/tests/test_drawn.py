import json
from pathlib import Path
from types import SimpleNamespace

from capmap import drawn

JOB = json.loads((Path(__file__).resolve().parent / "fixtures" / "drawn-job-arondite.json").read_text())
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
    assert drawn.main([str(Path(__file__).resolve().parent / "fixtures" / "drawn-job-arondite.json"),
                       str(tmp_path / "p")]) == 1
    assert not (tmp_path / "p").exists()


PROOF = Path(__file__).resolve().parent / "fixtures" / "drawn-episode-arondite.json"


def _ep(fmt="yc"):
    ep = json.loads(PROOF.read_text())
    for sc in ep["scenes"]:
        for b in sc.get("shots") or []:
            b.pop("drawn", None)
    return {**ep, "format": fmt}


def _cfg(tmp_path, **kw):
    return {"work_dir": tmp_path, "render": {"video_dir": tmp_path / "video"}, "drawn_beats": kw}


def test_off_by_default_and_only_for_yc_and_breakdown(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPMAP_DRAWN_BEATS", raising=False)
    monkeypatch.setattr(drawn, "draw", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no call when off")))
    assert drawn.attach(_cfg(tmp_path), _ep()) == _ep()
    monkeypatch.setenv("CAPMAP_DRAWN_BEATS", "on")
    assert drawn.settings(_cfg(tmp_path))["enabled"]
    assert drawn.attach(_cfg(tmp_path), _ep("deal")) == _ep("deal")  # daily deal stories keep the templates


def test_it_picks_the_longest_deal_page_diagram_after_the_page_opens():
    ep = _ep()
    si, bi = drawn.choose(ep, 3.0, 9.0)
    b = ep["scenes"][si]["shots"][bi]
    assert ep["scenes"][si]["kind"] == "deal" and b["from"] == 10.82
    job = drawn.job_for(ep, si, bi)
    assert job["sentence"].startswith("Sifted reports") and job["duration"] == 7.78
    assert job["words"][0] == {"text": "Sifted", "start": 0.0}


def test_a_drawn_beat_replaces_the_template_on_the_page(monkeypatch, tmp_path):
    monkeypatch.setenv("CAPMAP_DRAWN_BEATS", "on")
    monkeypatch.setattr(drawn, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(drawn.shutil, "which", lambda _: "/usr/bin/node")
    calls = []

    def fake_draw(job, out, fix="", log=print):
        calls.append(fix)
        (out / "renders").mkdir(parents=True, exist_ok=True)
        (out / "renders" / "final.mp4").write_bytes(b"mp4")

    monkeypatch.setattr(drawn, "draw", fake_draw)
    monkeypatch.setattr(drawn, "render_piece", lambda piece, log_file: True)
    ep = drawn.attach(_cfg(tmp_path), _ep(), log=lambda *_: None)
    shot = ep["scenes"][2]["shots"][2]
    assert shot["drawn"].startswith("drawn/") and shot["diagram"]["kind"] == "flow"  # template kept underneath
    assert (tmp_path / "video" / "public" / shot["drawn"]).read_bytes() == b"mp4"
    assert calls == [""]


def test_two_failed_checks_keep_the_template(monkeypatch, tmp_path):
    monkeypatch.setenv("CAPMAP_DRAWN_BEATS", "on")
    monkeypatch.setattr(drawn, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(drawn.shutil, "which", lambda _: "/usr/bin/node")
    calls = []

    def fake_draw(job, out, fix="", log=print):
        calls.append(fix)

    def fake_render(piece, log_file):
        log_file.write_text("  FAIL  text in the safe zone")
        return False

    monkeypatch.setattr(drawn, "draw", fake_draw)
    monkeypatch.setattr(drawn, "render_piece", fake_render)
    ep = drawn.attach(_cfg(tmp_path), _ep(), log=lambda *_: None)
    assert not any(b.get("drawn") for sc in ep["scenes"] for b in sc.get("shots") or [])
    assert calls == ["", "  FAIL  text in the safe zone"]


def test_an_error_never_fails_the_render(monkeypatch, tmp_path):
    monkeypatch.setenv("CAPMAP_DRAWN_BEATS", "on")
    monkeypatch.setattr(drawn, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(drawn.shutil, "which", lambda _: "/usr/bin/node")
    monkeypatch.setattr(drawn, "draw", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no drawn beat")))
    assert drawn.attach(_cfg(tmp_path), _ep(), log=lambda *_: None) == _ep()


def test_the_prompt_asks_for_a_full_first_frame_and_story_order():
    assert "Open full" in drawn.SYSTEM and "Story order, not word order" in drawn.SYSTEM


def test_drawn_beat_follows_the_look():
    from capmap import drawn
    ep = {"id": "x", "scenes": []}
    assert drawn.look_of({"render": {"look": "pastel"}}, ep) == "pastel"
    assert drawn.look_of({"render": {"look": "pastel"}}, {**ep, "look": "classic"}) == "classic"
    assert drawn.look_of({}, ep) == "classic"
    assert drawn.STYLE_FOR_LOOK["pastel"] == "capmap-pastel"
    assert (drawn.STYLES / "capmap-pastel" / "kit.js").exists() and (drawn.STYLES / "capmap-pastel" / "STYLE.md").exists()
