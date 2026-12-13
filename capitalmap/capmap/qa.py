"""Visual QA: checks a rendered video before it posts, with ffmpeg (free) and, if switched on, a vision model.

ffmpeg finds black frames, dead air inside the narration, and loudness off the -14 LUFS target. contact_sheet() tiles one
frame per second into a single PNG, which is what the vision review (config qa.vision, off by default) reads for wrong
photos, unreadable or clipped text and holds that never change. The result is a report; nothing here blocks a post.
"""
import base64
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel, Field

DEFAULTS = {
    "enabled": True,
    "black_min_s": 0.25,   # shorter black is a cut, longer is a hole
    "silence_db": -45,
    "silence_min_s": 0.7,  # a pause longer than this inside the narration reads as dead air
    "edge_s": 1.0,         # silence touching the first or last second is the intro or the tail, not a gap
    "lufs": -14.0,
    "lufs_tol": 2.0,
    "max_peak": -0.5,      # dBTP; render.loudnorm aims for -1
    "vision": False,
    "vision_effort": "low",
}

BLACK = re.compile(r"black_start:\s*(\d+(?:\.\d+)?)\s+black_end:\s*(\d+(?:\.\d+)?)")
SIL_START = re.compile(r"silence_start:\s*(-?\d+(?:\.\d+)?)")
SIL_END = re.compile(r"silence_end:\s*(\d+(?:\.\d+)?)")
LUFS = re.compile(r"\bI:\s+(-?\d+(?:\.\d+)?) LUFS")
PEAK = re.compile(r"\bPeak:\s+(-?\d+(?:\.\d+)?|-inf) dBFS")


def settings(cfg: dict | None) -> dict:
    return {**DEFAULTS, **((cfg or {}).get("qa") or {})}


def available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _ff(video: Path, *args: str) -> str:
    """ffmpeg's log (stderr) for one analysis pass that writes nothing."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), *args, "-f", "null", "-"],
                       capture_output=True, text=True)
    return r.stderr


def duration(video: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def black_spans(log: str) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for a, b in BLACK.findall(log)]


def silence_spans(log: str, total: float) -> list[tuple[float, float]]:
    """Pairs silence_start with the next silence_end; a silence still open at the end runs to the video's end."""
    events = sorted([(m.start(), "s", float(m.group(1))) for m in SIL_START.finditer(log)]
                    + [(m.start(), "e", float(m.group(1))) for m in SIL_END.finditer(log)])
    spans, start = [], None
    for _, kind, t in events:
        if kind == "s":
            start = max(0.0, t)
        elif start is not None:
            spans.append((start, t))
            start = None
    if start is not None:
        spans.append((start, total))
    return spans


def loudness(log: str) -> tuple[float | None, float | None]:
    """(integrated LUFS, true peak dBTP) from ebur128's summary: the last I: and Peak: lines in the log."""
    i = LUFS.findall(log)
    p = PEAK.findall(log)
    peak = None if not p else (-math.inf if p[-1] == "-inf" else float(p[-1]))
    return (float(i[-1]) if i else None), peak


def issues_for(rep: dict, s: dict) -> list[str]:
    out = [f"black frames {a:.1f}-{b:.1f} s" for a, b in rep["black"]]
    total = rep["duration"]
    out += [f"silence {a:.1f}-{b:.1f} s" for a, b in rep["silence"] if a > s["edge_s"] and b < total - s["edge_s"]]
    if rep["lufs"] is not None and abs(rep["lufs"] - s["lufs"]) > s["lufs_tol"]:
        out.append(f"loudness {rep['lufs']:.1f} LUFS, target {s['lufs']:.0f}")
    if rep["true_peak"] is not None and rep["true_peak"] > s["max_peak"]:
        out.append(f"true peak {rep['true_peak']:.1f} dBTP")
    return out


def report(video: Path, cfg: dict | None = None) -> dict:
    s = settings(cfg)
    video = Path(video)
    total = duration(video)
    rep = {
        "video": video.name,
        "duration": round(total, 2),
        "black": black_spans(_ff(video, "-vf", f"blackdetect=d={s['black_min_s']}:pix_th=0.10", "-an")),
        "silence": silence_spans(_ff(video, "-af", f"silencedetect=noise={s['silence_db']}dB:d={s['silence_min_s']}",
                                     "-vn"), total),
    }
    rep["lufs"], rep["true_peak"] = loudness(_ff(video, "-af", "ebur128=peak=true", "-vn"))
    rep["issues"] = issues_for(rep, s)
    rep["ok"] = not rep["issues"]
    return rep


def contact_sheet(video: Path, out: Path, every_s: float = 1.0, cols: int = 6, width: int = 180) -> Path:
    """One frame every every_s seconds, tiled cols wide into a single PNG (frame 0 first)."""
    n = max(1, math.ceil(duration(Path(video)) / every_s))
    rows = math.ceil(n / cols)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-vf",
                    f"fps=1/{every_s},scale={width}:-2,tile={cols}x{rows}", "-frames:v", "1", str(out)], check=True)
    return Path(out)


VISION = """You check a vertical news video before it posts. The image is a contact sheet: one frame per second, read left
to right, top to bottom, starting at 0 s. Report only what a viewer would notice: a photo that shows the wrong person or
place for what the text on it says, text that is cut off, overlapping or too small to read on a phone, a black or empty
frame, the same picture held for more than three frames in a row, or graphic imagery. Give the second of each problem
(its frame number, counting from 0). Return an empty list when there is nothing to fix."""


class Finding(BaseModel):
    second: int = Field(description="Frame number on the sheet, counting from 0")
    problem: str = Field(description="What is wrong, in one sentence")


class Findings(BaseModel):
    findings: list[Finding]


def vision_review(cfg: dict, sheet: Path, log=print) -> list[str] | None:
    """The vision model's findings on a contact sheet, or None when it is off or unavailable."""
    s = settings(cfg)
    if not s["vision"]:
        return None
    from .write import _client
    data = base64.standard_b64encode(Path(sheet).read_bytes()).decode()
    try:
        msg = _client().messages.parse(
            max_tokens=4000,
            output_config={"effort": s["vision_effort"]},
            purpose="qa vision",
            system=VISION,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
                {"type": "text", "text": "Contact sheet of the video to check."},
            ]}],
            output_format=Findings,
        )
    except Exception as e:
        log(f"  vision QA unavailable ({type(e).__name__})")
        return None
    f = getattr(msg, "parsed_output", None)
    if f is None:
        return None
    return [f"{x.second} s: {x.problem}" for x in f.findings]


def run(cfg: dict, video: Path, log=print) -> dict | None:
    """report() plus the optional vision pass, logged. None when QA is off or ffmpeg is missing."""
    s = settings(cfg)
    if not s["enabled"] or not available():
        return None
    try:
        rep = report(video, cfg)
        if s["vision"]:
            sheet = contact_sheet(video, Path(video).with_suffix(".sheet.png"))
            found = vision_review(cfg, sheet, log) or []
            rep["vision"] = found
            rep["issues"] += [f"vision: {x}" for x in found]
            rep["ok"] = not rep["issues"]
    except Exception as e:  # QA reports; it never stops a post
        log(f"  QA skipped ({type(e).__name__}: {e})")
        return None
    log(f"  QA {'ok' if rep['ok'] else 'flags'}: {rep['duration']} s, "
        f"{rep['lufs'] if rep['lufs'] is not None else '?'} LUFS"
        + ("" if rep["ok"] else "; " + "; ".join(rep["issues"])))
    return rep
