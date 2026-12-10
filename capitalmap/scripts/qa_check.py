"""Fail the render if it is quieter than -16 LUFS or any freeze lasts longer than 3 seconds.

freezedetect uses n=0.003 and d=1.5, the same bar as the teardown. A freeze that lasts past 3s fails.
"""
import re
import subprocess
import sys


def main(path: str) -> int:
    eb = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    found = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", eb.stderr)
    if not found:
        print("FAIL no integrated loudness")
        return 1
    lufs = float(found[-1])
    fr = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", path, "-vf", "freezedetect=n=0.003:d=1.5", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    durs = [float(x) for x in re.findall(r"freeze_duration:\s*(\d+(?:\.\d+)?)", fr.stderr)]
    long = [d for d in durs if d > 3]
    print(f"lufs {lufs:.1f} freezes>1.5s {len(durs)} longest {max(durs) if durs else 0:.2f}s")
    if lufs < -16 or long:
        print("FAIL")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
