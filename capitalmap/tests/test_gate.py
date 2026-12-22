import shutil
import subprocess
from types import SimpleNamespace

import pytest

from capmap import digest
from capmap.crew import gate


def test_compare_finds_a_stumble_and_ignores_case_and_punctuation():
    share, diffs = gate.compare("Amazon, Nvidia and OpenAI put in $2 billion.", "amazon nvidia and open ai put in $2 billion")
    assert 0.7 < share < 1.0
    assert any("openai" in d and "open ai" in d for d in diffs)
    assert gate.compare("Same words here.", "same words, here")[0] == 1.0


def test_speech_fails_when_most_of_the_script_is_lost(monkeypatch):
    ep = {"scenes": [{"narration": "Acme raised forty million dollars from Index to build farm drones."}]}
    monkeypatch.setattr(gate, "transcribe", lambda video, model, language="en": "acme music music music")
    fails, _ = gate.speech(ep, "v.mp4", gate.settings({}))
    assert fails and "music over the voice" in fails[0]
    monkeypatch.setattr(gate, "transcribe", lambda video, model, language="en": (_ for _ in ()).throw(ImportError()))
    assert gate.speech(ep, "v.mp4", gate.settings({})) == ([], ["speech not transcribed (ImportError)"])


def test_a_spanish_channel_is_heard_in_spanish(monkeypatch):
    s = gate.settings({"channel": {"language": "es"}})
    assert s["language"] == "es" and s["whisper_model"] == "base"  # base.en only hears English
    assert gate.settings({})["whisper_model"] == "base.en" and gate.settings({})["language"] == "en"
    assert gate.settings({"channel": {"language": "es"}, "gate": {"whisper_model": "small"}})["whisper_model"] == "small"
    heard = {}
    monkeypatch.setattr(gate, "transcribe", lambda video, model, language="en": heard.update(model=model, language=language)
                        or "el año pasado recaudó trescientos millones de dólares")
    ep = {"scenes": [{"narration": "El año pasado recaudó trescientos millones de dólares."}]}
    assert gate.speech(ep, "v.mp4", s) == ([], []) and heard == {"model": "base", "language": "es"}
    assert gate._words("Dólares del año") == ["dólares", "del", "año"]  # accented words stay whole


def test_captions_must_cover_each_narrated_scene():
    ep = {"scenes": [{"kind": "hook", "narration": "one two three four five", "words": [{}] * 5},
                     {"kind": "deal", "narration": "six seven eight nine ten", "words": []},
                     {"kind": "map", "narration": "a b c d e f g h i j", "words": [{}] * 3}]}
    fails, _ = gate.captions(ep)
    assert fails == ["scene 1 (deal) has no captions", "scene 2 captions cover 3 of 10 words"]


def test_sound_reads_earshot_measures(monkeypatch):
    monkeypatch.setattr(gate, "measure", lambda x: {
        "integrated_lufs": -19.5, "true_peak_dbtp": 0.2, "clipping": {"runs": 2, "times": [4.1]},
        "silences": [{"start": 0, "end": 0.4, "where": "lead-in"}, {"start": 10, "end": 12, "kind": "drop"},
                     {"start": 20, "end": 20.8}]})
    monkeypatch.setattr(gate, "_load_mono", lambda p: None)
    fails, warns = gate.sound("v.mp4", gate.settings({}))
    assert "loudness -19.5 LUFS, target -14" in fails and "true peak +0.2 dBTP" in fails
    assert any("clipped" in f for f in fails) and "audio drops out 10.0-12.0s" in fails
    assert warns == ["pause 20.0-20.8s"]


def test_a_missing_tool_is_a_note_not_a_failure(monkeypatch):
    monkeypatch.setattr(gate, "_tool", lambda name: None)
    assert gate.probe("v.mp4", gate.settings({})) == ([], ["ffmpeg missing: file not probed"], 0.0)
    assert gate.frames("v.mp4", 0, gate.settings({}))[0] == []


def test_run_holds_in_block_mode_and_only_reports_otherwise(monkeypatch):
    monkeypatch.setattr(gate, "probe", lambda v, s: (["no audio stream"], [], 30.0))
    for name in ("frames",):
        monkeypatch.setattr(gate, name, lambda *a: ([], []))
    monkeypatch.setattr(gate, "sound", lambda *a: ([], []))
    monkeypatch.setattr(gate, "speech", lambda *a: ([], ["heard differently: x"]))
    monkeypatch.setattr(gate, "captions", lambda *a: ([], []))
    monkeypatch.setattr(gate, "drawings", lambda *a: ([], []))
    monkeypatch.setattr(gate, "look", lambda *a: ([], []))
    quiet = lambda *a: None  # noqa: E731
    assert gate.run({}, {}, "v.mp4", quiet) == {"ok": False, "fails": ["no audio stream"], "warns": ["heard differently: x"]}
    assert gate.run({"gate": {"mode": "report"}}, {}, "v.mp4", quiet)["ok"] is True
    assert gate.run({"gate": {"mode": "off"}}, {}, "v.mp4", quiet) == {"ok": True, "fails": [], "warns": []}


def test_look_asks_opus_at_high_effort_and_splits_by_severity(monkeypatch, tmp_path):
    from capmap import write
    seen = []
    found = gate.Look(findings=[gate.Finding(kind="cut_off", severity="block", frames=[7, 8], what="tag off the right edge"),
                                gate.Finding(kind="repeated_photo", severity="warn", frames=[3, 19], what="same GPU photo")])

    def parse(**kw):
        seen.append(kw)
        return SimpleNamespace(parsed_output=found, stop_reason="end_turn")

    def sheet(video, out, dur, **kw):
        out.write_bytes(b"png")
        return out

    monkeypatch.setattr(gate, "contact_sheet", sheet)
    monkeypatch.setattr(write, "_client", lambda: SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    fails, warns = gate.look({}, {"company": {"name": "Acme"}, "investors": [{"name": "Index"}]}, "v.mp4", gate.settings({}))
    assert fails == ["cut_off at frames [7, 8]: tag off the right edge"] and warns == ["repeated_photo at frames [3, 19]: same GPU photo"]
    assert seen[0]["model"] == "claude-opus-5-6" and seen[0]["output_config"] == {"effort": "high"}
    assert "Acme, Index" in seen[0]["messages"][0]["content"][1]["text"]


def test_force_is_a_digest_reply():
    assert digest.parse("force 2") == ["2"] and digest.parse("approve 1 3") == ["1", "3"]


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
def test_probe_and_frames_on_a_real_file(tmp_path):
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=12:r=30",
                    "-f", "lavfi", "-i", "sine=f=440:d=12", "-shortest", "-pix_fmt", "yuv420p", str(video)], check=True)
    s = gate.settings({})
    fails, _, dur = gate.probe(video, s)
    assert fails == [] and 11 < dur < 13
    assert gate._probe_with_ffmpeg(video, s)[0] == [] and 11 < gate._probe_with_ffmpeg(video, s)[2] < 13
    ffails, _ = gate.frames(video, dur, s)
    assert ffails  # all black and frozen


def test_measure_on_real_samples():
    import numpy as np
    from earshot import audio
    sr = audio.SR
    tone = 0.3 * np.sin(2 * np.pi * 220 * np.arange(sr * 4) / sr)
    x = np.concatenate([tone, np.zeros(sr * 2), tone])
    x[sr: sr + 10] = 1.0  # a clipped run
    r = gate.measure(x)
    assert -20 < r["integrated_lufs"] < -5 and r["clipping"]["runs"] == 1
    assert any(s["where"] == "middle" and 3.5 < s["start"] < 4.5 and s["end"] > 5.5 for s in r["silences"])


def test_pcm16k_decodes_with_ffmpeg(tmp_path):
    import subprocess
    v = tmp_path / "t.mp4"
    subprocess.run([gate._tool("ffmpeg"), "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    str(v)], check=True)
    pcm = gate._pcm16k(v)
    assert 15000 < len(pcm) < 17500 and pcm.dtype.name == "float32"


def test_a_video_with_no_drawn_diagram_is_held():
    ep = {"scenes": [{"kind": "deal", "shots": [{"kind": "image"}, {"kind": "quote"}]}, {"kind": "map"}]}
    assert gate.drawings(ep)[0] == ["no drawn diagrams anywhere in the video"]
    ep["scenes"][0]["shots"].append({"kind": "diagram"})
    assert gate.drawings(ep) == ([], [])
