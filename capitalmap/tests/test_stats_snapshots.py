import csv
from datetime import datetime, timedelta, timezone

from capmap import stats

T = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def test_young_posts_are_due_every_hour_then_daily():
    young = {"publishDate": iso(T - timedelta(hours=10)), "checked": (T - timedelta(minutes=50)).isoformat()}
    assert stats.due(young, T)
    young["checked"] = (T - timedelta(minutes=20)).isoformat()
    assert not stats.due(young, T)
    week = {"publishDate": iso(T - timedelta(days=4)), "checked": (T - timedelta(hours=5)).isoformat()}
    assert not stats.due(week, T)
    week["checked"] = (T - timedelta(hours=21)).isoformat()
    assert stats.due(week, T)


def test_order_puts_youngest_hourly_posts_first():
    todo = [
        ("old", {"publishDate": iso(T - timedelta(days=10))}),
        ("h30", {"publishDate": iso(T - timedelta(hours=30)), "checked": "x"}),
        ("h2", {"publishDate": iso(T - timedelta(hours=2)), "checked": "x"}),
        ("new3d", {"publishDate": iso(T - timedelta(days=3))}),
    ]
    assert [p for p, _ in stats.order(todo, T)] == ["h2", "h30", "old", "new3d"]


def test_snapshot_rows_and_ledger(tmp_path):
    led = tmp_path / "ledger.csv"
    led.write_text("logged_at,episode,postiz_post_ids\nx,2026-12-12-albacore,\"a1,a2\"\n")
    assert stats.episodes_from_ledger(led) == {"a1": "2026-12-12-albacore", "a2": "2026-12-12-albacore"}
    assert stats.episodes_from_ledger(tmp_path / "missing.csv") == {}
    rec = {"publishDate": iso(T - timedelta(hours=3)), "platform": "X", "episode": "2026-12-12-albacore", "views": 40,
           "metrics": {"Impressions": 40, "Likes": 2, "Replies": 1, "Retweets": 0, "Bookmarks": 3}}
    row = stats.snapshot_row("a1", rec, T)
    assert row["age_hours"] == 3.0 and row["likes"] == 2 and row["comments"] == 1 and row["shares"] == 0
    assert row["saves"] == 3 and row["reach"] == ""
    stats.append_snapshots(tmp_path, [row])
    stats.append_snapshots(tmp_path, [row])
    rows = list(csv.DictReader((tmp_path / "snapshots.csv").open()))
    assert len(rows) == 2 and rows[0]["episode"] == "2026-12-12-albacore" and rows[1]["views"] == "40"
