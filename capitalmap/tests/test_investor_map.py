"""Who writes the first checks: firm selection, the thin-data skip, hashtags, format tagging, the daily cap.

No network. Run from capitalmap/: python3 -m pytest
"""
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from capmap import __main__ as cli
from capmap.growth import format_of_content, kind_of_content
from capmap.investor_map import (
    SAVE_LINE, build_episode, caption_for, choose, city_point, due, extract_deals,
    hashtags, load_headquarters, slot_budget, when_phrase, youtube_text,
)
from capmap.postiz import next_slot

CR = ZoneInfo("America/Costa_Rica")
DASH = "\u2013"


def firm(name, city, *aliases):
    loc = city_point(city, "US")
    return {
        "name": name, "aliases": [name, *aliases], "city": loc["name"], "lat": loc["lat"], "lon": loc["lon"],
        "country": "US", "source_url": f"https://example.com/{name.replace(' ', '-').lower()}",
        "source_quote": city, "basis": "office", "site": "",
    }


CATALOG = [
    firm("Andreessen Horowitz", "Menlo Park", "a16z"),
    firm("Lightspeed Venture Partners", "Menlo Park", "Lightspeed"),
    firm("Y Combinator", "Mountain View", "YC"),
    firm("Decibel", "Menlo Park", "Decibel Partners"),
    firm("Motive Partners", "New York"),
    firm("Sequoia Capital", "Menlo Park", "Sequoia"),
]

PANGRAM = (
    f"Pangram Labs {DASH} $50M AI Pangram Labs , an AI detection platform that identifies AI-generated text and images, "
    "has raised $50M in Series A funding led by Andreessen Horowitz with participation from ScOp Venture Capital , "
    "Menlo Ventures , Haystack , and FirstMark ."
)
ROUNDUP = (
    f"Obin AI {DASH} $28M AI FinTech Obin AI , a platform that deploys AI agents to run complex workflows for financial "
    "institutions, has raised $28M in Series A funding led by Peak XV Partners with participation from New York Life and "
    f"Motive Partners . Zo Computer {DASH} $20M AI Enterprise Zo Computer , a cloud platform that lets autonomous AI agents "
    "collaborate on enterprise tasks, has raised $20M in Series A funding led by Decibel and Lightspeed Venture Partners ."
)
GOJI = (
    "French AI salestech startup Gojiberry today announced $4 million in seed funding from investors including "
    "Y Combinator and Rebel Fund ."
)
SERIES_B = "Runlayer , the control layer for enterprise AI, has raised $90 million in Series B funding led by Sequoia Capital ."


def item(text, url, source, published):
    return {"title": text[:80], "url": url, "source": source, "published": published, "summary": "", "text": text}


def items():
    return [
        item(PANGRAM, "https://alleywatch.example/pangram", "AlleyWatch", "2026-12-03T12:00:00+00:00"),
        item(ROUNDUP, "https://alleywatch.example/1208", "AlleyWatch", "2026-12-08T12:00:00+00:00"),
        item(GOJI, "https://tech.eu/gojiberry", "Tech.eu", "2026-12-10T12:00:00+00:00"),
        item(SERIES_B, "https://pr.example/runlayer", "PR Newswire", "2026-12-10T15:00:00+00:00"),
    ]


def test_firm_selection_uses_only_early_rounds_and_catalog_firms():
    chosen, report = choose(items(), CATALOG)
    assert chosen, report
    assert chosen["sector"]["id"] == "ai"
    by = {row["firm"]["name"]: row for row in chosen["firms"]}
    assert set(by) == {
        "Andreessen Horowitz", "Lightspeed Venture Partners", "Decibel", "Y Combinator", "Motive Partners",
    }
    assert "Sequoia Capital" not in by  # Series B is not a first check
    assert by["Andreessen Horowitz"]["deals"][0]["role"] == "led"
    assert by["Andreessen Horowitz"]["deals"][0]["company"] == "Pangram Labs"
    assert by["Andreessen Horowitz"]["deals"][0]["amount"] == "$50M"
    assert by["Lightspeed Venture Partners"]["deals"][0]["role"] == "led"
    assert by["Lightspeed Venture Partners"]["deals"][0]["company"] == "Zo Computer"
    assert by["Decibel"]["deals"][0]["role"] == "led"
    assert by["Y Combinator"]["deals"][0]["role"] == "joined"
    assert by["Y Combinator"]["deals"][0]["company"] == "Gojiberry"
    assert by["Y Combinator"]["deals"][0]["amount"] == "$4 million"
    assert by["Motive Partners"]["deals"][0]["role"] == "joined"
    assert by["Motive Partners"]["deals"][0]["company"] == "Obin AI"
    # Menlo Ventures is in the Pangram sentence and not in the catalog, so it is not a pin.
    blobs = (PANGRAM, ROUNDUP, GOJI)
    assert all(any(d["quote"] in blob for blob in blobs) for row in chosen["firms"] for d in row["deals"])


def test_roundup_sentence_does_not_attach_the_other_deals_investors():
    deals = extract_deals(item(ROUNDUP, "u", "AlleyWatch", "2026-12-08T12:00:00+00:00"), CATALOG)
    by = {d["company"]: {p["name"] for p in d["firms"]} for d in deals}
    assert by["Zo Computer"] == {"Decibel", "Lightspeed Venture Partners"}
    assert "Motive Partners" not in by["Zo Computer"]
    assert by["Obin AI"] == {"Motive Partners"}


def test_thin_data_skips_and_says_why():
    thin = [
        item(PANGRAM, "https://alleywatch.example/pangram", "AlleyWatch", "2026-12-03T12:00:00+00:00"),
        item(GOJI, "https://tech.eu/gojiberry", "Tech.eu", "2026-12-10T12:00:00+00:00"),
    ]
    chosen, report = choose(thin, CATALOG)
    assert chosen is None
    assert "skipped" in report
    assert "need 3" in report
    assert "2 firm" in report


def test_hashtags_are_the_sector_the_firms_and_venture_capital():
    chosen, _ = choose(items(), CATALOG)
    ep, _ = build_episode(chosen, date(2026, 12, 12))
    tags = hashtags(ep["sector"]["tag"], [f["name"] for f in ep["firms"]])
    assert tags == ep["hashtags"]
    assert tags[0] == "#ai"
    assert tags[-1] == "#venturecapital"
    assert set(tags[1:-1]) == {
        "#andreessenhorowitz", "#lightspeedventurepartners", "#ycombinator", "#decibel", "#motivepartners",
    }
    assert "#startups" not in tags and "#funding" not in tags


def test_script_uses_only_the_supplied_facts():
    chosen, _ = choose(items(), CATALOG)
    ep, review = build_episode(chosen, date(2026, 12, 12))
    narration = " ".join(s["narration"] for s in ep["scenes"])
    for row in chosen["firms"]:
        assert row["firm"]["name"] in narration
        for d in row["deals"]:
            assert d["company"] in narration
    assert "Sequoia" not in narration
    assert "Menlo Ventures" not in narration
    assert "Peak XV" not in narration
    assert "Rebel Fund" not in narration
    assert "$" not in narration
    assert SAVE_LINE in narration
    assert "good investment" not in narration.lower() and "smart bet" not in narration.lower()
    assert narration.startswith("Everyone pitches the same famous firms. These five wrote the first checks in AI this month.")
    blob = narration + caption_for(ep) + youtube_text(ep)
    assert not re.search(r"\b(led|joined)\b", blob, re.I)
    assert "backed" in narration and "backed" in caption_for(ep) and "backed" in youtube_text(ep)
    # The parsed role stays on the deal. It is not what the video says.
    assert any(d["role"] in ("led", "joined") for f in ep["firms"] for d in f["deals"])
    assert ep["format"] == "investor-map"
    assert ep["id"].endswith("-investor-map-ai")
    assert review["format"] == "investor-map"
    assert "per video" not in blob.lower()
    assert "pricing" not in blob.lower()


def test_time_claim_is_this_month_only_when_every_deal_is():
    chosen, _ = choose(items(), CATALOG)
    deals = [d for row in chosen["firms"] for d in row["deals"]]
    assert when_phrase(deals, date(2026, 12, 12)) == "this month"
    older = dict(deals[0])
    older["published"] = "2026-11-02T12:00:00+00:00"
    assert when_phrase([older, *deals[1:]], date(2026, 12, 12)) == "in the last forty days"
    ep, _ = build_episode(chosen, date(2026, 12, 12))
    assert "this month" in ep["scenes"][0]["narration"]


def test_format_tag_on_caption_stats_and_ledger(tmp_path):
    chosen, _ = choose(items(), CATALOG)
    ep, _ = build_episode(chosen, date(2026, 12, 12))
    cap = caption_for(ep)
    assert cap.lower().startswith("who writes the first checks")
    assert format_of_content(cap) == "investor-map"
    assert kind_of_content(cap) == "investor-map"
    assert format_of_content("Baseten raised $3B. Source: TechCrunch.") == ""
    assert kind_of_content("Explaining this YC startup. Source: Y Combinator.") == "yc"
    assert cli.kind_of(ep["id"]) == "investor-map"
    cfg = {"work_dir": tmp_path, "posting": {"timezone": "UTC", "mode": "draft"}}
    cli._ledger(cfg, {"episode": ep["id"], "video": "v.mp4", "scheduled_for": "2026-12-12T16:15:00+00:00",
                      "postiz_post_ids": "p1", "status": "draft"})
    row = cli._rows(cfg)[-1]
    assert row["kind"] == "investor-map"
    assert row["format"] == "investor-map"


def test_catalog_entries_have_a_source_and_a_known_city():
    firms = load_headquarters()
    assert len(firms) >= 3
    for f in firms:
        assert f["source_url"].startswith("https://")
        assert f["source_quote"]
        assert f["basis"]
        assert city_point(f["city"], f["country"])["name"] == f["city"]


def test_cadence_defaults_to_tuesday_thursday_saturday():
    assert due({"writer": {}}, date(2026, 12, 10))  # Thursday
    assert due({"writer": {}}, date(2026, 12, 12))  # Saturday
    assert due({"writer": {}}, date(2026, 12, 8))   # Tuesday
    assert not due({"writer": {}}, date(2026, 12, 11))  # Friday
    assert not due({"writer": {"investor_map": {"enabled": False}}}, date(2026, 12, 10))
    assert not due({"writer": {"investor_map": {"days": []}}}, date(2026, 12, 10))


def test_cadence_cap_holds_a_day_at_four_videos():
    day = date(2026, 12, 12)
    now = datetime(2026, 12, 12, 8, 0, tzinfo=CR)
    slots = ["10:15", "14:00", "21:30"]
    per, counts = slot_budget({"max_videos_per_day": 4, "deals_per_day": 2}, "investor-map", {}, {day: 4})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() > day
    per, counts = slot_budget({"max_videos_per_day": 4}, "investor-map", {}, {day: 3})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() == day
    # The deal cap still blocks a third deal on a day that is under the 4-video cap.
    per, counts = slot_budget({"max_videos_per_day": 4, "deals_per_day": 2}, "deal", {day: 2}, {day: 2})
    assert next_slot(["07:30", "11:30", "16:00"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() > day


def test_investor_map_days_allow_five_and_other_days_stay_at_four():
    """Tue/Thu/Sat can take a 5th video. Mon/Wed/Fri/Sun still stop at 4. Without the raise key, Saturday stops at 4."""
    posting = {"max_videos_per_day": 4, "max_videos_per_day_investor_map_days": 5}
    slots = ["10:15", "14:00", "21:30"]
    saturday = date(2026, 12, 12)
    monday = date(2026, 12, 14)
    thursday = date(2026, 12, 10)
    friday = date(2026, 12, 11)

    def at(day, hour=8):
        return datetime(day.year, day.month, day.day, hour, 0, tzinfo=CR)

    per, counts = slot_budget(posting, "investor-map", {}, {saturday: 4})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(saturday)).date() == saturday
    per, counts = slot_budget(posting, "investor-map", {}, {saturday: 5})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(saturday)).date() > saturday
    per, counts = slot_budget(posting, "investor-map", {}, {thursday: 4})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(thursday)).date() == thursday
    per, counts = slot_budget(posting, "money_map", {}, {monday: 4})
    assert next_slot(["12:00"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(monday)).date() > monday
    per, counts = slot_budget(posting, "deal", {}, {friday: 4})
    assert next_slot(["07:30", "11:30"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(friday)).date() > friday
    # A custom weekday list moves the raise. Monday is not a default investor-map day.
    custom = {**posting, "investor_map_cap_days": ["Mon"]}
    per, counts = slot_budget(custom, "investor-map", {}, {monday: 4})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(monday)).date() == monday
    per, counts = slot_budget(custom, "investor-map", {}, {saturday: 4})
    assert next_slot(slots, "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=at(saturday)).date() > saturday
