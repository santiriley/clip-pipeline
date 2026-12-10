#!/usr/bin/env python3
"""Render a Money Map episode from local per-scene audio. No API calls.

The folder holds one pair per scene, in scene order:

    0.mp3  0.json
    1.mp3  1.json
    ...

Each JSON file is an ElevenLabs ``/with-timestamps`` response body. The renderer
reads ``alignment.characters``, ``alignment.character_start_times_seconds`` and
``alignment.character_end_times_seconds`` (a bare alignment object is also accepted).

From capitalmap/:

    python scripts/render_sample_from_audio.py /path/to/audio \\
        --episode samples/money-map/episode.json \\
        --out samples/money-map/alaska-voiced.mp4
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # capitalmap/
sys.path.insert(0, str(HERE))

from capmap.money_map import attach_scene_audio  # noqa: E402
from capmap.render import render  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio_dir", type=Path, help="folder of i.mp3 and i.json, one pair per scene")
    ap.add_argument("--episode", type=Path, default=HERE / "samples" / "money-map" / "episode.json")
    ap.add_argument("--out", type=Path, default=HERE / "samples" / "money-map" / "alaska-voiced.mp4")
    args = ap.parse_args()
    audio_dir = args.audio_dir.resolve()
    ep = json.loads(args.episode.read_text())
    public = HERE / "video" / "public" / "episodes" / ep["id"]
    public.mkdir(parents=True, exist_ok=True)
    for i, scene in enumerate(ep["scenes"]):
        mp3 = audio_dir / f"{i}.mp3"
        meta = audio_dir / f"{i}.json"
        if not mp3.is_file() or not meta.is_file():
            raise SystemExit(f"scene {i} needs {mp3.name} and {meta.name} in {audio_dir}")
        shutil.copy2(mp3, public / f"{i}.mp3")
        attach_scene_audio(scene, json.loads(meta.read_text()), f"episodes/{ep['id']}/{i}.mp3")
        print(f"scene {i}: {scene['durationSec']:.1f}s  {scene['narration'][:72]}")
    cfg = {"work_dir": HERE / "data", "render": {"video_dir": HERE / "video", "browser_executable": ""}}
    (cfg["work_dir"] / "episodes").mkdir(parents=True, exist_ok=True)
    video = render(cfg, ep, print)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(video, args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
