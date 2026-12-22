from types import SimpleNamespace

from capmap.crew import researcher


def _pack(**kw):
    base = dict(company="Acme", what_it_does="Makes drones for farms.", round_type="Series A", amount="$20M",
                valuation="", announced="Dec 12", lead_investors=["Index"], other_investors=["YC"],
                key_facts=[researcher.Fact(claim="Revenue tripled in 2026", source="TechCrunch", quote="tripled")],
                conflicts=["amount: $20M (TechCrunch) vs $25M (Axios)"], gaps=["valuation"])
    return researcher.FactPack(**{**base, **kw})


def _client(reply=None, error=None, seen=None):
    def parse(**kw):
        if seen is not None:
            seen.append(kw)
        if error:
            raise error
        return reply
    return SimpleNamespace(parse=parse)


def test_researcher_uses_sonnet_at_medium_and_caps_each_source():
    seen = []
    out = researcher.research(_client(SimpleNamespace(parsed_output=_pack(), stop_reason="end_turn"), seen=seen),
                              {"title": "Acme raises $20M", "source": "TechCrunch", "url": "u1"}, "a" * 20000,
                              [{"source": "Axios", "url": "u2", "text": "b" * 20000}, {"source": "Empty", "text": ""}])
    assert out.company == "Acme"
    kw = seen[0]
    assert kw["model"] == "claude-sonnet-5-6" and kw["output_config"] == {"effort": "medium"}
    assert kw["purpose"] == "researcher"
    content = kw["messages"][0]["content"]
    assert "SOURCE: TechCrunch (u1)" in content and "SOURCE: Axios (u2)" in content and "Empty" not in content
    assert content.count("a") <= researcher.SOURCE_CHARS + 50 and content.count("b") <= researcher.SOURCE_CHARS + 50


def test_researcher_fails_open():
    assert researcher.research(_client(error=RuntimeError("down")), {}, "x", []) is None
    assert researcher.research(_client(SimpleNamespace(parsed_output=None, stop_reason="refusal")), {}, "x", []) is None
    assert researcher.notes(None) == ""


def test_notes_carry_quotes_conflicts_and_gaps_and_defer_to_the_articles():
    text = researcher.notes(_pack())
    assert "the articles decide" in text
    assert 'Revenue tripled in 2026 (TechCrunch: "tripled")' in text
    assert "$20M (TechCrunch) vs $25M (Axios)" in text and "No article states: valuation" in text
    assert "Lead: Index; also: YC" in text


def test_writer_gets_the_fact_pack_and_can_switch_it_off(monkeypatch, tmp_path):
    from capmap import write
    seen = []

    class Stop(Exception):
        pass

    def parse(**kw):
        seen.append(kw)
        if kw.get("purpose") == "researcher":
            return SimpleNamespace(parsed_output=_pack(), stop_reason="end_turn")
        raise Stop()  # the writer call: we only need its prompt

    monkeypatch.setattr(write, "article_text", lambda cfg, url: "x" * 3000)
    monkeypatch.setattr(write, "corroborate", lambda *a, **k: [])
    monkeypatch.setattr(write, "_client", lambda: SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    item = {"title": "Acme raises $20M", "url": "u", "source": "s", "summary": "", "published": "2026-12-12",
            "paywall": "none", "company": ""}
    for crew, expect in [({}, True), ({"researcher": False}, False)]:
        seen.clear()
        assert write.write_one({"work_dir": tmp_path, "crew": crew}, dict(item), lambda *a: None) is None
        writer_prompt = seen[-1]["messages"][0]["content"]
        assert ("RESEARCH NOTES" in writer_prompt) is expect
        assert any(k.get("purpose") == "researcher" for k in seen) is expect
