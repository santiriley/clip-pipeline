"""Music bed and sound effects for long-form, synthesized here so there is nothing to license and nothing for
Content ID to claim. Soft sine-based pads (no harsh edges) that change mood per chapter, plus a whoosh, a hit
and a tick for the graphics.

score(ep, out_dir) writes music.wav, whoosh.wav, hit.wav and tick.wav, and returns their paths under public/.
"""
import shutil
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
    # WAV, not MP3: the render reads it locally, and GitHub's runners have no ffmpeg on the PATH.
    _wav(folder / "music.wav", _music(total, spans))
    for name, fn in (("whoosh", _whoosh), ("hit", _hit), ("tick", _tick)):
        _wav(folder / f"{name}.wav", fn())
    rel = f"episodes/{ep['id']}"
    ep["music"] = f"{rel}/music.wav"
    ep["sfx"] = {k: f"{rel}/{k}.wav" for k in ("whoosh", "hit", "tick")}
    log(f"score: {total / 60:.1f} min bed, moods {[m for _, m in spans]}")
    return ep


# Sound cues for the Shorts (crew 4, Santi, Dec 13): the shot planner names a few moments in words (broll.py puts
# them on scene["sounds"]), Earshot makes each one in code (MIT, no model, no download, about a second each), and the
# template plays them under Simon (CapitalMap.tsx, scene.cues). The map-to-page cut always gets a paper whoosh.
PAGE_CUT = "a soft paper whoosh for a page turn transition"
CUE_LUFS = -20.0   # momentary max; Simon sits near -14 integrated, so a cue stays under the voice
CUE_MAX_S = 2.0


def page_cuts(ep: dict) -> list[dict]:
    """The deal scenes that open the paper page straight from the map (or the hook)."""
    sc = ep.get("scenes") or []
    return [s for k, s in enumerate(sc) if s.get("kind") == "deal" and k > 0 and sc[k - 1].get("kind") in ("map", "hook")]


def _earshot(want: str, out: Path, seed: int) -> bool:
    from earshot.make import make
    make(want, str(out), mono=True, lufs=CUE_LUFS, seed=seed, dur=CUE_MAX_S)
    return out.exists() and out.stat().st_size > 1000


def cues(cfg, ep: dict, public: Path, log=print) -> int:
    """Write the episode's sound cues under public/episodes/<id>/cues/ and put them on the scenes as scene["cues"]:
    [{at, src, volume}]. Never fails the render: without Earshot the page cut falls back to the built-in whoosh and
    the other cues are left out. Returns how many cues were written."""
    crew = cfg.get("crew") or {}
    for s in ep.get("scenes") or []:
        s.pop("cues", None)
    if crew.get("sound_cues", True) is False:
        return 0
    volume = float(crew.get("cue_volume", 0.8))
    folder = public / "episodes" / ep["id"] / "cues"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    rel = f"episodes/{ep['id']}/cues"
    wants = [(s, 0.0, PAGE_CUT) for s in page_cuts(ep)]
    wants += [(s, float(c["at"]), c["want"]) for s in ep.get("scenes") or [] for c in s.get("sounds") or [] if c.get("want")]
    try:
        import earshot.make  # noqa: F401
        have = True
    except Exception:  # noqa: BLE001
        have = False
        log("  sound cues: earshot is not installed, so only the page-cut whoosh plays")
    made, n = {}, 0
    for k, (scene, at, want) in enumerate(wants):
        name = f"cue{k}.wav"
        if want in made:
            name = made[want]
        else:
            try:
                if have:
                    ok = _earshot(want, folder / name, seed=k)
                elif want == PAGE_CUT:
                    _wav(folder / name, 0.6 * _whoosh())
                    ok = True
                else:
                    ok = False
            except Exception as e:  # noqa: BLE001
                log(f"  sound cue '{want}' left out: {type(e).__name__}: {str(e)[:120]}")
                ok = False
            if not ok:
                continue
            made[want] = name
        scene.setdefault("cues", []).append({"at": round(max(0.0, at), 3), "src": f"{rel}/{name}", "volume": volume})
        n += 1
    if n:
        log(f"  sound cues: {n} ({', '.join(sorted(made))})")
    return n
