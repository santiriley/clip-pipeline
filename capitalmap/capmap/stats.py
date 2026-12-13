"""Views per post across platforms, read from Postiz analytics, kept in stats/posts.json.

    python -m capmap.stats update STATE_DIR [--budget 16] [--ledger ledger.csv]   refresh the posts that are due
    python -m capmap.stats report STATE_DIR OUT.md                                 markdown table for the stats issue

Postiz's public API allows 30 requests an hour (shared with uploads and scheduling), so each run spends at most
--budget calls and refreshes posts by age: hourly for the first 48 hours, daily to day 8, then less often.
Every read is also appended to STATE_DIR/snapshots.csv (one row per post per read, with the post's age in hours),
the time series for forecasting a post's 7-day views from its first hours. Needs POSTIZ_API_KEY.
"""
import argparse
import csv
import html
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import retention
from .hooks import hook_of
from .growth import cta_of, daily_series, format_of_content, kind_of_content, script_variant_of, section, test_format_of

FIRST_DAY = "2026-12-04"  # first Capital Map posts
PLATFORMS = {"youtube": "YT", "instagram": "IG", "instagram-standalone": "IG", "tiktok": "TT", "tiktok-business": "TT", "x": "X",
             "facebook": "FB", "linkedin-page": "LI", "threads": "TH"}
ORDER = ["YT", "IG", "TT", "X", "FB", "LI", "TH"]
VIEW_LABELS = ("views", "video views", "plays", "impressions", "reach")  # first match wins


def clean_title(content: str) -> str:
    """First line of a caption, without HTML or the trailing 'Source: ...'."""
    text = html.unescape(re.sub(r"</p>|<br\s*/?>", "\n", content or ""))
    text = re.sub(r"<[^>]+>", "", text)
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return re.split(r"\s+Source:", first)[0][:90]


def now() -> datetime:
    return datetime.now(timezone.utc)


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class Api:
    def __init__(self):
        key = os.getenv("POSTIZ_API_KEY", "")
        if not key:
            sys.exit("POSTIZ_API_KEY is empty")
        self.url = os.getenv("POSTIZ_API_URL", "https://api.postiz.com/public/v1").rstrip("/")
        self.s = requests.Session()
        self.s.headers["Authorization"] = key
        self.calls = 0

    def get(self, path: str, **params):
        self.calls += 1
        r = self.s.get(f"{self.url}{path}", params=params, timeout=60)
        if r.status_code == 429:
            raise RateLimited(r.text[:200])
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
        return r.json()


class RateLimited(Exception):
    pass


def load(state: Path) -> dict:
    f = state / "posts.json"
    return json.loads(f.read_text()) if f.exists() else {}


def save(state: Path, posts: dict) -> None:
    state.mkdir(parents=True, exist_ok=True)
    (state / "posts.json").write_text(json.dumps(posts, indent=1, sort_keys=True))


def views_of(metrics: list) -> tuple[int | None, dict]:
    """(views, {label: latest value}) from a Postiz analytics answer."""
    flat = {}
    for m in metrics or []:
        label = str(m.get("label", "")).strip()
        if not label:
            continue
        val = m.get("total")
        if val is None:
            pts = [p for p in m.get("data") or [] if p.get("total") not in (None, "")]
            if not pts:
                continue
            nums = [float(p["total"]) for p in pts]
            # a cumulative series only grows; a daily series goes up and down, so add it up
            val = nums[-1] if m.get("aggregation") in ("latest",) or nums == sorted(nums) else sum(nums)
            if m.get("aggregation") == "sum":
                val = sum(nums)
        try:
            flat[label] = int(float(val))
        except (TypeError, ValueError):
            continue
    low = {k.lower(): v for k, v in flat.items()}
    for want in VIEW_LABELS:
        if want in low:
            return low[want], flat
    for k, v in low.items():
        if "view" in k or "play" in k or "impression" in k:
            return v, flat
    return None, flat


HOURLY = timedelta(hours=48)  # read every hour while a post is this young
SNAP_COLS = ["checked_at", "age_hours", "episode", "platform", "post_id", "published_at", "views", "likes",
             "comments", "shares", "saves", "reach", "metrics", "hook"] + retention.COLS


def due(p: dict, t: datetime) -> bool:
    if not p.get("checked"):
        return True
    age = t - _dt(p["publishDate"])
    since = t - _dt(p["checked"])
    if age < HOURLY:
        return since > timedelta(minutes=45)
    if age < timedelta(days=8):
        return since > timedelta(hours=20)
    if age < timedelta(days=14):
        return since > timedelta(hours=68)
    if age < timedelta(days=90):
        return since > timedelta(days=7)
    return False


def episodes_from_ledger(path: Path | None) -> dict:
    """Postiz post id -> episode (draft id) from the pipeline's ledger.csv, so a story's platform copies line up."""
    if not path or not path.exists():
        return {}
    out = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            for pid in (row.get("postiz_post_ids") or "").split(","):
                if pid.strip():
                    out[pid.strip()] = row.get("episode", "")
    return out


def hooks_from_ledger(path: Path | None) -> dict:
    """Postiz post id -> 'b:cause' for posts that were part of a hook test (ledger column hook_variants)."""
    if not path or not path.exists():
        return {}
    out = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            try:
                hv = json.loads(row.get("hook_variants") or "{}")
            except ValueError:
                continue
            for vid, v in hv.items():
                for pid in v.get("post_ids", []):
                    out[str(pid)] = f"{vid}:{v.get('angle', '')}"
    return out


def snapshot_row(pid: str, rec: dict, t: datetime) -> dict:
    m = rec.get("metrics") or {}

    def pick(*names):
        return next((m[n] for n in names if m.get(n) is not None), "")
    return {
        "checked_at": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "age_hours": round((t - _dt(rec["publishDate"])).total_seconds() / 3600, 2),
        "episode": rec.get("episode", ""),
        "platform": rec.get("platform", ""),
        "post_id": pid,
        "published_at": rec.get("publishDate", ""),
        "views": "" if rec.get("views") is None else rec["views"],
        "likes": pick("Likes", "Reactions"),
        "comments": pick("Comments", "Replies"),
        "shares": pick("Shares", "Retweets"),
        "saves": pick("Saves", "Bookmarks"),
        "reach": pick("Reach"),
        "metrics": json.dumps(m, sort_keys=True),
        "hook": rec.get("hook", ""),
        **retention.cells(rec),
    }


def append_snapshots(state: Path, rows: list[dict]) -> None:
    if not rows:
        return
    state.mkdir(parents=True, exist_ok=True)
    f = state / "snapshots.csv"
    new = not f.exists()
    if not new:
        with f.open(newline="") as fh:
            old = list(csv.DictReader(fh))
            head = list(old[0].keys()) if old else SNAP_COLS
        if head != SNAP_COLS:  # an older log without the newest columns: rewrite it once, old rows keep blanks
            with f.open("w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=SNAP_COLS, extrasaction="ignore")
                w.writeheader()
                w.writerows(old)
    with f.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SNAP_COLS)
        if new:
            w.writeheader()
        w.writerows(rows)


def order(todo: list, t: datetime) -> list:
    """Posts still in their hourly window first (youngest first), then never-read, then longest since read."""
    def key(x):
        r = x[1]
        young = t - _dt(r["publishDate"]) < HOURLY
        return (not young, -_dt(r["publishDate"]).timestamp() if young else 0, bool(r.get("checked")),
                r.get("checked", ""), r["publishDate"])
    return sorted(todo, key=key)


def update(state: Path, budget: int, log=print, ledger: Path | None = None) -> None:
    api, posts, t = Api(), load(state), now()
    yt, ig = retention.YouTube.from_env(), retention.Instagram.from_env()
    episodes, hooks = episodes_from_ledger(ledger), hooks_from_ledger(ledger)
    listed = api.get("/posts", startDate=f"{FIRST_DAY}T00:00:00.000Z",
                     endDate=(t + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"))
    for p in listed.get("posts", listed if isinstance(listed, list) else []):
        integ = p.get("integration") or {}
        rec = posts.setdefault(p["id"], {})
        rec.update({
            "platform": PLATFORMS.get(integ.get("providerIdentifier", ""), integ.get("providerIdentifier", "?")),
            "publishDate": p.get("publishDate"),
            "state": p.get("state"),
            "url": p.get("releaseURL") or rec.get("url", ""),
            "title": clean_title(p.get("content", "")) or rec.get("title", ""),
            "kind": kind_of_content(p.get("content", "")),
            "format": format_of_content(p.get("content", "")) or rec.get("format", ""),
            "cta": cta_of(html.unescape(re.sub(r"<[^>]+>", " ", p.get("content", "")))),
            "script_variant": script_variant_of(p.get("content") or ""),
            "test_format": test_format_of(p.get("content") or ""),
            "hook": hooks.get(p["id"]) or hook_of(p.get("content") or ""),
            "deleted": False,
        })
        if episodes.get(p["id"]):
            rec["episode"] = episodes[p["id"]]
    seen = {p["id"] for p in listed.get("posts", [])} if isinstance(listed, dict) else set()
    for pid, rec in posts.items():
        if seen and pid not in seen and rec.get("publishDate", "") >= FIRST_DAY:
            rec["deleted"] = True
    todo = [(pid, r) for pid, r in posts.items()
            if r.get("state") == "PUBLISHED" and not r.get("deleted") and _dt(r["publishDate"]) < t and due(r, t)]
    todo = order(todo, t)
    reads = max(0, budget - api.calls)
    log(f"{len(listed.get('posts', []))} posts in Postiz, {len(todo)} due, {reads} reads allowed (budget {budget} calls)")
    shown, snaps = set(), []
    for pid, rec in todo[:reads]:
        days = max(7, min(90, (t - _dt(rec["publishDate"])).days + 2))
        try:
            raw = api.get(f"/analytics/post/{pid}", date=str(days))
        except RateLimited as e:
            log(f"rate limited, stopping: {e}")
            break
        except Exception as e:
            rec["error"], rec["checked"] = str(e)[:200], t.isoformat()
            log(f"  {rec['platform']} {rec['title'][:40]}: {e}")
            continue
        v, flat = views_of(raw if isinstance(raw, list) else raw.get("data", []))
        rec.update({"views": v, "metrics": flat, "checked": t.isoformat(), "error": ""})
        if v is not None:
            rec.setdefault("history", {})[t.strftime("%Y-%m-%d")] = v
        if rec["platform"] in ("YT", "IG"):  # watch time and retention, straight from the platform (no Postiz calls)
            try:
                rec["retention"] = retention.read_for(rec, t, yt, ig)
            except Exception as e:
                rec["retention"] = {}
                log(f"  retention {rec['platform']} {rec['title'][:40]}: {e}")
        if flat:
            snaps.append(snapshot_row(pid, rec, t))
        if os.getenv("STATS_DEBUG") and rec["platform"] not in shown:
            shown.add(rec["platform"])
            log(f"  raw {rec['platform']}: {json.dumps(raw)[:600]}")
        log(f"  {rec['platform']} {rec['title'][:40]}: views={v} {flat}")
        time.sleep(1)
    save(state, posts)
    append_snapshots(state, snaps)
    log(f"{len(snaps)} snapshots logged, {api.calls} Postiz calls, "
        f"retention: YouTube {'off' if not yt else str(yt.calls) + ' calls'}, "
        f"Instagram {'off' if not ig else str(ig.calls) + ' calls'}")
    try:  # channel totals (YT watch time, followers): once a day, 1 + one call per channel, only if the budget allows
        if budget - api.calls >= 7:
            channels(api, state, t, log)
    except RateLimited as e:
        log(f"channel analytics rate limited: {e}")
    except Exception as e:
        log(f"channel analytics failed: {e}")


def channels(api, state: Path, t: datetime, log=print) -> None:
    f = state / "channels.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    if old.get("checked") and t - _dt(old["checked"]) < timedelta(hours=20):
        return
    out = {"checked": t.isoformat(), "channels": {}}
    for i in api.get("/integrations"):
        plat = PLATFORMS.get(i.get("providerIdentifier", i.get("identifier", "")), "")
        if not plat or i.get("disabled"):
            continue
        raw = api.get(f"/analytics/{i['id']}", date="30")
        out["channels"][plat] = daily_series(raw if isinstance(raw, list) else raw.get("data", raw.get("analytics", [])))
        time.sleep(1)
    f.write_text(json.dumps(out, indent=1, sort_keys=True))
    log(f"channel analytics: {', '.join(out['channels'])}")


def sends_per_1k(g: list[dict]) -> float | None:
    """Shares (IG sends, TikTok shares) per 1,000 reached: the virality signal, since Instagram widens a Reel's test
    pool on sends. Reach where the platform gives it, else views; only platforms that report shares count."""
    shares = reached = 0
    for p in g:
        m = p.get("metrics") or {}
        sh = m.get("Shares")
        base = m.get("Reach") or p.get("views") or m.get("Views")
        if sh is None or not base:
            continue
        shares += sh
        reached += base
    return round(1000 * shares / reached, 1) if reached else None


def _fmt(n) -> str:
    if n is None:
        return "–"
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{n:,}"


def hook_table(posts: list[dict]) -> list[str]:
    """Median views by hook angle and platform, for posts tagged by the hook test. Empty until one has run."""
    from statistics import median
    cells = defaultdict(list)
    for p in posts:
        if p.get("hook") and p.get("views") is not None:
            cells[(p["hook"].split(":")[-1] or "?", p["platform"])].append(p["views"])
    if not cells:
        return []
    angles = sorted({a for a, _ in cells})
    plats = [c for c in ORDER if any(pl == c for _, pl in cells)]
    out = ["", "**Hook test:** median views per post by hook angle (posts in brackets). Platforms differ, so compare "
           "angles within a column.", "", "| Angle | " + " | ".join(plats) + " |", "|---|" + "---|" * len(plats)]
    for a in angles:
        out.append(f"| {a} | " + " | ".join(
            f"{_fmt(round(median(cells[(a, pl)])))} ({len(cells[(a, pl)])})" if cells.get((a, pl)) else " "
            for pl in plats) + " |")
    return out


def report(state: Path, out: Path, tz: str = "America/Costa_Rica") -> None:
    from zoneinfo import ZoneInfo
    posts = [p for p in load(state).values() if p.get("state") == "PUBLISHED" and not p.get("deleted")]
    zone = ZoneInfo(tz)
    groups = defaultdict(list)
    for p in posts:
        # Postiz gives each channel's copy its own group, so one video = same minute + same first line
        key = f"{p['publishDate'][:16]}|{p.get('title', '')[:40]}"
        groups[key].append(p)
    rows, by_platform = [], defaultdict(int)
    for g in groups.values():
        first = min(g, key=lambda p: p["publishDate"])
        cells = {p["platform"]: p.get("views") for p in g}
        read = [v for v in cells.values() if v is not None]
        total = sum(read) if read else None
        for k, v in cells.items():
            by_platform[k] += v or 0
        if any(p.get("state") == "PUBLISHED" for p in g):
            rows.append((first["publishDate"], first.get("title", ""), cells, total, g))
    rows.sort(key=lambda r: r[0], reverse=True)
    cols = [c for c in ORDER if any(c in r[2] for r in rows)]
    stamp = now().astimezone(zone).strftime("%b %d, %I:%M %p")
    lines = [f"Views per post, from Postiz analytics. Updated {stamp} Costa Rica time. Newest first; – = not read yet "
             "or the platform gave no view count. Sends/1k = shares per 1,000 reached (IG + TikTok), the number that "
             "makes a Reel spread: above ~20 is strong.", "",
             f"**All posts:** {_fmt(sum(by_platform.values()))} views · " +
             " · ".join(f"{c} {_fmt(by_platform[c])}" for c in cols), "",
             "| Date | Post | " + " | ".join(cols) + " | Total | Sends/1k |",
             "|---|---|" + "---|" * len(cols) + "---|---|"]
    for when, title, cells, total, g in rows:
        d = _dt(when).astimezone(zone).strftime("%b %d")
        url = next((p["url"] for p in g if p["platform"] == "YT" and p.get("url")), "") or \
            next((p["url"] for p in g if p.get("url")), "")
        name = title.replace("|", "/")[:48] + ("" if {"YT", "TT"} & set(cells) else " (slides)")
        name = f"[{name}]({url})" if url else name
        lines.append(f"| {d} | {name} | " + " | ".join(_fmt(cells.get(c)) if c in cells else " " for c in cols)
                     + f" | **{_fmt(total)}** | {sends_per_1k(g) if sends_per_1k(g) is not None else '–'} |")
    lines += hook_table(posts)
    errs = [p for p in posts if p.get("error")]
    if errs:
        lines += ["", f"<details><summary>{len(errs)} posts Postiz couldn't read</summary>", ""]
        lines += [f"- {p['platform']} {p.get('title', '')[:50]}: {p['error'][:120]}" for p in errs[:30]]
        lines += ["", "</details>"]
    lines += ["", "Posted by hand outside Postiz (the first Narrative and Riverlane videos, some early IG posts) "
              "can't be tracked here."]
    ch = state / "channels.json"
    lines = section(posts, tz, channels=json.loads(ch.read_text()).get("channels") if ch.exists() else None) + lines
    out.write_text("\n".join(lines) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("update")
    u.add_argument("state")
    u.add_argument("--budget", type=int, default=16, help="max Postiz calls this run, the posts list included")
    u.add_argument("--ledger", default="", help="ledger.csv from capmap-data, to tag rows with their episode")
    r = sub.add_parser("report")
    r.add_argument("state")
    r.add_argument("out")
    a = ap.parse_args()
    if a.cmd == "update":
        update(Path(a.state), a.budget, ledger=Path(a.ledger) if a.ledger else None)
    else:
        report(Path(a.state), Path(a.out))


if __name__ == "__main__":
    main()
