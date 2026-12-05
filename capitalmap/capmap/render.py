"""Render an episode with the Remotion template in video/."""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def render(cfg, ep: dict, log=print) -> Path:
    vd = Path(cfg["render"]["video_dir"])
    if not (vd / "node_modules").exists():
        log("  installing the video template's packages (first run only)")
        subprocess.run(["npm", "install", "--no-fund", "--no-audit"], cwd=vd, check=True)
    props = cfg["work_dir"] / "episodes" / f"{ep['id']}.json"
    props.write_text(json.dumps(ep, indent=2))
    out = cfg["work_dir"] / "videos" / f"{ep['id']}.mp4"
    # A long frame timeout survives a slow or throttled machine; caffeinate keeps a Mac awake for the whole render.
    cmd = ["npx", "remotion", "render", "CapitalMap", str(out), f"--props={props}", "--timeout=120000"]
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        cmd = ["caffeinate", "-dims", *cmd]
    if cfg["render"].get("browser_executable"):
        cmd.append(f"--browser-executable={cfg['render']['browser_executable']}")
    if not shutil.which("npx"):
        raise SystemExit("Node.js is needed to render. Install it (brew install node) and retry.")
    subprocess.run(cmd, cwd=vd, check=True)
    return out
