"""The check before posting: the rendered video is measured and looked at, and a video that fails is held, not posted.

The checklist borrows the ideas (not the code; it is AGPL) of OpenMontage's post-render self-review: probe the file,
sample frames for black screens and broken overlays, measure the audio, and check the captions. On top of that:
- Earshot (MIT) measures the mix: loudness, true peak, clipped samples and drop-outs inside the narration.
- faster-whisper transcribes the finished video and the words are compared with the script, which catches stumbles,
  misreads and music loud enough to bury Simon.
- Opus 5.5 at high effort looks at one frame a second for an empty stage, cut-off or overlapping text, a repeated or
  wrong photo, and broken overlays.
config `gate.mode`: block (default: a failure holds the post), report (log only) or off. Every check that cannot run
(a tool missing, a model unreachable) is a warning, never a failure, so an outage can't stop the day's posts.
"""
import base64
import difflib
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .. import config

DEFAULTS = {
    "mode": "block",
    "min_s": 10.0, "max_s": 180.0, "width": 1080, "height": 1920,
    "black_s": 0.5,          # black longer than this, away from the first and last second, fails
    "freeze_s": 3.0,         # same bar as scripts/qa_check.py
    "lufs": -14.0, "lufs_tol": 3.0, "max_peak": -0.5,
    "dropout_s": 1.5,        # a silence inside the narration longer than this fails; 0.7 s and up is a warning
    "min_match": 0.80,       # share of script words the transcript must match
    "whisper_model": "base.en",
    "vision": True, "vision_effort": "high",
}

VISION_RULES = """You check a finished vertical short video before it posts. The image is a contact sheet: one frame
per second, left to right, top to bottom, six to a row; frame
number = row x 6 + column, counting from 0 (it is also the second in the video). The video explains one startup funding round over a map,
a beige company page and photos. Report only what you can see in the frames:
- empty: a stage with nothing on it for 2 or more frames in a row (blank beige page, empty map with no label)
- cut_off: text or a tag running off the edge, clipped, or covered by another element
- overlap: two text elements on top of each other
- unreadable: text too small, blurred or with too little contrast to read on a phone
- repeated_photo: the same photo shown in two separate parts of the video
- broken: a missing image box, placeholder, error text, a glitch or a stretched or squashed image
- wrong_photo: a photo that plainly does not match the company or person the on-screen text names
Severity "block" for broken, cut_off, overlap and empty; "warn" for the rest. Give the frame numbers. Return an empty
list when the frames are clean. Never invent problems to look thorough."""


class Finding(BaseModel):
    kind: Literal["empty", "cut_off", "overlap", "unreadable", "repeated_photo", "broken", "wrong_photo"]
    severity: Literal["block", "warn"]
    frames: list[int]
    what: str = Field(description="One sentence: what is wrong")


class Look(BaseModel):
    findings: list[Finding]


def settings(cfg: dict | None) -> dict:
    s = {**DEFAULTS, **((cfg or {}).get("gate") or {})}
    if s["mode"] is False or s["mode"] not in ("block", "report", "off"):
        s["mode"] = "off" if s["mode"] is False else "block"
    s["language"] = config.language(cfg or {})
    if s["language"] != "en" and str(s["whisper_model"]).endswith(".en"):
        s["whisper_model"] = s["whisper_model"][:-3]  # an English-only model can't hear another channel's language
    return s


def _tool(name: str) -> str | None:
    found = shutil.which(name)
    if found or name != "ffmpeg":
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _ff_log(video: Path, *args: str) -> str:
    return subprocess.run([_tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(video), *args, "-f", "null", "-"],
                          capture_output=True, text=True).stderr


# ---- the file itself ----

def _probe_with_ffmpeg(video: Path, s: dict) -> tuple[list[str], list[str], float]:
    if not _tool("ffmpeg"):
        return [], ["ffmpeg missing: file not probed"], 0.0
    head = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-i", str(video)], capture_output=True, text=True).stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", head)
    dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
    size = re.search(r"Stream #.*Video:.*?(\d{2,5})x(\d{2,5})", head)
    fails = []
    if not size:
        fails.append("no video stream")
    elif (int(size[1]), int(size[2])) != (s["width"], s["height"]):
        fails.append(f"size {size[1]}x{size[2]}, expected {s['width']}x{s['height']}")
    if not re.search(r"Stream #.*Audio:", head):
        fails.append("no audio stream")
    if not s["min_s"] <= dur <= s["max_s"]:
        fails.append(f"length {dur:.1f}s is outside {s['min_s']:.0f}-{s['max_s']:.0f}s")
    return fails, [], dur


def probe(video: Path, s: dict) -> tuple[list[str], list[str], float]:
    """(fails, warns, duration) from ffprobe: streams, size and length."""
    if not _tool("ffprobe"):  # GitHub's runners have no ffmpeg on the PATH; imageio-ffmpeg's binary still reads the header
        return _probe_with_ffmpeg(video, s)
    r = subprocess.run([_tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                       capture_output=True, text=True)
    try:
        info = json.loads(r.stdout)
    except ValueError:
        return ["the file could not be read"], [], 0.0
    streams = info.get("streams", [])
    v = next((x for x in streams if x.get("codec_type") == "video"), None)
    a = next((x for x in streams if x.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration") or 0)
    fails = []
    if not v:
        fails.append("no video stream")
    elif (v.get("width"), v.get("height")) != (s["width"], s["height"]):
        fails.append(f"size {v.get('width')}x{v.get('height')}, expected {s['width']}x{s['height']}")
    if not a:
        fails.append("no audio stream")
    if not s["min_s"] <= dur <= s["max_s"]:
        fails.append(f"length {dur:.1f}s is outside {s['min_s']:.0f}-{s['max_s']:.0f}s")
    return fails, [], dur


def frames(video: Path, dur: float, s: dict) -> tuple[list[str], list[str]]:
    """Black screens away from the ends, and frozen picture, sampled by ffmpeg."""
    if not _tool("ffmpeg"):
        return [], ["ffmpeg missing: frames not checked"]
    fails = []
    end = dur or 1e9
    for a, b in re.findall(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)", _ff_log(video, "-vf", "blackdetect=d=0.25")):
        a, b = float(a), float(b)
        inside = min(b, end - 1.0) - max(a, 1.0)  # black in the first or last second is a fade, not a hole
        if inside > s["black_s"]:
            fails.append(f"black screen {a:.1f}-{b:.1f}s")
    log = _ff_log(video, "-vf", "freezedetect=n=0.003:d=1.5")
    freezes = [float(x) for x in re.findall(r"freeze_duration:\s*([\d.]+)", log)]
    starts = [float(x) for x in re.findall(r"freeze_start:\s*([\d.]+)", log)]
    if dur and len(starts) > len(freezes):  # a freeze that runs to the end never logs its duration
        freezes.append(dur - starts[-1])
    # Say where, so the held video can be fixed without downloading it (Valkai, Dec 13).
    fails += [f"picture frozen for {d:.1f}s" + (f" from {starts[k]:.1f}s" if k < len(starts) else "")
              for k, d in enumerate(freezes) if d > s["freeze_s"]]
    return fails, []


# ---- sound ----

def _load_mono(path: Path):
    """The mix as (n, 2) float32 at Earshot's rate, decoded with our own ffmpeg: Earshot's loader calls an ffmpeg on
    the PATH, which GitHub's runners lack. Stereo, as BS.1770 measures it: a mono downmix of a centred voice reads up
    to 3 dB hotter. (The name is kept for the tests that patch it.)"""
    from earshot import audio
    return _pcm(path, audio.SR, channels=2).reshape(-1, 2)


def measure(x) -> dict:
    """Loudness, true peak, clipping and drop-outs of mono samples at earshot.audio.SR, with Earshot's base install
    (its BS.1770 meter in earshot.features; earshot.timeline needs the torch extra, which the runner leaves out)."""
    import numpy as np
    from earshot import audio, features
    sr = audio.SR
    x = np.asarray(x, dtype=np.float64)
    lufs = features.integrated_lufs(x)
    hot = (np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)) >= 0.999
    starts = np.flatnonzero(hot[1:] & ~hot[:-1]) + 1 if len(x) > 1 else np.array([], dtype=int)
    if len(x) and hot[0]:
        starts = np.concatenate([[0], starts])
    runs = [i for i in starts if hot[i:i + 3].all()]  # 3 samples in a row at full scale
    t, mom = features.loudness_curve(x, 0.4, 0.1)
    quiet = mom < -50
    silences, i, dur = [], 0, x.shape[0] / sr
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j + 1 < len(quiet) and quiet[j + 1]:
                j += 1
            a, b = max(0.0, t[i] - 0.2), min(dur, t[j] + 0.2)
            where = "lead-in" if a <= 0.3 else "tail" if b >= dur - 0.3 else "middle"
            silences.append({"start": a, "end": b, "where": where})
            i = j + 1
        else:
            i += 1
    return {"integrated_lufs": None if lufs <= -69.9 else lufs, "true_peak_dbtp": features.true_peak_dbtp(x),
            "clipping": {"runs": len(runs), "times": [i / sr for i in runs[:5]]}, "silences": silences}


def sound(video: Path, s: dict) -> tuple[list[str], list[str]]:
    """Earshot's loudness picture of the final mix: level, true peak, clipping and drop-outs."""
    try:
        r = measure(_load_mono(video))
    except Exception as e:  # not installed, or the file has no readable audio
        return [], [f"sound not measured ({type(e).__name__}: {str(e)[:80]})"]
    fails, warns = [], []
    lufs, peak = r.get("integrated_lufs"), r.get("true_peak_dbtp")
    if lufs is None:
        fails.append("the audio is silent")
    elif abs(lufs - s["lufs"]) > s["lufs_tol"]:
        fails.append(f"loudness {lufs:.1f} LUFS, target {s['lufs']:.0f}")
    if peak is not None and peak > s["max_peak"]:
        fails.append(f"true peak {peak:+.1f} dBTP")
    if r.get("clipping", {}).get("runs"):
        fails.append(f"clipped audio in {r['clipping']['runs']} places, first at {r['clipping']['times'][0]:.1f}s")
    for gap in r.get("silences", []):
        if gap.get("where") in ("lead-in", "tail"):
            continue
        start, end = float(gap.get("start", 0)), float(gap.get("end", 0))
        if end - start > s["dropout_s"]:
            fails.append(f"audio drops out {start:.1f}-{end:.1f}s")
        elif end - start > 0.7:
            warns.append(f"pause {start:.1f}-{end:.1f}s")
    return fails, warns


WORD = re.compile(r"[^\W_]+")  # letters and digits, accents included (dólares, año)


def _words(text: str) -> list[str]:
    return WORD.findall(text.lower().replace("%", " percent").replace("&", " and "))


def compare(script: str, heard: str) -> tuple[float, list[str]]:
    """(share of script words matched, the spans that differ) between the script and the transcript."""
    a, b = _words(script), _words(heard)
    if not a:
        return 1.0, []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    matched = sum(blk.size for blk in sm.get_matching_blocks())
    diffs = [f"script \"{' '.join(a[i1:i2])}\" / heard \"{' '.join(b[j1:j2])}\""
             for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal" and (i2 - i1) + (j2 - j1) > 1]
    return matched / len(a), diffs[:8]


def _pcm(video: Path, rate: int, channels: int = 1):
    """The mix as interleaved float32 at `rate`, decoded with our own ffmpeg."""
    import numpy as np
    out = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-i", str(video), "-vn", "-ac", str(channels),
                          "-ar", str(rate), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def _pcm16k(video: Path):
    """16 kHz for faster-whisper, whose own PyAV decoder breaks on PyAV 19."""
    return _pcm(video, 16000)


def transcribe(video: Path, model: str, language: str = "en") -> str:
    from faster_whisper import WhisperModel
    segments, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(_pcm16k(video), language=language,
                                                                                     vad_filter=False)
    return " ".join(seg.text for seg in segments)


def speech(ep: dict, video: Path, s: dict) -> tuple[list[str], list[str]]:
    """What Simon is heard saying in the finished mix, against the script."""
    script = " ".join(sc.get("narration", "") for sc in ep.get("scenes", []))
    try:
        heard = transcribe(video, s["whisper_model"], s.get("language", "en"))
    except Exception as e:
        return [], [f"speech not transcribed ({type(e).__name__}{': ' + str(e)[:80] if str(e) else ''})"]
    share, diffs = compare(script, heard)
    if share < s["min_match"]:
        return [f"only {share:.0%} of the script is heard as written (misread, stumble or music over the voice): "
                + "; ".join(diffs[:4])], []
    return [], [f"heard differently: {d}" for d in diffs[:3]]


def captions(ep: dict) -> tuple[list[str], list[str]]:
    """Every narrated scene needs timed caption words that cover its narration."""
    fails = []
    for i, sc in enumerate(ep.get("scenes", [])):
        n = len(_words(sc.get("narration", "")))
        got = len(sc.get("words") or [])
        if n and not got:
            fails.append(f"scene {i} ({sc.get('kind', '')}) has no captions")
        elif n and got < 0.8 * n:
            fails.append(f"scene {i} captions cover {got} of {n} words")
    return fails, []


def drawings(ep: dict) -> tuple[list[str], list[str]]:
    """Every video that posts has at least one drawn diagram (Santi, Dec 13: 'we have to have diagrams in all
    publishes')."""
    if any(b.get("kind") == "diagram" for sc in ep.get("scenes", []) for b in sc.get("shots") or []):
        return [], []
    return ["no drawn diagrams anywhere in the video"], []


# ---- the picture, looked at ----

def contact_sheet(video: Path, out: Path, dur: float, cols: int = 6, width: int = 200) -> Path:
    """One frame a second (every two seconds past 90 s) tiled six to a row; tall sheets stay under the API's 8,000 px."""
    fps = 1 if dur <= 90 else 0.5
    rows = max(1, math.ceil(max(dur, 1) * fps / cols))
    subprocess.run([_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vf",
                    f"fps={fps},scale={width}:-1,tile={cols}x{rows}", "-frames:v", "1", str(out)],
                   check=True, capture_output=True)
    return out


def look(cfg: dict, ep: dict, video: Path, s: dict, dur: float = 60.0, log=print) -> tuple[list[str], list[str]]:
    if not s["vision"]:
        return [], []
    from ..write import _client
    try:
        with tempfile.TemporaryDirectory() as tmp:
            sheet = contact_sheet(video, Path(tmp) / "sheet.png", dur)
            data = base64.b64encode(sheet.read_bytes()).decode()
        names = ", ".join(filter(None, [ep.get("company", {}).get("name", "")]
                                 + [i.get("name", "") for i in ep.get("investors", [])]))
        msg = _client().messages.parse(
            model="claude-opus-5-5",
            max_tokens=16000,
            output_config={"effort": s["vision_effort"]},
            purpose="visual-check",
            system=VISION_RULES,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
                {"type": "text", "text": f"Names on screen should be: {names or 'unknown'}."}]}],
            output_format=Look,
        )
    except Exception as e:
        return [], [f"frames not looked at ({type(e).__name__})"]
    found = getattr(msg, "parsed_output", None)
    if getattr(msg, "stop_reason", "") == "refusal" or found is None:
        return [], ["frames not looked at (no readable answer)"]
    fails = [f"{f.kind} at frames {f.frames}: {f.what}" for f in found.findings if f.severity == "block"]
    warns = [f"{f.kind} at frames {f.frames}: {f.what}" for f in found.findings if f.severity != "block"]
    return fails, warns


def run(cfg: dict, ep: dict, video: Path, log=print) -> dict:
    """{"ok", "fails", "warns"}. ok is False only when mode is block and something failed."""
    s = settings(cfg)
    if s["mode"] == "off":
        return {"ok": True, "fails": [], "warns": []}
    fails, warns, dur = probe(video, s)
    for f, w in (frames(video, dur, s), sound(video, s), speech(ep, video, s), captions(ep), drawings(ep), look(cfg, ep, video, s, dur, log)):
        fails += f
        warns += w
    for line in fails:
        log(f"  check FAIL: {line}")
    for line in warns:
        log(f"  check note: {line}")
    return {"ok": not (fails and s["mode"] == "block"), "fails": fails, "warns": warns}
