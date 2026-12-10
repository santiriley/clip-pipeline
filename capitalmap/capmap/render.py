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


def render_slides(cfg, ep: dict, log=print) -> list[Path]:
    """Carousel slides for a deal: one PNG per frame of the Carousel composition (1080x1350)."""
    vd, props = _prep(cfg, ep)
    out = cfg["work_dir"] / "videos" / f"{ep['id']}-slides"
    shutil.rmtree(out, ignore_errors=True)
    _run(cfg, vd, ["npx", "remotion", "render", "Carousel", str(out), f"--props={props}", "--sequence",
                   "--image-format=png", "--timeout=120000"])
    slides = sorted(out.glob("*.png"))
    log(f"  carousel: {len(slides)} slides")
    return slides


def render(cfg, ep: dict, log=print) -> Path:
    vd, props = _prep(cfg, ep)
    out = cfg["work_dir"] / "videos" / f"{ep['id']}.mp4"
    comp = {
        "roundup": "Roundup", "longform": "Longform", "investor-map": "InvestorMap", "money_map": "MoneyMap",
    }.get(ep.get("format", ""), "CapitalMap")
    # A long frame timeout survives a slow or throttled machine; caffeinate keeps a Mac awake for the whole render.
    cmd = ["npx", "remotion", "render", comp, str(out), f"--props={props}", "--timeout=120000"]
    if comp == "Longform":
        # 20+ minutes at 1080p: a slightly higher CRF keeps the file small enough to upload, and the log quieter.
        cmd += ["--crf=21", "--log=warn"]
    _run(cfg, vd, cmd)
    return out
