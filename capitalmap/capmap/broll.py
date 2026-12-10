"""B-roll for the shorts: a cut every 2-3 seconds that shows what the narrator is talking about.

Santi, Dec 9 2026: "we sit there on the stats so much while talking about planes and don't show their planes".
After narration (word timings known), each sentence of the map/deal/take scenes gets a picture of its subject:

1. Claude reads the sentences and says what each one should show, with a Wikimedia Commons search for it.
2. Candidates: the company's own site and press pages, the og:images of the source and open news articles about it,
   and free-licensed Wikimedia Commons photos for those searches.
3. Claude looks at the candidates and assigns to each sentence only images that literally show what it says
   (no logos, no unrelated stock, never a person passed off as someone else).
4. Sentences become beats of at most ~3 seconds (long ones are split across images or camera moves); the amount
   sentence stays the animated deal card, and the take's final question stays the take card.

Any failure leaves the episode as it was: the video still renders with the globe and cards.
"""
import base64
import hashlib
import io
import re
import shutil
from pathlib import Path
from urllib.parse import urljoin, urlparse

from pydantic import BaseModel, Field

from . import sourceshot
from .fetch import LOCKED, news_search

MAX_BEAT = 3.0  # seconds on one shot before a cut
MIN_BEAT = 1.2
MAP_HOLD = 6.0  # the map scene keeps the globe while the investor arcs draw
COMMONS = "https://commons.wikimedia.org/w/api.php"
NUMBER = re.compile(r"\b(\d|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
                    r"forty|fifty|sixty|seventy|eighty|ninety|hundred)\b.*\b(million|billion|thousand)\b", re.I)
SKIP_IMG = re.compile(r"logo|icon|favicon|sprite|badge|avatar|placeholder|pixel|tracking|\.svg|\.gif", re.I)


class ShotPlan(BaseModel):
    sentence: int
    shows: str = Field(description="What the picture should show, concretely, in under 10 words")
    commons_query: str = Field(description="2-4 word Wikimedia Commons search for a real photo of it, e.g. "
                               "'Lockheed U-2', 'solar powered aircraft', 'data center servers'. Empty if only the "
                               "company's own images could show it (its product UI, its team)")


class ShotPlans(BaseModel):
    shots: list[ShotPlan]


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


def _commons(cfg, query: str, n: int = 3) -> list[dict]:
    """Free-licensed photos for a search: [{url, credit}]."""
    try:
        r = sourceshot._get(cfg, COMMONS, params={
            "action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{query} filetype:bitmap",
            "gsrlimit": n * 3, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1280, "format": "json"})
        pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    except Exception:
        return []
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", ""))
        if not lic or re.search(r"fair use|non-free", lic, re.I) or (info.get("width") or 0) < 800:
            continue
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()[:40]
        out.append({"url": info.get("thumburl") or info.get("url"),
                    "credit": f"{artist}, {lic}, Wikimedia Commons" if artist else f"{lic}, Wikimedia Commons"})
        if len(out) >= n:
            break
    return out


def _load(cfg, url: str, folder: Path, n: int):
    """Download, keep only real photos (>= 600x400), save as JPEG: (path, w, h) or None."""
    from PIL import Image
    try:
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
    pages.append((src, f"Image: {urlparse(src).netloc.replace('www.', '')}", "article"))
    for a in news_search(cfg, f'"{ep["company"]["name"]}"')[:6]:
        if not LOCKED.search(a["url"]):
            pages.append((a["url"], f"Image: {urlparse(a['url']).netloc.replace('www.', '')}", "article"))
    urls = []
    for page, credit, origin in pages:
        for u in _img_urls(cfg, page, 6 if origin == "company" else 1):
            urls.append((u, credit, origin))
    for q in dict.fromkeys(q for q in queries if q):
        for c in _commons(cfg, q):
            urls.append((c["url"], "Photo: " + c["credit"], "commons"))
    for u, credit, origin in urls:
        if len(found) >= 20:
            break
        got = _load(cfg, u, folder, len(found))
        if not got:
            continue
        digest = hashlib.md5(got[0].read_bytes()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        found.append({"path": got[0], "w": got[1], "h": got[2], "credit": credit, "origin": origin, "url": u})
        log(f"    candidate {len(found) - 1}: {origin} {u[:120]}")
    log(f"  b-roll: {len(found)} candidate images ({sum(c['origin'] == 'commons' for c in found)} from Commons)")
    return found


def _beats_for(scene: dict, sents: list[dict], picks: dict[int, list[int]], first: int, cands: list[dict],
               used_last: list[int]) -> list[dict]:
    """Beats over one scene: seconds relative to the scene start."""
    kind = scene["kind"]
    beats = []
    stat_done = False
    for k, s in enumerate(sents):
        gi = first + k
        start, end = s["start"], (sents[k + 1]["start"] if k + 1 < len(sents) else scene["durationSec"])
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
        pool = [i for i in picks.get(gi, []) if i < len(cands)]
        if not pool and beats and beats[-1]["kind"] == "image":
            pool = [beats[-1]["img"]]  # nothing fits: stay on the last picture with a new camera move
        if not pool:
            beats.append({"kind": "card" if kind != "map" else "globe", "from": start, "to": end})
            continue
        n = max(1, round((end - start) / MAX_BEAT + 0.49))
        step = (end - start) / n
        for j in range(n):
            choice = [i for i in pool if not used_last or i != used_last[-1]] or pool
            img = choice[j % len(choice)]
            used_last.append(img)
            beats.append({"kind": "image", "from": start + j * step, "to": start + (j + 1) * step, "img": img})
    # Merge neighbours of the same non-image kind; fold too-short beats into the previous one.
    merged = []
    for b in beats:
        if merged and b["kind"] != "image" and merged[-1]["kind"] == b["kind"]:
            merged[-1]["to"] = b["to"]
        elif merged and b["to"] - b["from"] < MIN_BEAT * 0.6:
            merged[-1]["to"] = b["to"]
        else:
            merged.append(dict(b))
    # A card needs ~3 seconds to be read: borrow time from the next shot.
    for i, b in enumerate(merged[:-1]):
        nxt = merged[i + 1]
        if b["kind"] == "card" and b["to"] - b["from"] < 2.8:
            new_to = min(b["from"] + 2.8, nxt["to"] - MIN_BEAT)
            if new_to > b["to"]:
                b["to"] = nxt["from"] = new_to
    return merged


def plan(cfg, ep: dict, log=print) -> dict:
    """Add scene beats (with b-roll images) to a narrated episode. Never fails the render."""
    try:
        return _plan(cfg, ep, log)
    except Exception as e:  # noqa: BLE001
        log(f"  b-roll skipped: {type(e).__name__}: {str(e)[:200]}")
        return ep


def _plan(cfg, ep: dict, log) -> dict:
    from .write import _client
    scenes = [s for s in ep["scenes"] if s["kind"] in ("map", "deal", "take") and s.get("words")]
    if not scenes:
        return ep
    per = [(s, sentences(s)) for s in scenes]
    flat = [x for _, ss in per for x in ss]
    listing = "\n".join(f"{i}. {x['text']}" for i, x in enumerate(flat))
    model = cfg.get("writer", {}).get("model", "claude-opus-5-5")
    who = f"{ep['company']['name']}: {ep['company']['what']}"
    msg = _client().messages.parse(
        model=model, max_tokens=3000, output_config={"effort": "low"},
        messages=[{"role": "user", "content": (
            f"A short video about {who}. For each narration sentence, say what a picture on screen should show so the "
            "viewer sees what is being said (the product, the machine, the place, the customer, the problem). Then a "
            "Wikimedia Commons search that would find a real photo of that subject.\n\n" + listing)}],
        output_format=ShotPlans,
    )
    shots = {s.sentence: s for s in (msg.parsed_output.shots if msg.parsed_output else [])}
    public = Path(cfg["render"]["video_dir"]) / "public"
    folder = public / "episodes" / ep["id"] / "broll"
    shutil.rmtree(folder, ignore_errors=True)
    cands = candidates(cfg, ep, [s.commons_query for s in shots.values()], folder, log)
    if not cands:
        return ep
    content = []
    for i, c in enumerate(cands):
        content += [{"type": "text", "text": f"Candidate {i} ({c['origin']}, {c['credit']}):"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": _thumb(c["path"])}}]
    content.append({"type": "text", "text": (
        f"These are candidate pictures for a short video about {who}. Narration sentences, with what each should "
        "show:\n" + "\n".join(f"{i}. {x['text']}  [show: {shots[i].shows if i in shots else '?'}]" for i, x in enumerate(flat))
        + "\n\nFor each sentence, list up to 3 candidates that literally show what it says, best first. Rules: the "
        "company's own product photos and screenshots beat everything when they fit; a Commons photo must show the "
        "actual subject (the right aircraft, place or object), not a loose association; no logos, no text-heavy "
        "graphics, no blurry or tiny pictures, no watermarks; a person only if the picture's own source makes clear "
        "who it is and the sentence is about them or their company. Leave a sentence empty rather than force a bad "
        "match. Use each good picture where it fits best; the same picture may serve two sentences.")})
    msg = _client().messages.parse(model=model, max_tokens=3000, output_config={"effort": "medium"},
                                   messages=[{"role": "user", "content": content}], output_format=Picks)
    picks = {p.sentence: p.images for p in (msg.parsed_output.picks if msg.parsed_output else [])}
    used, keep = [], {}
    first = 0
    for scene, ss in per:
        scene["shots"] = _beats_for(scene, ss, picks, first, cands, used)
        first += len(ss)
    # Copy only the images in use, under stable names, and point the beats at them.
    for scene, _ in per:
        for b in scene["shots"]:
            if b["kind"] != "image":
                continue
            c = cands[b.pop("img")]
            if c["path"] not in keep:
                keep[c["path"]] = len(keep)
            b.update({"image": c["path"].relative_to(public).as_posix(), "w": c["w"], "h": c["h"], "credit": c["credit"]})
            b["from"], b["to"] = round(b["from"], 3), round(b["to"], 3)
    n_img = sum(b["kind"] == "image" for s, _ in per for b in s["shots"])
    log(f"  b-roll: {n_img} image shots from {len(keep)} pictures; "
        + "; ".join(f"{s['kind']} {''.join('I' if b['kind'] == 'image' else b['kind'][0].upper() for b in s['shots'])}" for s, _ in per))
    for s, _ in per:
        for b in s["shots"]:
            if b["kind"] == "image":
                log(f"    {s['kind']} {b['from']:.1f}-{b['to']:.1f}s: {b['credit']} {b['image'].rsplit('/', 1)[-1]}")
    for c in cands:
        if c["path"] not in keep:
            c["path"].unlink(missing_ok=True)
    return ep
