import csv
import json
from datetime import datetime, timedelta, timezone

from capmap import retention, stats

T = datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc)


class Resp:
    def __init__(self, data, code=200):
        self.data, self.status_code, self.text = data, code, json.dumps(data)

    def json(self):
        return self.data


class FakeSession:
    """Records every GET; subclasses answer them. Token refresh always succeeds."""
    def __init__(self, answers):
        self.gets = []

    def post(self, url, data=None, timeout=None):
        return Resp({"access_token": "tok"})


def test_ids_from_links():
    assert retention.youtube_id("https://www.youtube.com/shorts/AbC_dEf-123") == "AbC_dEf-123"
    assert retention.youtube_id("https://youtube.com/watch?v=AbC_dEf-123&t=3") == "AbC_dEf-123"
    assert retention.youtube_id("https://youtu.be/AbC_dEf-123") == "AbC_dEf-123"
    assert retention.youtube_id("https://tiktok.com/@x/video/1") == ""
    assert retention.instagram_code("https://www.instagram.com/reel/DQx1aB2cD3e/") == "DQx1aB2cD3e"
    assert retention.instagram_code("https://www.instagram.com/capitalmap/p/DQx1aB2cD3e/?igsh=1") == "DQx1aB2cD3e"


def test_curve_is_sampled_to_20_points():
    rows = [[i / 100, 1 - i / 200] for i in range(1, 101)]
    c = retention.sample_curve(rows)
    assert len(c) == 20 and c[0] == 0.975 and c[-1] == 0.5
    assert retention.sample_curve([]) == []


def test_youtube_read_skips_young_posts_and_reads_old_ones():
    basic = {"columnHeaders": [{"name": n} for n in ("views", "estimatedMinutesWatched", "averageViewDuration",
                                                       "averageViewPercentage")], "rows": [[900, 120.5, 14.2, 61.3]]}
    curve = {"rows": [[i / 100, 1.0 - i / 100] for i in range(1, 101)]}

    class S(FakeSession):
        def get(self, url, params=None, headers=None, timeout=None):
            self.gets.append((url, params))
            return Resp(curve if "dimensions" in params else basic)
    s = S({})
    yt = retention.YouTube("id", "secret", "refresh", session=s)
    young = {"platform": "YT", "url": "https://youtube.com/shorts/AbC_dEf-123",
             "publishDate": (T - timedelta(hours=10)).isoformat()}
    assert retention.read_for(young, T, yt, None) == {} and s.gets == []
    old = dict(young, publishDate=(T - timedelta(days=3)).isoformat())
    out = retention.read_for(old, T, yt, None)
    assert out["watch_avg_sec"] == 14.2 and out["watch_pct"] == 61.3 and out["watch_total_sec"] == 7230
    assert len(out["retention"]) == 20 and s.gets[0][1]["filters"] == "video==AbC_dEf-123"


def test_instagram_read_matches_link_and_converts_ms():
    class S(FakeSession):
        def get(self, url, params=None, headers=None, timeout=None):
            self.gets.append((url, params))
            if url.endswith("/media"):
                return Resp({"data": [{"id": "1789", "permalink": "https://www.instagram.com/reel/DQx1aB2cD3e/"}]})
            return Resp({"data": [{"name": "ig_reels_avg_watch_time", "values": [{"value": 6400}]},
                                  {"name": "ig_reels_video_view_total_time", "values": [{"value": 2_000_000}]},
                                  {"name": "reels_skip_rate", "total_value": {"value": 41.25}}]})
    s = S({})
    ig = retention.Instagram("tok", session=s)
    rec = {"platform": "IG", "url": "https://www.instagram.com/reel/DQx1aB2cD3e/", "publishDate": T.isoformat()}
    assert retention.read_for(rec, T, None, ig) == {"watch_avg_sec": 6.4, "watch_total_sec": 2000, "skip_rate": 41.2}
    assert s.gets[1][0].endswith("/1789/insights")
    assert retention.read_for(dict(rec, url="https://www.instagram.com/reel/other/"), T, None, ig) == {}
    assert len([g for g in s.gets if g[0].endswith("/media")]) == 1  # the media list is read once a run


def test_platforms_without_keys_are_skipped(monkeypatch):
    for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "IG_ACCESS_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    assert retention.YouTube.from_env() is None and retention.Instagram.from_env() is None
    rec = {"platform": "TT", "url": "x", "publishDate": T.isoformat()}
    assert retention.read_for(rec, T, None, None) == {}


def test_snapshot_rows_carry_retention_columns(tmp_path):
    rec = {"publishDate": (T - timedelta(days=3)).isoformat(), "platform": "YT", "views": 900,
           "metrics": {"Views": 900}, "retention": {"watch_avg_sec": 14.2, "retention": [0.9, 0.5]}}
    row = stats.snapshot_row("y1", rec, T)
    assert row["watch_avg_sec"] == 14.2 and row["retention"] == "[0.9, 0.5]" and row["skip_rate"] == ""
    (tmp_path / "snapshots.csv").write_text("checked_at,age_hours,episode,platform,post_id,published_at,views,likes,"
                                            "comments,shares,saves,reach,metrics,hook\nx,1,,IG,p,,5,,,,,,{},\n")
    stats.append_snapshots(tmp_path, [row])
    rows = list(csv.DictReader((tmp_path / "snapshots.csv").open()))
    assert len(rows) == 2 and rows[0]["watch_avg_sec"] == "" and rows[1]["watch_pct"] == ""
    assert rows[1]["watch_avg_sec"] == "14.2"
