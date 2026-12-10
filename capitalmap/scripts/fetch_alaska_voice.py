#!/usr/bin/env python3
"""POST the 15 Alaska scenes in capitalmap/samples/money-map/alaska-tts.json.

One request per scene, in order. At most one retry, and only on HTTP 429 or 5xx.
Does not print the API key. Refuses to run if the voiced mp4 is already present.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent.parent  # capitalmap/


def retryable(status: int) -> bool:
    return status == 429 or status >= 500


def post_scene(url: str, key: str, body: dict, index: int) -> dict:
    headers = {"xi-api-key": key, "Content-Type": "application/json"}
    last = None
    for attempt in (1, 2):
        try:
            last = requests.post(url, headers=headers, json=body, timeout=120)
        except requests.RequestException as e:
            # Not an HTTP 429/5xx. Do not retry.
            raise SystemExit(f"scene {index}: request failed before a status code: {type(e).__name__}") from e
        if last.status_code < 400:
            return last.json()
        if retryable(last.status_code) and attempt == 1:
            print(f"scene {index}: HTTP {last.status_code}, one retry", flush=True)
            time.sleep(2)
            continue
        detail = (last.text or "")[:180].replace("\n", " ")
        raise SystemExit(f"scene {index}: HTTP {last.status_code} {detail}")
    raise SystemExit(f"scene {index}: no response")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path, default=HERE / "samples" / "money-map" / "alaska-tts.json")
    ap.add_argument("--out", type=Path, required=True, help="directory for i.mp3 and i.json")
    ap.add_argument("--mp4", type=Path, default=HERE / "samples" / "money-map" / "alaska-voiced.mp4")
    args = ap.parse_args()
    if args.mp4.is_file():
        print(f"{args.mp4} already exists. Not calling ElevenLabs.")
        return
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        raise SystemExit("ELEVENLABS_API_KEY is empty")
    spec = json.loads(args.spec.read_text())
    scenes = spec["scenes"]
    if len(scenes) != 15:
        raise SystemExit(f"expected 15 scenes, found {len(scenes)}")
    chars = sum(len(s["request"]["text"]) for s in scenes)
    if chars != spec.get("character_count"):
        raise SystemExit(f"character_count is {spec.get('character_count')} but the texts sum to {chars}")
    url = spec["endpoint"].strip()
    if url.upper().startswith("POST "):
        url = url.split(None, 1)[1].strip()
    if not url.startswith("https://"):
        raise SystemExit("endpoint is not an https URL")
    args.out.mkdir(parents=True, exist_ok=True)
    for scene in scenes:
        i = scene["index"]
        body = {k: v for k, v in scene["request"].items() if v is not None}
        print(f"scene {i}: sending {len(body['text'])} characters", flush=True)
        data = post_scene(url, key, body, i)
        audio = data.get("audio_base64")
        alignment = data.get("alignment") or {}
        if not audio or not alignment.get("characters"):
            raise SystemExit(f"scene {i}: response missing audio or alignment")
        (args.out / f"{i}.mp3").write_bytes(base64.b64decode(audio))
        saved = {k: v for k, v in data.items() if k != "audio_base64"}
        (args.out / f"{i}.json").write_text(json.dumps(saved))
        print(f"scene {i}: saved", flush=True)
    print(f"CHARACTERS {chars}", flush=True)


if __name__ == "__main__":
    main()
