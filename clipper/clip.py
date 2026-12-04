import glob
import shutil
import subprocess
import time
from pathlib import Path


def find_new_mp4s(export_glob: str, since: float, exclude=()) -> list[Path]:
    hits = []
    for f in glob.glob(str(Path(export_glob).expanduser()), recursive=True):
        p = Path(f)
        if p.stat().st_mtime < since:
            continue
        if any(x in str(p) for x in exclude):
            continue
        hits.append(p)
    return sorted(hits, key=lambda p: p.stat().st_mtime)


def run_autoclip(video: Path, dest: Path, cfg: dict, max_clips: int | None = None) -> list[Path]:
    """Run `autoclip clip <file>`, then collect the MP4s it exported into dest/."""
    ac = cfg.get("autoclip", {})
    bin_ = ac.get("bin", "autoclip")
    if not shutil.which(bin_) and not Path(bin_).exists():
        raise RuntimeError(f"AutoClip not found at '{bin_}'. Run scripts/setup.sh or set autoclip.bin.")

    started = time.time() - 1
    subprocess.run([bin_, "clip", str(video)], check=True, timeout=ac.get("timeout_min", 120) * 60)

    clips = find_new_mp4s(ac.get("export_glob", "~/.autoclip/**/*.mp4"), started, ac.get("exclude_substrings", []))
    if not clips:
        raise RuntimeError(
            "AutoClip finished but no new MP4s matched autoclip.export_glob. "
            "Run `python -m clipper find-exports` and fix the glob."
        )
    if max_clips:
        clips = clips[:max_clips]
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for i, c in enumerate(clips, 1):
        target = dest / f"{video.stem}_{i:02d}{c.suffix}"
        shutil.copy2(c, target)
        out.append(target)
    return out
