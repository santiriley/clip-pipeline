"""Watch time and retention per post, read straight from YouTube and Instagram (Postiz gives views only).

Postiz stays the source of every post and its views; this only adds columns to the same snapshot rows, and it never
spends Postiz calls. Each platform is optional: with its keys missing it is skipped and the columns stay blank.

YouTube (YouTube Analytics API, scope https://www.googleapis.com/auth/yt-analytics.readonly), env:
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   an OAuth client and a refresh token for the channel's account
  Gives average view duration, average % watched, total watch time, and the retention curve (audienceWatchRatio,
  sampled to 20 points). YouTube's data runs 2 to 3 days behind, so posts younger than YT_MIN_AGE_HOURS are skipped.

Instagram (Instagram API media insights), env:
  IG_ACCESS_TOKEN   a token with instagram_business_basic + instagram_business_manage_insights (Instagram Login)
                    or instagram_basic + instagram_manage_insights (Facebook Login; then set IG_GRAPH_HOST)
  IG_GRAPH_HOST     graph.instagram.com (default, Instagram Login) or graph.facebook.com (Facebook Login)
  IG_USER_ID        the Instagram professional account id; default "me" (Instagram Login only)
  IG_API_VERSION    default v27.0
  Gives average watch time, total watch time and the 3-second skip rate for Reels. Instagram has no retention curve.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

import requests

YT_MIN_AGE_HOURS = 48
CURVE_POINTS = 20
COLS = ["watch_avg_sec", "watch_pct", "watch_total_sec", "skip_rate", "retention"]


def youtube_id(url: str) -> str:
    m = re.search(r"(?:youtube\.com/(?:shorts/|watch\?(?:.*&)?v=|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else ""


def instagram_code(url: str) -> str:
    m = re.search(r"instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:reels?|p|tv)/([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else ""


def sample_curve(rows: list, points: int = CURVE_POINTS) -> list[float]:
    """[[elapsedRatio, watchRatio], ...] (up to 100 rows) -> watch ratio at 5%, 10%, ... 100% of the video."""
    pts = sorted((float(r[0]), float(r[1])) for r in rows or [] if len(r) >= 2 and r[1] is not None)
    if not pts:
        return []
    out = []
    for i in range(1, points + 1):
        x = i / points
        best = min(pts, key=lambda p: abs(p[0] - x))
        out.append(round(best[1], 3))
    return out


class YouTube:
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    REPORTS = "https://youtubeanalytics.googleapis.com/v2/reports"

    def __init__(self, client_id: str, client_secret: str, refresh_token: str, session=None):
        self.cid, self.secret, self.refresh = client_id, client_secret, refresh_token
        self.s = session or requests.Session()
        self.token = ""
        self.calls = 0

    @classmethod
    def from_env(cls):
        k = [os.getenv(n, "") for n in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")]
        return cls(*k) if all(k) else None

    def _auth(self):
        if self.token:
            return
        r = self.s.post(self.TOKEN_URL, data={"client_id": self.cid, "client_secret": self.secret,
                                              "refresh_token": self.refresh, "grant_type": "refresh_token"}, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(f"YouTube token refresh -> {r.status_code}: {r.text[:200]}")
        self.token = r.json()["access_token"]

    def _report(self, **params) -> dict:
        self._auth()
        self.calls += 1
        r = self.s.get(self.REPORTS, params={"ids": "channel==MINE", **params},
                       headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(f"YouTube Analytics -> {r.status_code}: {r.text[:200]}")
        return r.json()

    def read(self, video_id: str, published: datetime, t: datetime) -> dict:
        start = published.astimezone(timezone.utc).strftime("%Y-%m-%d")
        end = t.astimezone(timezone.utc).strftime("%Y-%m-%d")
        out = {}
        basic = self._report(startDate=start, endDate=end, filters=f"video=={video_id}",
                             metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage")
        heads = [h["name"] for h in basic.get("columnHeaders", [])]
        row = (basic.get("rows") or [[]])[0]
        vals = dict(zip(heads, row))
        if vals.get("averageViewDuration") is not None:
            out["watch_avg_sec"] = round(float(vals["averageViewDuration"]), 1)
        if vals.get("averageViewPercentage") is not None:
            out["watch_pct"] = round(float(vals["averageViewPercentage"]), 1)
        if vals.get("estimatedMinutesWatched") is not None:
            out["watch_total_sec"] = round(float(vals["estimatedMinutesWatched"]) * 60)
        curve = self._report(startDate=start, endDate=end, filters=f"video=={video_id}",
                             dimensions="elapsedVideoTimeRatio", metrics="audienceWatchRatio")
        c = sample_curve(curve.get("rows") or [])
        if c:
            out["retention"] = c
        return out


class Instagram:
    def __init__(self, token: str, host: str = "graph.instagram.com", user_id: str = "me", version: str = "v27.0",
                 session=None):
        self.token, self.user = token, user_id
        self.base = f"https://{host}/{version}"
        self.s = session or requests.Session()
        self.ids: dict[str, str] | None = None
        self.calls = 0

    @classmethod
    def from_env(cls):
        tok = os.getenv("IG_ACCESS_TOKEN", "")
        if not tok:
            return None
        return cls(tok, os.getenv("IG_GRAPH_HOST", "graph.instagram.com"), os.getenv("IG_USER_ID", "me"),
                   os.getenv("IG_API_VERSION", "v27.0"))

    def _get(self, path: str, **params) -> dict:
        self.calls += 1
        r = self.s.get(f"{self.base}/{path}", params={**params, "access_token": self.token}, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(f"Instagram {path.split('/')[-1]} -> {r.status_code}: {r.text[:200]}")
        return r.json()

    def media_id(self, code: str) -> str:
        """Shortcode (from the post's link) -> media id, from the account's latest 100 posts, read once a run."""
        if self.ids is None:
            self.ids = {}
            data = self._get(f"{self.user}/media", fields="id,permalink", limit=100)
            for m in data.get("data", []):
                c = instagram_code(m.get("permalink", ""))
                if c:
                    self.ids[c] = m["id"]
        return self.ids.get(code, "")

    def read(self, media_id: str) -> dict:
        data = self._get(f"{media_id}/insights",
                         metric="ig_reels_avg_watch_time,ig_reels_video_view_total_time,reels_skip_rate")
        vals = {}
        for m in data.get("data", []):
            v = (m.get("values") or [{}])[0].get("value")
            if v is None:
                v = (m.get("total_value") or {}).get("value")
            vals[m.get("name")] = v
        out = {}
        if vals.get("ig_reels_avg_watch_time") is not None:
            out["watch_avg_sec"] = round(float(vals["ig_reels_avg_watch_time"]) / 1000, 1)
        if vals.get("ig_reels_video_view_total_time") is not None:
            out["watch_total_sec"] = round(float(vals["ig_reels_video_view_total_time"]) / 1000)
        if vals.get("reels_skip_rate") is not None:
            out["skip_rate"] = round(float(vals["reels_skip_rate"]), 1)
        return out


def read_for(rec: dict, t: datetime, yt: "YouTube | None", ig: "Instagram | None") -> dict:
    """Retention fields for one post record (platform, url, publishDate), or {} when its platform isn't set up."""
    plat, url = rec.get("platform"), rec.get("url", "")
    published = datetime.fromisoformat(rec["publishDate"].replace("Z", "+00:00"))
    if plat == "YT" and yt:
        vid = youtube_id(url)
        if vid and t - published >= timedelta(hours=YT_MIN_AGE_HOURS):
            return yt.read(vid, published, t)
    if plat == "IG" and ig:
        code = instagram_code(url)
        mid = ig.media_id(code) if code else ""
        if mid:
            return ig.read(mid)
    return {}


def cells(rec: dict) -> dict:
    """The snapshot columns for a record's latest retention read (blank where the platform gives nothing)."""
    r = rec.get("retention") or {}
    out = {c: r.get(c, "") for c in COLS}
    if isinstance(out["retention"], list):
        out["retention"] = json.dumps(out["retention"])
    return out
