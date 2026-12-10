"""Comment-bait CTA rotation and the offer line. No network."""
from capmap import captions as cta
from capmap.postiz import build_body

DEAL = "a16z bets $50M on spotting AI. Source: TechCrunch.\n\nWould you pay to prove you're human? Yes or no?\n\n#venturecapital #startups"
ROUNDUP = "Breaking down the last 24 hours in VC in 70 seconds 🌍\n\n🇺🇸 Acme raised $5M\n\nSources: AlleyWatch. Not investment advice. AI voice."


def test_rotation_walks_the_variants():
    v = ["a?", "b?", "c?"]
    assert [cta.pick(v, k) for k in range(4)] == [(0, "a?"), (1, "b?"), (2, "c?"), (0, "a?")]
    assert cta.pick([], 3) == (-1, "")


def test_cta_goes_above_the_hashtags():
    out, i = cta.apply({"cta": {"enabled": True, "variants": ["Who should we map next?"]}}, DEAL, 7)
    assert i == "0"
    assert out.endswith("Who should we map next?\n\n#venturecapital #startups")
    assert "Yes or no?\n\nWho should we map next?" in out


def test_cta_appends_when_no_hashtags():
    out, _ = cta.apply({"cta": {"enabled": True}}, ROUNDUP, 1)
    assert out.startswith(ROUNDUP) and out.endswith(cta.DEFAULT_VARIANTS[1])


def test_disabled_changes_nothing():
    assert cta.apply({}, DEAL, 0) == (DEAL, "")
    assert cta.apply({"cta": {"enabled": False}}, DEAL, 0) == (DEAL, "")


def test_offer_only_with_a_link():
    c = {"cta": {"enabled": True, "variants": ["Q?"], "offer": "Want one of these for your round? {LINK}"}}
    out, _ = cta.apply(c, DEAL, 0)
    assert "Want one" not in out
    c["cta"]["offer_link"] = "https://capitalmap.example/order"
    out, _ = cta.apply(c, DEAL, 0)
    assert "Q?\n\nWant one of these for your round? https://capitalmap.example/order\n\n#venturecapital" in out


def test_first_comment_rides_in_the_same_post():
    posting = {"mode": "draft", "platforms": {
        "x": {"integration_id": "x1", "settings": {"__type": "x"}},
        "tiktok": {"integration_id": "t1", "settings": {"__type": "tiktok"}}}}
    from datetime import datetime, timezone
    body = build_body({"id": "m", "path": "p"}, "cap", "t", datetime(2099, 1, 1, tzinfo=timezone.utc), posting,
                      comments={"x": "Our take: yes. You?"})
    by = {p["integration"]["id"]: p["value"] for p in body["posts"]}
    assert [v["content"] for v in by["x1"]] == ["cap", "Our take: yes. You?"]
    assert len(by["t1"]) == 1


def test_cmd_post_adds_cta_and_logs_variant(tmp_path, monkeypatch):
    import json
    from pathlib import Path
    import capmap.postiz as pz
    from capmap import __main__ as cli
    sent = []

    class Fake:
        def __init__(self, *a):
            pass

        def upload(self, f):
            return {"id": "m", "path": "https://cdn/v.mp4"}

        def create(self, body):
            sent.append(body)
            return [{"postId": "p1"}]

    monkeypatch.setattr(pz, "Postiz", Fake)
    ep = json.loads((Path(__file__).resolve().parent.parent / "video" / "sample-episode.json").read_text())
    ep["id"] = "2099-01-01-sample"
    cfg = {"work_dir": tmp_path, "posting": {"api_url": "u", "api_key": "k", "mode": "draft", "timezone": "UTC",
                                            "slots": ["08:30"], "hashtags": ["#vc"],
                                            "cta": {"enabled": True, "variants": ["Who next?"], "first_comment_platforms": ["x"]},
                                            "platforms": {"x": {"integration_id": "x1", "settings": {"__type": "x"}}}}}
    cli.cmd_post(cfg, ep, tmp_path / "v.mp4", first_comment="Our take: yes.")
    value = sent[0]["posts"][0]["value"]
    assert "Who next?" in value[0]["content"] and value[1]["content"] == "Our take: yes."
    assert cli._rows(cfg)[-1]["cta"] == "0"
