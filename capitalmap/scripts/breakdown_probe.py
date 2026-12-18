"""Read-only probe for the video breakdown format (no API keys, no paid calls, nothing saved).

For each candidate channel: resolve its channel id, read its public RSS feed (newest 15 uploads, with view counts),
and report uploads in the last 30 days, long videos vs Shorts and median views. Then, on the newest long video of the
first two channels, test every free way to get a transcript from a GitHub runner.

  python scripts/breakdown_probe.py
"""
import re
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
HANDLES = ["ycombinator", "a16z", "stanfordgsb", "20VC", "sequoiacapital", "StanfordeCorner", "AcquiredFM",
           "LightconePod", "lennyspodcast", "ycrootaccess", "theallinpod", "a16zspeedrun"]
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}


def channel_id(handle: str) -> str:
    try:
        r = requests.get(f"https://www.youtube.com/@{handle}", headers=UA, timeout=30)
    except Exception as e:
        print(f"  @{handle}: page failed {type(e).__name__}")
        return ""
    m = re.search(r'"externalId":"(UC[\w-]{22})"', r.text) or re.search(r'channel_id=(UC[\w-]{22})', r.text) \
        or re.search(r'"channelId":"(UC[\w-]{22})"', r.text)
    if not m:
        print(f"  @{handle}: HTTP {r.status_code}, no channel id in page ({len(r.text)} bytes)")
    return m[1] if m else ""


def feed(cid: str) -> list[dict]:
    r = requests.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", headers=UA, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    for e in root.findall("a:entry", NS):
        link = e.find("a:link", NS).get("href")
        stats = e.find("media:group/media:community/media:statistics", NS)
        out.append({"id": e.find("yt:videoId", NS).text, "title": e.find("a:title", NS).text, "url": link,
                    "short": "/shorts/" in link,
                    "published": datetime.fromisoformat(e.find("a:published", NS).text),
                    "views": int(stats.get("views")) if stats is not None else 0})
    return out


def try_transcript_api(vid: str) -> str:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        t = YouTubeTranscriptApi().fetch(vid, languages=["en"])
        text = " ".join(s.text for s in t)
        return f"OK {len(text.split())} words: {text[:160]!r}"
    except Exception as e:
        return f"FAILED {type(e).__name__}: {str(e).strip().splitlines()[0][:200] if str(e).strip() else ''}"


def try_ytdlp_subs(vid: str) -> str:
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download", "--write-auto-subs", "--write-subs",
                            "--sub-langs", "en.*,en", "--sub-format", "vtt", "-o", f"{d}/%(id)s.%(ext)s",
                            "--no-warnings", f"https://www.youtube.com/watch?v={vid}"],
                           capture_output=True, text=True, timeout=180)
        files = list(Path(d).glob("*.vtt"))
        if files:
            words = len(re.sub(r"<[^>]+>|\d\d:\d\d[^\n]*", " ", files[0].read_text()).split())
            return f"OK {files[0].name} ~{words} words (with repeats)"
        return f"FAILED rc={r.returncode}: {r.stderr.strip()[-220:]}"


def try_ytdlp_meta(vid: str) -> str:
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download", "--print",
                        "%(duration)s|%(view_count)s|%(channel)s|%(chapters)s", "--no-warnings",
                        f"https://www.youtube.com/watch?v={vid}"], capture_output=True, text=True, timeout=120)
    return f"OK {r.stdout.strip()[:200]}" if r.returncode == 0 else f"FAILED: {r.stderr.strip()[-200:]}"


def try_watch_page(vid: str) -> str:
    r = requests.get(f"https://www.youtube.com/watch?v={vid}", headers=UA, timeout=30)
    desc = re.search(r'"shortDescription":"(.{0,300})', r.text)
    caps = "captionTracks" in r.text
    return f"HTTP {r.status_code}, {len(r.text)} bytes, description {'yes' if desc else 'no'}, captionTracks {caps}"


def main() -> None:
    now = datetime.now(timezone.utc)
    rows, newest_long = [], {}
    for h in HANDLES:
        cid = channel_id(h)
        if not cid:
            continue
        try:
            items = feed(cid)
        except Exception as e:
            print(f"  @{h} ({cid}): feed failed {type(e).__name__} {e}")
            continue
        recent = [i for i in items if now - i["published"] <= timedelta(days=30)]
        longs = [i for i in recent if not i["short"]]
        med = int(statistics.median([i["views"] for i in longs])) if longs else 0
        rows.append((h, cid, len(items), len(recent), len(longs), med))
        print(f"\n@{h} {cid}: feed {len(items)} items, last 30 days {len(recent)} ({len(longs)} long), "
              f"median long views {med:,}")
        for i in items[:15]:
            age = (now - i["published"]).days
            print(f"   {'SHORT' if i['short'] else 'LONG '} {age:>3}d {i['views']:>9,}  {i['id']}  {i['title'][:90]}")
        if longs:
            newest_long[h] = sorted(longs, key=lambda i: i["published"], reverse=True)[0]
    print("\nSUMMARY handle | channel id | feed items | uploads 30d | long 30d | median long views")
    for r in rows:
        print("  " + " | ".join(str(x) for x in r))
    for h in list(newest_long)[:3]:
        v = newest_long[h]
        print(f"\nTRANSCRIPT TESTS on @{h} {v['id']} {v['title'][:80]}")
        print("  watch page:", try_watch_page(v["id"]))
        print("  youtube-transcript-api:", try_transcript_api(v["id"]))
        print("  yt-dlp subtitles:", try_ytdlp_subs(v["id"]))
        print("  yt-dlp metadata:", try_ytdlp_meta(v["id"]))


if __name__ == "__main__":
    main()
