"""
Usage:
  python -m clipper check                 # verify tools, config, Postiz connection
  python -m clipper integrations          # list Postiz channels and their ids
  python -m clipper run                   # download + clip + post every source in config.yaml
  python -m clipper download              # step 1 only
  python -m clipper clip                  # step 2 only (on downloaded files)
  python -m clipper post [--dir DIR]      # step 3 only (any folder of MP4s, e.g. clips exported from the AutoClip UI)
  python -m clipper find-exports [--minutes N]   # show MP4s written recently, to set autoclip.export_glob
"""
import argparse
import csv
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import clip as clipmod
from . import config as cfgmod
from . import ledger
from .download import download
from .post import Postiz, build_body, build_caption, next_slot


def log(msg):
    print(f"[clipper] {msg}", flush=True)


def source_id(work_dir: Path, url: str) -> str | None:
    for info in (work_dir / "raw").glob("*.info.json"):
        try:
            d = json.loads(info.read_text())
        except Exception:
            continue
        if url in (d.get("webpage_url"), d.get("original_url")):
            return d["id"]
    return None


def captions_file(clip_dir: Path) -> Path:
    return clip_dir / "captions.csv"


def write_caption_stub(clip_dir: Path, clips: list[Path], base_title: str):
    """Prefill captions so you can edit hooks before posting. Edit this file, it's the highest-leverage step."""
    p = captions_file(clip_dir)
    existing = {}
    if p.exists():
        with p.open() as f:
            existing = {r["file"]: r for r in csv.DictReader(f)}
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "title", "caption"])
        w.writeheader()
        for i, c in enumerate(clips, 1):
            r = existing.get(c.name) or {"file": c.name, "title": f"{base_title} (part {i})", "caption": ""}
            w.writerow(r)


def read_captions(clip_dir: Path) -> dict:
    p = captions_file(clip_dir)
    if not p.exists():
        return {}
    with p.open() as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def cmd_check(cfg, _):
    ok = True
    for tool in ("ffmpeg", "deno", cfg.get("autoclip", {}).get("bin", "autoclip")):
        found = shutil.which(tool) or Path(tool).exists()
        log(f"{tool}: {'ok' if found else 'MISSING'}")
        ok &= bool(found)
    if shutil.which("ffmpeg"):
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        has_ass = " subtitles " in filters or " ass " in filters
        log(f"ffmpeg libass (needed for burned-in captions): {'ok' if has_ass else 'MISSING'}")
        ok &= has_ass
    for s in cfg.get("sources", []):
        try:
            cfgmod.check_source(s)
            log(f"source ok: {s['url']} ({s['rights']})")
        except cfgmod.ConfigError as e:
            log(f"source BLOCKED: {e}")
            ok = False
    try:
        n = len(Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).integrations())
        log(f"Postiz: ok, {n} channels connected")
    except Exception as e:
        log(f"Postiz: {e}")
        ok = False
    log("all good" if ok else "fix the items above")
    return 0 if ok else 1


def cmd_integrations(cfg, _):
    for i in Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).integrations():
        flag = " (disabled)" if i.get("disabled") else ""
        print(f"{i['identifier']:<20} {i['id']:<30} {i['name']}{flag}")


def cmd_download(cfg, _):
    out = []
    for s in cfg.get("sources", []):
        cfgmod.check_source(s)
        sid = source_id(cfg["work_dir"], s["url"])
        if sid and (cfg["work_dir"] / "raw" / f"{sid}.mp4").exists():
            log(f"already downloaded: {s['url']}")
            out.append((s, cfg["work_dir"] / "raw" / f"{sid}.mp4"))
            continue
        d = cfg.get("download", {})
        log(f"downloading {s['url']}")
        path = download(s["url"], cfg["work_dir"] / "raw", d.get("max_height", 1080), s.get("section"), d.get("cookies_from_browser"))
        out.append((s, path))
    return out


def cmd_clip(cfg, args, downloaded=None):
    downloaded = downloaded or cmd_download(cfg, args)
    for s, video in downloaded:
        clip_dir = cfg["work_dir"] / "clips" / video.stem
        if clip_dir.exists() and any(clip_dir.glob("*.mp4")):
            log(f"already clipped: {video.name}")
            continue
        log(f"clipping {video.name} with AutoClip (can take a while on CPU)")
        clips = clipmod.run_autoclip(video, clip_dir, cfg, s.get("max_clips"))
        info = video.with_suffix(".info.json")
        title = json.loads(info.read_text()).get("title", video.stem) if info.exists() else video.stem
        write_caption_stub(clip_dir, clips, title)
        (clip_dir / "source.json").write_text(json.dumps(s, indent=2))
        log(f"{len(clips)} clips in {clip_dir}. Edit {captions_file(clip_dir).name} before posting.")


def cmd_post(cfg, args):
    posting = cfg["posting"]
    api = Postiz(posting["api_url"], posting["api_key"])
    dirs = [Path(args.dir).expanduser()] if getattr(args, "dir", None) else sorted((cfg["work_dir"] / "clips").iterdir())
    sent = 0
    for d in dirs:
        if not d.is_dir():
            continue
        src = json.loads((d / "source.json").read_text()) if (d / "source.json").exists() else {}
        if not src:
            log(f"{d}: no source.json; posting as rights=own. Add one if this came from a campaign.")
            src = {"url": "", "rights": "own"}
        caps = read_captions(d)
        for clip in sorted(d.glob("*.mp4")):
            if ledger.already_posted(cfg["work_dir"], str(clip)):
                continue
            c = caps.get(clip.name, {})
            title = c.get("title") or clip.stem
            caption = build_caption(c.get("caption") or title, posting)
            when = next_slot(posting.get("slots", ["18:00"]), posting.get("timezone", "UTC"), ledger.taken_slots(cfg["work_dir"]))
            row = {"source_url": src.get("url", ""), "rights": src.get("rights", ""), "campaign": src.get("campaign", ""),
                   "clip_file": str(clip), "scheduled_for": when.isoformat(), "mode": posting.get("mode", "draft")}
            try:
                log(f"uploading {clip.name}")
                media = api.upload(clip)
                res = api.create(build_body(media, caption, title, when, posting))
                ids = ",".join(str(r.get("postId")) for r in res) if isinstance(res, list) else str(res)
                ledger.append(cfg["work_dir"], {**row, "postiz_post_ids": ids, "status": "sent"})
                log(f"{posting.get('mode', 'draft')} -> {when:%a %b %d %H:%M} ({ids})")
                sent += 1
            except Exception as e:
                ledger.append(cfg["work_dir"], {**row, "postiz_post_ids": "", "status": f"error: {e}"[:300]})
                log(f"FAILED {clip.name}: {e}")
    log(f"done, {sent} clips sent to Postiz. Ledger: {ledger.path(cfg['work_dir'])}")


def cmd_run(cfg, args):
    downloaded = cmd_download(cfg, args)
    cmd_clip(cfg, args, downloaded)
    if cfg["posting"].get("mode") != "draft":
        log("posting.mode is not draft: clips go out without review. Ctrl-C in 10s to stop.")
        time.sleep(10)
    cmd_post(cfg, args)


def cmd_find_exports(cfg, args):
    since = time.time() - args.minutes * 60
    hits = clipmod.find_new_mp4s("~/**/*.mp4", since)
    for h in hits:
        print(h)
    if not hits:
        log(f"no MP4s under ~ in the last {args.minutes} min")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="clipper")
    ap.add_argument("--config", default="config.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "integrations", "run", "download", "clip"):
        sub.add_parser(name)
    p = sub.add_parser("post")
    p.add_argument("--dir")
    f = sub.add_parser("find-exports")
    f.add_argument("--minutes", type=int, default=60)
    args = ap.parse_args(argv)
    try:
        cfg = cfgmod.load(args.config)
    except cfgmod.ConfigError as e:
        log(str(e))
        return 1
    fn = {"check": cmd_check, "integrations": cmd_integrations, "run": cmd_run, "download": cmd_download,
          "clip": cmd_clip, "post": cmd_post, "find-exports": cmd_find_exports}[args.cmd]
    try:
        rc = fn(cfg, args)
        return rc if isinstance(rc, int) else 0
    except (cfgmod.ConfigError, RuntimeError) as e:
        log(str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
