"""The breakdown: a new talk or interview from a venture channel (YC, a16z, Stanford GSB...), explained in our graphics.

Test format only: nothing here runs in the morning draft. `python -m capmap preview --breakdown <video id|url|auto>`
writes, narrates and renders one breakdown and uploads the MP4 to Postiz media (never posts).

What it does:
- Finds new long uploads from the tracked channels through YouTube's public RSS feeds (no key; each feed lists the
  newest 15 uploads with their view counts).
- Gets the talk's words: an optional transcript file (CAPMAP_TRANSCRIPT_FILE), else YouTube captions through
  youtube-transcript-api, else yt-dlp subtitles. GitHub's runners are often asked to sign in by YouTube; YT_COOKIES helps.
- Writes with the same STYLE, writer and reviewer as the deal videos, plus BREAKDOWN_RULES: who the speaker is and a
  short take on their journey, then the talk's three best insights, then our take. Short verbatim quotes only.
- Footage rule: our own graphics, maps, photos of the speaker's company and stock only. The broll step skips every
  YouTube source for this format, so no frame or sound of the original video is used (Content ID would flag it).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from pydantic import BaseModel, Field

from .fetch import LOCKED, _domain, _english, article_text, news_search
from .notes import skipped
from .write import STYLE, Draft, _client, _slug, assemble, meta_lines

SERIES = "THE BREAKDOWN"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}
MAX_TRANSCRIPT = 70000  # characters (~12k words, a 75-minute talk); longer talks are cut, the writer is told

# The tracked channels. `firm` is who the map's arc starts from; its home is a well-known HQ (flagged as such).
CHANNELS = [
    {"name": "Y Combinator", "channel_id": "UCcefcZRL2oaA_uBNeo5UOWg", "firm": "Y Combinator",
     "city": "San Francisco", "country": "US", "podcast": "Y Combinator Startup Podcast"},
    {"name": "a16z", "channel_id": "UC9cn0TuPq4dnbTY-CBsm8XA", "firm": "Andreessen Horowitz",
     "city": "Menlo Park", "country": "US", "podcast": "a16z Podcast"},
    {"name": "20VC", "channel_id": "UCf0PBRjhf0rF8fWBIxTuoWA", "firm": "20VC",
     "city": "London", "country": "GB", "podcast": "The Twenty Minute VC"},
    {"name": "Sequoia Capital", "channel_id": "UCWrF0oN6unbXrWsTN7RctTw", "firm": "Sequoia Capital",
     "city": "Menlo Park", "country": "US", "podcast": "Training Data"},
    {"name": "Stanford Graduate School of Business", "channel_id": "UCGwuxdEeCf0TIA2RbPOj-8g",
     "firm": "Stanford GSB", "city": "Stanford", "country": "US", "podcast": ""},
]

BREAKDOWN_RULES = """
This is "The Breakdown": one new talk or interview from a venture channel, explained so the viewer gets its value
without watching the full video. There is NO funding round in this episode. Ignore every rule above about the
round's amount: amount_usd_millions 0, amount_display "", amount_evidence "", valuation_display "", no amount chip.
Same voice and accuracy rules as the deal videos. Facts come only from the TRANSCRIPT, the VIDEO PAGE text and the
BACKGROUND texts below. 130 to 145 words of narration (about 52 seconds, never over 58); cut words, not insights.
- hook: the talk's single most surprising or useful claim, said as the speaker's claim, with the speaker (or the
  channel, if the speaker is not famous) named in the first sentence. e.g. "Y Combinator's CEO says most founders
  quit one month too early." No "in this video", no "today we're breaking down". hook_text: that claim in capitals as a plain sentence with
  its verb and the speaker's name, e.g. "SAM ALTMAN WANTS A CAP ON AI" (no colons, no "CEO: ..." headline style).
- map: who the speaker is and where they are based, then their journey in two or three short sentences (what they
  built, a turn in the road, why people listen to them), only from the texts. The journey is required: use the
  BIO and BACKGROUND texts for it, and say it in the speaker's story order (started, turned, now). The video draws an arc from the
  channel's home to the speaker's company, so name the channel's firm once.
- deal: the talk's three best insights, in the order they matter, each as "One...", "Two...", "Three...". Each
  insight is a concrete claim, rule, number or story from the transcript, not a vague theme, and each gets its
  own full sentence with the reason or example the speaker gave. Never end on "he also gets into..." filler. You may quote the
  speaker word for word for at most one short line (under 15 words, exact words from the transcript, said as
  "In his words" / "As she put it"). Everything else is your own paraphrase.
- take: what this means for founders or investors, as our stance, then the closing line that echoes the hook. No
  verdict on any company's value. The closing line is in `question`.
- chart: only if the talk gives 3 or more comparable numbers; otherwise omit it.
Fields: company_name = the speaker's company (the startup or fund they run); if the speaker runs no company, the
speaker's own full name. company_what = what that company does, under 10 words (for a person: who they are).
company_city = where that company (or person) is based, from the texts; set usable false if the texts never say.
round = the channel and format in capitals, e.g. "YC TALK", "A16Z PODCAST", "STANFORD GSB TALK".
investors: the channel's firm first (lead true, city_from_knowledge true), then at most two investors in the
speaker's company that the texts name. kicker e.g. "BREAKDOWN · Y COMBINATOR". headline: the hook claim, under 40
characters. cover_face: the speaker, when the texts name them and they are famous enough for a Wikipedia article.
facts_to_check: every name the transcript may have misspelled (auto captions mangle names), and every number.
first_comment: credit the original, e.g. "Full talk: Y Combinator on YouTube. Which of the three would you use?"
Set usable to false if the transcript is too thin, a trailer or clip under three minutes, or has no concrete insight.
"""


class Subject(BaseModel):
    speaker: str = Field(description="Main speaker's full name as the texts give it, or empty")
    speaker_company: str = Field(description="The company or fund the speaker runs or founded, or empty")
    worth_it: bool = Field(description="False for a trailer, a short clip, a livestream announcement or a panel with no main speaker")
    reason: str


def feed(channel_id: str) -> list[dict]:
    """The channel's newest 15 uploads, newest first: id, title, url, short (a /shorts/ link), published, views, description."""
    r = requests.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}", headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for e in ET.fromstring(r.content).findall("a:entry", NS):
        link = e.find("a:link", NS).get("href")
        stats = e.find("media:group/media:community/media:statistics", NS)
        desc = e.find("media:group/media:description", NS)
        out.append({"id": e.find("yt:videoId", NS).text, "title": e.find("a:title", NS).text, "url": link,
                    "short": "/shorts/" in link, "published": e.find("a:published", NS).text,
                    "views": int(stats.get("views")) if stats is not None else 0,
                    "description": (desc.text or "") if desc is not None else ""})
    return out


def _settings(cfg) -> dict:
    return (cfg.get("writer", {}) or {}).get("breakdown", {}) or {}


def channels(cfg) -> list[dict]:
    """The tracked channels: writer.breakdown.channels names them (e.g. [Y Combinator, a16z]); by default every
    channel with a podcast feed, since that is where the transcript comes from (Stanford GSB has none yet)."""
    names = [str(n).lower() for n in (_settings(cfg).get("channels") or [])]
    if names:
        return [c for c in CHANNELS if c["name"].lower() in names or c["firm"].lower() in names]
    return [c for c in CHANNELS if c["podcast"]]


def due(cfg, today: datetime | None = None) -> bool:
    """True on the days in writer.breakdown.days ([] or missing = off)."""
    return (today or datetime.now()).strftime("%a") in (_settings(cfg).get("days") or [])


def done_ids(cfg) -> set[str]:
    """Video ids that already have a breakdown draft or pitch, posted or not, so no talk is offered twice."""
    out = set()
    for path in (Path(cfg["work_dir"]) / "drafts").glob("*.json"):
        try:
            ep = json.loads(path.read_text()).get("episode") or {}
            vid = (ep.get("breakdown") or {}).get("video")
            if not vid and ep.get("format") == "pitch" and ep.get("pitchKind") == "breakdown":
                vid = ((ep.get("payload") or {}).get("video") or {}).get("id")
        except (OSError, ValueError, AttributeError):
            continue
        if vid:
            out.add(vid)
    return out


def daily(cfg, log=print) -> dict | None:
    """The day's breakdown candidate: the best new upload that has no breakdown yet, trying up to `tries` videos
    (a talk with no podcast episode or no usable transcript is skipped for the next)."""
    st = _settings(cfg)
    done = done_ids(cfg)
    fresh = [v for v in uploads(cfg, days=int(st.get("lookback_days", 7)), log=log) if v["id"] not in done]
    fresh = [v for v in fresh if v["views"] >= int(st.get("min_views", 0))]
    for v in fresh[: int(st.get("tries", 3))]:
        ep = draft(cfg, v["id"], log)
        if ep:
            return ep
    log("  breakdown: no new talk worth a breakdown today")
    return None


def uploads(cfg, days: int = 3, log=print) -> list[dict]:
    """New long uploads (not Shorts) across the tracked channels from the last `days`, best views-per-hour first."""
    chans = channels(cfg)
    now = datetime.now(timezone.utc)
    out = []
    for ch in chans:
        try:
            items = feed(ch["channel_id"])
        except Exception as e:  # noqa: BLE001
            log(f"  breakdown: {ch['name']} feed failed ({type(e).__name__})")
            continue
        for v in items:
            age_h = max((now - datetime.fromisoformat(v["published"])).total_seconds() / 3600, 1)
            if not v["short"] and age_h <= days * 24:
                out.append({**v, "channel": ch, "per_hour": v["views"] / age_h})
    out.sort(key=lambda v: -v["per_hour"])
    log(f"  breakdown: {len(out)} new long uploads in {days} days")
    return out


def find_video(cfg, want: str, log=print) -> dict | None:
    """A video id or URL from a tracked channel (searched in the feeds), or 'auto' for the best new upload."""
    chans = CHANNELS
    if want in ("", "auto"):
        new = uploads(cfg, days=7, log=log)
        return new[0] if new else None
    m = re.search(r"(?:v=|youtu\.be/|shorts/|^)([\w-]{11})(?:\b|$)", want.strip())
    vid = m[1] if m else want.strip()
    for ch in chans:
        try:
            for v in feed(ch["channel_id"]):
                if v["id"] == vid:
                    return {**v, "channel": ch}
        except Exception:  # noqa: BLE001
            continue
    log(f"  breakdown: {vid} is not in a tracked channel's newest 15 uploads")
    return None


def _cookies() -> list[str]:
    raw = os.environ.get("YT_COOKIES", "").strip()
    if not raw:
        return []
    f = Path(tempfile.gettempdir()) / "yt_cookies.txt"
    f.write_text(raw + "\n")
    return ["--cookies", str(f)]


def _vtt_text(vtt: str) -> str:
    """Auto-caption VTT to plain text: drop timings and tags, and the rolling repeats auto captions carry."""
    lines, last = [], ""
    for ln in vtt.splitlines():
        ln = re.sub(r"<[^>]+>", "", ln).strip()
        if not ln or "-->" in ln or ln.startswith(("WEBVTT", "Kind:", "Language:")) or ln == last:
            continue
        lines.append(ln)
        last = ln
    return " ".join(lines)


def _norm_title(t: str) -> str:
    return " ".join(re.findall(r"[a-z0-9$]+", (t or "").lower()))


def podcast_episode(v: dict, log=print) -> dict | None:
    """The same talk in the channel's podcast feed (found through Apple's free podcast search): {title, audio, date}.
    Matched on title words within ten days of the upload. YouTube blocks GitHub's runners; podcast hosts do not."""
    import difflib

    import feedparser
    name = v["channel"].get("podcast")
    if not name:
        return None
    try:
        r = requests.get("https://itunes.apple.com/search", params={"term": name, "media": "podcast", "limit": 5},
                         headers=UA, timeout=30)
        hits = [h for h in r.json().get("results", []) if h.get("feedUrl")]
    except Exception as e:  # noqa: BLE001
        log(f"  podcast search failed: {type(e).__name__}")
        return None
    if not hits:
        log(f"  podcast: no feed found for {name}")
        return None
    hit = next((h for h in hits if _norm_title(name) in _norm_title(h.get("collectionName", ""))), hits[0])
    f = feedparser.parse(requests.get(hit["feedUrl"], headers=UA, timeout=60).content)
    up = datetime.fromisoformat(v["published"])
    want = _norm_title(v["title"])
    long_words = [w for w in want.split() if len(w) > 3]
    # Names in the video's title and description (a16z retitles its podcast: "OpenAI CEO..." on YouTube is
    # "Sam Altman..." in the feed), matched against the episode's title and notes.
    names = {w.lower() for w in re.findall(r"\b[A-Z][a-zA-Z]{2,}\b", f"{v['title']} {v['description'][:600]}")}
    names -= {"the", "this", "how", "why", "what", "and", "for", "with", "from", "subscribe", "follow", "chapters"}
    scored = []
    for e in f.entries[:60]:
        audio = next((l["href"] for l in e.get("links", []) if l.get("type", "").startswith("audio")), "")
        if not audio:
            continue
        t = e.get("published_parsed")
        when = datetime(*t[:6], tzinfo=timezone.utc) if t else None
        if when and abs((when - up).days) > 10:
            continue
        got = _norm_title(e.get("title", ""))
        score = difflib.SequenceMatcher(None, want, got).ratio()
        score = max(score, len(set(long_words) & set(got.split())) / max(len(long_words), 1))
        if names and when and abs((when - up).days) <= 4:
            notes = set(_norm_title(f"{e.get('title', '')} {e.get('summary', '')[:2000]}").split())
            score = max(score, 0.8 * len(names & notes) / min(len(names), 6))
        scored.append((score, {"title": e.get("title", ""), "audio": audio, "date": when, "feed": hit["collectionName"]}))
    scored.sort(key=lambda x: -x[0])
    for sc, ep in scored[:3]:
        log(f"  podcast {hit['collectionName']}: {sc:.2f} {ep['title'][:80]}")
    best_score, best = scored[0] if scored else (0.0, None)
    return best if best and best_score >= 0.5 else None


def whisper_transcript(audio_url: str, log=print, model: str = "base.en") -> str:
    """Download the episode's audio and transcribe it on the runner (faster-whisper, free, CPU)."""
    import time

    from faster_whisper import WhisperModel
    with tempfile.TemporaryDirectory() as d:
        mp3 = Path(d) / "ep.mp3"
        with requests.get(audio_url, headers=UA, timeout=120, stream=True) as r:
            r.raise_for_status()
            with open(mp3, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        t0 = time.time()
        from .crew.gate import _pcm16k  # faster-whisper's own PyAV decoder breaks on PyAV 19
        pcm = _pcm16k(mp3)
        segs, _ = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4) \
            .transcribe(pcm, language="en", beam_size=1, vad_filter=True)
        text = " ".join(s.text.strip() for s in segs)
        log(f"  whisper {model}: {len(pcm) / 16000 / 60:.0f} min of audio in {(time.time() - t0) / 60:.1f} min")
        return text


def transcript(v: dict, log=print) -> tuple[str, str]:
    """(text, how) for the video, or ("", reasons). Tries a supplied file, the same talk in the channel's podcast
    feed (transcribed here), then YouTube's captions and yt-dlp (both blocked on GitHub runners without YT_COOKIES)."""
    vid = v["id"]
    reasons = []
    path = os.environ.get("CAPMAP_TRANSCRIPT_FILE", "").strip()
    if path and Path(path).is_file():
        text = Path(path).read_text()
        return (_vtt_text(text) if "-->" in text else text), f"file {Path(path).name}"
    try:
        ep = podcast_episode(v, log)
        if ep:
            text = whisper_transcript(ep["audio"], log)
            if len(text.split()) >= 400:
                return text, f"podcast audio ({ep['feed']}: {ep['title'][:60]}), transcribed here"
        reasons.append("podcast: no matching episode")
    except Exception as e:  # noqa: BLE001
        reasons.append(f"podcast: {type(e).__name__} {str(e)[:80]}")
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        t = YouTubeTranscriptApi().fetch(vid, languages=["en", "en-US", "en-GB"])
        return " ".join(s.text.replace("\n", " ") for s in t), "youtube captions"
    except Exception as e:  # noqa: BLE001
        reasons.append(f"captions api: {type(e).__name__}")
    with tempfile.TemporaryDirectory() as d:
        try:
            r = subprocess.run([sys.executable, "-m", "yt_dlp", *_cookies(), "--skip-download", "--write-auto-subs",
                                "--write-subs", "--sub-langs", "en.*,en", "--sub-format", "vtt", "--no-warnings",
                                "-o", f"{d}/%(id)s.%(ext)s", f"https://www.youtube.com/watch?v={vid}"],
                               capture_output=True, text=True, timeout=180)
            files = sorted(Path(d).glob("*.vtt"))
            if files:
                return _vtt_text(files[0].read_text()), "yt-dlp subtitles"
            reasons.append(f"yt-dlp: {r.stderr.strip()[-120:]}")
        except Exception as e:  # noqa: BLE001
            reasons.append(f"yt-dlp: {type(e).__name__}")
    return "", "; ".join(reasons)


def subject(cfg, v: dict, words: str) -> Subject | None:
    """Who is speaking (a cheap Haiku read of the title, description and the first minutes)."""
    msg = _client().messages.parse(
        model="claude-haiku-5-5", max_tokens=600,
        messages=[{"role": "user", "content": (
            f"Who is the main speaker in this video, and what company do they run?\nCHANNEL: {v['channel']['name']}\n"
            f"TITLE: {v['title']}\nDESCRIPTION: {v['description'][:1500]}\nFIRST MINUTES: {words[:3000]}")}],
        output_format=Subject)
    return msg.parsed_output if msg.stop_reason != "refusal" else None


def background(cfg, s: Subject, log=print) -> list[dict]:
    """Up to two open articles about the speaker or their company, for the journey part."""
    out, seen = [], set()
    queries = [q for q in (f'"{s.speaker}" {s.speaker_company}'.strip() if s.speaker else "",
                           f'"{s.speaker_company}"' if s.speaker_company else "") if q]
    for q in queries:
        for a in news_search(cfg, q)[:8]:
            d = _domain(a["url"])
            if not d or d in seen or LOCKED.search(a["url"]) or d.endswith("msn.com"):
                continue
            seen.add(d)
            text = article_text(cfg, a["url"], limit=8000)
            key = (s.speaker.split()[-1] if s.speaker else s.speaker_company).lower()
            if len(text) >= 800 and key in text.lower() and _english(text):
                out.append({"source": d, "url": a["url"], "text": text})
                if len(out) >= 2:
                    return out
    return out


def wiki_bio(name: str, log=print) -> dict | None:
    """The speaker's Wikipedia article (intro and early sections, plain text), for the journey part, or None."""
    if not name:
        return None
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", timeout=20, headers={"User-Agent": "capmap/1.0"},
                         params={"action": "query", "format": "json", "redirects": 1, "prop": "extracts|info",
                                 "inprop": "url", "explaintext": 1, "titles": name})
        page = next(iter(r.json().get("query", {}).get("pages", {}).values()), {})
    except Exception as e:  # noqa: BLE001
        log(f"  bio: wikipedia failed ({type(e).__name__})")
        return None
    text = (page.get("extract") or "").strip()
    last = name.split()[-1].lower()
    if len(text) < 500 or last not in text[:400].lower() or "may refer to" in text[:300]:
        return None
    return {"source": "Wikipedia", "url": page.get("fullurl", ""), "text": text[:9000]}


def _prepare(cfg, v: dict, log=print) -> dict | None:
    """Transcript and speaker for a video: {words, how, cut, subject}, or None when it can't carry a breakdown."""
    words, how = transcript(v, log)
    if len(words.split()) < 400:
        skipped(f"breakdown {v['id']}: no usable transcript ({how})", log)
        return None
    cut = len(words) > MAX_TRANSCRIPT
    words = words[:MAX_TRANSCRIPT]
    log(f"  transcript: {len(words.split()):,} words via {how}{' (cut)' if cut else ''}")
    s = subject(cfg, v, words)
    if not s or not s.worth_it:
        skipped(f"breakdown {v['id']}: {s.reason if s else 'no subject'}", log)
        return None
    return {"words": words, "how": how, "cut": cut, "subject": s}


def draft(cfg, want: str = "auto", log=print, notes: str = "") -> dict | None:
    """One breakdown episode for a video (id, URL or 'auto'), saved as a draft, or None."""
    v = find_video(cfg, want, log)
    if not v:
        skipped("breakdown: no video", log)
        return None
    log(f"  breakdown video: {v['channel']['name']}: {v['title']} ({v['views']:,} views) {v['url']}")
    prep = _prepare(cfg, v, log)
    return _write(cfg, v, prep, log, notes) if prep else None


def _write(cfg, v: dict, prep: dict, log=print, notes: str = "") -> dict | None:
    """The full breakdown script (writer, reviewer) for a prepared video, saved as a draft, or None."""
    words, how, cut, s = prep["words"], prep["how"], prep["cut"], prep["subject"]
    log(f"  speaker: {s.speaker or '?'} ({s.speaker_company or 'no company'})")
    extra = background(cfg, s, log)
    bio = wiki_bio(s.speaker, log)
    if bio:
        extra = [bio] + extra
    log(f"  background: {[e['source'] for e in extra]}")
    ch = v["channel"]
    page = f"CHANNEL: {ch['name']}\nTITLE: {v['title']}\nPUBLISHED: {v['published'][:10]}\nDESCRIPTION:\n{v['description']}"
    others = "".join(f"\n\n{'BIO' if e['source'] == 'Wikipedia' else 'BACKGROUND'}: {e['source']} ({e['url']}):"
                     f"\n{e['text']}" for e in extra)
    messages = [{"role": "user", "content": (
        f"Write a Capital Map breakdown of this {ch['name']} video.\n\nVIDEO PAGE:\n{page}\n\n"
        f"CHANNEL'S FIRM: {ch['firm']}, based in {ch['city']}, {ch['country']} (well-known HQ: flag it)\n\n"
        f"TRANSCRIPT ({'machine transcript, names may be misspelled, ' if 'file' not in how else ''}"
        f"{'first part only' if cut else 'full'}):\n{words}{others}\n\n"
        "Every fact must come from these texts. The video is the on-screen source.")}]
    system = STYLE + "\n" + BREAKDOWN_RULES + (("\nNOTES FROM THE EDITOR (a person) for this story. Follow them "
                                                "where the sources allow:\n" + notes.strip()) if notes.strip() else "")
    for _ in range(2):
        msg = _client().messages.parse(
            model=cfg.get("writer", {}).get("model", "claude-opus-5-5"), max_tokens=16000,
            output_config={"effort": "high"}, script=True, system=system, messages=messages, output_format=Draft)
        d = msg.parsed_output
        if msg.stop_reason == "refusal" or not d:
            break
        if not d.usable:
            skipped(f"breakdown {v['id']}: {d.skip_reason}", log)
            return None
        bad = meta_lines(d)
        if bad:
            messages = messages + [{"role": "assistant", "content": d.model_dump_json()},
                                   {"role": "user", "content": "These lines talk about the source or sound "
                                    "machine-written: " + " | ".join(bad) + ". Rewrite without them."}]
            continue
        from .write import reviewed
        label = d.round
        d = reviewed(cfg, d, [(f"{ch['name']} video page", page), (f"{ch['name']} transcript", words)]
                     + [(e["source"], e["text"]) for e in extra], "", notes, [], [], log,
                     source_chars=MAX_TRANSCRIPT)
        # The checker treats `round` as a funding round and writes "NO ROUND" over it; here it is the format label.
        d.round = label or f"{ch['firm'].upper()} TALK"
        item = {"id": f"breakdown-{v['id']}", "source": f"{ch['name']} · YouTube", "url": v["url"],
                "title": v["title"], "summary": v["description"][:500], "pick_reason": f"{v['views']:,} views"}
        ep = assemble(cfg, item, d, log, extra={
            "id": f"{datetime.now():%Y-%m-%d}-breakdown-{_slug(d.company_name)}", "format": "breakdown",
            "series": SERIES, "deal": {"round": d.round, "amount": "", "amountValue": 0},
            "breakdown": {"video": v["id"], "channel": ch["name"], "title": v["title"], "transcript": how,
                          "published": v["published"][:10]}})
        if ep:
            log(f"  breakdown drafted: {d.company_name}")
        return ep
    skipped(f"breakdown {v['id']}: no usable script", log)
    return None


# ---- Two-stage episodes (January 2027 rhythm, capmap/pitch.py): a text pitch on the draft day, the full script only
# once Santi picks it. The pitch reads the same transcript the script will, so what it promises is in the talk.

class BreakdownPitch(BaseModel):
    usable: bool = Field(description="False when the talk can't carry a 45-60 second breakdown")
    skip_reason: str = ""
    angle: str = Field(description="one sentence: the story this breakdown tells, not a summary of the talk")
    hook: str = Field(description="the first spoken line, under 20 words: the talk's sharpest claim, said as the "
                                  "speaker's claim, with the speaker named")
    key_facts: list[str] = Field(description="the three insights the script would use, each one concrete sentence "
                                             "from the transcript, plus one line on the speaker's path")
    why_it_travels: str = Field(description="one sentence: why someone outside venture would watch to the end")
    appeal: int = Field(description="1-10: how likely this is to be the best breakdown of the week")


PITCH_RULES = (
    "You are pitching one Capital Map breakdown to the editor, who picks the strongest pitch of the week. Do not "
    "write the script. Every claim must come from the transcript or the video page. The angle is the story (a "
    "reversal, a rule that cuts against habit, a number that surprises), never 'X talks about Y'. Be honest in "
    "appeal: a generic advice talk is a 4. Set usable to false for a trailer, a clip, a panel with no main speaker "
    "or a talk with no concrete insight."
)


def pitch_fields(v: dict, s: Subject, p: BreakdownPitch) -> dict:
    """The pitch dict pitch.py shows on the drafts issue (company, angle, hook, key_facts, why_it_travels, appeal)."""
    who = s.speaker or s.speaker_company or v["channel"]["name"]
    return {"company": f"{who} ({s.speaker_company})" if s.speaker and s.speaker_company else who,
            "amount": "", "round": f"{v['channel']['name']} talk", "lead_investor": "",
            "angle": p.angle, "hook": p.hook, "key_facts": list(p.key_facts),
            "why_it_travels": p.why_it_travels, "appeal": p.appeal}


def pitch_one(cfg, v: dict, log=print) -> dict | None:
    """One text-only pitch for a video, saved as a pitch draft (no script, no voice), or None."""
    from . import pitch, write
    log(f"  breakdown video: {v['channel']['name']}: {v['title']} ({v['views']:,} views) {v['url']}")
    prep = _prepare(cfg, v, log)
    if not prep:
        return None
    s = prep["subject"]
    w = cfg.get("writer", {})
    msg = _client().messages.parse(
        model=w.get("pick_model") or w.get("model", "claude-opus-5-5"), max_tokens=2000,
        output_config={"effort": "low"}, purpose="pitch breakdown", system=PITCH_RULES,
        messages=[{"role": "user", "content": (
            f"CHANNEL: {v['channel']['name']}\nTITLE: {v['title']}\nPUBLISHED: {v['published'][:10]}\n"
            f"VIEWS: {v['views']:,}\nSPEAKER: {s.speaker or '?'} ({s.speaker_company or 'no company'})\n"
            f"DESCRIPTION:\n{v['description'][:1500]}\n\nTRANSCRIPT ({'cut' if prep['cut'] else 'full'}):\n"
            f"{prep['words']}")}],
        output_format=BreakdownPitch)
    p = msg.parsed_output
    if msg.stop_reason == "refusal" or not p:
        skipped(f"breakdown {v['id']}: pitch declined (stop: {msg.stop_reason})", log)
        return None
    if not p.usable:
        skipped(f"breakdown {v['id']}: {p.skip_reason}", log)
        return None
    fields = pitch_fields(v, s, p)
    # The transcript rides along so the picked pitch is scripted from the same text without transcribing again.
    payload = {"video": {k: v[k] for k in ("id", "title", "url", "published", "views", "description")},
               "channel": v["channel"]["channel_id"], "transcript": prep["words"], "how": prep["how"],
               "cut": prep["cut"], "subject": s.model_dump()}
    ep = pitch._episode("breakdown", f"{datetime.now():%Y-%m-%d}-pitch-breakdown-{_slug(fields['company'])}",
                        v["title"], v["url"], f"{v['channel']['name']} · YouTube", fields, payload)
    write.save_draft(cfg, ep, {"status": "draft", "pick_reason": p.why_it_travels})
    log(f"  breakdown pitched: {fields['company']}, appeal {p.appeal}")
    return ep


def pitches(cfg, log=print, n: int = 1) -> list[dict]:
    """Up to n breakdown pitches from the newest talks with no breakdown or pitch yet, best views per hour first.
    A talk with no usable transcript is skipped for the next, trying at most n + `tries` talks."""
    st = _settings(cfg)
    done = done_ids(cfg)
    fresh = [v for v in uploads(cfg, days=int(st.get("lookback_days", 7)), log=log) if v["id"] not in done]
    fresh = [v for v in fresh if v["views"] >= int(st.get("min_views", 0))]
    out: list[dict] = []
    for v in fresh[: n + int(st.get("tries", 3))]:
        if len(out) >= n:
            break
        try:
            ep = pitch_one(cfg, v, log)
        except Exception as e:  # noqa: BLE001  one bad talk never stops the others
            skipped(f"breakdown {v['id']}: pitch failed ({type(e).__name__})", log)
            continue
        if ep:
            out.append(ep)
    if len(out) < n:
        log(f"  breakdown: {len(out)} of {n} pitches (not enough new talks with a usable transcript)")
    return out


def script_from_pitch(cfg, d: dict, log=print) -> dict | None:
    """The full breakdown draft for a picked pitch (d = the loaded pitch draft), or None. Returns the new episode."""
    ep = d["episode"]
    payload, p = ep.get("payload") or {}, ep.get("pitch") or {}
    ch = next((c for c in CHANNELS if c["channel_id"] == payload.get("channel")), None)
    if not ch or not payload.get("video"):
        skipped(f"{ep.get('id')}: pitch has no video or channel", log)
        return None
    v = {**payload["video"], "channel": ch}
    if payload.get("transcript"):
        prep = {"words": payload["transcript"], "how": payload.get("how", "pitch"), "cut": bool(payload.get("cut")),
                "subject": Subject(**payload["subject"])}
    else:
        prep = _prepare(cfg, v, log)
        if not prep:
            return None
    notes = ("THE EDITOR PICKED THIS PITCH. Build the breakdown on its angle and open close to its hook, as far "
             f"as the transcript allows.\nAngle: {p.get('angle', '')}\nHook idea: {p.get('hook', '')}\n"
             "Insights the pitch promised:\n" + "\n".join(f"- {f}" for f in p.get("key_facts", [])))
    return _write(cfg, v, prep, log, notes)
