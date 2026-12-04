from pathlib import Path

import yt_dlp


def download(url: str, out_dir: Path, max_height: int = 1080, section=None, cookies_from_browser=None) -> Path:
    """Download one video (or a finished stream VOD) as MP4. Returns the file path."""
    opts = {
        "format": f"bv*[height<={max_height}][ext=mp4]+ba[ext=m4a]/b[height<={max_height}]/b",
        "merge_output_format": "mp4",
        "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
        "writeinfojson": True,
        "noplaylist": True,
        "quiet": False,
        "no_warnings": False,
    }
    if section:
        start, end = section
        opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(start, end)])
        opts["force_keyframes_at_cuts"] = True
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
    if not path.exists():
        raise RuntimeError(f"yt-dlp finished but {path} is missing")
    return path
