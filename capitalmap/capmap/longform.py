"""Long-form (16:9) episodes: narrate, render, list YouTube chapters, and put the file on Postiz for a phone link.

  python -m capmap.longform longform/sequoia.json            # narrate + render + upload
  python -m capmap.longform longform/sequoia.json --silent   # render without narration (layout check, no credits)
"""
import argparse
import copy
import json
import os
from pathlib import Path

import requests

from . import config
from .render import render
from .tts import narrate

FPS = 30
PAD = 0.35  # must match timing.ts
WPS = 2.8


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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--silent", action="store_true", help="skip narration (estimated timings, no audio)")
    ap.add_argument("--speed", type=float, default=1.04, help="narration pace; long-form reads calmer than Shorts")
    ap.add_argument("--no-upload", action="store_true")
    a = ap.parse_args()

    cfg = config.load()
    ep = json.loads(Path(a.episode).read_text())
    chars = sum(len(s["narration"]) for s in ep["scenes"])
    log(f"{ep['title']}: {len(ep['scenes'])} scenes, {chars:,} characters of narration")

    if not a.silent:
        left = credits_left()
        if left is not None:
            log(f"ElevenLabs credits left: {left:,} (this needs about {chars:,})")
            if left < chars:
                raise SystemExit("Not enough ElevenLabs credits for the narration. Nothing was spent.")
        vcfg = copy.deepcopy(cfg)
        vcfg.setdefault("voice", {})["speed"] = a.speed
        ep = narrate(vcfg, ep, log)
        spoken = sum(s["durationSec"] for s in ep["scenes"])
        log(f"narration: {spoken / 60:.1f} min spoken")
        (cfg["work_dir"] / "episodes" / f"{ep['id']}.narrated.json").write_text(json.dumps(ep, indent=1))

    ch = chapters(ep)
    log("YouTube chapters:\n" + "\n".join(ch))
    video = render(cfg, ep, log)
    mb = video.stat().st_size / 1e6
    log(f"made: {video} ({mb:.0f} MB)")

    if a.no_upload or not cfg["posting"].get("api_key"):
        return
    try:
        from .postiz import Postiz

        media = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).upload(video)
        log(f"preview {ep['title']}: {media.get('path')}")
    except Exception as e:  # noqa: BLE001 - the GitHub artifact still has the file
        log(f"Postiz upload failed ({e}); the video is in the run's artifacts.")


if __name__ == "__main__":
    main()
