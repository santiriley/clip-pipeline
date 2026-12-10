"""Weekly views vs target, by platform, plus what to learn from the posts (hour, weekday, kind, CTA, best/worst).

Pure functions over stats/posts.json records (no network); stats.report() appends this to the stats issue.
Only the standard library: the stats job installs nothing but requests.
"""
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent.parent  # capitalmap/
PLATS = ["TT", "IG", "YT", "FB", "X"]
VIDEO_PLATS = {"TT", "YT"}  # a group without these is a carousel / slides post


def format_of_content(content: str) -> str:
    """investor-map when the caption is a 'Who writes the first checks' post, else ''."""
    if "who writes the first checks" in (content or "").lower():
        return "investor-map"
    return ""


def kind_of_content(content: str) -> str:
    """deal / yc / roundup / investor-map from a caption (the first lines are enough)."""
    c = (content or "").lower()
    if format_of_content(c) == "investor-map":
        return "investor-map"
    if re.search(r"last 24 hours|last 7 days|in \d+ seconds|the rounds behind it", c):
        return "roundup"
    if "source: y combinator" in c or "explaining this yc" in c:
        return "yc"
    return "deal"


def load_targets(path: Path | None = None) -> dict:
    p = path or HERE / "growth-targets.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _dt(s: str) -> datetime:
    from datetime import timezone
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)  # Postiz dates are UTC


# The share/save lines capmap/captions.py rotates (keep in sync): which one a caption carries, for the CTA table.
CTA_MARKERS = ["Send this to a founder who is raising", "Save this for the next round you watch",
               "Send this to someone who follows the checks", "Save this. The last line answers the first",
               "Send this to a founder in the same sector"]

_VARIANT = re.compile(r"variant:\s*(story-shape|control)\b", re.I)
_FORMAT = re.compile(r"format:\s*([a-z0-9-]+)", re.I)


def cta_of(content: str) -> str:
    for i, m in enumerate(CTA_MARKERS):
        if m.lower() in (content or "").lower():
            return f"{i}: {m}"
    return ""


def script_variant_of(content: str) -> str:
    m = _VARIANT.search(content or "")
    return m.group(1).lower() if m else ""


def test_format_of(content: str) -> str:
    """Explicit Format: tag, else the investor-map caption marker."""
    m = _FORMAT.search(content or "")
    if m:
        return m.group(1).lower()
    return format_of_content(content)


def median(nums: list[float]) -> float:
    s = sorted(nums)
    n = len(s)
    if not n:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (float(s[mid - 1]) + float(s[mid])) / 2.0


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def videos(posts: list[dict], zone: ZoneInfo) -> list[dict]:
    """One row per video (Postiz gives each channel its own post: same minute + same first line)."""
    groups = defaultdict(list)
    for p in posts:
        groups[f"{p['publishDate'][:16]}|{p.get('title', '')[:40]}"].append(p)
    out = []
    for g in groups.values():
        first = min(g, key=lambda p: p["publishDate"])
        plats = {p["platform"] for p in g}
        kind = first.get("kind") or "deal"
        if not plats & VIDEO_PLATS:
            kind = "slides"
        elif plats == {"YT"}:
            kind = "longform"
        views = {p["platform"]: p.get("views") or 0 for p in g}
        m = defaultdict(int)
        for p in g:
            for k, v in (p.get("metrics") or {}).items():
                m[k.lower()] += v if isinstance(v, int) else 0
        local = _dt(first["publishDate"]).astimezone(zone)
        out.append({"when": local, "title": first.get("title", ""), "kind": kind, "views": views,
                    "total": sum(views.values()), "comments": m["comments"] + m["replies"],
                    "likes": m["likes"] + m["reactions"], "shares": m["shares"] + m["retweets"] + m["reposts"],
                    "saves": m["saves"] + m["bookmarks"], "cta": first.get("cta", ""),
                    "script_variant": first.get("script_variant") or "",
                    "test_format": first.get("test_format") or ""})
    return sorted(out, key=lambda v: v["when"])


def weekly(vids: list[dict], today: date, weeks: int = 4) -> list[dict]:
    """Last `weeks` Monday-weeks (the current one included): views per platform of the posts published that week."""
    cur = week_start(today)
    rows = []
    for i in range(weeks - 1, -1, -1):
        ws = cur - timedelta(weeks=i)
        we = ws + timedelta(days=7)
        vs = [v for v in vids if ws <= v["when"].date() < we]
        per = {p: sum(v["views"].get(p, 0) for v in vs) for p in PLATS}
        rows.append({"week_of": ws, "videos": sum(1 for v in vs if v["kind"] != "slides"), "per": per,
                     "total": sum(per.values()), "comments": sum(v["comments"] for v in vs),
                     "shares_saves": sum(v["shares"] + v["saves"] for v in vs), "partial": today < we - timedelta(days=1)})
    return rows


def target_for(targets: dict, week_of: date) -> dict | None:
    for w in targets.get("weeks", []):
        if w["week_of"] == week_of.isoformat():
            return w
    return None


def by(vids: list[dict], key, min_age_days: float, now: datetime) -> list[tuple[str, int, float, float, float]]:
    """(bucket, videos, avg total, avg TT, avg IG) for videos old enough to compare."""
    b = defaultdict(list)
    for v in vids:
        if v["kind"] in ("slides", "longform") or (now - v["when"]).total_seconds() < min_age_days * 86400:
            continue
        b[key(v)].append(v)
    out = []
    for k, vs in sorted(b.items()):
        n = len(vs)
        out.append((k, n, sum(v["total"] for v in vs) / n, sum(v["views"].get("TT", 0) for v in vs) / n,
                    sum(v["views"].get("IG", 0) for v in vs) / n))
    return out


def _median_rows(vids: list[dict], key, min_age_days: float, now: datetime) -> list[tuple[str, int, float]]:
    """(bucket, videos, median total views) for videos old enough to compare."""
    b = defaultdict(list)
    for v in vids:
        if v["kind"] in ("slides", "longform") or (now - v["when"]).total_seconds() < min_age_days * 86400:
            continue
        b[key(v)].append(v["total"])
    return [(k, len(xs), median(xs)) for k, xs in sorted(b.items())]


def _f(n) -> str:
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{round(n):,}"


def section(posts: list[dict], tz: str = "America/Costa_Rica", targets: dict | None = None,
            now: datetime | None = None, channels: dict | None = None) -> list[str]:
    zone = ZoneInfo(tz)
    now = (now or datetime.now(zone)).astimezone(zone)
    targets = load_targets() if targets is None else targets
    vids = videos(posts, zone)
    rows = weekly(vids, now.date())
    lines = ["## Weekly views vs target", "",
             "Views of the posts published each week (Mon-Sun, Costa Rica time), from Postiz post analytics. "
             "Targets: capitalmap/growth-targets.json.", ""]
    base = targets.get("baseline") or {}
    if base:
        lines += [f"Baseline ({base.get('label', '')}): **{_f(base.get('total', 0))}/week** · "
                  + " · ".join(f"{p} {_f(base.get(p, 0))}" for p in PLATS), ""]
    lines += ["| Week of | Videos | " + " | ".join(PLATS) + " | Total | Target | Comments | Shares+saves |",
              "|---|---|" + "---|" * len(PLATS) + "---|---|---|---|"]
    for r in rows:
        t = target_for(targets, r["week_of"])
        cells = []
        for p in PLATS:
            c = _f(r["per"][p])
            if t and t.get(p):
                c += f" / {_f(t[p])}" + (" ✅" if r["per"][p] >= t[p] else "")
            cells.append(c)
        tgt = (f"{_f(t['total'])} ({round(100 * r['total'] / t['total'])}%)" if t else "–")
        lines.append(f"| {r['week_of']:%b %d}{' (so far)' if r['partial'] else ''} | {r['videos']} | " + " | ".join(cells)
                     + f" | **{_f(r['total'])}** | {tgt} | {r['comments']} | {r['shares_saves']} |")
    nxt = [w for w in targets.get("weeks", []) if w["week_of"] >= rows[-1]["week_of"].isoformat()]
    if nxt and not target_for(targets, rows[-1]["week_of"]):
        lines += ["", f"Next target: week of {nxt[0]['week_of']}: {_f(nxt[0]['total'])} views."]
    sec = targets.get("secondary") or {}
    if channels or sec:
        lines += ["", "**Secondary:** "
                  + " · ".join(x for x in [
                      f"comments target {sec['comments_per_week']}/week" if sec.get("comments_per_week") else "",
                      f"shares+saves target {sec['shares_saves_per_week']}/week" if sec.get("shares_saves_per_week") else "",
                      _yt_line(channels, sec), _followers_line(channels)] if x)]

    def hour_bucket(v):
        return f"{v['when']:%H}:00"
    lines += ["", "<details><summary>What's working: by posting hour, weekday, kind and CTA (videos 2+ days old)</summary>", ""]
    for title, key in (("Posting hour (CR)", hour_bucket), ("Weekday", lambda v: f"{v['when']:%u %a}"),
                       ("Kind", lambda v: v["kind"]), ("CTA variant", lambda v: v["cta"] or "none")):
        rows_ = by(vids, key, 2, now)
        if not rows_:
            continue
        lines += [f"| {title} | Videos | Avg views | Avg TT | Avg IG |", "|---|---|---|---|---|"]
        lines += [f"| {k[2:] if title == 'Weekday' else k} | {n} | {_f(a)} | {_f(tt)} | {_f(ig)} |" for k, n, a, tt, ig in rows_]
        lines.append("")
    for title, key in (("Script variant (median views)", lambda v: v.get("script_variant") or "untagged"),
                       ("Format (median views)", lambda v: v.get("test_format") or "untagged")):
        rows_ = _median_rows(vids, key, 2, now)
        if not rows_:
            continue
        lines += [f"| {title} | Videos | Median views |", "|---|---|---|"]
        lines += [f"| {k} | {n} | {_f(med)} |" for k, n, med in rows_]
        lines.append("")
    ranked = [v for v in vids if v["kind"] not in ("slides", "longform") and (now - v["when"]).days >= 2]
    ranked.sort(key=lambda v: -v["total"])
    if ranked:
        lines += ["Best: " + "; ".join(f"{v['title'][:45]} ({_f(v['total'])}, {v['when']:%a %H:%M})" for v in ranked[:3]),
                  "", "Worst: " + "; ".join(f"{v['title'][:45]} ({_f(v['total'])}, {v['when']:%a %H:%M})" for v in ranked[-3:][::-1])]
    lines += ["", "</details>", ""]
    return lines


def _yt_line(channels: dict | None, sec: dict) -> str:
    yt = (channels or {}).get("YT") or {}
    days = [d for d in yt.get("Average View Duration", []) if d[1] > 0]
    if not days:
        return ""
    avg = sum(v for _, v in days[-7:]) / len(days[-7:])
    goal = f" (target {sec['yt_avg_view_seconds']}s)" if sec.get("yt_avg_view_seconds") else ""
    return f"YT avg view duration {avg:.0f}s over the last {len(days[-7:])} days with views{goal}"


def _followers_line(channels: dict | None) -> str:
    out = []
    for p, m in (channels or {}).items():
        for label in ("Subscribers Gained", "Page followers", "Followers", "New Followers"):
            if m.get(label):
                out.append(f"{p} {label.lower()} {sum(v for _, v in m[label][-28:]):,} (28 days)")
                break
    return " · ".join(out)


def daily_series(metrics: list) -> dict[str, list[tuple[str, float]]]:
    """Postiz channel analytics -> {label: [(date, value), ...]}."""
    out = {}
    for m in metrics or []:
        pts = []
        for p in m.get("data") or []:
            try:
                pts.append((p["date"], float(p["total"])))
            except (KeyError, TypeError, ValueError):
                continue
        if m.get("label"):
            out[m["label"]] = pts
    return out
