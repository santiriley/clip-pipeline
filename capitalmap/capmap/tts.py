"""Narration with word timings, one ElevenLabs call per scene.

The raw MP3 and alignment JSON are stored under data/tts-cache, keyed by the request (text, voice, model,
settings, and the neighbouring text when it is sent). A hit copies that audio and skips the API, so ducking,
trimming, and pads can change without buying the same line again. ci/data.sh save keeps the cache on the
data branch; the preview workflow also restores it with actions/cache.
"""
import base64
import hashlib
import json
import os
import re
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


# How names should sound, as plain words the voice can't misread (it reads "Y Combinator" as "I Combinator").
# Each spoken form has the same number of words as the written one, so captions keep the written spelling.
SAY = [(re.compile(r"\bY Combinator\b"), "Why Combinator")]


def spoken(text: str) -> str:
    for pat, say in SAY:
        text = pat.sub(say, text)
    return text


def written_words(words: list[dict], text: str) -> list[dict]:
    """Put the script's own spelling back on the timed words (the alignment spells what the voice was given)."""
    toks = text.split()
    if len(toks) != len(words):
        return words
    return [{**w, "text": t} for w, t in zip(words, toks)]


BREATH_GAP = 0.12  # only real pauses. Shorter gaps are consonants; ducking them chops the line.
# Measured on cached takes (Dec 11): an inhale is a 120-180ms hiss at 25-30 dB under the words, and it ends 20 to 70ms
# before ElevenLabs' aligned start of the next word, which in turn sits at or a little before the real sound.
# The old duck (0.35, restored over 40ms ending 15ms before that start) and tighten_pauses (which keeps the 0.19s
# before the word, exactly where the inhale is) left the hiss right before each word: the gasp on every pause.
# Now a pause sits 24 dB down and the voice comes back in 10ms at the word's measured onset.
BREATH_GAIN = 0.06
FADE_DOWN = 0.04  # out of a word: slow, so its tail decays naturally
FADE_UP = 0.01  # into the next word: fast, so no inhale rides the ramp
ONSET_LATE = 0.04  # the onset may sit up to this far after the aligned start (silence between them stays ducked)
ONSET_EARLY = 0.06  # or this far before it, when loud speech is already there (alignment late)
LEAD_KEEP = 0.02  # seconds of audio kept before the first word. 0.08 left the inhale in.
PAUSE_CAP = 0.38  # a pause in the middle of a line is kept this long, not the full breath
PAUSE_FADE = 0.04  # fade at each side of a cut so the join is not a click


def lead_in(words: list[dict]) -> float:
    """How much to skip at the start of a clip. The inhale sits in the silence before the first word."""
    if not words:
        return 0.0
    return round(max(0.0, words[0]["start"] - LEAD_KEEP), 3)


def breath_spans(words: list[dict], onsets: dict[int, float] | None = None) -> list[tuple[float, float]]:
    """Regions to duck: the inhale before the first word, the gaps between words, and the tail after the last.

    Each span ends where the voice is back at full volume. That is the next word's measured onset (onsets, by word
    index, from voiced_onsets) when there is one, else its aligned start. The restore ramp (FADE_UP) sits inside
    the span, so nothing before the onset is played loud.
    """
    onsets = onsets or {}
    spans = []
    if words and words[0]["start"] > 0.05:
        spans.append((0.0, max(0.0, onsets.get(0, words[0]["start"]))))
    for i, (a, b) in enumerate(zip(words, words[1:]), start=1):
        if b["start"] - a["end"] > BREATH_GAP:
            spans.append((a["end"] + 0.02, onsets.get(i, b["start"])))
    if words:
        spans.append((words[-1]["end"] + 0.04, 9999))
    return [(x, y) for x, y in spans if y - x > 0.04]


def voiced_onsets(pcm, rate: int, words: list[dict]) -> dict[int, float]:
    """Where each word after a pause really starts, measured on the audio.

    Forward from the aligned start: the first 5ms frame within 30 dB of the word's loudest frame, so an "s" or "ch"
    counts while the near-silence after an inhale does not. Backward: only speech within 12 dB of that peak moves the
    onset earlier, which an inhale (25 to 30 dB down) never reaches. Limited to ONSET_EARLY / ONSET_LATE.
    """
    import numpy as np

    x = np.asarray(pcm, dtype=float)
    hop = max(1, int(rate * 0.005))
    out: dict[int, float] = {}

    def level(t0: float, t1: float):
        a, b = max(0, int(t0 * rate)), min(len(x), int(t1 * rate))
        n = (b - a) // hop
        if n <= 0:
            return a, np.zeros(0)
        seg = x[a: a + n * hop].reshape(n, hop)
        return a, 20 * np.log10(np.sqrt((seg ** 2).mean(axis=1)) + 1e-9)

    for i, w in enumerate(words):
        if i == 0 or w["start"] - words[i - 1]["end"] <= BREATH_GAP:
            continue
        t0 = w["start"]
        a, ahead = level(t0, t0 + 0.3)
        if not len(ahead) or ahead.max() < -70:
            continue
        peak = ahead.max()
        onset = t0
        b0, behind = level(max(words[i - 1]["end"] + 0.02, t0 - ONSET_EARLY), t0)
        loud = np.nonzero(behind >= peak - 12)[0]
        if len(loud):
            onset = (b0 + loud[0] * hop) / rate
        else:
            hits = np.nonzero(ahead >= peak - 30)[0]
            if len(hits):
                onset = min(t0 + ONSET_LATE, (a + hits[0] * hop) / rate)
        out[i] = round(onset, 3)
    return out


def breath_volume_expr(spans: list[tuple[float, float]], gain: float = BREATH_GAIN, fade: float = FADE_DOWN,
                       fade_up: float = FADE_UP) -> str:
    """ffmpeg volume expression. Each ducked region fades down slowly and comes back fast, ending at its edge."""
    depth = 1 - gain
    parts = []
    for a, b in spans:
        down = f"min(1\\,max(0\\,(t-{a:.3f})/{fade:.3f}))"
        if b >= 100:
            parts.append(down)
        else:
            up = f"min(1\\,max(0\\,({b:.3f}-t)/{fade_up:.3f}))"
            parts.append(f"{down}*{up}")
    # ffmpeg's max() takes exactly two arguments. The flat max(a,b,c,...) used until Dec 11 failed to parse on any
    # clip with a pause in it, so quiet_breaths() returned 0 and no breath was ever ducked. Nest it instead.
    inner = parts[-1]
    for part in reversed(parts[:-1]):
        inner = f"max({part}\\,{inner})"
    return f"1-{depth:.3f}*({inner})"


def excess_cuts(words: list[dict], cap: float = PAUSE_CAP) -> list[tuple[float, float]]:
    """Middle of a line only: the slice of a long gap that is past the cap, in original seconds."""
    cuts = []
    for a, b in zip(words, words[1:]):
        gap = b["start"] - a["end"]
        if gap <= cap + 0.04:
            continue
        left = a["end"] + cap / 2
        right = b["start"] - cap / 2
        if right - left >= 0.05:
            cuts.append((round(left, 3), round(right, 3)))
    return cuts


def shift_words_for_cuts(words: list[dict], cuts: list[tuple[float, float]]) -> list[dict]:
    """Move each word back by the silence removed before it, so captions stay on the voice."""
    def shift(t: float) -> float:
        removed = 0.0
        for a, b in cuts:
            if t >= b:
                removed += b - a
            elif t > a:
                return round(a - removed, 3)
        return round(t - removed, 3)

    return [{**w, "start": shift(w["start"]), "end": shift(w["end"])} for w in words]


def tighten_pauses(path: Path, words: list[dict], cap: float = PAUSE_CAP) -> tuple[list[dict], int]:
    """Cut mid-line pauses down to about 0.38s, with a short fade on each side of the splice.

    Returns the words on the new timeline. The file is unchanged when there is nothing to cut
    or ffmpeg is missing.
    """
    cuts = excess_cuts(words, cap)
    if not cuts:
        return words, 0
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        ff = shutil.which("ffmpeg")
    if not ff:
        return words, 0
    file_len = duration(path) or (words[-1]["end"] + 0.5)
    bounds = []
    cursor = 0.0
    for a, b in cuts:
        bounds.append((cursor, a))
        cursor = b
    bounds.append((cursor, max(file_len, cursor + 0.05)))
    parts, labels = [], []
    for i, (a, b) in enumerate(bounds):
        dur = max(0.05, b - a)
        chain = f"atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS"
        if i > 0:
            chain += f",afade=t=in:st=0:d={PAUSE_FADE:.3f}"
        if i < len(bounds) - 1:
            chain += f",afade=t=out:st={max(0.0, dur - PAUSE_FADE):.3f}:d={PAUSE_FADE:.3f}"
        parts.append(f"[0:a]{chain}[s{i}]")
        labels.append(f"[s{i}]")
    fc = ";".join(parts) + ";" + "".join(labels) + f"concat=n={len(labels)}:v=0:a=1[out]"
    tmp = path.with_suffix(".tight" + path.suffix)
    codec = ["-c:a", "libmp3lame", "-b:a", "192k"] if path.suffix == ".mp3" else ["-c:a", "pcm_s16le"]
    try:
        subprocess.run(
            [ff, "-loglevel", "error", "-y", "-i", str(path), "-filter_complex", fc, "-map", "[out]", *codec, str(tmp)],
            check=True, timeout=120, capture_output=True,
        )
        tmp.replace(path)
    except Exception:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        return words, 0
    return shift_words_for_cuts(words, cuts), len(cuts)


def measured_onsets(ff: str, path: Path, words: list[dict]) -> dict[int, float]:
    """Decode the clip to 16 kHz mono and measure each post-pause onset. Empty when decoding fails."""
    if not words:
        return {}
    try:
        import numpy as np

        raw = subprocess.run([ff, "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             check=True, timeout=120, capture_output=True).stdout
        return voiced_onsets(np.frombuffer(raw, dtype=np.int16) / 32768.0, 16000, words)
    except Exception:  # noqa: BLE001
        return {}


def quiet_breaths(path: Path, words: list[dict], gain: float = BREATH_GAIN) -> int:
    """Turn down the inhales (before the first word, between words, and after the last) to near silence.
    Returns how many pauses were treated; leaves the file alone if ffmpeg isn't there or fails."""
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        ff = shutil.which("ffmpeg")
    if not ff:
        return 0
    spans = breath_spans(words, measured_onsets(ff, path, words))
    if not spans:
        return 0
    # eval=frame: the gain follows t. Without it ffmpeg evaluates once at t=NaN and the filter fails. asetnsamples
    # makes each audio frame 64 samples (~1.5ms), so a 10ms fade is a fade and not one 23ms step.
    chain = "asetnsamples=n=64,volume=volume='" + breath_volume_expr(spans, gain) + "':eval=frame"
    tmp = path.with_suffix(".q.mp3")
    try:
        subprocess.run([ff, "-loglevel", "error", "-y", "-i", str(path), "-af", chain, "-c:a", "libmp3lame",
                        "-b:a", "192k", str(tmp)], check=True, timeout=120, capture_output=True)
        tmp.replace(path)
    except Exception as e:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        err = getattr(e, "stderr", b"") or b""
        print(f"  breaths NOT quieted ({type(e).__name__}): {err.decode(errors='replace')[:160] if isinstance(err, bytes) else err}")
        return 0
    return len(spans)


def voice_settings(v: dict) -> dict:
    """The settings sent to ElevenLabs. These are part of the cache key."""
    return {
        "stability": float(v.get("stability", 0.65)),
        "similarity_boost": float(v.get("similarity_boost", 0.75)),
        "speed": float(v.get("speed", 1.12)),
    }


def speech_body(text: str, model_id: str, settings: dict, previous_text, next_text) -> dict:
    return {
        "text": text,
        "model_id": model_id,
        # 1.0 is ElevenLabs' default pace; Santi found it slow. Range 0.7-1.2.
        # Higher stability reads steadier, with fewer gasps and breaths (0.5 let them through).
        "voice_settings": settings,
        # Neighbouring scenes as context keeps the read sounding like one take.
        "previous_text": previous_text,
        "next_text": next_text,
    }


def speech_key(voice_id: str, body: dict) -> str:
    """sha256 of everything that changes the audio ElevenLabs returns."""
    payload = {
        "text": body["text"],
        "voice_id": voice_id,
        "model_id": body["model_id"],
        "voice_settings": body["voice_settings"],
        "previous_text": body.get("previous_text"),
        "next_text": body.get("next_text"),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def cache_dir(cfg) -> Path:
    return Path(cfg["work_dir"]) / "tts-cache"


class ElevenLabs:
    """Thin client so tests can substitute a fake and prove the cache skips the network."""

    def __init__(self, api_key: str):
        self.api_key = api_key

    def synthesize(self, voice_id: str, body: dict) -> tuple[bytes, dict]:
        r = requests.post(
            API.format(voice=voice_id),
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
            json=body,
            timeout=120,
        )
        if r.status_code >= 400:
            raise SystemExit(f"ElevenLabs {r.status_code}: {r.text[:300]}")
        data = r.json()
        alignment = data.get("alignment") or {
            "characters": [], "character_start_times_seconds": [], "character_end_times_seconds": [],
        }
        return base64.b64decode(data["audio_base64"]), alignment


def cached_speech(client, folder: Path, voice_id: str, body: dict) -> tuple[bytes, dict, bool]:
    """Return (raw mp3, alignment, hit). The files are the API response, before ducking or trimming."""
    folder.mkdir(parents=True, exist_ok=True)
    key = speech_key(voice_id, body)
    mp3, meta = folder / f"{key}.mp3", folder / f"{key}.json"
    if mp3.is_file() and meta.is_file():
        try:
            return mp3.read_bytes(), json.loads(meta.read_text()), True
        except ValueError:
            pass
    audio, alignment = client.synthesize(voice_id, body)
    from . import costs
    costs.append(model=f"elevenlabs {body.get('model_id', '')}".strip(), kind="voice", purpose=voice_id[:8],
                 output_tokens=len(body.get("text", "")), usd="0")  # the Creator plan is monthly: characters are the cost
    mp3.write_bytes(audio)
    meta.write_text(json.dumps(alignment))
    return audio, alignment, False


def split_alignment(words: list[dict], scene_texts: list[str]) -> list[list[dict]]:
    """Give each scene the alignment words for its own text, timed from zero.

    One ElevenLabs call returns words for the whole script. Scenes are split by
    walking that list in order, one token per narration word. A scene with no
    remaining words gets an empty list. Times are shifted so each scene starts at 0.
    """
    idx = 0
    out = []
    for text in scene_texts:
        n = len((text or "").split())
        chunk = words[idx:idx + n]
        idx += n
        if not chunk:
            out.append([])
            continue
        origin = chunk[0]["start"]
        out.append([{**w, "start": round(w["start"] - origin, 3), "end": round(w["end"] - origin, 3)} for w in chunk])
    return out


def voice_speed(cfg, ep: dict | None = None) -> float:
    """Control pace is voice.speed. A story-shape episode uses its own speed when config sets one."""
    from .story import voice_speed as _speed
    return _speed(cfg, ep)


def narrate(cfg, ep: dict, log=print, client=None, only: set[int] | None = None) -> dict:
    """Voice every scene, or only the scenes in `only` (a hook variant re-voices its hook line and keeps the rest)."""
    v = cfg.get("voice", {})
    if client is None:
        key = os.getenv("ELEVENLABS_API_KEY", "")
        if not key or not v.get("voice_id"):
            raise SystemExit("Set ELEVENLABS_API_KEY in .env and voice.voice_id in config.yaml first.")
        client = ElevenLabs(key)
    elif not v.get("voice_id"):
        raise SystemExit("Set voice.voice_id in config.yaml first.")
    public = Path(cfg["render"]["video_dir"]) / "public" / "episodes" / ep["id"]
    public.mkdir(parents=True, exist_ok=True)
    folder = cache_dir(cfg)
    settings = voice_settings(v)
    # Story-shape uses its own pace. The speed is inside the cache key, so the two variants do not share a file.
    settings = {**settings, "speed": voice_speed(cfg, ep)}
    model_id = v.get("model_id", "eleven_multilingual_v2")
    narrations = [spoken(s["narration"]) for s in ep["scenes"]]
    # single_take is off by default. One call costs about the same characters as the
    # scenes do today (ElevenLabs bills the text, not the number of requests) and uses
    # 1 request instead of one per scene: about 4-5 for a deal, about 10 for a roundup.
    if v.get("single_take") and only is None:
        return _narrate_single(cfg, ep, v, narrations, log)
    for i, s in enumerate(ep["scenes"]):
        if only is not None and i not in only:
            continue
        body = speech_body(
            narrations[i], model_id, settings,
            " ".join(narrations[:i])[-500:] or None,
            " ".join(narrations[i + 1:])[:500] or None,
        )
        audio, alignment, hit = cached_speech(client, folder, v["voice_id"], body)
        f = public / f"{i}.mp3"
        f.write_bytes(audio)
        words = words_from_alignment(alignment)
        if narrations[i] != s["narration"]:
            words = written_words(words, s["narration"])
        breaths = quiet_breaths(f, words) if v.get("quiet_breaths", True) else 0
        if words:
            words, _ = tighten_pauses(f, words)
        s["audio"] = f"episodes/{ep['id']}/{i}.mp3"
        file_len = duration(f)
        if words:
            # Cut the silence ElevenLabs leaves before the first and after the last word.
            lead = lead_in(words)
            s["audioOffsetSec"] = round(lead, 3)
            s["words"] = [{**w, "start": w["start"] - lead, "end": w["end"] - lead} for w in words]
            s["durationSec"] = round(words[-1]["end"] - lead + 0.15, 3)
        else:
            s["audioOffsetSec"] = 0
            s["words"] = []
            s["durationSec"] = file_len
        n = len(s["narration"].split())
        log(f"  scene {i} ({s['kind']}): {s['durationSec']:.1f}s spoken ({n / max(s['durationSec'], 0.1):.1f} words/s; file {file_len:.1f}s; {breaths} pauses quieted){' [tts cache]' if hit else ''}")
    return ep


def _stamp(s: dict, f: Path, words: list[dict], quiet: bool, log) -> None:
    breaths = quiet_breaths(f, words) if quiet else 0
    if words:
        words, _ = tighten_pauses(f, words)
    file_len = duration(f)
    if words:
        lead = lead_in(words)
        s["audioOffsetSec"] = round(lead, 3)
        s["words"] = [{**w, "start": w["start"] - lead, "end": w["end"] - lead} for w in words]
        s["durationSec"] = round(words[-1]["end"] - lead + 0.15, 3)
    else:
        s["audioOffsetSec"] = 0
        s["words"] = []
        s["durationSec"] = file_len
    n = len(s["narration"].split())
    log(f"  scene {s['kind']}: {s['durationSec']:.1f}s spoken ({n / max(s['durationSec'], 0.1):.1f} words/s; file {file_len:.1f}s; {breaths} pauses quieted)")


def _narrate_single(cfg, ep: dict, v: dict, narrations: list[str], log) -> dict:
    """One ElevenLabs request for the whole episode, then one file per scene."""
    key = os.getenv("ELEVENLABS_API_KEY", "")
    public = Path(cfg["render"]["video_dir"]) / "public" / "episodes" / ep["id"]
    r = requests.post(
        API.format(voice=v["voice_id"]),
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        json={
            "text": " ".join(narrations),
            "model_id": v.get("model_id", "eleven_multilingual_v2"),
            "voice_settings": {"stability": float(v.get("stability", 0.65)), "similarity_boost": 0.75, "speed": voice_speed(cfg, ep)},
        },
        timeout=180,
    )
    if r.status_code >= 400:
        raise SystemExit(f"ElevenLabs {r.status_code}: {r.text[:300]}")
    data = r.json()
    whole = public / "take.mp3"
    whole.write_bytes(base64.b64decode(data["audio_base64"]))
    words = words_from_alignment(data.get("alignment") or {"characters": [], "character_start_times_seconds": [], "character_end_times_seconds": []})
    idx = 0
    ranges = []
    for text in narrations:
        n = len(text.split())
        chunk = words[idx:idx + n]
        idx += n
        if chunk:
            ranges.append((max(0.0, chunk[0]["start"] - 0.02), chunk[-1]["end"] + 0.08))
        else:
            ranges.append(None)
    scenes = split_alignment(words, narrations)
    for i, s in enumerate(ep["scenes"]):
        f = public / f"{i}.mp3"
        if ranges[i] is None:
            f.write_bytes(b"")
            _stamp(s, f, [], False, log)
        else:
            a, b = ranges[i]
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(whole), "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-c:a", "libmp3lame", "-q:a", "4", str(f)],
                check=True,
            )
            _stamp(s, f, scenes[i], bool(v.get("quiet_breaths", True)), log)
        s["audio"] = f"episodes/{ep['id']}/{i}.mp3"
    return ep
