"""Long-form (16:9) episodes: narrate, add logos/portraits/music, render, make the thumbnail, and hand it to Postiz.

  python -m capmap.longform longform/sequoia.json                       # narrate + render + preview link
  python -m capmap.longform longform/sequoia.json --audio-from FILE     # reuse a narrated JSON (no ElevenLabs credits)
  python -m capmap.longform longform/sequoia.json --silent              # layout check, no narration
  python -m capmap.longform longform/sequoia.json --publish             # also post it on YouTube through Postiz

GitHub splits the work: --stage prep (narration, assets, music, thumbnail, frame count), a matrix of
`remotion render --frames=a-b` chunks plus one audio-only render, an ffmpeg join, then --stage finish.

Every long-form goes through the packaging and script skills (.claude/skills) before narration: see longform/README.md.
"""
import argparse
import copy
import html
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import config, score, sourceshot
from .render import _prep, _run, render
from .tts import narrate

FPS = 30
PAD = 0.35  # must match timing.ts
WPS = 2.8
# Wikimedia asks bots for a way to reach the operator; without one it rate-limits media downloads hard (Dec 10).
UA = {"User-Agent": "CapitalMapBot/1.0 (faceless YouTube documentary; portraits from Wikimedia Commons"
      + (f"; {os.environ['CONTACT_EMAIL']}" if os.getenv("CONTACT_EMAIL") else "") + ")"}
AUDIO_KEYS = ("audio", "durationSec", "audioOffsetSec", "words")
GEORGE = "JBFqnCBsd6RMkjVDRZzb"  # British storyteller: Santi's long-form voice (Dec 8, 2026). Shorts use Simon (config voice.voice_id).


def log(msg: str) -> None:
    print(msg, flush=True)


def scene_seconds(s: dict) -> float:
    if s.get("durationSec"):
        return s["durationSec"] + PAD
    return max(2.5, len(s["narration"].split()) / WPS) + PAD


def chapters(ep: dict) -> list[str]:
    """YouTube chapter lines ("0:00 Title"), from the same frame layout the video uses."""
    out, frame = [], 0
    for s in ep["scenes"]:
        if s.get("chapter"):
            t = frame // FPS
            out.append(f"{t // 60}:{t % 60:02d} {s['chapter']['title']}")
        frame += round(scene_seconds(s) * FPS)
    if out:
        out[0] = "0:00" + out[0][out[0].index(" "):]
    return out


def credits_left() -> int | None:
    key = os.getenv("ELEVENLABS_API_KEY", "")
    try:
        r = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key}, timeout=30)
        d = r.json()
        return int(d["character_limit"]) - int(d["character_count"])
    except Exception:  # noqa: BLE001 - only a pre-flight hint
        return None


def reuse_audio(ep: dict, narrated: dict) -> dict:
    """Copy narration audio and timings from an earlier run, scene by scene; the words must be identical."""
    old = narrated["scenes"]
    if len(old) != len(ep["scenes"]):
        raise SystemExit(f"Narrated file has {len(old)} scenes, the episode has {len(ep['scenes'])}. Re-narrate instead.")
    for i, (s, o) in enumerate(zip(ep["scenes"], old)):
        if " ".join(s["narration"].split()) != " ".join(o["narration"].split()):
            raise SystemExit(f"Scene {i} narration changed since the recording. Re-narrate instead.")
        for k in AUDIO_KEYS:
            if k in o:
                s[k] = o[k]
    return ep


def _strip(x: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x or ""))).strip()


_last = [0.0]


def _wm(url: str, params: dict | None = None, timeout: int = 30) -> requests.Response:
    """Polite Wikimedia GET: at most one call every 3 s, and on 429 wait as long as asked (or 30 s), 4 tries."""
    for attempt in range(4):
        wait = _last[0] + 3.0 - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = requests.get(url, headers=UA, params=params, timeout=timeout)
        if r.status_code != 429:
            r.raise_for_status()
            return r
        time.sleep(min(120, int(r.headers.get("Retry-After") or 30) * (attempt + 1)))
    r.raise_for_status()
    return r


def _cached(stem: Path) -> tuple[Path, str] | None:
    """A file fetched by an earlier run (restored with its narration): reuse it instead of asking Wikimedia again."""
    for ext in (".jpg", ".png"):
        f, c = stem.with_suffix(ext), stem.with_suffix(ext + ".credit")
        if f.exists() and c.exists():
            return f, c.read_text()
    return None


def _lead_image(title: str, why: list) -> str | None:
    """The file name of an article's lead image: the action API, else the REST summary (different rate limits)."""
    try:
        r = _wm("https://en.wikipedia.org/w/api.php", {
            "action": "query", "titles": title, "prop": "pageimages", "piprop": "name", "format": "json", "redirects": 1})
        return next(iter(r.json()["query"]["pages"].values())).get("pageimage")
    except Exception as e:  # noqa: BLE001
        why.append(f"api {type(e).__name__} {getattr(getattr(e, 'response', None), 'status_code', '')}".strip())
    r = _wm(f"https://en.wikipedia.org/api/rest_v1/page/summary/{requests.utils.quote(title.replace(' ', '_'))}")
    src = (r.json().get("originalimage") or {}).get("source", "")
    if not src:
        return None
    from urllib.parse import unquote
    parts = src.split("/")
    # .../commons/a/ab/Name.jpg  or  .../commons/thumb/a/ab/Name.jpg/640px-Name.jpg
    return unquote(parts[-2] if "/thumb/" in src else parts[-1])


def portrait(title: str, out_stem: Path, why: list, width: int = 700) -> tuple[Path, str] | None:
    """Wikipedia's lead image for an article, only if the file lives on Wikimedia Commons (so it is free-licensed)."""
    hit = _cached(out_stem)
    if hit:
        return hit
    try:
        name = _lead_image(title, why)
        if not name:
            why.append("no lead image")
            return None
        r = _wm("https://commons.wikimedia.org/w/api.php", {
            "action": "query", "titles": f"File:{name}", "prop": "imageinfo", "iiprop": "url|extmetadata",
            "iiurlwidth": width, "format": "json"})
        info = next(iter(r.json()["query"]["pages"].values())).get("imageinfo")
        if not info:
            why.append(f"{name} not on Commons")
            return None  # not on Commons: a local (often non-free) file, so leave it out
        meta = info[0].get("extmetadata", {})
        lic = _strip(meta.get("LicenseShortName", {}).get("value", ""))
        if not lic or re.search(r"fair use|non-free", lic, re.I):
            why.append(f"licence {lic or '?'}")
            return None
        artist = _strip(meta.get("Artist", {}).get("value", ""))[:60]
        img = _wm(info[0].get("thumburl") or info[0]["url"], timeout=60)
        ext = ".png" if "png" in img.headers.get("content-type", "") else ".jpg"
        out = out_stem.with_suffix(ext)
        out.write_bytes(img.content)
        credit = f"Photo: {artist}, {lic}, via Wikimedia Commons" if artist else f"Photo: {lic}, via Wikimedia Commons"
        out.with_suffix(ext + ".credit").write_text(credit)
        return out, credit
    except Exception as e:  # noqa: BLE001 - a missing portrait just means no card
        why.append(f"{type(e).__name__}: {str(e)[:80]}")
        return None


def assets(cfg, ep: dict) -> dict:
    """Company logos and portraits into public/episodes/<id>/."""
    public = Path(cfg["render"]["video_dir"]) / "public"
    folder = public / "episodes" / ep["id"]
    (folder / "logos").mkdir(parents=True, exist_ok=True)
    (folder / "people").mkdir(parents=True, exist_ok=True)
    rel = lambda p: p.relative_to(public).as_posix()  # noqa: E731
    got = 0
    for pid, pin in ep["pins"].items():
        site = pin.get("site")
        if not site:
            continue
        base = f"https://{site}"
        soup, final = sourceshot._soup(cfg, base)
        icon = sourceshot._icon(soup, final) if soup else f"{base}/apple-touch-icon.png"
        p = sourceshot.download(cfg, icon, folder / "logos" / pid, 600)
        if not p and icon != f"{base}/apple-touch-icon.png":
            p = sourceshot.download(cfg, f"{base}/apple-touch-icon.png", folder / "logos" / pid, 600)
        if p:
            pin["logo"] = rel(p)
            got += 1
    log(f"logos: {got}/{sum(1 for p in ep['pins'].values() if p.get('site'))}")
    have = []
    for key, person in (ep.get("people") or {}).items():
        why: list = []
        res = None
        res = portrait(person.get("wiki", ""), folder / "people" / key, why)
        if res:
            person["image"], person["credit"] = rel(res[0]), res[1]
            have.append(person["name"])
        else:
            log(f"  no portrait for {person['name']}: {'; '.join(why[-2:])}")
    log(f"portraits ({len(have)}): {', '.join(have) or 'none'}")
    # Full-frame archive photos: panels of type photo, in scenes and in beats.
    (folder / "photos").mkdir(parents=True, exist_ok=True)
    panels = [sc.get("panel") for sc in ep["scenes"]] + [b.get("panel") for sc in ep["scenes"] for b in sc.get("beats", [])]
    photos = [pn for pn in panels if pn and pn.get("type") == "photo" and pn.get("wiki")]
    cache: dict = {}
    for pn in photos:
        title = pn["wiki"]
        if title not in cache:
            why = []
            res = portrait(title, folder / "photos" / re.sub(r"[^a-z0-9]+", "-", title.lower()), why, 1920)
            cache[title] = res
            if not res:
                log(f"  no photo for {title}: {'; '.join(why[-2:])}")
        if cache[title]:
            pn["image"], pn["credit"] = rel(cache[title][0]), cache[title][1].replace("Photo: ", "")
    log(f"photos: {sum(1 for v in cache.values() if v)}/{len(cache)}")
    return ep


def total_frames(ep: dict) -> int:
    """Same arithmetic as timing.ts layout(): JS Math.round on each scene, plus the 0.8 s tail."""
    jsround = lambda x: int(x + 0.5)  # noqa: E731
    return sum(jsround(scene_seconds(s) * FPS) for s in ep["scenes"]) + jsround(0.8 * FPS)


def thumbnail(cfg, ep: dict) -> Path:
    vd, props = _prep(cfg, ep)
    out = cfg["work_dir"] / "videos" / f"{ep['id']}-thumb.png"
    _run(cfg, vd, ["npx", "remotion", "still", "LongThumb", str(out), f"--props={props}", "--timeout=120000"])
    return out


def description(ep: dict) -> str:
    lines = [ep.get("youtube", {}).get("hook") or
             "How did one firm on Sand Hill Road end up behind Apple, Google, Nvidia, Airbnb, WhatsApp, Stripe and "
             "OpenAI? Fifty years of Sequoia Capital: the trades it got wrong, the bets it got right, and why it "
             "just tore down half of what it built.",
             "", "Chapters", *chapters(ep), ""]
    credits = sorted({p["credit"] for p in (ep.get("people") or {}).values() if p.get("credit")})
    panels = [sc.get("panel") for sc in ep["scenes"]] + [b.get("panel") for sc in ep["scenes"] for b in sc.get("beats", [])]
    credits += sorted({f"{pn.get('caption') or pn['wiki']}: {pn['credit']}" for pn in panels if pn and pn.get("type") == "photo" and pn.get("credit")})
    if credits:
        lines += ["Photos", *credits, ""]
    if ep.get("sources"):
        lines += ["Sources", *ep["sources"], ""]
    lines += ["Narration is an AI voice (ElevenLabs). Script researched and written for Capital Map; every figure is "
              "sourced above. Not investment advice.", "", "Daily venture deals, mapped: @capitalmapdaily"]
    return "\n".join(lines)[:4900]


def publish(cfg, ep: dict, video: Path, thumb: Path | None) -> None:
    from .postiz import Postiz

    yt = os.getenv("POSTIZ_YOUTUBE_ID", "") or cfg["posting"].get("platforms", {}).get("youtube", {}).get("integration_id", "")
    if not yt:
        raise SystemExit("No YouTube channel id (POSTIZ_YOUTUBE_ID).")
    pz = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"])
    media = pz.upload(video)
    log(f"preview {ep['youtube']['title']}: {media.get('path')}")
    settings = {"__type": "youtube", "title": ep["youtube"]["title"][:100], "type": "public",
                "selfDeclaredMadeForKids": "no",
                "tags": [{"value": t, "label": t} for t in ("Sequoia Capital", "venture capital", "startups", "Silicon Valley")]}
    if thumb:
        tm = pz.upload(thumb)
        settings["thumbnail"] = {"id": tm["id"], "path": tm["path"]}
        log(f"thumbnail: {tm.get('path')}")
    body = {
        "type": "now",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "shortLink": False,
        "tags": [],
        "posts": [{"integration": {"id": yt}, "value": [{"content": description(ep), "image": [{"id": media["id"], "path": media["path"]}]}],
                   "settings": settings}],
    }
    res = pz.create(body)
    log(f"published to YouTube via Postiz: {json.dumps(res)[:300]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--silent", action="store_true", help="skip narration (estimated timings, no audio)")
    ap.add_argument("--audio-from", default="", help="narrated JSON from an earlier run: reuse its audio, no credits")
    ap.add_argument("--speed", type=float, default=1.05, help="narration pace; long-form reads calmer than Shorts")
    ap.add_argument("--voice", default=GEORGE, help="ElevenLabs voice id (default George, British)")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--publish", action="store_true", help="post on YouTube now through Postiz")
    ap.add_argument("--stage", choices=["all", "prep", "finish"], default="all",
                    help="prep: everything before the render; finish: description + upload of a joined video")
    a = ap.parse_args()

    cfg = config.load()
    ep = json.loads(Path(a.episode).read_text())
    prepared = cfg["work_dir"] / "episodes" / f"{ep['id']}.prepared.json"
    if a.stage == "finish":
        ep = json.loads(prepared.read_text())
        thumb = cfg["work_dir"] / "videos" / f"{ep['id']}-thumb.png"
        video = cfg["work_dir"] / "videos" / f"{ep['id']}.mp4"
        log(f"made: {video} ({video.stat().st_size / 1e6:.0f} MB)")
        return deliver(cfg, ep, a, video, thumb if thumb.exists() else None)
    chars = sum(len(s["narration"]) for s in ep["scenes"])
    log(f"{ep['title']}: {len(ep['scenes'])} scenes, {chars:,} characters of narration")

    if a.audio_from:
        ep = reuse_audio(ep, json.loads(Path(a.audio_from).read_text()))
        missing = [s["audio"] for s in ep["scenes"] if s.get("audio") and not (Path(cfg["render"]["video_dir"]) / "public" / s["audio"]).exists()]
        if missing:
            raise SystemExit(f"{len(missing)} narration files missing, e.g. {missing[0]}")
        log(f"narration: reused from {a.audio_from} (no ElevenLabs credits)")
    elif not a.silent:
        left = credits_left()
        if left is not None:
            log(f"ElevenLabs credits left: {left:,} (this needs about {chars:,})")
            if left < chars:
                raise SystemExit("Not enough ElevenLabs credits for the narration. Nothing was spent.")
        vcfg = copy.deepcopy(cfg)
        vcfg.setdefault("voice", {})["speed"] = a.speed
        vcfg["voice"]["voice_id"] = ep.get("voice_id") or a.voice
        ep = narrate(vcfg, ep, log)
        (cfg["work_dir"] / "episodes" / f"{ep['id']}.narrated.json").write_text(json.dumps(ep, indent=1))
    if ep["scenes"][0].get("durationSec"):
        log(f"narration: {sum(s['durationSec'] for s in ep['scenes']) / 60:.1f} min spoken")

    ep = assets(cfg, ep)
    ep = score.score(ep, Path(cfg["render"]["video_dir"]) / "public", log)
    log("YouTube chapters:\n" + "\n".join(chapters(ep)))
    thumb = None
    try:
        thumb = thumbnail(cfg, ep)
        log(f"thumbnail made: {thumb}")
    except subprocess.CalledProcessError as e:
        log(f"thumbnail failed ({e}); publishing without a custom one")
    if a.stage == "prep":
        _prep(cfg, ep)  # writes the render props
        prepared.write_text(json.dumps(ep, indent=1))
        frames = total_frames(ep)
        log(f"frames: {frames}")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"id={ep['id']}\nframes={frames}\n")
        return
    video = render(cfg, ep, log)
    log(f"made: {video} ({video.stat().st_size / 1e6:.0f} MB)")
    deliver(cfg, ep, a, video, thumb)


def deliver(cfg, ep: dict, a, video: Path, thumb: Path | None) -> None:
    (cfg["work_dir"] / "episodes" / f"{ep['id']}.description.txt").write_text(description(ep))

    if a.no_upload or not cfg["posting"].get("api_key"):
        return
    if a.publish:
        publish(cfg, ep, video, thumb)
        return
    try:
        from .postiz import Postiz

        pz = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"])
        log(f"preview {ep['title']}: {pz.upload(video).get('path')}")
        if thumb:
            log(f"thumbnail: {pz.upload(thumb).get('path')}")
    except Exception as e:  # noqa: BLE001 - the GitHub artifact still has the file
        log(f"Postiz upload failed ({e}); the video is in the run's artifacts.")


if __name__ == "__main__":
    main()
