"""Weekly views vs target and the 'what's working' tables. No network."""
from datetime import datetime
from zoneinfo import ZoneInfo

from capmap import growth

CR = ZoneInfo("America/Costa_Rica")


def post(pid, when_utc, plat, views, title, kind="deal", **metrics):
    return {"id": pid, "publishDate": when_utc, "platform": plat, "views": views, "title": title, "kind": kind,
            "state": "PUBLISHED", "metrics": {"Views": views, **metrics}}


POSTS = [
    post("1", "2026-12-07T13:30:00", "TT", 690, "Contract first"), post("2", "2026-12-07T13:30:00", "IG", 1179, "Contract first", Saves=4, Shares=4),
    post("3", "2026-12-08T13:30:00", "TT", 732, "a16z bets"), post("4", "2026-12-08T13:30:00", "IG", 123, "a16z bets"),
    post("5", "2026-12-08T15:30:00", "IG", 2, "a16z bets"),  # carousel: no TT/YT in its group
    post("6", "2026-12-09T22:30:00", "TT", 259, "The AI Spending Spree in 70 seconds", "roundup", Comments=2),
    post("7", "2026-12-01T13:30:00", "TT", 100, "old one"),
    post("8", "2026-12-14T13:30:00", "TT", 5000, "next week"),
]


def test_kind_of_content():
    assert growth.kind_of_content("Breaking down the last 24 hours in VC in 70 seconds 🌍") == "roundup"
    assert growth.kind_of_content("The AI Spending Spree: the rounds behind it in 70 seconds") == "roundup"
    assert growth.kind_of_content("Solar spy planes at 60,000 feet. Source: Y Combinator.") == "yc"
    assert growth.kind_of_content("a16z bets $50M on spotting AI. Source: TechCrunch.") == "deal"


def test_cta_of():
    assert growth.cta_of("x\n\nSend this to a founder who is raising.\n\n#vc").startswith("0:")
    assert growth.cta_of("no cta here") == ""
    assert growth.script_variant_of("Variant: story-shape\n\n#vc") == "story-shape"
    assert growth.test_format_of("Format: investor-map") == "investor-map"
    assert growth.median([10, 40, 20]) == 20
    assert growth.median([10, 40]) == 25


def test_videos_group_platforms_and_mark_slides():
    vids = growth.videos(POSTS, CR)
    by_title = {v["title"]: v for v in vids if v["kind"] != "slides"}
    assert by_title["Contract first"]["total"] == 1869
    assert by_title["Contract first"]["when"].hour == 7  # 13:30 UTC = 7:30 CR
    assert [v["kind"] for v in vids if v["title"] == "a16z bets"].count("slides") == 1
    assert by_title["Contract first"]["shares"] + by_title["Contract first"]["saves"] == 8


def test_weekly_buckets_by_monday_week_cr_time():
    rows = growth.weekly(growth.videos(POSTS, CR), datetime(2026, 12, 10, tzinfo=CR).date())
    assert [r["week_of"].isoformat() for r in rows] == ["2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07"]
    wk = rows[-1]
    assert wk["per"]["TT"] == 690 + 732 + 259 and wk["per"]["IG"] == 1179 + 123 + 2
    assert wk["videos"] == 3 and wk["comments"] == 2 and wk["partial"]
    assert rows[2]["total"] == 100


def test_section_shows_target_and_percent():
    targets = {"baseline": {"label": "b", "total": 5300, "TT": 2700}, "weeks": [
        {"week_of": "2026-12-14", "total": 8000, "TT": 4000, "IG": 2950, "YT": 650, "FB": 320, "X": 80}]}
    md = "\n".join(growth.section(POSTS, targets=targets, now=datetime(2026, 12, 15, 9, tzinfo=CR)))
    assert "| Dec 14 (so far) | 1 | 5,000 / 4,000 ✅ | 0 / 2,950 |" in md
    assert "5,000** | 8,000 (62%)" in md
    assert "| 07:00 | 3 |" in md  # Arondite, Pangram and the Dec 1 post, all 7:30 CR


def test_hour_table_skips_young_videos():
    rows = growth.by(growth.videos(POSTS, CR), lambda v: v["kind"], 2, datetime(2026, 12, 10, 9, tzinfo=CR))
    assert "roundup" not in [r[0] for r in rows]  # the Dec 9 reel is under 2 days old


def test_real_targets_file_is_consistent():
    t = growth.load_targets()
    for w in t["weeks"]:
        assert abs(sum(w[p] for p in growth.PLATS) - w["total"]) <= 0.02 * w["total"], w
    assert t["weeks"][-1]["total"] >= 2.5 * t["baseline"]["total"]
