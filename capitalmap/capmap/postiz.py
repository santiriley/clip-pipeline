"""Minimal Postiz Public API client. Spec: https://docs.postiz.com/public-api/openapi.json"""
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests


class Postiz:
    def __init__(self, api_url: str, api_key: str):
        if not api_key:
            raise RuntimeError("POSTIZ_API_KEY is empty. Get it from Postiz > Settings > Public API and put it in .env")
        self.url = api_url
        self.s = requests.Session()
        self.s.headers["Authorization"] = api_key  # raw key, no "Bearer"

    def _check(self, r):
        if r.status_code >= 400:
            raise RuntimeError(f"Postiz {r.request.method} {r.url} -> {r.status_code}: {r.text[:500]}")
        return r.json()

    def integrations(self):
        return self._check(self.s.get(f"{self.url}/integrations", timeout=30))

    def upload(self, path: Path) -> dict:
        with open(path, "rb") as f:
            mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(path.suffix.lower(), "video/mp4")
            return self._check(self.s.post(f"{self.url}/upload", files={"file": (path.name, f, mime)}, timeout=600))

    def delete(self, post_id: str):
        """Delete a scheduled post (Postiz removes its whole group: every channel of that upload)."""
        r = self.s.delete(f"{self.url}/posts/{post_id}", timeout=30)
        if r.status_code >= 400 and r.status_code != 404:
            raise RuntimeError(f"Postiz DELETE {post_id} -> {r.status_code}: {r.text[:300]}")

    def create(self, body: dict):
        return self._check(self.s.post(f"{self.url}/posts", json=body, timeout=60))

    def get_post(self, post_id: str):
        r = self.s.get(f"{self.url}/posts/{post_id}", timeout=30)
        return None if r.status_code >= 400 else r.json()

    def list_posts(self, start: datetime, end: datetime) -> list[dict]:
        fmt = "%Y-%m-%dT%H:%M:%S.000Z"
        res = self._check(self.s.get(f"{self.url}/posts", timeout=60, params={
            "startDate": start.astimezone(ZoneInfo("UTC")).strftime(fmt),
            "endDate": end.astimezone(ZoneInfo("UTC")).strftime(fmt)}))
        return res.get("posts", res) if isinstance(res, dict) else res


def rotate(seq: list, k: int) -> list:
    """seq started at position k (wrapping): the posting-time test walks its candidate times this way."""
    seq = list(seq)
    if not seq:
        return seq
    k %= len(seq)
    return seq[k:] + seq[:k]


def next_slot(slots: list[str], tz: str, taken: set[str], rotation: int | None = None,
              now: datetime | None = None, per_day: int | None = None, day_counts: dict | None = None,
              min_gap_minutes: int = 0, post_days: list[str] | None = None) -> datetime:
    """First configured HH:MM slot in the future that isn't already used.

    rotation=None keeps the old order (earliest free slot of the day). With a number (the posting-time test), each
    day's slots are tried starting from position `rotation`, so consecutive videos land on different times of day
    while still going out the same day when one of the rotated times is still ahead.

    per_day caps videos of this kind per local day (day_counts: {date: already scheduled}); min_gap_minutes keeps
    every post at least that far from any taken one (deals, the YC explainer and the reel never stack up)."""
    zone = ZoneInfo(tz)
    now = now.astimezone(zone) if now else datetime.now(zone)
    order = sorted(slots) if rotation is None else rotate(sorted(slots), rotation)
    taken_at = _instants(taken)
    gap = timedelta(minutes=min_gap_minutes or 0)
    counts = dict(day_counts or {})
    for day in range(0, 60):
        d = (now + timedelta(days=day)).date()
        if per_day is not None and counts.get(d, 0) >= per_day:
            continue
        if post_days and d.strftime("%a") not in post_days:  # Jan 2027 rhythm: Tue, Wed, Fri, Sun only
            continue
        for s in order:
            h, m = map(int, s.split(":"))
            t = datetime(d.year, d.month, d.day, h, m, tzinfo=zone)
            if t <= now + timedelta(minutes=10) or t.isoformat() in taken or t in taken_at:
                continue
            if gap and any(abs(t - x) < gap for x in taken_at):
                continue
            return t
    raise RuntimeError("No free slot in the next 60 days")


def _instants(taken: set[str]) -> set[datetime]:
    out = set()
    for x in taken:
        try:
            out.add(datetime.fromisoformat(x))
        except (TypeError, ValueError):
            continue
    return out


def platform_times(base: datetime, names: list[str], lists: dict[str, list[str]], tz: str, rotation: int,
                   taken: dict[str, set[str]] | None = None, now: datetime | None = None) -> dict[str, datetime]:
    """When each platform posts. Platforms without their own list in `lists` post at `base`. A platform with a list
    posts on base's local date (or the next days if all are past) at its rotated time, so the test can try a
    different hour per platform. Every distinct time costs one Postiz create call (30 calls an hour, shared)."""
    zone = ZoneInfo(tz)
    now = now.astimezone(zone) if now else datetime.now(zone)
    taken = taken or {}
    out = {}
    for name in names:
        cands = lists.get(name) or []
        if not cands:
            out[name] = base
            continue
        out[name] = next_slot(cands, tz, taken.get(name, set()), rotation,
                              now=max(now, datetime.combine(base.astimezone(zone).date(), datetime.min.time(), zone)))
    return out


def group_times(times: dict[str, datetime]) -> list[tuple[datetime, set[str]]]:
    """{platform: time} -> [(time, {platforms})], earliest first: one Postiz request per distinct time."""
    g: dict[datetime, set[str]] = {}
    for name, t in times.items():
        g.setdefault(t, set()).add(name)
    return sorted(g.items(), key=lambda x: x[0])


def build_caption(title: str, posting: dict) -> str:
    parts = [title.strip()]
    if posting.get("disclosure"):
        parts.insert(0, posting["disclosure"])
    tags = " ".join(posting.get("hashtags", []))
    return " ".join(p for p in parts if p) + ("\n\n" + tags if tags else "")


IMAGE_PLATFORMS = {"instagram", "facebook", "x", "linkedin", "linkedin-page", "threads"}


def build_body(media: dict | list[dict], caption: str, title: str, when: datetime, posting: dict,
               only: set[str] | None = None, names: set[str] | None = None,
               captions: dict[str, str] | None = None, comments: dict[str, str] | None = None,
               settings_extra: dict[str, dict] | None = None) -> dict:
    """One request covers every platform for a clip (create-post is rate limited). media can be a list (a carousel);
    `only` limits it to platforms by settings __type (e.g. IMAGE_PLATFORMS for slides); `names` limits it to
    platforms by their config name (the posting-time test sends platforms with different times separately);
    `captions` gives a platform (by config name) its own text, still in the same request; `comments` adds the
    account's own first comment under the post on those platforms (Postiz posts it right after the post);
    `settings_extra` adds provider settings per platform name (an Instagram trial reel)."""
    media = media if isinstance(media, list) else [media]
    posts = []
    for name, p in posting.get("platforms", {}).items():
        if not p.get("integration_id"):
            continue
        if only and p.get("settings", {}).get("__type", name) not in only:
            continue
        if names is not None and name not in names:
            continue
        settings = {**p.get("settings", {}), **(settings_extra or {}).get(name, {})}
        if settings.get("__type") == "youtube":
            settings["title"] = title[:100]
        text = (captions or {}).get(name, caption)
        if settings.get("__type") == "x" and len(text) > 280:
            # X (non-Premium) caps posts at 280 characters: keep the opening lines, then the first two hashtags.
            head, _, tags = text.partition("\n\n#")
            tag2 = " ".join(("#" + tags).split()[:2]) if tags else ""
            room = 280 - (len(tag2) + 2 if tag2 else 0)
            head = head if len(head) <= room else head[: room - 1].rsplit(" ", 1)[0] + "…"
            text = head + ("\n\n" + tag2 if tag2 else "")
        value = [{"content": text, "image": [{"id": m["id"], "path": m["path"]} for m in media[:4 if settings.get("__type") == "x" else 10]]}]
        if (comments or {}).get(name):
            value.append({"content": comments[name][:280 if settings.get("__type") == "x" else 2000], "image": []})
        posts.append({
            "integration": {"id": p["integration_id"]},
            "value": value,
            "settings": settings,
        })
    if not posts:
        raise RuntimeError("No platform has an integration_id. Run `python -m capmap integrations` and fill config.yaml.")
    return {
        "type": posting.get("mode", "draft"),
        "date": when.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "shortLink": False,
        "tags": [],
        "posts": posts,
    }
