"""Posting-time test: slot rotation, per-platform times and the ledger columns. No network.

Run from capitalmap/:  pip install pytest && python -m pytest tests
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from capmap import __main__ as cli
from capmap.postiz import build_body, group_times, next_slot, platform_times, rotate

CR = "America/Costa_Rica"
Z = ZoneInfo(CR)


def at(day, hh, mm=0):
    return datetime(2026, 12, day, hh, mm, tzinfo=Z)


def cfg_for(tmp_path, **posting):
    return {"work_dir": tmp_path, "posting": {"timezone": "America/New_York", "mode": "draft", **posting}}


def test_rotate_wraps():
    assert rotate(["a", "b", "c"], 0) == ["a", "b", "c"]
    assert rotate(["a", "b", "c"], 4) == ["b", "c", "a"]
    assert rotate([], 3) == []


def test_next_slot_without_rotation_is_unchanged():
    t = next_slot(["12:30", "08:30"], CR, set(), now=at(10, 6))
    assert t == at(10, 8, 30)


def test_rotation_moves_the_time_of_day_but_stays_same_day():
    slots = ["07:30", "11:30", "16:00", "20:30"]
    now = at(10, 7)
    assert next_slot(slots, CR, set(), rotation=1, now=now) == at(10, 11, 30)
    assert next_slot(slots, CR, set(), rotation=3, now=now) == at(10, 20, 30)
    # rotation 0 wants 07:30, which is 30 minutes out: still fine (needs > 10 min)
    assert next_slot(slots, CR, set(), rotation=0, now=now) == at(10, 7, 30)
    # past candidates are skipped for the next rotated one on the same day, not pushed to tomorrow
    assert next_slot(slots, CR, set(), rotation=0, now=at(10, 12)) == at(10, 16)


def test_taken_slots_are_skipped_across_offset_spellings():
    slots = ["07:30", "11:30"]
    taken = {at(10, 11, 30).astimezone(ZoneInfo("America/New_York")).isoformat()}  # 12:30 ET == 11:30 CR
    assert next_slot(slots, CR, taken, rotation=1, now=at(10, 7, 0)) == at(10, 7, 30)


def test_platform_times_and_groups():
    base = at(10, 11, 30)
    times = platform_times(base, ["tiktok", "instagram", "youtube"], {"youtube": ["10:00", "19:00"]}, CR, rotation=1,
                           now=at(10, 7))
    assert times["tiktok"] == base and times["instagram"] == base
    assert times["youtube"] == at(10, 19)
    groups = group_times(times)
    assert groups[0] == (base, {"tiktok", "instagram"})
    assert groups[1] == (at(10, 19), {"youtube"})


def test_platform_time_never_before_base_day():
    base = at(12, 7, 30)  # base slot is two days out
    times = platform_times(base, ["youtube"], {"youtube": ["10:00"]}, CR, rotation=0, now=at(10, 7))
    assert times["youtube"] == at(12, 10)


def test_build_body_names_filter():
    posting = {"mode": "draft", "platforms": {
        "tiktok": {"integration_id": "t", "settings": {"__type": "tiktok"}},
        "youtube": {"integration_id": "y", "settings": {"__type": "youtube"}}}}
    body = build_body({"id": "m", "path": "p"}, "cap", "title", at(10, 9), posting, names={"youtube"})
    assert [p["integration"]["id"] for p in body["posts"]] == ["y"]


def test_kind_of():
    assert cli.kind_of("2026-12-10-yc-icarus") == "yc"
    assert cli.kind_of("2026-12-10-roundup") == "roundup"
    assert cli.kind_of("2026-12-08-pangram-carousel") == "carousel"
    assert cli.kind_of("2026-12-08-pangram") == "deal"
    assert cli.kind_of("2026-12-08-yc-rounds-inc") == "yc"


OLD_LEDGER = ("logged_at,episode,video,scheduled_for,postiz_post_ids,status\n"
              "2026-12-07T13:14:50,2026-12-07-arondite,v.mp4,2026-12-07T08:30:00-05:00,\"a,b\",draft\n"
              "2026-12-08T13:14:50,2026-12-08-viktor,v.mp4,2026-12-08T12:30:00-05:00,\"c\",draft\n"
              "2026-12-08T14:00:00,2026-12-08-viktor,v.mp4,,\"c\",deleted\n")


def test_old_ledger_is_migrated_and_rotation_counts_live_videos(tmp_path):
    (tmp_path / "ledger.csv").write_text(OLD_LEDGER)
    cfg = cfg_for(tmp_path, time_test={"enabled": True, "timezone": CR, "deal": ["07:30", "11:30", "16:00"]})
    assert cli._rotation(cfg, "deal") == 1  # viktor was deleted by a remake
    slots, tz, rot, lists = cli.time_plan(cfg, "deal", ["08:30"])
    assert (slots, tz, rot, lists) == (["07:30", "11:30", "16:00"], CR, 1, {})
    cli._ledger(cfg, {"episode": "2026-12-10-white-circle", "scheduled_for": at(10, 11, 30).isoformat(),
                      "postiz_post_ids": "d", "status": "draft", "slot_local": "Thu 11:30",
                      "platform_times": '{"tiktok": "%s"}' % at(10, 11, 30).isoformat()})
    rows = cli._rows(cfg)
    assert list(rows[0].keys()) == cli.LEDGER_FIELDS
    assert rows[-1]["kind"] == "deal" and rows[-1]["slot_local"] == "Thu 11:30"
    assert rows[0]["episode"] == "2026-12-07-arondite"
    assert at(10, 11, 30).isoformat() in cli._taken(cfg)
    assert cli._rotation(cfg, "deal") == 2


def test_time_test_off_keeps_fixed_slots(tmp_path):
    cfg = cfg_for(tmp_path, time_test={"enabled": False, "deal": ["07:30"]})
    assert cli.time_plan(cfg, "deal", ["08:30", "12:30"]) == (["08:30", "12:30"], "America/New_York", None, {})
    assert cli.time_plan(cfg_for(tmp_path), "roundup", ["17:30"])[2] is None


class FakePostiz:
    calls = []

    def __init__(self, *a):
        pass

    def upload(self, f):
        return {"id": "m1", "path": "https://cdn/x.mp4"}

    def create(self, body):
        FakePostiz.calls.append(body)
        return [{"postId": f"p{len(FakePostiz.calls)}-{i}"} for i, _ in enumerate(body["posts"])]


def test_schedule_one_request_per_time_and_logs_slot(tmp_path, monkeypatch):
    import capmap.postiz as pz
    monkeypatch.setattr(pz, "Postiz", FakePostiz)
    FakePostiz.calls = []
    platforms = {n: {"integration_id": n[0], "settings": {"__type": n}} for n in ("tiktok", "instagram", "youtube")}
    cfg = cfg_for(tmp_path, api_url="u", api_key="k", platforms=platforms,
                  time_test={"enabled": True, "timezone": CR, "deal": ["07:30", "11:30"],
                             "platforms": {"youtube": ["10:00", "19:00"]}})
    cli._schedule(cfg, "2099-01-01-acme", [tmp_path / "v.mp4"], "cap", "title", ["08:30"], "Acme",
                  captions={"tiktok": "cap TT"})
    # tiktok + instagram share a time (one create, TikTok with its own caption), youtube has its own time
    assert len(FakePostiz.calls) == 2
    texts = {p["integration"]["id"]: p["value"][0]["content"] for b in FakePostiz.calls for p in b["posts"]}
    assert texts == {"t": "cap TT", "i": "cap", "y": "cap"}
    row = cli._rows(cfg)[-1]
    assert row["kind"] == "deal" and row["slot_local"].endswith(CR)
    assert set(__import__("json").loads(row["platform_times"])) == {"tiktok", "instagram", "youtube"}
    assert len(row["postiz_post_ids"].split(",")) == 3


def test_per_day_cap_rolls_to_tomorrow():
    slots = ["07:30", "11:30", "16:00"]
    t = next_slot(slots, CR, set(), now=at(10, 7), per_day=2, day_counts={at(10, 0).date(): 2})
    assert t == at(11, 7, 30)


def test_min_gap_skips_slots_next_to_other_videos():
    slots = ["09:00", "11:30", "16:00"]
    taken = {at(10, 9, 30).isoformat()}  # the YC explainer
    assert next_slot(slots, CR, taken, now=at(10, 7), min_gap_minutes=90) == at(10, 11, 30)
    assert next_slot(slots, CR, taken, now=at(10, 7), min_gap_minutes=180) == at(10, 16)
    assert next_slot(slots, CR, taken, now=at(10, 7)) == at(10, 9)


def test_schedule_respects_deals_per_day(tmp_path, monkeypatch):
    import capmap.postiz as pz
    monkeypatch.setattr(pz, "Postiz", FakePostiz)
    platforms = {"tiktok": {"integration_id": "t", "settings": {"__type": "tiktok"}}}
    cfg = cfg_for(tmp_path, api_url="u", api_key="k", platforms=platforms, deals_per_day=2, min_gap_minutes=60,
                  timezone=CR, slots=["07:30", "11:30", "16:00", "20:00"])
    for i in range(3):
        cli._schedule(cfg, f"2099-01-01-co{i}", [tmp_path / "v.mp4"], "cap", "t", cfg["posting"]["slots"], "x")
    days = [datetime.fromisoformat(r["scheduled_for"]).date() for r in cli._rows(cfg)]
    # Wall-clock dependent (late in the day only the last slot is left today), so check the rule itself:
    # never more than 2 deals on one day, and the days run in order.
    from collections import Counter
    assert max(Counter(days).values()) <= 2 and days == sorted(days)


def test_post_days_keep_two_picks_a_week_on_their_days():
    # Jan 2027 rhythm: Monday's two picks go out Tue and Wed, Thursday's go Fri and Sun (never Sat or Mon/Thu)
    days = ["Tue", "Wed", "Fri", "Sun"]
    mon = datetime(2027, 1, 4, 8, 0, tzinfo=Z)
    first = next_slot(["07:30"], CR, set(), now=mon, per_day=1, post_days=days)
    assert first == datetime(2027, 1, 5, 7, 30, tzinfo=Z)
    second = next_slot(["07:30"], CR, set(), now=mon, per_day=1, post_days=days,
                       day_counts={first.date(): 1})
    assert second == datetime(2027, 1, 6, 7, 30, tzinfo=Z)
    thu = datetime(2027, 1, 7, 8, 0, tzinfo=Z)
    third = next_slot(["07:30"], CR, set(), now=thu, per_day=1, post_days=days)
    fourth = next_slot(["07:30"], CR, set(), now=thu, per_day=1, post_days=days, day_counts={third.date(): 1})
    assert (third.strftime("%a"), fourth.strftime("%a")) == ("Fri", "Sun")
