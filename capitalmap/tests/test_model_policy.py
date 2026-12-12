from types import SimpleNamespace

from capmap import write


def test_production_runs_opus_at_max_with_room(monkeypatch):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    assert write.call_settings("claude-opus-5-5", "low", 500) == ("claude-opus-5-5", "max", 64000)
    assert write.call_settings(None, "high", 16000) == ("claude-opus-5-5", "max", 64000)


def test_test_runs_use_sonnet_at_the_calls_own_effort(monkeypatch):
    monkeypatch.setenv("CAPMAP_RUN", "test")
    assert write.call_settings("claude-opus-5-5", "low", 500) == ("claude-sonnet-5-5", "low", 500)


def test_parse_streams_with_the_policy(monkeypatch):
    seen = {}

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return SimpleNamespace(parsed_output="ok", stop_reason="end_turn")

    def stream(**kw):
        seen.update(kw)
        return Stream()

    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    msgs = write._Messages(SimpleNamespace(messages=SimpleNamespace(stream=stream)))
    out = msgs.parse(model="claude-opus-5-5", max_tokens=3000, output_config={"effort": "low"}, messages=[], output_format=int)
    assert out.parsed_output == "ok"
    assert seen["model"] == "claude-opus-5-5" and seen["max_tokens"] == 64000
    assert seen["output_config"] == {"effort": "max"} and seen["output_format"] is int
