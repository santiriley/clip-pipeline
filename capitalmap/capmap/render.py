"""Render an episode with the Remotion template in video/."""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def _prep(cfg, ep: dict) -> tuple[Path, Path]:
    vd = Path(cfg["render"]["video_dir"])
    if not (vd / "node_modules").exists():
        print("  installing the video template's packages (first run only)", flush=True)
        subprocess.run(["npm", "install", "--no-fund", "--no-audit"], cwd=vd, check=True)
    props = cfg["work_dir"] / "episodes" / f"{ep['id']}.json"
    props.write_text(json.dumps(ep, indent=2))
    return vd, props


def _run(cfg, vd: Path, cmd: list[str]) -> None:
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        cmd = ["caffeinate", "-dims", *cmd]
    if cfg["render"].get("browser_executable"):
        cmd.append(f"--browser-executable={cfg['render']['browser_executable']}")
    if not shutil.which("npx"):
        raise SystemExit("Node.js is needed to render. Install it (brew install node) and retry.")
    subprocess.run(cmd, cwd=vd, check=True)


def _music(cfg, ep: dict) -> None:
    """Bed from the long-form scorer, ducked under the voice. No new track and no license."""
    music = cfg.get("music") or {}
    if music.get("enabled", True) is False or ep.get("music"):
        if isinstance(ep.get("music"), str):
            db = float(music.get("volume_db", -22))
            # score.py already peaks the file near -14 dBFS, so the player only takes the rest of the way to -22.
            ep["music"] = {"src": ep["music"], "volume": 10 ** ((db + 14) / 20)}
        return
    from .score import score
    public = Path(cfg["render"]["video_dir"]) / "public"
    score(ep, public, log=lambda *_: None)
    _music(cfg, ep)


def loudnorm(path: Path) -> None:
    """Two-pass EBU R128: -14 LUFS integrated, aimed at -2 dB true peak so the AAC encode's overshoot stays under the
    check's -1 dBTP (breakdown test, Dec 14: aimed at -1, measured -0.5 after the encode)."""
    ff = shutil.which("ffmpeg")
    if not ff:
        # GitHub's runners have no ffmpeg on the PATH, so this step was skipped there without a word and the videos
        # went out unnormalised (the check before posting measured Edgerun at about -17, Dec 13). Use imageio-ffmpeg's.
        try:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return
    probe = subprocess.run(
        [ff, "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-14:TP=-2:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    raw = probe.stderr
    start, end = raw.rfind("{"), raw.rfind("}")
    if start < 0 or end < start:
        return
    measured = json.loads(raw[start:end + 1])
    af = (
        "loudnorm=I=-14:TP=-2:LRA=11:"
        f"measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
        f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:linear=true"
    )
    tmp = path.with_suffix(".ln.mp4")
    subprocess.run([ff, "-y", "-i", str(path), "-af", af, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(tmp)], check=True)
    tmp.replace(path)


def _cues(cfg, ep: dict, log=print) -> None:
    """Sound cues the shot planner asked for (score.cues). Shorts only: the other templates don't play them yet.
    Never fails the render."""
    if ep.get("format") in ("roundup", "longform", "investor-map", "carousel"):
        return
    try:
        from .score import cues
        cues(cfg, ep, Path(cfg["render"]["video_dir"]) / "public", log)
    except Exception as e:  # noqa: BLE001
        log(f"  sound cues left out: {type(e).__name__}: {str(e)[:160]}")


def render(cfg, ep: dict, log=print) -> Path:
    # The look (classic beige page, or the pastel vector look Santi picked on Dec 18): render.look in config, unless
    # the episode names its own. The video template reads ep.look; without it the template draws classic.
    look = ep.get("look") or cfg.get("render", {}).get("look")
    if look in ("classic", "pastel"):
        ep["look"] = look
    _music(cfg, ep)
    _cues(cfg, ep, log)
    vd, props = _prep(cfg, ep)
    out = cfg["work_dir"] / "videos" / f"{ep['id']}.mp4"
    comp = {"roundup": "Roundup", "longform": "Longform", "investor-map": "InvestorMap"}.get(ep.get("format", ""), "CapitalMap")
    # A long frame timeout survives a slow or throttled machine; caffeinate keeps a Mac awake for the whole render.
    cmd = ["npx", "remotion", "render", comp, str(out), f"--props={props}", "--timeout=120000"]
    if comp == "Longform":
        # 20+ minutes at 1080p: a slightly higher CRF keeps the file small enough to upload, and the log quieter.
        cmd += ["--crf=21", "--log=warn"]
    _run(cfg, vd, cmd)
    if cfg.get("render", {}).get("loudnorm", True) and comp != "Carousel":
        loudnorm(out)
        log(f"  loudnorm: -14 LUFS, -2 dBTP target")
    return out
