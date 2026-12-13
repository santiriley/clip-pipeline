from types import SimpleNamespace

from capmap.crew import screener


def _client(reply=None, error=None, seen=None):
    def parse(**kw):
        if seen is not None:
            seen.append(kw)
        if error:
            raise error
        return reply
    return SimpleNamespace(parse=parse)


def test_screener_uses_haiku_at_low_effort_and_lists_covered_companies():
    seen = []
    verdict = screener.Screen(keep=False, kind="roundup", company="", reason="weekly digest of 12 deals")
    out = screener.screen(_client(SimpleNamespace(parsed_output=verdict, stop_reason="end_turn"), seen=seen),
                          {"title": "This week's funding roundup", "source": "X"}, "a" * 5000, {"arondite"})
    assert out.kind == "roundup" and not out.keep
    assert seen[0]["model"] == "claude-haiku-5-5" and seen[0]["output_config"] == {"effort": "low"}
    content = seen[0]["messages"][0]["content"]
    assert "arondite" in content and content.count("a" * 100) <= 20 + 1  # only the start of the article


def test_screener_fails_open():
    assert screener.screen(_client(error=RuntimeError("down")), {"title": "t"}, "x", set()) is None
    assert screener.screen(_client(SimpleNamespace(parsed_output=None, stop_reason="refusal")), {"title": "t"}, "x", set()) is None


def test_daily_writer_skips_what_the_screener_drops(monkeypatch, tmp_path):
    from capmap import write
    verdict = screener.Screen(keep=False, kind="not_funding", company="Acme", reason="an acquisition")
    monkeypatch.setattr(write, "article_text", lambda cfg, url: "text")
    monkeypatch.setattr(screener, "screen", lambda *a, **k: verdict)
    monkeypatch.setattr(write, "covered", lambda cfg: set())
    monkeypatch.setattr(write, "corroborate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("writer ran")))
    monkeypatch.setattr(write, "_client", lambda: SimpleNamespace(messages=None))
    cfg = {"work_dir": tmp_path}
    item = {"title": "Acme buys Beta", "url": "u", "source": "s"}
    assert write.write_one(cfg, item, lambda *a: None, screen=True) is None
