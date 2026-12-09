"""Music bed and sound effects for long-form, synthesized here so there is nothing to license and nothing for
Content ID to claim. Soft sine-based pads (no harsh edges) that change mood per chapter, plus a whoosh, a hit
and a tick for the graphics.

score(ep, out_dir) writes music.mp3, whoosh.wav, hit.wav and tick.wav, and returns their paths under public/.
"""
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 32000
FPS = 30
PAD = 0.35  # must match timing.ts

# Chords as semitones above A2 (110 Hz). Each mood cycles its progression, one chord every CHORD_SEC.
MOODS = {
    # calm, curious: Am - F - C - G
    "neutral": [[0, 3, 7, 12], [-4, 0, 3, 8], [3, 7, 10, 15], [-2, 2, 5, 10]],
    # rising, hopeful: C - G - Am - F, a little brighter
    "up": [[3, 7, 10, 15], [-2, 2, 5, 10], [0, 3, 7, 12], [-4, 0, 3, 8]],
    # tense: Am - Bb - Am - E (with a low pulse)
    "tense": [[0, 3, 7, 12], [1, 5, 8, 13], [0, 3, 7, 12], [-5, -1, 2, 7]],
}
CHORD_SEC = 8.0


def _wav(path: Path, x: np.ndarray) -> None:
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def _smooth(n: int, a: float, r: float) -> np.ndarray:
    """Envelope with attack a and release r seconds over n samples."""
    t = np.arange(n) / SR
    env = np.minimum(1, t / max(a, 1e-3)) * np.minimum(1, (n / SR - t) / max(r, 1e-3))
    return np.clip(env, 0, 1)


def _pad(chord: list[int], dur: float, mood: str, rng: np.random.Generator) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k, st in enumerate(chord):
        f = 110 * 2 ** (st / 12)
        for det in (-0.12, 0.12):  # two slightly detuned voices make it breathe
            ph = rng.uniform(0, 2 * np.pi)
            amp = 0.5 if k == 0 else 0.32
            out += amp * np.sin(2 * np.pi * (f + det) * t + ph)
            out += 0.08 * amp * np.sin(2 * np.pi * 2 * (f + det) * t + ph)  # a soft octave partial
    bass = 110 * 2 ** (chord[0] / 12) / 2
    out += 0.45 * np.sin(2 * np.pi * bass * t)
    if mood == "tense":
        # a slow heartbeat-like pulse in the bass, every 1.5 s
        pulse = np.exp(-((t % 1.5) / 0.18)) * np.sin(2 * np.pi * bass / 2 * t)
        out += 0.5 * pulse
    out *= 1 + 0.15 * np.sin(2 * np.pi * t / 6.3)  # slow swell
    return out * _smooth(n, 2.0, 2.0)


def _music(total: float, spans: list[tuple[float, str]], seed: int = 7) -> np.ndarray:
    """Overlapping chord pads across the whole video, mood set by spans [(start_sec, mood), ...]."""
    rng = np.random.default_rng(seed)
    n = int((total + 4) * SR)
    out = np.zeros(n)
    t0, i = 0.0, 0
    while t0 < total:
        mood = [m for s, m in spans if s <= t0 + 0.01][-1] if spans else "neutral"
        prog = MOODS[mood]
        chord = prog[i % len(prog)]
        seg = _pad(chord, CHORD_SEC + 2.5, mood, rng)  # 2.5 s overlap = crossfade between chords
        a = int(t0 * SR)
        out[a:a + len(seg)] += seg[: n - a]
        t0 += CHORD_SEC
        i += 1
    # Soft air: lowpassed noise, very quiet.
    noise = rng.normal(0, 1, n)
    k = 400
    air = np.convolve(noise, np.ones(k) / k, mode="same")
    out += 0.6 * air / (np.abs(air).max() + 1e-9) * 0.08
    out = out[: int(total * SR)]
    # Fade in/out and normalize to a quiet bed (peak about -14 dBFS; the player sets the final level).
    out *= _smooth(len(out), 3.0, 5.0)
    return 0.2 * out / (np.abs(out).max() + 1e-9)


def _whoosh() -> np.ndarray:
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 1, n)
    # Sweep a simple one-pole lowpass cutoff up then down.
    cut = 300 + 3500 * np.sin(np.pi * t / t[-1]) ** 2
    y, prev = np.zeros(n), 0.0
    for i in range(n):
        a = 1 - np.exp(-2 * np.pi * cut[i] / SR)
        prev += a * (noise[i] - prev)
        y[i] = prev
    env = np.sin(np.pi * t / t[-1]) ** 1.5
    y = y * env
    return 0.5 * y / (np.abs(y).max() + 1e-9)


def _hit() -> np.ndarray:
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    f = 55 * (1 + 0.6 * np.exp(-t / 0.05))  # pitch drops fast: a soft boom
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.45)
    rng = np.random.default_rng(2)
    y += 0.25 * rng.normal(0, 1, n) * np.exp(-t / 0.02)
    return 0.7 * y / (np.abs(y).max() + 1e-9)


def _tick() -> np.ndarray:
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    y = np.sin(2 * np.pi * 1800 * t) * np.exp(-t / 0.018) + 0.5 * np.sin(2 * np.pi * 900 * t) * np.exp(-t / 0.03)
    return 0.35 * y / (np.abs(y).max() + 1e-9)


def chapter_starts(ep: dict) -> list[tuple[float, dict]]:
    out, frame = [], 0
    for s in ep["scenes"]:
        if s.get("chapter"):
            out.append((frame / FPS, s["chapter"]))
        sec = (s.get("durationSec") or max(2.5, len(s["narration"].split()) / 2.8)) + PAD
        frame += round(sec * FPS)
    return out


def total_seconds(ep: dict) -> float:
    frame = 0
    for s in ep["scenes"]:
        sec = (s.get("durationSec") or max(2.5, len(s["narration"].split()) / 2.8)) + PAD
        frame += round(sec * FPS)
    return frame / FPS + 0.8


def score(ep: dict, public: Path, log=print) -> dict:
    """Write the bed and effects into public/episodes/<id>/ and record them on the episode."""
    folder = public / "episodes" / ep["id"]
    folder.mkdir(parents=True, exist_ok=True)
    spans = [(t, ch.get("mood", "neutral")) for t, ch in chapter_starts(ep)] or [(0.0, "neutral")]
    total = total_seconds(ep)
    wav = folder / "music.wav"
    _wav(wav, _music(total, spans))
    mp3 = folder / "music.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "96k", str(mp3)], check=True)
    wav.unlink()
    for name, fn in (("whoosh", _whoosh), ("hit", _hit), ("tick", _tick)):
        _wav(folder / f"{name}.wav", fn())
    rel = f"episodes/{ep['id']}"
    ep["music"] = f"{rel}/music.mp3"
    ep["sfx"] = {k: f"{rel}/{k}.wav" for k in ("whoosh", "hit", "tick")}
    log(f"score: {total / 60:.1f} min bed, moods {[m for _, m in spans]}")
    return ep
