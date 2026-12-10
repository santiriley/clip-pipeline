"""Comment-bait CTA rotation, the offer line, and the service-price guard. No network."""
import json
from pathlib import Path

import pytest

from capmap import captions as cta
from capmap.postiz import build_body, build_caption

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


# The hidden offer from config.example.yaml (PR #43). It names the service and sends people to a link. No price.
OFFER = "Want one of these for your round? Founders order here: {LINK}"


@pytest.mark.parametrize("text", [
    "$60M Series A",
    "raises $299M",
    "a $99M seed",
    "$99,000",
    "$99.5M",
    "$1.2B",
    "€12M",
    "£40M",
    "USD 60M",
    "ninety-nine million dollars",
    "299 million dollars",
    "$2B to $30B in 15 months",
    "Facebook's price, days later",
    "investors priced it at thirty billion",
    OFFER,
    *cta.DEFAULT_VARIANTS,
])
def test_funding_amounts_and_builtin_ctas_pass(text):
    assert cta.service_price_hit(text) is None


@pytest.mark.parametrize("text", [
    "$99",
    "$299",
    "$99.00",
    "€299",
    "£99",
    "USD 99",
    "EUR 299",
    "$299/video",
    "$49/video",
    "only $299 per video",
    "two hundred ninety-nine dollars",
    "ninety-nine dollars",
    "see our pricing",
    "Pricing",
])
def test_service_price_is_refused(text):
    assert cta.service_price_hit(text)


def test_apply_refuses_a_priced_variant_and_offer():
    posting = {"cta": {"enabled": True, "variants": ["Maps are $299"], "offer": ""}}
    with pytest.raises(cta.ServicePriceError):
        cta.apply(posting, DEAL, 0)
    posting = {"cta": {"enabled": True, "variants": ["Q?"], "offer": "Order for $99 {LINK}", "offer_link": "https://example.com"}}
    with pytest.raises(cta.ServicePriceError):
        cta.apply(posting, DEAL, 0)


def test_apply_still_allows_the_hidden_offer_without_a_price():
    posting = {"cta": {"enabled": True, "variants": ["Q?"], "offer": OFFER, "offer_link": "https://capitalmap.example/order"}}
    out, _ = cta.apply(posting, DEAL, 0)
    assert "Want one of these for your round? Founders order here: https://capitalmap.example/order" in out
    assert cta.service_price_hit(out) is None


def test_disabled_cta_still_refuses_a_priced_caption():
    with pytest.raises(cta.ServicePriceError):
        cta.apply({"cta": {"enabled": False}}, "Our videos are $299.", 0)


def test_extra_patterns_add_to_the_defaults():
    posting = {"cta": {"service_price_patterns": [r"(?i)\bfree trial\b"]}}
    assert cta.service_price_hit("Start a free trial", posting) == "free trial"
    assert cta.service_price_hit("$299", posting)
    assert cta.service_price_hit("$60M Series A", posting) is None


def test_build_body_refuses_a_priced_caption_comment_and_title():
    from datetime import datetime, timezone
    posting = {"mode": "draft", "platforms": {"x": {"integration_id": "x1", "settings": {"__type": "x"}}}}
    at = datetime(2099, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(cta.ServicePriceError):
        build_body({"id": "m", "path": "p"}, "cap $99", "t", at, posting)
    with pytest.raises(cta.ServicePriceError):
        build_body({"id": "m", "path": "p"}, "cap", "$299 a map", at, posting)
    with pytest.raises(cta.ServicePriceError):
        build_body({"id": "m", "path": "p"}, "cap", "t", at, posting, comments={"x": "It is $299 per video"})
    body = build_body({"id": "m", "path": "p"}, "Acme raised $60M", "Acme raised $60M", at, posting)
    assert body["posts"][0]["value"][0]["content"] == "Acme raised $60M"


def test_build_caption_allows_a_round_and_refuses_a_sticker():
    posting = {"hashtags": ["#vc"], "disclosure": "Paid partnership with Acme."}
    assert "Paid partnership with Acme. Acme raised $25M." in build_caption("Acme raised $25M.", posting)
    with pytest.raises(cta.ServicePriceError):
        build_caption("Maps for $299.", posting)


def test_sample_episode_copy_is_funding_not_our_price():
    ep = json.loads((Path(__file__).resolve().parent.parent / "video" / "sample-episode.json").read_text())
    cta.reject_episode(ep, None, "Baseten raised $3B. Here's who wrote the checks.")
