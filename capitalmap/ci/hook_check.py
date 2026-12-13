"""Throwaway: free silent stills of one hook variant (no audio, no ElevenLabs, no Claude, nothing posted).
Blue Origin's main hook against a hand-written test variant with estimated word timings."""
import json, sys
from pathlib import Path
sys.path.insert(0, ".")
from capmap import hooks

ep = json.loads(Path("data/drafts/2026-12-12-blue-origin.json").read_text())["episode"]
ep["id"] = "hook-check-blue-origin"
for k in ("logo", "image"):
    ep["source"].pop(k, None)
ep["company"].pop("logo", None)
ep.pop("music", None)
ep.pop("punch", None)
for s in ep["scenes"]:
    s.pop("audio", None)
    if s["kind"] == "map":
        s["shots"] = [{"kind": "globe", "from": 0, "to": s["durationSec"]}]
    if s["kind"] == "deal":
        s["shots"] = [x for x in s.get("shots", []) if x.get("kind") != "image"]
ep["hookVariants"] = [{"id": "b", "angle": "stake",
                       "narration": "Data centers in orbit just got ten billion dollars. Blue Origin wants to build them.",
                       "hookText": "DATA CENTERS IN ORBIT"}]
v = hooks.variants(ep)[1]
vep = hooks.variant_episode(ep, v)
h = vep["scenes"][hooks.hook_index(vep)]
t, words = 0.0, []
for w in h["narration"].split():
    words.append({"text": w, "start": round(t, 3), "end": round(t + 0.34, 3)})
    t += 0.39 + (0.3 if w.endswith(".") else 0)
h["words"], h["durationSec"], h["audioOffsetSec"] = words, round(words[-1]["end"] + 0.15, 3), 0
Path("props-a.json").write_text(json.dumps(ep, indent=1))
Path("props-b.json").write_text(json.dumps(vep, indent=1))
print("main hook", ep["scenes"][0]["durationSec"], "variant hook", h["durationSec"], flush=True)
Path("times.txt").write_text(" ".join(f"{x:.1f}" for x in (0.3, 1.0, 2.0, 3.0, 4.2, h["durationSec"] - 0.3,
                                                           h["durationSec"] + 0.6, h["durationSec"] + 3.0)))
