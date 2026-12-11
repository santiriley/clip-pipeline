"""The cover's cut-out face: Wikipedia's free-licensed lead photo of the story's most famous person, with the
background removed (rembg, a local model: nothing generated, the photo is real), saved as a PNG for the Punch scene.
A missing photo, licence or model just means a cover with the word and the label only."""
from __future__ import annotations

from pathlib import Path

from .notes import skipped


def attach(cfg, ep: dict, log=print) -> dict:
    p = ep.get("punch")
    if not p or not p.get("face") or p.get("cutout"):
        return ep
    try:
        from rembg import new_session, remove
        from PIL import Image
    except ImportError:
        skipped("cover: rembg not installed, no cut-out", log)
        return ep
    from .longform import portrait
    public = Path(cfg["render"]["video_dir"]) / "public"
    folder = public / "episodes" / ep["id"]
    folder.mkdir(parents=True, exist_ok=True)
    why: list = []
    got = portrait(p["face"], folder / "punch-src", why, width=1200)
    if not got:
        skipped(f"cover: no free photo of {p['face']} ({'; '.join(why) or 'none'})", log)
        return ep
    src, credit = got
    try:
        im = Image.open(src).convert("RGB")
        cut = remove(im, session=new_session("u2net_human_seg"))
        box = cut.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
        if not box or (box[2] - box[0]) * (box[3] - box[1]) < 0.08 * im.width * im.height:
            skipped(f"cover: cut-out of {p['face']} found no person", log)
            return ep
        cut = cut.crop(box)
        out = folder / "punch.png"
        cut.save(out)
    except Exception as e:  # noqa: BLE001
        skipped(f"cover: cut-out failed: {type(e).__name__}", log)
        return ep
    p["cutout"] = out.relative_to(public).as_posix()
    p["credit"] = credit.replace(", via Wikimedia Commons", "")[:70]
    log(f"  cover: {p['word']} + {p['face']} cut-out")
    return ep
