from types import SimpleNamespace

from capmap import checker, write


def _issue(kind="unsupported", severity="block", quote="300 millones", why="The source says 30.", fix="Say 30 millones."):
    return {"kind": kind, "severity": severity, "quote": quote, "why": why, "fix": fix}


def test_verdict_rules():
    good = {"issues": [], "scores": {"hook": 4, "clarity": 5, "accuracy": 5}}
    assert checker.verdict(good) == "pass"
    assert checker.verdict({**good, "issues": [_issue()]}) == "fail"
    assert checker.verdict({**good, "issues": [_issue(kind="meta", severity="warn")]}) == "pass"
    assert checker.verdict({**good, "scores": {"hook": 2, "clarity": 5, "accuracy": 5}}) == "fail"
    # a blocking kind fails even if the model marked it warn
    assert checker.verdict({**good, "issues": [_issue(kind="advice", severity="warn")]}) == "fail"


def test_off_by_default_makes_no_call(monkeypatch):
    def boom():
        raise AssertionError("the checker must not call Claude when it is off")
    monkeypatch.setattr(write, "_client", boom)
    assert checker.check({}, "texto", [], []) is None
    assert checker.check({"checker": {"mode": False}}, "texto", [], []) is None  # unquoted `off` in YAML


class _Client:
    def __init__(self, parsed=None, exc=None, seen=None):
        self.parsed, self.exc, self.seen = parsed, exc, seen if seen is not None else {}
        self.messages = self

    def parse(self, **kw):
        self.seen.update(kw)
        if self.exc:
            raise self.exc
        return SimpleNamespace(parsed_output=self.parsed, stop_reason="end_turn")


def test_report_mode_returns_findings_with_clamped_scores(monkeypatch):
    parsed = checker.Check(issues=[checker.Issue(**_issue())], hook=7, clarity=0, accuracy=4)
    seen = {}
    monkeypatch.setattr(write, "_client", lambda: _Client(parsed, seen=seen))
    out = checker.check({"checker": {"mode": "report"}}, "Brasil sube tasas a 300 millones.", ["HOOK"],
                        [{"name": "Reuters", "url": "https://x", "text": "rates rose to 30"}])
    assert out["scores"] == {"hook": 5, "clarity": 1, "accuracy": 4}
    assert out["verdict"] == "fail"
    assert out["issues"][0]["quote"] == "300 millones"
    body = seen["messages"][0]["content"]
    assert "SOURCE 1: Reuters" in body and "rates rose to 30" in body and "- HOOK" in body
    assert seen["output_config"] == {"effort": "medium"}
    assert seen["output_format"] is checker.Check


def test_long_sources_are_trimmed(monkeypatch):
    seen = {}
    parsed = checker.Check(issues=[], hook=4, clarity=4, accuracy=4)
    monkeypatch.setattr(write, "_client", lambda: _Client(parsed, seen=seen))
    checker.check({"checker": {"mode": "report"}}, "x", [], [{"name": "A", "url": "u", "text": "y" * 50000}])
    assert seen["messages"][0]["content"].count("y") == checker.MAX_SOURCE_CHARS


def test_an_outage_never_blocks(monkeypatch):
    monkeypatch.setattr(write, "_client", lambda: _Client(exc=RuntimeError("503")))
    assert checker.check({"checker": {"mode": "block"}}, "x", [], [], log=lambda m: None) is None


def test_rewrite_note_and_markdown():
    chk = {"issues": [_issue(), _issue(kind="meta", severity="warn", quote="según el texto")],
           "scores": {"hook": 2, "clarity": 4, "accuracy": 4}, "verdict": "fail"}
    note = checker.rewrite_note(chk)
    assert "300 millones" in note and "según el texto" not in note and "hook" in note
    md = checker.markdown(chk)
    assert md[0].startswith("- Checker: **fail**") and len(md) == 3
    assert checker.markdown(None) == []


# write_one with the Checker switched on: everything around the two Claude calls is stubbed.
def _stub_writer(monkeypatch, checks):
    from capmap import fetch, portfolio
    monkeypatch.setattr(write, "article_text", lambda cfg, url: "x" * 2000)
    monkeypatch.setattr(write, "corroborate", lambda *a, **k: [])
    monkeypatch.setattr(fetch, "company_site", lambda *a, **k: "")
    monkeypatch.setattr(portfolio, "in_portfolios", lambda *a, **k: [])
    monkeypatch.setattr(write.story, "ab_index", lambda cfg: 0)
    monkeypatch.setattr(write.story, "script_variant", lambda cfg, i: "control")
    monkeypatch.setattr(write.story, "script_spec", lambda cfg: {"control": {"min_words": 100},
                                                                 "story_shape": {"min_words": 150}})
    monkeypatch.setattr(write.story, "with_variant", lambda style, cfg, v: style)
    monkeypatch.setattr(write, "meta_lines", lambda d: [])
    monkeypatch.setattr(write, "_hook_issues", lambda *a: [])
    monkeypatch.setattr(write, "checked_variants", lambda *a, **k: [])
    monkeypatch.setattr(write.checker, "check", lambda *a, **k: checks.pop(0))
    calls, finished = [], {}

    def draft(tag):
        scene = SimpleNamespace(kind="hook", narration=f"narration {tag}")
        return SimpleNamespace(tag=tag, usable=True, company_name="Co", investors=[], scenes=[scene], hook_text="H", kicker="K", headline="HL", take="T",
                               question="Q", hook_variants=[], model_dump_json=lambda: f'{{"tag": "{tag}"}}')

    class Client:
        def __init__(self):
            self.messages = self

        def parse(self, **kw):
            calls.append(kw)
            return SimpleNamespace(parsed_output=draft(f"v{len(calls)}"), stop_reason="end_turn")

    monkeypatch.setattr(write, "_client", Client)
    monkeypatch.setattr(write, "_finish_episode", lambda cfg, item, d, log, text, extra, variant, fmt, check=None:
                        finished.update(d=d, check=check) or {"id": "ep"})
    return calls, finished


ITEM = {"url": "https://x", "title": "Brasil sube tasas", "source": "S", "published": "2026-12-13", "summary": "s",
        "paywall": "none", "company": "Co"}
FAIL = {"verdict": "fail", "issues": [_issue()], "scores": {"hook": 4, "clarity": 4, "accuracy": 2}}
PASS = {"verdict": "pass", "issues": [], "scores": {"hook": 4, "clarity": 4, "accuracy": 5}}


def test_block_mode_rewrites_once_then_keeps_the_passing_script(monkeypatch):
    calls, finished = _stub_writer(monkeypatch, [FAIL, PASS])
    out = write.write_one({"checker": {"mode": "block"}}, dict(ITEM), log=lambda m: None)
    assert out == {"id": "ep"} and finished["d"].tag == "v2" and finished["check"] is PASS
    assert len(calls) == 2 and "independent fact check" in calls[1]["messages"][-1]["content"]


def test_block_mode_drops_a_script_that_fails_twice(monkeypatch):
    calls, finished = _stub_writer(monkeypatch, [FAIL, FAIL])
    assert write.write_one({"checker": {"mode": "block"}}, dict(ITEM), log=lambda m: None) is None
    assert not finished and len(calls) == 2


def test_report_mode_keeps_the_script_and_attaches_the_findings(monkeypatch):
    calls, finished = _stub_writer(monkeypatch, [FAIL])
    assert write.write_one({"checker": {"mode": "report"}}, dict(ITEM), log=lambda m: None) == {"id": "ep"}
    assert len(calls) == 1 and finished["check"] is FAIL


def test_spanish_channel_rules_reach_the_writer_prompt(monkeypatch):
    calls, _ = _stub_writer(monkeypatch, [None])
    write.write_one({"channel": {"language": "es"}}, dict(ITEM), log=lambda m: None)
    assert "mil millones" in calls[0]["system"]
    calls2, _ = _stub_writer(monkeypatch, [None])
    write.write_one({}, dict(ITEM), log=lambda m: None)
    assert "mil millones" not in calls2[0]["system"]
