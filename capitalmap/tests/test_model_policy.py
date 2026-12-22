from types import SimpleNamespace

from capmap import write


def test_production_scripts_run_opus_at_high_with_room(monkeypatch):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.delenv("CAPMAP_SCRIPT_EFFORT", raising=False)
    assert write.call_settings("claude-opus-5-6", "high", 16000, script=True) == ("claude-opus-5-6", "high", 64000)
    assert write.call_settings(None, "high", 3000, script=True) == ("claude-opus-5-6", "high", 64000)


def test_production_helpers_keep_their_own_effort(monkeypatch):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    assert write.call_settings("claude-opus-5-6", "low", 500) == ("claude-opus-5-6", "low", 500)


def test_test_runs_use_sonnet_at_the_calls_own_effort(monkeypatch):
    monkeypatch.setenv("CAPMAP_RUN", "test")
    assert write.call_settings("claude-opus-5-6", "low", 500) == ("claude-sonnet-5-6", "low", 500)
    assert write.call_settings("claude-opus-5-6", "high", 16000, script=True) == ("claude-sonnet-5-6", "high", 16000)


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
    ns = SimpleNamespace(stream=stream)
    msgs = write._Messages(SimpleNamespace(messages=ns, beta=SimpleNamespace(messages=ns)))
    out = msgs.parse(model="claude-opus-5-6", max_tokens=3000, output_config={"effort": "high"}, script=True, messages=[],
                     output_format=int)
    assert out.parsed_output == "ok"
    assert seen["model"] == "claude-opus-5-6" and seen["max_tokens"] == 64000
    assert seen["output_config"] == {"effort": "high"} and seen["output_format"] is int
    assert seen["fallbacks"] == "default" and seen["betas"] == [write.FALLBACK_BETA]


def test_the_five_narration_calls_are_marked_as_scripts():
    from pathlib import Path
    src = Path(write.__file__).parent
    counts = {f: (src / f).read_text().count("script=True,") for f in ["brief.py", "roundup.py", "write.py", "yc.py"]}
    assert counts == {"brief.py": 1, "roundup.py": 2, "write.py": 1, "yc.py": 1}


def _fake_client(replies, seen):
    class Stream:
        def __init__(self, reply):
            self.reply = reply

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return self.reply

    def stream(**kw):
        seen.append(kw)
        return Stream(replies.pop(0))

    ns = SimpleNamespace(stream=stream)
    return write._Messages(SimpleNamespace(messages=ns, beta=SimpleNamespace(messages=ns)))


def test_script_that_runs_out_of_room_retries_once_at_high(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.setenv("CAPMAP_SCRIPT_EFFORT", "max")
    monkeypatch.setenv("CAPMAP_COST_LOG", str(tmp_path / "costs.csv"))
    usage = SimpleNamespace(input_tokens=10000, output_tokens=64000, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    seen = []
    msgs = _fake_client([SimpleNamespace(parsed_output=None, stop_reason="max_tokens", usage=usage),
                         SimpleNamespace(parsed_output="script", stop_reason="end_turn", usage=usage)], seen)
    out = msgs.parse(model="claude-opus-5-6", max_tokens=16000, output_config={"effort": "high"}, script=True, messages=[])
    assert out.parsed_output == "script"
    assert [s["output_config"]["effort"] for s in seen] == ["max", "high"]
    assert seen[1]["max_tokens"] == write.FALLBACK_MAX_TOKENS
    log = (tmp_path / "costs.csv").read_text().splitlines()
    assert len(log) == 3 and "max_tokens" in log[1] and log[1].endswith("1.3200")


def test_a_normal_answer_is_not_retried(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.setenv("CAPMAP_COST_LOG", str(tmp_path / "costs.csv"))
    seen = []
    msgs = _fake_client([SimpleNamespace(parsed_output="ok", stop_reason="end_turn")], seen)
    assert msgs.parse(model="claude-opus-5-6", max_tokens=3000, output_config={"effort": "low"}, messages=[]).parsed_output == "ok"
    assert len(seen) == 1


def test_costs_report_sums_by_day(tmp_path):
    from datetime import datetime, timezone
    from capmap.costs import report
    p = tmp_path / "costs.csv"
    p.write_text("time,workflow,model,effort,kind,purpose,stop_reason,input_tokens,output_tokens,cache_read_tokens,usd\n"
                 "2026-12-13T11:40:00+00:00,Capital Map daily,claude-opus-5-6,max,script,,max_tokens,1,1,0,1.3000\n"
                 "2026-12-13T11:50:00+00:00,Capital Map daily,claude-opus-5-6,high,script,,end_turn,1,1,0,0.2000\n"
                 "2026-12-12T11:50:00+00:00,Capital Map daily,claude-opus-5-6,low,helper,,end_turn,1,1,0,0.0500\n")
    out = report(p, 7, datetime(2026, 12, 13, 20, tzinfo=timezone.utc))
    assert "today:** $1.50" in out and "Last 7 days:** $1.55" in out and "$1.30 on calls that ran out of room" in out


def test_haiku_calls_skip_the_fallback_and_refusals_log_their_category(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.setenv("CAPMAP_COST_LOG", str(tmp_path / "costs.csv"))
    usage = SimpleNamespace(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    seen = []
    msgs = _fake_client([SimpleNamespace(parsed_output=None, stop_reason="refusal", usage=usage,
                                         stop_details=SimpleNamespace(category="bio"))], seen)
    msgs.parse(model="claude-haiku-5-5", max_tokens=500, output_config={"effort": "low"}, messages=[], purpose="screen")
    assert "fallbacks" not in seen[0]
    row = (tmp_path / "costs.csv").read_text().splitlines()[1]
    assert ",refusal:bio," in row and ",screen," in row


def test_a_rejected_fallback_request_is_sent_plain(monkeypatch):
    import anthropic, httpx2
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    plain = []

    def beta_stream(**kw):
        raise anthropic.BadRequestError("no", response=httpx2.Response(400, request=httpx2.Request("POST", "https://x")),
                                        body=None)

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return SimpleNamespace(parsed_output="ok", stop_reason="end_turn")

    def stream(**kw):
        plain.append(kw)
        return Stream()

    msgs = write._Messages(SimpleNamespace(messages=SimpleNamespace(stream=stream),
                                           beta=SimpleNamespace(messages=SimpleNamespace(stream=beta_stream))))
    assert msgs.parse(model="claude-opus-5-6", max_tokens=100, messages=[]).parsed_output == "ok"
    assert "fallbacks" not in plain[0]


def test_costs_report_counts_refusals_and_voice(tmp_path):
    from datetime import datetime, timezone
    from capmap.costs import report
    p = tmp_path / "costs.csv"
    p.write_text("time,workflow,model,effort,kind,purpose,stop_reason,input_tokens,output_tokens,cache_read_tokens,usd\n"
                 "2026-12-13T11:40:00+00:00,daily,claude-opus-5-6,high,script,,refusal:bio,1,1,0,0.0100\n"
                 "2026-12-13T12:40:00+00:00,approve,elevenlabs eleven_v3,,voice,scene 1,,0,820,0,0\n")
    out = report(p, 7, datetime(2026, 12, 13, 20, tzinfo=timezone.utc))
    assert "refusal:bio x1" in out and "820 new characters" in out


def test_an_answer_that_misses_its_schema_is_sent_once_more(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.setenv("CAPMAP_COST_LOG", str(tmp_path / "costs.csv"))
    usage = SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    seen = []
    msgs = _fake_client([SimpleNamespace(parsed_output="cut", stop_reason=write.SCHEMA_FAILED, usage=usage),
                         SimpleNamespace(parsed_output="ok", stop_reason="end_turn", usage=usage)], seen)
    out = msgs.parse(model="claude-opus-5-6", max_tokens=3000, output_config={"effort": "high"}, messages=[], purpose="pick")
    assert out.parsed_output == "ok" and len(seen) == 2 and seen[0] == seen[1]
    log = (tmp_path / "costs.csv").read_text().splitlines()
    assert len(log) == 3 and write.SCHEMA_FAILED in log[1] and ",pick schema retry," in log[2]


def test_two_schema_misses_give_the_caller_no_answer(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.setenv("CAPMAP_COST_LOG", str(tmp_path / "costs.csv"))
    seen = []
    bad = SimpleNamespace(parsed_output="cut", stop_reason=write.SCHEMA_FAILED)
    msgs = _fake_client([bad, bad], seen)
    out = msgs.parse(model="claude-sonnet-5-6", max_tokens=3000, output_config={"effort": "medium"}, messages=[])
    assert out.parsed_output is None and out.stop_reason == write.SCHEMA_FAILED and len(seen) == 2


def test_unreadable_json_is_sent_once_more(monkeypatch, tmp_path):
    from pydantic import BaseModel, ValidationError
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    monkeypatch.setenv("CAPMAP_COST_LOG", str(tmp_path / "costs.csv"))

    class M(BaseModel):
        x: int

    try:
        M.model_validate_json('{"x": ')
    except ValidationError as e:
        err = e
    calls = []

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            if len(calls) == 1:
                raise err
            return SimpleNamespace(parsed_output="ok", stop_reason="end_turn")

    def stream(**kw):
        calls.append(kw)
        return Stream()

    ns = SimpleNamespace(stream=stream)
    msgs = write._Messages(SimpleNamespace(messages=ns, beta=SimpleNamespace(messages=ns)))
    assert msgs.parse(model="claude-opus-5-6", max_tokens=3000, output_config={"effort": "low"}, messages=[]).parsed_output == "ok"
    assert len(calls) == 2
    assert "(unreadable)" in (tmp_path / "costs.csv").read_text()


def test_every_call_sends_an_effort_and_the_new_models_ask_for_fallbacks(monkeypatch):
    monkeypatch.delenv("CAPMAP_RUN", raising=False)
    seen = []
    msgs = _fake_client([SimpleNamespace(parsed_output="ok", stop_reason="end_turn")], seen)
    msgs.parse(model="claude-sonnet-5-6", max_tokens=500, messages=[])
    assert seen[0]["output_config"] == {"effort": "high"}
    assert seen[0]["fallbacks"] == "default"


def test_fallback_answers_are_priced_by_the_model_that_served_them():
    usage = SimpleNamespace(input_tokens=1_000_000, output_tokens=0, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    assert write.call_cost("claude-opus-5-6", usage) == 4.0
    assert write.call_cost("claude-opus-4-8", usage) == 5.0
    assert write.call_cost("claude-sonnet-5", usage) == 2.0


def test_no_claude_call_sets_thinking_or_fast_mode():
    # Opus 5.6 and Sonnet 5.6 reject thinking disabled/between_tools, and Opus 5.6 rejects speed="fast".
    from pathlib import Path
    for f in Path(write.__file__).parent.rglob("*.py"):
        src = f.read_text()
        assert "thinking=" not in src and '"thinking":' not in src and "speed=" not in src, f.name


def test_costs_report_counts_schema_misses(tmp_path):
    from datetime import datetime, timezone
    from capmap.costs import report
    p = tmp_path / "costs.csv"
    p.write_text("time,workflow,model,effort,kind,purpose,stop_reason,input_tokens,output_tokens,cache_read_tokens,usd\n"
                 "2026-12-13T11:40:00+00:00,daily,claude-opus-5-6,high,helper,pick,schema_enforcement_failed,1,1,0,0.0100\n")
    assert "didn't match their schema (thrown away, sent again):** 1" in report(p, 7, datetime(2026, 12, 13, 20, tzinfo=timezone.utc))
