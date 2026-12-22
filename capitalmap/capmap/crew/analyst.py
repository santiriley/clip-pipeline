"""Weekly analyst: one Sonnet pass over the last four weeks of posts that says what to keep and what to try.

It reads the view counts the stats job keeps (posts.json on the capmap-stats branch), lines each post up with its
script on capmap-data (headline, hook, kicker, format, CTA, script variant), and asks Sonnet at high effort what the
numbers support. Each finding carries the posts it rests on, and anything with fewer than three posts behind it is
marked as a hunch. The result goes to data/lessons/latest.md (and a dated copy). The writer only reads its short
"writer notes" when crew.lessons is on, so the first few weeks can be read before they shape any script.

    python -m capmap.crew.analyst STATS_DIR DATA_DIR      writes DATA_DIR/lessons/{latest,YYYY-MM-DD}.md
"""
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import BaseModel, Field

MODEL, EFFORT = "claude-sonnet-5-6", "high"
WINDOW_DAYS = 28
MIN_AGE_H = 48  # a post younger than this hasn't had its first two days, so its views aren't compared yet
NOTE_LINES = 5

RULES = """You are the weekly analyst for Capital Map, a faceless short-video account (TikTok, Instagram, YouTube
Shorts, Facebook, X) that explains one startup funding round per video over a map. You get one row per video from the
last four weeks: its views on each platform, how old it was when they were read, and what the video said (headline,
hook, format, call to action, script variant).

Say what the numbers support and nothing more:
- Compare like with like: the same platform, posts of a similar age. TikTok and YouTube numbers are not comparable
  with each other.
- Every finding names the videos it rests on. With fewer than three videos behind it, mark it a hunch.
- Look at hooks and headlines first (what the first seconds say), then topic, format, posting hour and weekday.
- Never invent a number, a reason the algorithm did something, or a trend outside this data.
- writer_notes are at most five short rules the script writer will read before every script. Only include one the
  data supports with at least three videos; leave the list empty rather than guess."""


class Finding(BaseModel):
    finding: str = Field(description="One plain sentence")
    videos: list[str] = Field(description="The video ids it rests on")
    confidence: str = Field(description="hunch (under 3 videos), likely, or clear")


class Lessons(BaseModel):
    summary: str = Field(description="Two sentences: how the four weeks went and the single biggest lesson")
    findings: list[Finding]
    try_next: list[str] = Field(description="Up to three things to test next week, each one change at a time")
    writer_notes: list[str] = Field(description="At most five short rules for the script writer, or empty")


def _dt(s: str) -> datetime | None:
    try:
        return datetime.fromisoformat((s or "").replace("Z", "+00:00"))
    except ValueError:
        return None


def episodes_by_post(ledger: Path) -> dict[str, str]:
    """Postiz post id -> episode id, from data/ledger.csv."""
    out: dict[str, str] = {}
    if not ledger.exists():
        return out
    with ledger.open(newline="") as f:
        for row in csv.DictReader(f):
            for pid in (row.get("postiz_post_ids") or "").split(","):
                if pid.strip():
                    out[pid.strip()] = row.get("episode", "")
    return out


def script_of(data: Path, episode: str) -> dict:
    """The bits of a draft the analyst needs: headline, kicker, first narration line, on-screen hook, take."""
    f = data / "drafts" / f"{episode}.json"
    if not f.exists():
        return {}
    try:
        ep = json.loads(f.read_text()).get("episode") or {}
    except ValueError:
        return {}
    scenes = ep.get("scenes") or []
    first = scenes[0] if scenes else {}
    hook = first.get("narration") or first.get("text") or ""
    return {"headline": ep.get("headline", ""), "kicker": ep.get("kicker", ""), "take": ep.get("take", ""),
            "hook": " ".join(str(hook).split())[:220], "hook_text": first.get("hook_text", "")}


def rows(posts: dict, by_post: dict[str, str], data: Path, now: datetime) -> list[dict]:
    """One row per video (its platform copies merged), newest first, from the last WINDOW_DAYS."""
    vids: dict[str, dict] = {}
    for pid, p in posts.items():
        if p.get("deleted") or p.get("state") not in (None, "", "PUBLISHED"):
            continue
        t = _dt(p.get("publishDate", ""))
        if not t or now - t > timedelta(days=WINDOW_DAYS):
            continue
        key = by_post.get(pid) or p.get("group") or pid
        v = vids.setdefault(key, {"id": key, "published": t, "kind": p.get("kind") or "deal", "views": {},
                                  "title": p.get("title", ""), "cta": p.get("cta", ""), "hook_test": p.get("hook", ""),
                                  "script_variant": p.get("script_variant", ""), "format": p.get("format", "")})
        v["published"] = min(v["published"], t)
        if p.get("views") is not None:
            v["views"][p.get("platform", "?")] = p["views"]
    out = []
    for v in vids.values():
        v["age_h"] = round((now - v["published"]).total_seconds() / 3600)
        v.update({k: x for k, x in script_of(data, v["id"]).items() if x})
        out.append(v)
    return sorted(out, key=lambda v: v["published"], reverse=True)


def table(vids: list[dict], tz: str = "America/Costa_Rica") -> str:
    from zoneinfo import ZoneInfo
    zone = ZoneInfo(tz)
    lines = []
    for v in vids:
        local = v["published"].astimezone(zone)
        views = ", ".join(f"{k} {n}" for k, n in sorted(v["views"].items())) or "no reads yet"
        young = " (under 2 days old: don't compare yet)" if v["age_h"] < MIN_AGE_H else ""
        lines.append(
            f"- {v['id']} | {local:%a %b %d %H:%M} | {v['kind']}{'/' + v['format'] if v.get('format') else ''} | "
            f"age {v['age_h']} h{young} | views: {views}\n"
            f"  headline: {v.get('headline') or v.get('title', '')} | kicker: {v.get('kicker', '')}\n"
            f"  hook: {v.get('hook', '')} | on-screen: {v.get('hook_text', '')}\n"
            f"  cta: {v.get('cta') or 'none'} | script: {v.get('script_variant') or 'control'}"
            + (f" | hook test: {v['hook_test']}" if v.get("hook_test") else ""))
    return "\n".join(lines)


def analyse(messages, vids: list[dict]) -> Lessons | None:
    """One Sonnet call through write._client().messages. None when there's nothing to read or the call fails."""
    if len([v for v in vids if v["views"] and v["age_h"] >= MIN_AGE_H]) < 3:
        return None
    try:
        msg = messages.parse(model=MODEL, max_tokens=12000, output_config={"effort": EFFORT}, purpose="analyst",
                             system=RULES, output_format=Lessons,
                             messages=[{"role": "user", "content": "The last four weeks, newest first:\n\n" + table(vids)}])
    except Exception as e:
        print(f"analyst failed ({type(e).__name__})")
        return None
    if getattr(msg, "stop_reason", "") == "refusal":
        return None
    return getattr(msg, "parsed_output", None)


def markdown(lessons: Lessons, n: int, day: str) -> str:
    out = [f"# What worked, week of {day}", "", f"From {n} videos in the last {WINDOW_DAYS} days. "
           "Inferred from view counts, so treat hunches as questions.", "", lessons.summary, "", "## Findings"]
    out += [f"- {f.finding} ({f.confidence}; {', '.join(f.videos)})" for f in lessons.findings] or ["- none yet"]
    out += ["", "## Try next week"] + ([f"- {t}" for t in lessons.try_next] or ["- nothing new"])
    out += ["", "## Writer notes", "These go into the writer's prompt when crew.lessons is on."]
    out += [f"- {w}" for w in lessons.writer_notes[:NOTE_LINES]] or ["- none yet"]
    return "\n".join(out) + "\n"


def writer_notes(data: Path) -> str:
    """The writer-notes lines of data/lessons/latest.md as a prompt block, or '' when there are none."""
    f = data / "lessons" / "latest.md"
    if not f.exists():
        return ""
    text = f.read_text()
    _, _, tail = text.partition("## Writer notes")
    notes = [ln[2:].strip() for ln in tail.splitlines() if ln.startswith("- ") and ln[2:].strip() != "none yet"]
    if not notes:
        return ""
    return ("LESSONS FROM OUR OWN VIEW COUNTS (last four weeks; follow them unless they clash with the facts or the "
            "rules above):\n" + "\n".join(f"- {n}" for n in notes[:NOTE_LINES]))


def run(stats: Path, data: Path, now: datetime | None = None, messages=None) -> Path | None:
    now = now or datetime.now(timezone.utc)
    posts = json.loads((stats / "posts.json").read_text()) if (stats / "posts.json").exists() else {}
    vids = rows(posts, episodes_by_post(data / "ledger.csv"), data, now)
    if messages is None:
        from ..write import _client
        messages = _client().messages
    lessons = analyse(messages, vids)
    if not lessons:
        print(f"analyst: nothing written ({len(vids)} videos in the window)")
        return None
    day = now.date().isoformat()
    md = markdown(lessons, len(vids), day)
    folder = data / "lessons"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{day}.md").write_text(md)
    (folder / "latest.md").write_text(md)
    print(md)
    return folder / "latest.md"


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
