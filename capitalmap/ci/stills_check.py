"""Throwaway: free silent stills of Blue Origin with the paid voice's word timings kept (no audio, no ElevenLabs,
no Claude, nothing posted), plus one real Commons photo on the New Glenn line of the beige page."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, ".")
from capmap import config, broll

cfg = config.load("config.yaml")
ep = json.loads(Path("data/drafts/2026-12-12-blue-origin.json").read_text())["episode"]
ep["id"] = "silent-check-blue-origin"
for k in ("logo", "image"):
    ep["source"].pop(k, None)
ep["company"].pop("logo", None)
ep.pop("music", None)
ep.pop("punch", None)  # its cutout lives off-repo
for s in ep["scenes"]:
    s.pop("audio", None)  # the paid mp3s are not needed for stills; words and durationSec stay
    if s["kind"] == "map":
        s["shots"] = [{"kind": "globe", "from": 0, "to": s["durationSec"]}]  # its street photos live off-repo

public = Path("video/public")
folder = public / "episodes" / ep["id"] / "broll"
folder.mkdir(parents=True, exist_ok=True)
got = None
for q in ("New Glenn rocket", "New Glenn launch", "New Glenn"):
    for n, c in enumerate(broll._commons(cfg, q, 8)):
        print(f"  {q!r}: {c['credit']} free={broll.free_licence(c['credit'])} {c['url'][:160]}", flush=True)
        # Stand-in for the picker's judgement: the rocket itself, not a weather-satellite view of its plume.
        if not broll.free_licence(c["credit"]) or "New_Glenn" not in c["url"] or re.search(r"CIRA|GOES|satellite", c["url"] + c["credit"], re.I):
            continue
        r = broll._load(cfg, c["url"], folder, n)
        if r:
            got = (r, c, q)
            break
    if got:
        break
deal = next(s for s in ep["scenes"] if s["kind"] == "deal")
if got:
    (path, w, h), c, q = got
    sh = deal["shots"][1]  # "The money buys more New Glenn launches." 2.4 s: short, so the photo replaces the drawing
    deal["shots"][1] = {"kind": "image", "from": sh["from"], "to": sh["to"], "paper": True, "text": sh["text"],
                        "s0": sh["s0"], "s1": sh["s1"], "label": "New Glenn rocket",
                        "image": path.relative_to(public).as_posix(), "w": w, "h": h, "credit": "Photo: " + c["credit"]}
    print("PHOTO", q, c["credit"], c["url"], flush=True)
else:
    print("PHOTO none found: the page keeps its drawing", flush=True)
Path("props.json").write_text(json.dumps(ep, indent=1))
