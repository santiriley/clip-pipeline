"""ElevenLabs cache: the second identical narration must not call the client. No network."""
import copy

from capmap import tts


ALIGN = {
    "characters": ["H", "i"],
    "character_start_times_seconds": [0.1, 0.2],
    "character_end_times_seconds": [0.2, 0.4],
}


class FakeClient:
    def __init__(self):
        self.calls = []

    def synthesize(self, voice_id, body):
        self.calls.append((voice_id, copy.deepcopy(body)))
        return b"raw-mp3-bytes", copy.deepcopy(ALIGN)


def cfg_for(tmp_path, **voice):
    return {
        "work_dir": tmp_path,
        "voice": {"voice_id": "voice123", "model_id": "eleven_multilingual_v2", "speed": 1.12,
                  "stability": 0.65, "quiet_breaths": False, **voice},
        "render": {"video_dir": tmp_path / "video"},
    }


def episode():
    return {"id": "ep1", "scenes": [{"kind": "hook", "narration": "Hi"}]}


def test_second_narration_does_not_call_the_api(tmp_path):
    client = FakeClient()
    cfg = cfg_for(tmp_path)
    tts.narrate(cfg, episode(), client=client)
    tts.narrate(cfg, episode(), client=client)
    assert len(client.calls) == 1
    cached = list((tmp_path / "tts-cache").glob("*.mp3"))
    assert len(cached) == 1
    assert cached[0].read_bytes() == b"raw-mp3-bytes"
    assert (cached[0].with_suffix(".json")).read_text()


def test_ducking_does_not_replace_the_cached_audio(tmp_path, monkeypatch):
    def duck(path, words, gain=0.04):
        path.write_bytes(b"ducked")
        return 3

    monkeypatch.setattr(tts, "quiet_breaths", duck)
    client = FakeClient()
    cfg = cfg_for(tmp_path, quiet_breaths=True)
    ep = tts.narrate(cfg, episode(), client=client)
    spoken = tmp_path / "video" / "public" / "episodes" / ep["id"] / "0.mp3"
    assert spoken.read_bytes() == b"ducked"
    assert list((tmp_path / "tts-cache").glob("*.mp3"))[0].read_bytes() == b"raw-mp3-bytes"
    tts.narrate(cfg, episode(), client=client)
    assert len(client.calls) == 1
    assert spoken.read_bytes() == b"ducked"


def test_speed_or_context_misses_the_cache(tmp_path):
    client = FakeClient()
    tts.narrate(cfg_for(tmp_path), episode(), client=client)
    tts.narrate(cfg_for(tmp_path, speed=1.0), episode(), client=client)
    assert len(client.calls) == 2
    two = {"id": "ep2", "scenes": [
        {"kind": "hook", "narration": "Hi"},
        {"kind": "take", "narration": "Bye"},
    ]}
    before = len(client.calls)
    tts.narrate(cfg_for(tmp_path), two, client=client)
    # "Hi" with a next_text is a different request from "Hi" alone, and "Bye" is new.
    assert len(client.calls) == before + 2
    assert client.calls[-2][1]["next_text"] == "Bye"
    assert client.calls[-1][1]["previous_text"] == "Hi"


def test_key_covers_voice_model_and_neighbours():
    settings = tts.voice_settings({"stability": 0.65, "speed": 1.12})
    body = tts.speech_body("Hi", "eleven_multilingual_v2", settings, None, None)
    base = tts.speech_key("voice", body)
    other = tts.speech_body("Hi", "eleven_multilingual_v2", {**settings, "stability": 0.9}, None, "later")
    assert tts.speech_key("voice", other) != base
    assert tts.speech_key("other-voice", body) != base
