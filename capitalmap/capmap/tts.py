"""Narration with word timings, one ElevenLabs call per scene."""
import base64
import os
import shutil
import subprocess
from pathlib import Path

import requests

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"


def words_from_alignment(al: dict) -> list[dict]:
    words, cur, start, end = [], "", None, 0.0
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append({"text": cur, "start": start, "end": end})
            cur, start = "", None
            continue
        if start is None:
            start = s
        cur += ch
        end = e
    if cur:
        words.append({"text": cur, "start": start, "end": end})
    return words


def duration(path: Path) -> float:
    if not shutil.which("ffprobe"):
        return 0.0
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def narrate(cfg, ep: dict, log=print) -> dict:
    key = os.getenv("ELEVENLABS_API_KEY", "")
    v = cfg.get("voice", {})
    if not key or not v.get("voice_id"):
        raise SystemExit("Set ELEVENLABS_API_KEY in .env and voice.voice_id in config.yaml first.")
    public = Path(cfg["render"]["video_dir"]) / "public" / "episodes" / ep["id"]
    public.mkdir(parents=True, exist_ok=True)
    narrations = [s["narration"] for s in ep["scenes"]]
    for i, s in enumerate(ep["scenes"]):
        r = requests.post(
            API.format(voice=v["voice_id"]),
            headers={"xi-api-key": key, "Content-Type": "application/json"},
            json={
                "text": s["narration"],
                "model_id": v.get("model_id", "eleven_multilingual_v2"),
                # 1.0 is ElevenLabs' default pace; Santi found it slow. Range 0.7-1.2.
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": float(v.get("speed", 1.12))},
                # Neighbouring scenes as context keeps the read sounding like one take.
                "previous_text": " ".join(narrations[:i])[-500:] or None,
                "next_text": " ".join(narrations[i + 1:])[:500] or None,
            },
            timeout=120,
        )
        if r.status_code >= 400:
            raise SystemExit(f"ElevenLabs {r.status_code}: {r.text[:300]}")
        data = r.json()
        f = public / f"{i}.mp3"
        f.write_bytes(base64.b64decode(data["audio_base64"]))
        words = words_from_alignment(data.get("alignment") or {"characters": [], "character_start_times_seconds": [], "character_end_times_seconds": []})
        s["audio"] = f"episodes/{ep['id']}/{i}.mp3"
        file_len = duration(f)
        if words:
            # Cut the silence ElevenLabs leaves before the first and after the last word.
            lead = max(0.0, words[0]["start"] - 0.08)
            s["audioOffsetSec"] = round(lead, 3)
            s["words"] = [{**w, "start": w["start"] - lead, "end": w["end"] - lead} for w in words]
            s["durationSec"] = round(words[-1]["end"] - lead + 0.15, 3)
        else:
            s["audioOffsetSec"] = 0
            s["words"] = []
            s["durationSec"] = file_len
        n = len(s["narration"].split())
        log(f"  scene {i} ({s['kind']}): {s['durationSec']:.1f}s spoken ({n / max(s['durationSec'], 0.1):.1f} words/s; file {file_len:.1f}s)")
    return ep
