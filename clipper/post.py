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
            return self._check(self.s.post(f"{self.url}/upload", files={"file": (path.name, f, "video/mp4")}, timeout=600))

    def create(self, body: dict):
        return self._check(self.s.post(f"{self.url}/posts", json=body, timeout=60))


def next_slot(slots: list[str], tz: str, taken: set[str]) -> datetime:
    """First configured HH:MM slot in the future that isn't already used."""
    zone = ZoneInfo(tz)
    now = datetime.now(zone)
    for day in range(0, 60):
        d = (now + timedelta(days=day)).date()
        for s in sorted(slots):
            h, m = map(int, s.split(":"))
            t = datetime(d.year, d.month, d.day, h, m, tzinfo=zone)
            if t > now + timedelta(minutes=10) and t.isoformat() not in taken:
                return t
    raise RuntimeError("No free slot in the next 60 days")


def build_caption(title: str, posting: dict) -> str:
    parts = [title.strip()]
    if posting.get("disclosure"):
        parts.insert(0, posting["disclosure"])
    tags = " ".join(posting.get("hashtags", []))
    return " ".join(p for p in parts if p) + ("\n\n" + tags if tags else "")


def build_body(media: dict, caption: str, title: str, when: datetime, posting: dict) -> dict:
    """One request covers every platform for a clip (create-post is rate limited)."""
    posts = []
    for name, p in posting.get("platforms", {}).items():
        if not p.get("integration_id"):
            continue
        settings = dict(p.get("settings", {}))
        if settings.get("__type") == "youtube":
            settings["title"] = title[:100]
        text = caption
        if settings.get("__type") == "x" and len(text) > 280:
            # X (non-Premium) caps posts at 280 characters: keep the opening lines, then the first two hashtags.
            head, _, tags = text.partition("\n\n#")
            tag2 = " ".join(("#" + tags).split()[:2]) if tags else ""
            room = 280 - (len(tag2) + 2 if tag2 else 0)
            head = head if len(head) <= room else head[: room - 1].rsplit(" ", 1)[0] + "…"
            text = head + ("\n\n" + tag2 if tag2 else "")
        posts.append({
            "integration": {"id": p["integration_id"]},
            "value": [{"content": text, "image": [{"id": media["id"], "path": media["path"]}]}],
            "settings": settings,
        })
    if not posts:
        raise RuntimeError("No platform has an integration_id. Run `python -m clipper integrations` and fill config.yaml.")
    return {
        "type": posting.get("mode", "draft"),
        "date": when.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "shortLink": False,
        "tags": [],
        "posts": posts,
    }
