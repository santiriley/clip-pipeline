"""Free check of the breakdown's transcript step on one or more videos (comma-separated ids, URLs or 'auto').
No Claude, no ElevenLabs: finds the video in the tracked feeds, gets its words, prints how and how long it took.

  python scripts/breakdown_transcript.py oXqDllZfe5g,78uR65ljtUU
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from capmap import breakdown as bd  # noqa: E402

for want in (sys.argv[1] if len(sys.argv) > 1 else "auto").split(","):
    t0 = time.time()
    v = bd.find_video({}, want.strip())
    if not v:
        print(f"{want}: not found in the tracked feeds")
        continue
    print(f"\n{v['channel']['name']}: {v['title']} ({v['views']:,} views, {v['published'][:10]})")
    text, how = bd.transcript(v)
    print(f"  {len(text.split()):,} words via {how} in {(time.time() - t0) / 60:.1f} min")
    print(f"  start: {text[:500]!r}")
