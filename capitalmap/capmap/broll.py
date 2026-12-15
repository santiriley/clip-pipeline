"""B-roll for the shorts: a cut every 2-3 seconds that shows what the narrator is talking about, moving footage first.

Santi, Dec 9 2026: "we sit there on the stats so much while talking about planes and don't show their planes".
After narration (word timings known), each sentence of the map/deal/take scenes gets a picture of its subject:

1. Claude reads the sentences and says what each one should show, with a Wikimedia Commons search for it.
2. Candidates: video clips first (free-licensed Wikimedia Commons footage for those searches, much of it public-domain
   government footage of aircraft, leaders and places, plus videos embedded on the company's own site), cut to 4s
   and re-encoded; then photos from the company's pages, the source and open news articles, and Commons.
3. Claude looks at the candidates and assigns to each sentence only images that literally show what it says
   (no logos, no unrelated stock, never a person passed off as someone else).
4. Sentences become beats of at most ~3 seconds (long ones are split across images or camera moves); the amount
   sentence stays the animated deal card, and the take's final question stays the take card.

Any failure leaves the episode as it was: the video still renders with the globe and cards.
"""
import base64
import hashlib
import html
import io
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlparse

from .notes import skipped

from typing import Literal

from pydantic import BaseModel, Field

from . import sourceshot
from .fetch import LOCKED, news_search
from . import longform
from .longform import UA, _wm

MAX_BEAT = 3.0  # seconds on one shot before a cut
MIN_BEAT = 1.2
MAP_HOLD = 3.5  # motionmedialabs has its box up within a few seconds
GENERIC_ORIGINS = ("commons", "stock video", "commons video")  # pictures of a subject, not of the story
MAX_USES = 1  # times one picture may appear in a video (once: the check flags repeats, Isengard Dec 14)  # the map scene keeps the globe while the investor arcs draw
COMMONS = "https://commons.wikimedia.org/w/api.php"
# Licences that allow a photo in a monetised video with a credit line: public domain, CC0, CC BY, CC BY-SA, GFDL.
# Anything else on Commons (and "NC"/"ND" variants that slip in) stays off the paper page.
FREE_LICENCE = re.compile(r"public domain|\bPD\b|\bPD-|CC0|CC[- ]BY(?:[- ]SA)?(?:[- ]\d(?:\.\d)?)?\b|GFDL|GNU Free", re.I)
PAPER_PHOTO_MIN = 3.2  # a drawn line must last this long (s) to open on a photo before its diagram
PAPER_PHOTO_SOLO = 1.6  # a shorter line that lasts at least this long shows the photo in place of its diagram
PAPER_PHOTOS_MAX = 2  # photos per paper page
NUMBER = re.compile(r"\b(\d|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
                    r"forty|fifty|sixty|seventy|eighty|ninety|hundred)\b.*\b(million|billion|thousand)\b", re.I)
SKIP_IMG = re.compile(r"logo|icon|favicon|sprite|badge|avatar|placeholder|pixel|tracking|\.svg|\.gif", re.I)


Icon = Literal["chip", "model", "agent", "shield", "document", "database", "tool", "user", "app", "server", "money",
               "globe", "lock", "alert", "check", "chat", "code", "bolt", "rocket", "factory", "heart", "car", "plane",
               "cart"]


class DiagramItem(BaseModel):
    icon: Icon
    label: str = Field(description="1-3 words taken from the sentence, under 18 characters, e.g. 'AI agent', "
                       "'Every action', 'GPU capacity'")
    value: str = Field(default="", description="A figure only if the narrator says it in this sentence, written short "
                       "('400x', '$11M', '7 months'); empty otherwise. Never invent or compute a number")


class DiagramSpec(BaseModel):
    kind: Literal["flow", "stack", "compare", "checklist", "meter", "none"] = Field(description=(
        "flow: 2-4 steps left to right (who acts, what checks it, what happens); stack: 2-4 layers bottom up "
        "(chips, models, apps); compare: 2-3 things side by side with spoken figures; checklist: 2-4 things it does or "
        "checks; meter: one big spoken figure. none: a question, a customer name or a line a drawing can't explain"))
    title: str = Field(default="", description="2-4 word caption in plain words, e.g. 'EVERY STEP CHECKED'")
    items: list[DiagramItem] = Field(default_factory=list)
    blocked: int = Field(default=-1, description="flow only: index of the step that gets stopped, or -1")


class ShotPlan(BaseModel):
    sentence: int
    shows: str = Field(description="What the picture should show, concretely, in under 7 words; it is also the on-screen "
                       "label over the picture, e.g. 'Lockheed U-2 spy plane', 'Lovable app builder'. A person is named alone, with no job title or role "
                       "('Demis Hassabis', never 'DeepMind chief'): titles change and the label is not fact-checked")
    commons_query: str = Field(description="2-4 word Wikimedia Commons search for real footage or a photo of a "
                               "specific, nameable subject, e.g. 'Lockheed U-2', 'Airbus Zephyr', 'Emmanuel Macron', "
                               "'Nvidia H100'. Never money, banknotes, keyboards, screens, offices or other generic "
                               "props. Empty if only the company's own images could show it (its product UI, its team)")
    # Required: left optional, the planner skipped it on every line in about half the runs, under every model, so the
    # deal pages came out with no drawings (Santi, Dec 13)
    diagram: DiagramSpec = Field(description="Required on every sentence. For sentences marked [explain]: an ink "
                                 "drawing that shows what the sentence says the product does (flow, stack, compare, "
                                 "checklist or meter, 1-4 items). For every other sentence: kind none with no items")


    sound: str = Field(default="", description="Leave empty for almost every sentence. Only where a sound effect "
                       "would land a moment (a rocket launching, a cash register, a stamp on a contract, a factory "
                       "line starting), a few plain words for it, e.g. 'short rocket launch'. Never music, never a "
                       "voice, at most three in the whole video")
    icon: str = Field(default="", description="One Phosphor icon name (phosphoricons.com, kebab-case) for the thing "
                      "this sentence is about, e.g. 'airplane-tilt', 'factory', 'cpu', 'rocket-launch', 'shield-check', "
                      "'currency-dollar', 'robot', 'heartbeat', 'globe-hemisphere-west', 'buildings'")


class ShotPlans(BaseModel):
    shots: list[ShotPlan]


def _drawable(d: "DiagramSpec | None") -> bool:
    return bool(d) and d.kind != "none" and 1 <= len(d.items) <= 4


ICONS = Path(__file__).resolve().parents[1] / "video" / "node_modules" / "@iconify-json" / "ph" / "icons.json"
_icon_set: dict = {}


def icon_svg(name: str) -> str:
    """The filled Phosphor icon's SVG body (viewBox 0 0 256 256), or "" if the name matches nothing. Accepts close
    names ('airplane' finds 'airplane-fill'; 'gpu' finds an icon whose name contains it)."""
    import json
    if not _icon_set:
        try:
            _icon_set.update(json.loads(ICONS.read_text())["icons"])
        except (OSError, ValueError, KeyError):
            return ""
    n = re.sub(r"^(ph:|ph-)", "", (name or "").strip().lower()).replace(" ", "-")
    n = re.sub(r"-(bold|duotone|fill|light|thin|regular)$", "", n)
    if not n:
        return ""
    for k in (f"{n}-fill", n):
        if k in _icon_set:
            return _icon_set[k]["body"]
    hit = sorted((k for k in _icon_set if k.endswith("-fill") and n in k), key=len)
    return _icon_set[hit[0]]["body"] if hit else ""


class Pick(BaseModel):
    sentence: int
    images: list[int] = Field(description="Up to 3 candidate numbers that literally show what this sentence says, best first; empty if none fits")


class Picks(BaseModel):
    picks: list[Pick]


def sentences(scene: dict) -> list[dict]:
    """[{text, start, end}] from the scene's word timings, split at . ? !"""
    out, cur = [], []
    for w in scene.get("words") or []:
        cur.append(w)
        if re.search(r"[.?!][\"')]*$", w["text"]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [{"text": " ".join(w["text"] for w in s), "start": s[0]["start"], "end": s[-1]["end"]} for s in out if s]


def _img_urls(cfg, page: str, limit: int = 8) -> list[str]:
    soup, final = sourceshot._soup(cfg, page)
    if not soup:
        return []
    urls = []
    og = sourceshot._meta(soup, "og:image", "twitter:image")
    if og:
        urls.append(urljoin(final, og))
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not src and img.get("srcset"):
            src = img["srcset"].split(",")[-1].split()[0]
        if not src or src.startswith("data:"):
            continue
        alt = (img.get("alt") or "") + " " + " ".join(img.get("class") or [])
        if SKIP_IMG.search(src) or SKIP_IMG.search(alt):
            continue
        urls.append(urljoin(final, src))
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:limit]


def free_licence(credit: str) -> bool:
    """True when a Commons credit line names a licence the paper page may use (not NC, not ND)."""
    return bool(FREE_LICENCE.search(credit or "")) and not re.search(r"\bNC\b|\bND\b|-NC|-ND|non-?commercial", credit or "", re.I)


def _commons(cfg, query: str, n: int = 3) -> list[dict]:
    """Free-licensed photos for a search: [{url, credit}]."""
    try:
        r = _wm(COMMONS, params={
            "action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{query} filetype:bitmap",
            "gsrlimit": n * 3, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1280, "format": "json"})
        pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    except Exception as e:  # noqa: BLE001
        print(f"    commons search '{query}' failed: {type(e).__name__} {str(e)[:120]}", flush=True)
        return []
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = html.unescape(re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", "")))
        if not lic or re.search(r"fair use|non-free", lic, re.I) or (info.get("width") or 0) < 800:
            continue
        artist = html.unescape(re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", ""))).strip()[:40]
        out.append({"url": info.get("thumburl") or info.get("url"),
                    "credit": f"{artist}, {lic}, Wikimedia Commons" if artist else f"{lic}, Wikimedia Commons"})
        if len(out) >= n:
            break
    return out


def _ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _commons_video(cfg, query: str, n: int = 2) -> list[dict]:
    """Free-licensed video files for a search: [{url, credit, duration}]. The url is Commons' own transcode at about
    720p when there is one (originals can be 4K and hundreds of MB; ffmpeg reads only the 4 s it needs)."""
    try:
        r = _wm(COMMONS, params={
            "action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{query} filetype:video",
            "gsrlimit": n * 4, "prop": "videoinfo", "viprop": "url|extmetadata|size|derivatives", "format": "json"})
        pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    except Exception as e:  # noqa: BLE001
        print(f"    commons video search '{query}' failed: {type(e).__name__} {str(e)[:120]}", flush=True)
        return []
    out = []
    for p in pages:
        info = (p.get("videoinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", ""))
        dur = float(info.get("duration") or 0)
        if not lic or re.search(r"fair use|non-free", lic, re.I) or (dur and dur < 5) or not info.get("url"):
            continue
        url = info["url"]
        ders = [d for d in info.get("derivatives") or [] if d.get("src") and 360 <= (d.get("height") or 0) <= 1080
                and "video" in (d.get("type") or "")]
        if ders:  # closest to 720p, WebM over MP4 (a cut-off WebM still plays; an MP4 often keeps its index at the end)
            url = min(ders, key=lambda d: (abs((d.get("height") or 0) - 720), "webm" not in d.get("type", "")))["src"]
        elif (info.get("size") or 0) > 400_000_000:
            continue
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()[:40]
        out.append({"url": url, "duration": dur, "title": p.get("title", ""),
                    "credit": f"{artist}, {lic}, Wikimedia Commons" if artist else f"{lic}, Wikimedia Commons"})
        if len(out) >= n:
            break
    print(f"    commons video '{query}': {len(pages)} results, {len(out)} usable "
          f"{[v['title'][5:60] for v in out]}", flush=True)
    return out


EMBED = re.compile(r"(youtube\.com/(embed/|watch\?v=|shorts/)|youtu\.be/|player\.vimeo\.com/video/|vimeo\.com/\d|"
                   r"fast\.wistia\.(net|com)/embed|loom\.com/(embed|share)/)", re.I)


def _site_videos(cfg, page: str, limit: int = 3) -> list[str]:
    """Video on a page: its own MP4/WebM files, og:video, and YouTube/Vimeo/Wistia/Loom embeds (fetched with yt-dlp)."""
    soup, final = sourceshot._soup(cfg, page)
    if not soup:
        return []
    urls = []
    for m in soup.find_all("meta", attrs={"property": re.compile(r"^og:video(:url|:secure_url)?$")}):
        if m.get("content"):
            urls.append(urljoin(final, m["content"]))
    for v in soup.find_all(["video", "source"]):
        src = v.get("src") or v.get("data-src") or ""
        if src and re.search(r"\.(mp4|webm|mov|m3u8)(\?|$)", src, re.I):
            urls.append(urljoin(final, src))
    for tag in soup.find_all(["iframe", "a"]):
        src = tag.get("src") or tag.get("data-src") or tag.get("href") or ""
        if src and EMBED.search(src):
            urls.append(urljoin(final, src.split("?")[0] if "youtube.com/embed" in src else src))
    return list(dict.fromkeys(urls))[:limit]


def _ytdlp() -> list[str] | None:
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    try:
        import yt_dlp  # noqa: F401
        import sys
        return [sys.executable, "-m", "yt_dlp"]
    except ImportError:
        return None


_yt_blocked = [False]  # YouTube asked this runner to sign in (datacenter IPs): skip its downloads for the rest of the run


def _yt_cookies() -> list[str]:
    """yt-dlp --cookies from the optional YT_COOKIES secret (a Netscape cookies.txt of a throwaway Google account),
    which gets past YouTube's 'confirm you're not a bot' wall on GitHub's runners."""
    raw = os.environ.get("YT_COOKIES", "").strip()
    if not raw:
        return []
    path = Path(tempfile.gettempdir()) / "capmap-yt-cookies.txt"
    if not path.exists():
        path.write_text(raw if raw.endswith("\n") else raw + "\n")
    return ["--cookies", str(path)]


def _youtube_search(company: str, what: str, n: int = 2) -> list[tuple[str, str, float]]:
    """The company's own videos and news segments about it on YouTube: [(url, credit, duration)], titles must name it."""
    yd = _ytdlp()
    if not yd:
        return []
    out = []
    for q in (f'"{company}" {what}', f'"{company}" startup'):
        try:
            r = subprocess.run(yd + ["--flat-playlist", "--no-warnings", "--print", "%(url)s\t%(title)s\t%(duration)s\t%(channel)s",
                                     f"ytsearch8:{q}"], capture_output=True, text=True, timeout=60)
        except Exception as e:  # noqa: BLE001
            print(f"    youtube search failed: {type(e).__name__}", flush=True)
            return out
        if r.returncode:
            print(f"    youtube search failed: {r.stderr.strip()[-160:]}", flush=True)
            return out
        for line in r.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) < 4:
                continue
            url, title, dur, channel = parts[:4]
            try:
                d = float(dur)
            except ValueError:
                d = 0
            if company.lower() in title.lower() and 8 <= d <= 3600 and url not in [o[0] for o in out]:
                out.append((url, f"Video: {channel} (YouTube)", d))
        if len(out) >= n:
            break
    print(f"    youtube: {len(out)} videos naming {company}", flush=True)
    return out[:n]


def _stock(query: str, n: int = 2) -> list[dict]:
    """Stock footage of a subject from whichever free library has a key set: Pixabay, then Pexels."""
    return (_pixabay(query, n) or _pexels(query, n))[:n]


def _pixabay(query: str, n: int = 2) -> list[dict]:
    """Free stock footage (Pixabay Content License: free to use, no attribution required). Needs PIXABAY_API_KEY."""
    import os
    import requests
    key = os.getenv("PIXABAY_API_KEY")
    if not key:
        return []
    try:
        r = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": query[:100], "per_page": max(3, n * 2),
                                                                     "safesearch": "true", "order": "popular"}, timeout=30)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        print(f"    pixabay '{query}' failed: {type(e).__name__}", flush=True)
        return []
    out = []
    for h in r.json().get("hits", []):
        v = h.get("videos") or {}
        f = next((v[k] for k in ("medium", "large", "small") if (v.get(k) or {}).get("url") and 640 <= (v[k].get("width") or 0) <= 1920), None)
        if not f or (h.get("duration") or 0) < 5:
            continue
        out.append({"url": f["url"], "duration": float(h.get("duration") or 0), "credit": f"Video: {h.get('user', 'Pixabay')} / Pixabay"})
        if len(out) >= n:
            break
    print(f"    pixabay '{query}': {len(out)} clips", flush=True)
    return out


def _pexels(query: str, n: int = 2) -> list[dict]:
    """Free stock footage of a subject (Pexels license: free to use, no attribution required). Needs PEXELS_API_KEY."""
    import os
    import requests
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        return []
    try:
        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                         params={"query": query, "per_page": n * 2, "orientation": "landscape", "size": "medium"}, timeout=30)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        print(f"    pexels '{query}' failed: {type(e).__name__} {str(e)[:100]}", flush=True)
        return []
    out = []
    for v in r.json().get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and 640 <= (f.get("width") or 0) <= 1920]
        if not files or (v.get("duration") or 0) < 5:
            continue
        f = min(files, key=lambda f: abs((f.get("width") or 0) - 1280))
        out.append({"url": f["link"], "duration": float(v.get("duration") or 0),
                    "credit": f"Video: {(v.get('user') or {}).get('name', 'Pexels')} / Pexels"})
        if len(out) >= n:
            break
    print(f"    pexels '{query}': {len(out)} clips", flush=True)
    return out


VIDEO_BYTES = 60_000_000


def _fetch_video(url: str, dest: Path) -> float:
    """Download up to VIDEO_BYTES of a video politely (Wikimedia answers bursts with 429, so ffmpeg can't stream it):
    the share of the file we got, 0 on failure. A cut-off WebM/MP4 still plays from the start."""
    import time
    import requests
    for attempt in range(4):
        wait = longform._last[0] + 3.0 - time.time()
        if wait > 0:
            time.sleep(wait)
        longform._last[0] = time.time()
        try:
            with requests.get(url, headers=UA, stream=True, timeout=60) as r:
                if r.status_code == 429:
                    time.sleep(min(120, int(r.headers.get("Retry-After") or 20) * (attempt + 1)))
                    continue
                r.raise_for_status()
                total = int(r.headers.get("content-length") or 0)
                got = 0
                with open(dest, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                        got += len(chunk)
                        if got >= VIDEO_BYTES:
                            break
                return 1.0 if not total or got >= total else got / total
        except Exception as e:  # noqa: BLE001
            print(f"    video download failed {url[:90]}: {type(e).__name__} {str(e)[:100]}", flush=True)
            return 0
    print(f"    video download gave up after 429s: {url[:90]}", flush=True)
    _throttled[0] += 1
    return 0


_throttled = [0]  # Wikimedia gave up on us this many times this run: after 2, skip the remaining videos


def _clip(url: str, folder: Path, n: int, duration: float = 0):
    """A 4-second silent H.264 cut from a quarter of the way in (skipping title cards), 1080 wide, plus a still from
    its middle for the picker: (clip, still, w, h) or None."""
    from PIL import Image
    raw, out, still = folder / f"v{n}.src", folder / f"v{n}.mp4", folder / f"v{n}.jpg"
    if EMBED.search(url) or url.endswith(".m3u8"):
        # A hosted player: yt-dlp fetches only a 6-second section, from a quarter in (past intros and title cards).
        yd = _ytdlp()
        youtube = "youtu" in url
        if not yd or (youtube and _yt_blocked[0]):
            return None
        a = max(2.0, duration * 0.25) if duration else 8.0
        try:
            r = subprocess.run(yd + (_yt_cookies() if youtube else []) + ["--no-warnings", "--no-playlist", "-f", "bv*[height<=720][ext=mp4]/bv*[height<=720]/b[height<=720]/b",
                                     "--download-sections", f"*{a:.0f}-{a + 6:.0f}", "--force-keyframes-at-cuts",
                                     "-o", str(raw) + ".%(ext)s", url], capture_output=True, text=True, timeout=240)
            got = sorted(folder.glob(f"v{n}.src.*"))
            if r.returncode or not got:
                print(f"    yt-dlp failed {url[:90]}: {r.stderr.strip()[-160:]}", flush=True)
                if youtube and ("not a bot" in r.stderr or "cookies" in r.stderr):
                    _yt_blocked[0] = True
                    print("    YouTube wants a sign-in from this runner: skipping its videos (set YT_COOKIES to fix)", flush=True)
                for g in got:
                    g.unlink(missing_ok=True)
                return None
            got[0].rename(raw)
        except Exception as e:  # noqa: BLE001
            print(f"    yt-dlp failed {url[:90]}: {type(e).__name__}", flush=True)
            return None
        start = 0.5
    else:
        share = _fetch_video(url, raw)
        if not share:
            raw.unlink(missing_ok=True)
            return None
        have = duration * share if duration else 0
        start = max(1.0, min(have * 0.25, have - 5)) if have > 8 else (1.0 if have else 2.0)
    try:
        subprocess.run([_ffmpeg(), "-loglevel", "error", "-y", "-ss", f"{start:.1f}", "-i", str(raw), "-t", "4.5", "-an",
                        "-vf", "scale='min(1080,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                       check=True, timeout=180, capture_output=True)
        subprocess.run([_ffmpeg(), "-loglevel", "error", "-y", "-ss", "1.5", "-i", str(out), "-frames:v", "1", str(still)],
                       check=True, timeout=60, capture_output=True)
        w, h = Image.open(still).size
    except Exception as e:  # noqa: BLE001
        err = getattr(e, "stderr", b"") or b""
        print(f"    clip failed {url[:90]}: {type(e).__name__} {err.decode(errors='ignore').strip()[-160:]}", flush=True)
        out.unlink(missing_ok=True)
        still.unlink(missing_ok=True)
        return None
    finally:
        raw.unlink(missing_ok=True)
    if out.stat().st_size < 50_000 or w < 480:
        out.unlink(missing_ok=True)
        still.unlink(missing_ok=True)
        return None
    return out, still, w, h


def _load(cfg, url: str, folder: Path, n: int):
    """Download, keep only real photos (>= 600x400), save as JPEG: (path, w, h) or None."""
    from PIL import Image
    try:
        if "wikimedia.org" in url:
            r = _wm(url, timeout=60)  # Wikimedia throttles bursts: its polite client, with retries on 429
        else:
            r = sourceshot._get(cfg, url)
            r.raise_for_status()
        if not r.headers.get("content-type", "").startswith("image/") or len(r.content) < 15000:
            return None
        im = Image.open(io.BytesIO(r.content))
        im = im.convert("RGB")
    except Exception:
        return None
    w, h = im.size
    if w < 600 or h < 400 or w / h > 3.2 or h / w > 3.2:
        return None
    if max(w, h) > 1600:
        im.thumbnail((1600, 1600))
    out = folder / f"c{n}.jpg"
    im.save(out, "JPEG", quality=88)
    return out, im.size[0], im.size[1]


def _thumb(path: Path) -> str:
    from PIL import Image
    im = Image.open(path)
    im.thumbnail((640, 640))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return base64.b64encode(b.getvalue()).decode()


def candidates(cfg, ep: dict, queries: list[str], folder: Path, log=print) -> list[dict]:
    """[{path, w, h, credit, origin}] from the company's pages, articles about it and Commons."""
    folder.mkdir(parents=True, exist_ok=True)
    found, seen = [], set()
    site = (ep["company"].get("site") or "").strip()
    pages = []
    if site:
        base = site if site.startswith("http") else f"https://{site}"
        pages += [(base, f"Image: {urlparse(base).netloc}", "company")]
        pages += [(urljoin(base, p), f"Image: {urlparse(base).netloc}", "company") for p in ("/about", "/product", "/press")]
    src = ep["source"]["url"]
    # A breakdown's source is someone else's YouTube video: never take its frames or sound (Content ID, and the
    # format's promise is our own graphics), so neither the video page nor any YouTube search is used.
    no_youtube = ep.get("format") == "breakdown"
    if not no_youtube:
        pages.append((src, f"Image: {urlparse(src).netloc.replace('www.', '')}", "article"))
    # News about the company, not a namesake (an "Icarus" search returns video games): the headline must name the
    # company and share a word with what it does.
    name = ep["company"]["name"].lower()
    what = {w for w in re.findall(r"[a-z]{4,}", (ep["company"].get("what") or "").lower())} | {"startup", "raises", "funding", "combinator"}
    for a in news_search(cfg, f'"{ep["company"]["name"]}"')[:8]:
        title = a["title"].lower()
        if name in title and any(w in title for w in what) and not LOCKED.search(a["url"]):
            pages.append((a["url"], f"Image: {urlparse(a['url']).netloc.replace('www.', '')}", "article"))
    # Moving footage first, the story's own before anything generic (motionmedialabs plays the outlet's report of
    # the event): video on the company's pages and the articles, the company's YouTube videos and news segments
    # about it, then stock footage of the subject (Pexels), then Commons.
    vids = []
    queries = list(dict.fromkeys(q for q in queries if q))[:8]  # Wikimedia allows ~1 call per 3s: keep it to a minute
    log(f"    commons searches: {queries}")
    for page, credit, origin in pages:
        vids += [(u, credit.replace("Image", "Video"), f"{origin} video", 0) for u in _site_videos(cfg, page)]
    what_short = " ".join((ep["company"].get("what") or "").split()[:3])
    if not no_youtube:
        vids += [(u, credit, "youtube video about the company", d) for u, credit, d in _youtube_search(ep["company"]["name"], what_short)]
    for q in queries:
        vids += [(v["url"], v["credit"], "stock video", v["duration"]) for v in _stock(q)]
    for q in queries:
        vids += [(v["url"], "Video: " + v["credit"], "commons video", v["duration"]) for v in _commons_video(cfg, q)]
    if no_youtube:  # also the YouTube players embedded on the company's or the articles' pages
        vids = [v for v in vids if "youtu" not in v[0]]
    vids = list({v[0]: v for v in vids}.values())
    log(f"    video sources: {len(vids)} ({', '.join(sorted({v[2] for v in vids}))})")
    _throttled[0] = 0
    for u, credit, origin, dur in vids:
        if sum(1 for c in found if c.get("video")) >= 10:
            break
        if _throttled[0] >= 2 and "wikimedia.org" in u:
            if _throttled[0] == 2:
                log("    Wikimedia is rate-limiting video downloads: skipping the rest of its videos")
                _throttled[0] += 1
            continue
        got = _clip(u, folder, len(found), dur)
        if got:
            found.append({"path": got[1], "video": got[0], "w": got[2], "h": got[3], "credit": credit, "origin": origin, "url": u})
            log(f"    candidate {len(found) - 1}: {origin} {u[:120]}")
    urls = []
    for page, credit, origin in pages:
        for u in _img_urls(cfg, page, 6 if origin == "company" else 1):
            urls.append((u, credit, origin))
    for q in queries:
        for c in _commons(cfg, q):
            urls.append((c["url"], "Photo: " + c["credit"], "commons"))
    for u, credit, origin in urls:
        if len(found) >= 22:
            break
        if origin == "article" and re.search(r"(\.png|\.svg|logo)", urlparse(u).path.lower()):
            # Other outlets' PNG cards are headline graphics with words printed on them (Valkai, Dec 13: a
            # 'Valkai Raises $250m' card under a script that says $250M is the total). Their words are not checked.
            log(f"    skipped an article graphic: {u.split('?')[0][:120]}")
            continue
        got = _load(cfg, u, folder, len(found))
        if not got:
            continue
        digest = hashlib.md5(got[0].read_bytes()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        found.append({"path": got[0], "w": got[1], "h": got[2], "credit": credit, "origin": origin, "url": u})
        log(f"    candidate {len(found) - 1}: {origin} {u[:120]}")
    log(f"  b-roll: {len(found)} candidates ({sum(1 for c in found if c.get('video'))} video clips, "
        f"{sum(c['origin'] == 'commons' for c in found)} Commons photos)")
    return found


def _beats_for(scene: dict, sents: list[dict], picks: dict[int, list[int]], first: int, cands: list[dict],
               used_last: list[int], drawn: dict[int, dict] | None = None, settled: bool = False,
               paper_photos: dict[int, int] | None = None) -> list[dict]:
    """Beats over one scene: seconds relative to the scene start.

    The deal scene is the paper page: its receipt stays up on its own, so a sentence there is a diagram when one was
    planned, a taped photo when a picture fits, and otherwise the receipt lines ("card"). The take stays on that page
    until its last sentence (the question): a diagram where one was planned, otherwise the line as a quote.
    A second deal scene (settled) carries on that page with its receipt already down, so it works like the take:
    a diagram, otherwise the line as a quote.
    A drawn deal line with an archive photo (paper_photos: sentence -> candidate, a freely licensed Commons photo of
    the exact thing it names) opens on that photo, taped to the page, then the diagram takes over (Santi, Dec 12).
    """
    kind = scene["kind"]
    drawn = drawn or {}
    paper_photos = paper_photos or {}
    photos_here = 0
    beats = []
    stat_done = False
    for k, s in enumerate(sents):
        gi = first + k
        start, end = s["start"], (sents[k + 1]["start"] if k + 1 < len(sents) else scene["durationSec"])
        if kind in ("deal", "take") and gi in drawn and not (kind == "take" and k == len(sents) - 1):
            img = paper_photos.get(gi)
            if (kind == "deal" and img is not None and img < len(cands) and end - start >= PAPER_PHOTO_SOLO
                    and photos_here < PAPER_PHOTOS_MAX and img not in used_last):
                # Long enough for both: the photo, then the drawing. Shorter: the photo is the shot.
                cut = start + min(2.6, max(1.6, 0.45 * (end - start))) if end - start >= PAPER_PHOTO_MIN else end
                beats.append({"kind": "image", "from": start, "to": cut, "img": img, "sent": gi, "paper": True,
                              "text": s["text"], "s0": round(s["start"], 3), "s1": round(s["end"], 3)})
                used_last.append(img)
                photos_here += 1
                if cut >= end:
                    continue
                start = cut
            beats.append({"kind": "diagram", "from": start, "to": end, "diagram": drawn[gi], "text": s["text"],
                          "s0": round(s["start"], 3), "s1": round(s["end"], 3)})
            continue
        if (kind == "take" and k < len(sents) - 1) or (kind == "deal" and settled):
            # Still on the paper page: the line itself, in big ink, until the question goes back to the map.
            beats.append({"kind": "quote", "from": start, "to": end, "text": s["text"],
                          "s0": round(s["start"], 3), "s1": round(s["end"], 3)})
            continue
        if kind == "map" and end <= MAP_HOLD:
            beats.append({"kind": "globe", "from": start, "to": end})
            continue
        if kind == "map" and start < MAP_HOLD:
            beats.append({"kind": "globe", "from": start, "to": MAP_HOLD})
            start = MAP_HOLD
        if kind == "deal" and not stat_done and NUMBER.search(s["text"]):
            beats.append({"kind": "card", "from": start, "to": end})
            stat_done = True
            continue
        if kind == "take" and k == len(sents) - 1:
            beats.append({"kind": "card", "from": start, "to": end})
            continue
        # This sentence's own picks first; then its neighbours' (the box stays up, like motionmedialabs', instead of
        # dropping back to an empty map whenever one sentence has no exact match).
        # Only the story's own pictures (the company's, the articles') carry over to a neighbour. A stock clip or
        # Commons photo fits only the sentence it was picked for: a New York skyline picked for "based in New York"
        # ran under "led by Quadrille", a Paris firm (Adonis, Dec 14), and a San Francisco clip came back under
        # "in Ukraine" (Isengard, Dec 14).
        near = [i for g in (gi - 1, gi + 1, gi - 2, gi + 2) for i in picks.get(g, [])
                if i < len(cands) and cands[i].get("origin") not in GENERIC_ORIGINS]
        pool = [i for i in list(dict.fromkeys(picks.get(gi, []) + near)) if i < len(cands) and used_last.count(i) < MAX_USES]
        if kind == "deal" and stat_done and not [i for i in pool if not used_last or i != used_last[-1]]:
            # Nothing drawn and no picture: the line in ink on the page, not the bare receipt. A deal page with
            # neither held still for 7 seconds and the check before posting stopped it (Valkai, Dec 13).
            beats.append({"kind": "quote", "from": start, "to": end, "text": s["text"],
                          "s0": round(s["start"], 3), "s1": round(s["end"], 3)})
            continue
        n = max(1, round((end - start) / MAX_BEAT + 0.49))
        step = (end - start) / n
        for j in range(n):
            # Never the same picture twice in a row; nothing left that fits: back to the map (the box drops out).
            choice = [i for i in pool if (not used_last or i != used_last[-1]) and used_last.count(i) < MAX_USES]
            a, z = start + j * step, start + (j + 1) * step
            if not choice and kind == "deal" and stat_done:
                beats.append({"kind": "quote", "from": a, "to": z, "text": s["text"],
                              "s0": round(s["start"], 3), "s1": round(s["end"], 3)})
                continue
            if not choice:
                fallback = "card" if kind == "deal" and not stat_done else "globe"
                stat_done = stat_done or fallback == "card"
                beats.append({"kind": fallback, "from": a, "to": z})
                used_last.append(-1)
                continue
            choice.sort(key=lambda i: 0 if cands[i].get("video") else 1)
            img = choice[0]
            pool = pool[1:] + pool[:1] if pool and pool[0] == img else pool
            used_last.append(img)
            own = gi if img in picks.get(gi, []) else next((g for g in (gi - 1, gi + 1, gi - 2, gi + 2) if img in picks.get(g, [])), gi)
            beats.append({"kind": "image", "from": a, "to": z, "img": img, "sent": own,
                          "text": s["text"], "s0": round(s["start"], 3), "s1": round(s["end"], 3)})
    # Merge neighbours of the same non-image kind; fold too-short beats into the previous one.
    merged = []
    for b in beats:
        if merged and b["kind"] in ("card", "globe") and merged[-1]["kind"] == b["kind"]:
            merged[-1]["to"] = b["to"]
        elif merged and b["kind"] == "quote" and merged[-1]["kind"] == "quote" and merged[-1]["text"] == b["text"]:
            merged[-1]["to"] = b["to"]
        elif merged and b["to"] - b["from"] < MIN_BEAT * 0.6:
            merged[-1]["to"] = b["to"]
        else:
            merged.append(dict(b))
    # A card needs ~3 seconds to be read: borrow time from the next shot. Not on the deal paper, where the receipt
    # stays up the whole scene and a diagram must start on its own sentence.
    for i, b in enumerate(merged[:-1] if kind != "deal" else []):
        nxt = merged[i + 1]
        if b["kind"] == "card" and b["to"] - b["from"] < 2.8:
            new_to = min(b["from"] + 2.8, nxt["to"] - MIN_BEAT)
            if new_to > b["to"]:
                b["to"] = nxt["from"] = new_to
    return merged


def paper_photo_picks(paper: dict[int, str], picks: dict[int, list[int]], cands: list[dict]) -> dict[int, int]:
    """For each paper-page line with a search, the first pick that is a still Commons photo under a free licence."""
    out = {}
    for i in paper:
        for c in picks.get(i, []):
            if (c < len(cands) and cands[c].get("origin") == "commons" and not cands[c].get("video")
                    and free_licence(cands[c].get("credit", "")) and c not in out.values()):
                out[i] = c
                break
    return out


SHOTS_MODEL, SHOTS_EFFORT = "claude-sonnet-5-5", "medium"
MAX_SOUNDS = 3


def shot_model(cfg) -> tuple[str, str]:
    """The shot planner's model and effort: Sonnet 5.5 at medium (Santi, Dec 13), unless config says otherwise."""
    sp = (cfg.get("crew") or {}).get("shot_planner") or {}
    return sp.get("model", SHOTS_MODEL), sp.get("effort", SHOTS_EFFORT)


def plan_sounds(flat: list[dict], shots: dict, limit: int = MAX_SOUNDS) -> int:
    """Put the planner's sound ideas on their scenes as {at, want} (seconds from the scene start). score.cues makes them."""
    for x in flat:
        x["_scene"].pop("sounds", None)
    n = 0
    for i, x in enumerate(flat):
        sp = shots.get(i)
        want = (getattr(sp, "sound", "") or "").strip()
        if not want or n >= limit:
            continue
        x["_scene"].setdefault("sounds", []).append({"at": round(max(0.0, x["start"]), 3), "want": want[:60]})
        n += 1
    return n


def plan(cfg, ep: dict, log=print) -> dict:
    """Add scene beats (with b-roll images) to a narrated episode, plus the cover's cut-out. Never fails the render."""
    from .punch import attach
    ep = attach(cfg, ep, log)
    try:
        return _plan(cfg, ep, log)
    except Exception as e:  # noqa: BLE001
        skipped(f"b-roll: {type(e).__name__}: {str(e)[:200]}", log)
        return ep


def shot_prompt(ep: dict, scenes: list[dict]) -> tuple[list[dict], set, set, str]:
    """(sentences, the [explain] ones, the take's paper ones, the planner's prompt) for the shot planner."""
    p = _shot_parts(ep, scenes)
    return p["flat"], p["explain"], p["take_paper"], p["prompt"]


def _shot_parts(ep: dict, scenes: list[dict]) -> dict:
    """Everything _plan needs from the sentences: per (scene, its sentences), flat, settled, explain, take_paper,
    who and the planner's prompt. The sentence dicts in per and flat are the same objects."""
    per = [(s, [{**x, "scene": s["kind"], "_scene": s} for x in sentences(s)]) for s in scenes]
    flat = [x for _, ss in per for x in ss]
    # The take reasons on the same paper page until its question (Santi, Dec 11), so its sentences before the last
    # are drawn too; whatever isn't drawn there is set as a quote on the page, never searched for.
    take_idx = [i for i, x in enumerate(flat) if x.get("scene") == "take"]
    take_paper = set(take_idx[:-1])
    # A deal scene right after another deal scene stays on the same page (no receipt), so its lines are drawn or
    # quoted like the take's, never searched for.
    kinds = [s["kind"] for s in ep["scenes"]]
    settled = {id(s) for s in scenes if s["kind"] == "deal" and ep["scenes"].index(s) > 0
               and kinds[ep["scenes"].index(s) - 1] == "deal"}
    take_paper |= {i for i, x in enumerate(flat) if id(x.get("_scene")) in settled}
    explain = {i for i, x in enumerate(flat) if x.get("scene") == "deal"} | take_paper
    listing = "\n".join(f"{i}. {'[explain] ' if i in explain else ''}{x['text']}" for i, x in enumerate(flat))
    who = f"{ep['company']['name']}: {ep['company']['what']}"
    return dict(per=per, flat=flat, settled=settled, explain=explain, take_paper=take_paper, who=who, prompt=(
            f"A short video about {who}. For each narration sentence, say what a picture on screen should show so the "
            "viewer sees what is being said (the product, the machine, the place, the customer, the problem), and one "
            "Phosphor icon for it (shown as a badge on the footage). Then a "
            "Wikimedia Commons search that would find real footage or a real photo of that subject. Search for specific named "
            "things (the aircraft model, the leader, the landmark, the chip), the kind of subject news footage exists "
            "for; a sentence about money or valuation shows the investor or the product, never cash.\n\n"
            "Sentences marked [explain] say what the company does, or why the money matters. They are drawn, not "
            "photographed: on a paper page, "
            "with simple ink icons, so give each one a diagram (flow, stack, compare, checklist or meter) built only from "
            "what that sentence says. Leave its search empty, except when the sentence names one specific real thing "
            "that real archive photos exist of (a named rocket, lander, aircraft, chip or machine, e.g. 'New Glenn "
            "rocket'): then give that search, and a photo of it may open the drawing. Never a person, a logo, a city "
            "or a generic thing. People, places and investors stay on the map, so a "
            "diagram never names an investor or a city. Pick the kind that fits the sentence's shape: a process is a "
            "flow, layers of technology a stack, a before and after with figures a compare, a list of what it does a "
            "checklist, one striking spoken figure a meter. Use kind none for a question or a line a drawing can't "
            "help.\n\nYou are also the sound designer: give a sound only to the one to three sentences where a real "
            "sound effect would make the moment land, and leave every other sound empty.\n\n" + listing))


def _plan(cfg, ep: dict, log) -> dict:
    from .write import _client
    scenes = [s for s in ep["scenes"] if s["kind"] in ("map", "deal", "take") and s.get("words")]
    if not scenes:
        return ep
    parts = _shot_parts(ep, scenes)
    per, flat, settled, explain, take_paper, who, prompt = (parts[k] for k in (
        "per", "flat", "settled", "explain", "take_paper", "who", "prompt"))
    model, effort = shot_model(cfg)
    shots, best = {}, -1
    for attempt in range(2):  # every published video needs drawings (Santi, Dec 13): ask once more if none came back
        msg = _client().messages.parse(
            model=model, max_tokens=4000, output_config={"effort": effort},
            messages=[{"role": "user", "content": prompt}],
            output_format=ShotPlans,
        )
        got = {s.sentence: s for s in (msg.parsed_output.shots if msg.parsed_output else [])}
        n = sum(1 for i in explain if i in got and _drawable(got[i].diagram))
        if n > best:
            shots, best = got, n
        if best >= min(2, len(explain)):
            break
        log(f"  shot planner drew {n} of {len(explain)} [explain] lines; asking again")
    if (cfg.get("crew") or {}).get("sound_cues", True):
        n = plan_sounds(flat, shots)
        if n:
            log(f"  sound cues planned: {n}")
    public = Path(cfg["render"]["video_dir"]) / "public"
    folder = public / "episodes" / ep["id"] / "broll"
    shutil.rmtree(folder, ignore_errors=True)
    drawn = {i: s.diagram.model_dump() for i, s in shots.items() if i in explain and _drawable(s.diagram)}
    queries = [s.commons_query for i, s in shots.items() if i not in drawn and i not in take_paper]
    # Archive photos for the paper page: only the first deal scene's drawn lines (the take and a second deal page
    # stay ink), and only when the planner named a real, photographed thing.
    paper = {i: shots[i].commons_query.strip() for i in drawn if i in explain and i not in take_paper
             and shots[i].commons_query.strip()}
    queries = [q for q in queries if q.strip()][:5] + list(paper.values())[:3] + [q for q in queries if q.strip()][5:]
    cands = candidates(cfg, ep, queries, folder, log) if any(q.strip() for q in queries) else []
    if not cands and not drawn and not take_paper:
        skipped(f"b-roll for {ep.get('id', 'video')}: no usable pictures", log)
        return ep
    content = []
    for i, c in enumerate(cands):
        kind = "VIDEO CLIP, a still from it" if c.get("video") else "photo"
        content += [{"type": "text", "text": f"Candidate {i} ({kind}; {c['origin']}, {c['credit']}):"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": _thumb(c["path"])}}]
    content.append({"type": "text", "text": (
        f"These are candidate pictures for a short video about {who}. Narration sentences, with what each should "
        "show:\n" + "\n".join(f"{i}. {'[paper] ' if i in paper else ''}{x['text']}  [show: "
                               f"{paper.get(i) or (shots[i].shows if i in shots else '?')}]" for i, x in enumerate(flat))
        + "\n\nFor each sentence, list up to 3 candidates that literally show what it says, best first. Rules: a "
        "VIDEO CLIP of the right subject beats any photo (moving footage is the point: the actual aircraft flying, "
        "the leader speaking, the place). Best of all is footage of the story itself: the company's own video "
        "(origin 'company video' or 'youtube video about the company': its product, demo, founders, news segment), "
        "then 'stock video' or 'commons video' of the exact subject; the company's own product photos and screenshots come next; a Commons photo must show the "
        "actual subject (the right aircraft, place or object), not a loose association; Never a picture with words or numbers printed on it (a headline card, a '$250M' banner, a press-release graphic): its words are not fact-checked and can contradict the script. no logos, no text-heavy "
        "graphics, no blurry or tiny pictures, no watermarks; generic stock scenes (handshakes, people typing, "
        "office meetings, a city skyline unless the sentence is about that city, servers unless the sentence is about "
        "chips, GPUs or compute) are never a match; a person only if the picture's own source makes clear "
        "who it is and the sentence is about them or their company. Leave a sentence empty rather than force a bad "
        "match. Use each good picture where it fits best; the same picture may serve two sentences. A sentence marked "
        "[paper] takes only a 'commons' photo (never a video, a company or article picture) that plainly shows "
        "exactly the named thing in its [show: ...]; anything less, leave it empty, and a drawing is used instead.")})
    picks = {}
    if cands:
        msg = _client().messages.parse(model=model, max_tokens=3000, output_config={"effort": effort},
                                       messages=[{"role": "user", "content": content}], output_format=Picks)
        picks = {p.sentence: p.images for p in (msg.parsed_output.picks if msg.parsed_output else [])}
    paper_photos = paper_photo_picks(paper, picks, cands)
    if paper:
        log(f"  paper photos: {len(paper_photos)} of {len(paper)} drawn lines with a search ({paper})")
    used, keep = [], {}
    first = 0
    for scene, ss in per:
        scene["shots"] = _beats_for(scene, ss, picks, first, cands, used, drawn, settled=id(scene) in settled,
                                    paper_photos=paper_photos)
        first += len(ss)
    # Copy only the images in use, under stable names, and point the beats at them.
    for scene, _ in per:
        for b in scene["shots"]:
            if b["kind"] != "image":
                continue
            c = cands[b.pop("img")]
            sp = shots.get(b.pop("sent", -1))
            if sp:
                # The label is what the planner wanted the shot to show, not what a stock or Commons picture shows:
                # "FIELD TESTS IN UKRAINE" over a stock soldier (Edgerun, Dec 13) read as the company's own tests.
                # Only the company's own pictures and videos carry it.
                if c.get("origin", "").startswith("company"):
                    b["label"] = sp.shows
                svg = icon_svg(sp.icon)
                if svg:
                    b["icon"] = svg
            if c["path"] not in keep:
                keep[c["path"]] = len(keep)
            b.update({"image": c["path"].relative_to(public).as_posix(), "w": c["w"], "h": c["h"], "credit": c["credit"]})
            if c.get("video"):
                b["video"] = c["video"].relative_to(public).as_posix()
            b["from"], b["to"] = round(b["from"], 3), round(b["to"], 3)
    n_img = sum(b["kind"] == "image" for s, _ in per for b in s["shots"])
    log(f"  b-roll: {n_img} image shots from {len(keep)} pictures; "
        + "; ".join(f"{s['kind']} {''.join('I' if b['kind'] == 'image' else b['kind'][0].upper() for b in s['shots'])}" for s, _ in per))
    for s, _ in per:
        for b in s["shots"]:
            if b["kind"] == "image":
                log(f"    {s['kind']} {b['from']:.1f}-{b['to']:.1f}s: {'VIDEO ' if b.get('video') else ''}{b['credit']} {b['image'].rsplit('/', 1)[-1]}")
    for c in cands:
        if c["path"] not in keep:
            c["path"].unlink(missing_ok=True)
            if c.get("video"):
                c["video"].unlink(missing_ok=True)
    return ep


# The 24-hour reel: one footage box per deal, above its card, showing what the company makes or works on.

class DealShot(BaseModel):
    deal: int
    shows: str = Field(description="What the footage shows, under 7 words; it is the on-screen label, e.g. "
                       "'F-35 fighter jets', 'Natural gas plant', 'Car dealership service bay'")
    queries: list[str] = Field(description="1-2 Wikimedia Commons searches (2-4 words) for real footage or a photo "
                               "of a specific, nameable subject this company works on: the machine, the product type, "
                               "the place, e.g. 'F-35 assembly line', 'LNG tanker', 'Tesla service center'. Never "
                               "money, keyboards, screens, offices or other generic props")
    icon: str = Field(default="", description="One Phosphor icon name (kebab-case) for what the company does, e.g. "
                      "'airplane-tilt', 'factory', 'cpu', 't-shirt', 'car', 'heartbeat'")
    explains: str = Field(default="", description="The exact words of this deal's narration that say what the company "
                          "does, copied word for word, without its name, the money or the investors, e.g. 'breaks up "
                          "kidney stones with no anesthesia and no incision'. Empty if the narration never says it")
    diagram: DiagramSpec = Field(description="Required. An ink drawing on a paper page of what the company does, built "
                                 "only from those words; kind none only if the narration never says what it does")


class DealShots(BaseModel):
    shots: list[DealShot]


class DealPick(BaseModel):
    images: list[int] = Field(description="Up to 2 candidate numbers that literally show what this company makes or "
                              "works on, best first; empty if none fits")


PAGE_LAND = 1.5  # the camera reaches the company's city before its page opens
PAGE_MIN = 3.0  # a page is up long enough to read its drawing
PAGE_MAP = 1.6  # and closes in time for the money to be said over the map
PAGE_CARD = 2.8  # the map card with the money reads this long before the page may open
PAGE_BREAK = 1.5  # and waits up to this long for a sentence or clause break to open on
MONEY = re.compile(r"\d|\$|€|£|million|billion|thousand|series|seed|led|valued|round", re.I)


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9$%]", "", t.lower())


def page_beat(scene: dict, explains: str, diagram: dict | None) -> dict | None:
    """The roundup deal's paper page: open while the narrator says what the company does, closed again before the
    scene ends so the map has the money. None when there is nothing to draw or the words aren't in the narration."""
    if not diagram or diagram.get("kind") in (None, "none", "meter") or not 1 <= len(diagram.get("items") or []) <= 4:
        return None
    words = scene.get("words") or []
    want = [t for t in (_norm(x) for x in explains.split()) if t]
    if not words or len(want) < 2:
        return None
    have = [_norm(w["text"]) for w in words]
    n, best = len(want), (0.0, -1)
    for i in range(0, max(1, len(have) - n + 1)):
        win = have[i:i + n]
        score = sum(a == b for a, b in zip(win, want)) / n
        if score > best[0]:
            best = (score, i)
    if best[0] < 0.7:
        return None
    i = best[1]
    j = min(len(words), i + n) - 1
    dur = float(scene.get("durationSec") or words[-1]["end"] + 0.35)
    a = max(PAGE_LAND, words[i]["start"] - 0.2)
    # Santi, Dec 11: pages were up only for the last 3 to 4 s of a company, so open the page at the first sentence or
    # clause break once the card has been read and the amount said, not only when the explanation starts.
    amt = next((k for k, w in enumerate(words[:i]) if MONEY.search(w["text"])), None)
    floor = max(PAGE_LAND + PAGE_CARD, words[amt]["end"] + 1.0 if amt is not None else 0.0)
    after = [(k, w) for k, w in enumerate(words[:i]) if k and w["start"] >= floor]
    brk = next((w["start"] - 0.1 for k, w in after if re.search(r"[.,;:!?]$", words[k - 1]["text"])), None)
    if brk is not None and brk <= floor + PAGE_BREAK:
        a = min(a, brk)
    elif after:
        a = min(a, after[0][1]["start"] - 0.1)
    # Money said after the explanation (an older line order) gets the map back; otherwise the page runs on until
    # the camera leaves for the next company.
    money_after = any(MONEY.search(w["text"]) for w in words[j + 1:])
    b = min(max(words[j]["end"] + 0.5, a + PAGE_MIN), dur - (PAGE_MAP if money_after else 0.1))
    if b - a < 2.2:
        return None
    d = {**diagram, "items": [{**it, "value": ""} for it in diagram["items"]]}
    if d["kind"] != "flow":
        d["blocked"] = -1
    return {"kind": "diagram", "from": round(a, 3), "to": round(b, 3), "diagram": d,
            "text": " ".join(w["text"] for w in words[i:j + 1])}


def plan_roundup(cfg, ep: dict, log=print) -> dict:
    """Footage for each deal of a narrated roundup (scene["shots"]). Never fails the render."""
    try:
        return _plan_roundup(cfg, ep, log)
    except Exception as e:  # noqa: BLE001
        skipped(f"roundup b-roll: {type(e).__name__}: {str(e)[:200]}", log)
        return ep


def _plan_roundup(cfg, ep: dict, log) -> dict:
    from .write import _client
    deals = ep["deals"]
    scenes = {s["deal"]: s for s in ep["scenes"] if s["kind"] == "deal" and s.get("deal") is not None}
    model, _ = shot_model(cfg)  # Sonnet 5.5; each call keeps its own effort
    listing = "\n".join(f"{n}. {d['company']} ({d['what']}): {scenes[n]['narration'] if n in scenes else ''}"
                        for n, d in enumerate(deals))
    msg = _client().messages.parse(
        model=model, max_tokens=2000, output_config={"effort": "low"},
        messages=[{"role": "user", "content": (
            "A fast news reel reads one funding round per line. Each company gets the map (where it is, how much, who "
            "led) and then its own paper page that explains what it does with a simple ink diagram (Santi, Dec 11: "
            "\"map, company beige page with explanation, transition to map, new company, new beige page\"). For each "
            "deal: copy the words of its narration that say what the company does, and draw them as a diagram (flow, "
            "stack, compare or checklist, 2-4 items) built only from those words. Pick the kind that fits: a process is "
            "a flow (who acts, what the product does, what comes out), layers of technology a stack, a before and after "
            "a compare, a list of what it does a checklist. Money, investors, valuations and cities stay on the map, so "
            "a diagram never names them and leaves every value empty. Use kind none if the words can't be drawn. "
            "Also say what footage would show what the company does (the jet, the factory, the product, the place), "
            "with Wikimedia Commons searches for it, used only when there is no diagram. Specific named things find "
            "real footage; never cash or generic office scenes.\n\n"
            + listing)}],
        output_format=DealShots,
    )
    plans = {s.deal: s for s in (msg.parsed_output.shots if msg.parsed_output else [])}
    public = Path(cfg["render"]["video_dir"]) / "public"
    root = public / "episodes" / ep["id"] / "broll"
    shutil.rmtree(root, ignore_errors=True)
    _throttled[0] = 0
    summary = []
    for n, d in enumerate(deals):
        sc, sp = scenes.get(n), plans.get(n)
        if not sc or not sp or not sc.get("durationSec"):
            summary.append("-")
            continue
        page = page_beat(sc, sp.explains, sp.diagram.model_dump() if sp.diagram else None)
        if page:
            sc["shots"] = [page]
            summary.append("D")
            log(f"    {d['company']}: page {page['from']:.1f}-{page['to']:.1f}s, {page['diagram']['kind']} "
                f"'{page['diagram']['title']}'")
            continue
        folder = root / f"d{n}"
        folder.mkdir(parents=True, exist_ok=True)
        queries = [q for q in sp.queries if q][:2]
        found = []
        vids = [{"url": u, "credit": c, "duration": du} for u, c, du in _youtube_search(d["company"], " ".join(d["what"].split()[:3]), n=1)]
        vids += [v for q in queries for v in _stock(q, n=1)]
        vids += [{**v, "credit": "Video: " + v["credit"]} for q in queries for v in _commons_video(cfg, q, n=1)]
        for v in vids[:4]:
            if _throttled[0] >= 2 and "wikimedia.org" in v["url"]:
                continue
            got = _clip(v["url"], folder, len(found), v["duration"])
            if got:
                found.append({"path": got[1], "video": got[0], "w": got[2], "h": got[3], "credit": v["credit"]})
        urls = []
        if d.get("url"):
            urls += [(u, f"Image: {urlparse(d['url']).netloc.replace('www.', '')}") for u in _img_urls(cfg, d["url"], 1)]
        urls += [(c["url"], "Photo: " + c["credit"]) for q in queries for c in _commons(cfg, q, n=2)]
        seen = set()
        for u, credit in urls:
            if len(found) >= 7:
                break
            got = _load(cfg, u, folder, len(found))
            if not got:
                continue
            digest = hashlib.md5(got[0].read_bytes()).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            found.append({"path": got[0], "w": got[1], "h": got[2], "credit": credit})
        if not found:
            skipped(f"roundup b-roll for {d['company']}: no usable pictures", log)
            summary.append("0")
            continue
        content = []
        for i, c in enumerate(found):
            kind = "VIDEO CLIP, a still from it" if c.get("video") else "photo"
            content += [{"type": "text", "text": f"Candidate {i} ({kind}; {c['credit']}):"},
                        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": _thumb(c["path"])}}]
        content.append({"type": "text", "text": (
            f"{d['company']}: {d['what']}. Narration: {sc['narration']}\nIt should show: {sp.shows}.\n\n"
            "Pick up to 2 candidates that literally show what this company makes or works on, best first. A VIDEO CLIP "
            "of the right subject beats any photo. Never a picture with words or numbers printed on it (a headline card, a '$250M' banner, a press-release graphic): its words are not fact-checked and can contradict the script. No logos, no text-heavy graphics, no blurry pictures, no watermarks, "
            "no generic stock (handshakes, people typing, offices, skylines, cash), no person unless the picture's own "
            "source makes clear who it is and they matter to this deal. Empty if nothing truly fits.")})
        pick = _client().messages.parse(model=model, max_tokens=500, output_config={"effort": "low"},
                                        messages=[{"role": "user", "content": content}], output_format=DealPick)
        idx = [i for i in (pick.parsed_output.images if pick.parsed_output else []) if 0 <= i < len(found)]
        idx = list(dict.fromkeys(idx))[:2]
        dur = float(sc["durationSec"])
        if dur < 5 and len(idx) > 1:
            idx = idx[:1]
        shots = []
        start = 0.2
        seg = (dur - start) / max(1, len(idx))
        for k, i in enumerate(idx):
            c = found[i]
            b = {"kind": "image", "from": round(start + k * seg, 3), "to": round(start + (k + 1) * seg, 3),
                 "image": c["path"].relative_to(public).as_posix(), "w": c["w"], "h": c["h"],
                 "credit": c["credit"], "label": sp.shows}
            if icon_svg(sp.icon):
                b["icon"] = icon_svg(sp.icon)
            if c.get("video"):
                b["video"] = c["video"].relative_to(public).as_posix()
            shots.append(b)
        sc["shots"] = shots
        keep = {found[i]["path"] for i in idx}
        for c in found:
            if c["path"] not in keep:
                c["path"].unlink(missing_ok=True)
                if c.get("video"):
                    c["video"].unlink(missing_ok=True)
        summary.append("".join("V" if s.get("video") else "P" for s in shots) or "0")
        for s in shots:
            log(f"    {d['company']}: {'VIDEO ' if s.get('video') else ''}{s['label']} ({s['credit']})")
    log(f"  roundup b-roll per deal: {' '.join(summary)} (D paper page, V video, P photo, 0 none)")
    return ep
