#!/usr/bin/env bash
# Look test: renders the Arondite episode in the pastel look and the classic look, from the Dec 18 Simon take.
# Branch only. Spends nothing: no Claude calls, no ElevenLabs, nothing posted.
set -euo pipefail
cd "$(dirname "$0")"
OUT="$PWD/out"; mkdir -p "$OUT"
# The drawn beat for each look: the hand-drawn Arondite test piece in capmap-beige and its copy in capmap-pastel,
# built and rendered with the Animate skill's tools (free, Chromium on the runner).
ROOT="$(cd ../.. && pwd)"; SK="$ROOT/.claude/skills/animate"
mkdir -p ../video/public/drawn
for p in arondite arondite-pastel; do
  piece="$ROOT/capitalmap/animate/pieces/$p"
  node "$SK/tools/build.mjs" "$piece"
  node "$SK/tools/export.mjs" "$piece" --no-audio --workers 2
  node "$SK/tools/still.mjs" "$piece" 0.6,1.8,3.0,4.3 "$OUT/drawn-$p-stills.png" --scale 0.4
  node "$SK/tools/review.mjs" "$piece" | tee "$OUT/drawn-$p-review.txt" || true
  cp "$piece/renders/final.mp4" "../video/public/drawn/$p.mp4"
done
cd ../video
npm ci --no-audit --no-fund
npx tsc --noEmit
npx remotion browser ensure
for look in pastel classic; do
  npx remotion render CapitalMap "$OUT/raw-$look.mp4" --props="$PWD/../look-test/arondite-$look.json" --timeout=120000 --log=warn
  ffmpeg -loglevel error -y -i "$OUT/raw-$look.mp4" -c:v copy -af loudnorm=I=-14:TP=-2:LRA=11 -c:a aac -b:a 192k "$OUT/arondite-$look.mp4"
  rm "$OUT/raw-$look.mp4"
  # Contact sheet: one frame every 2.5 s, 6 across.
  ffmpeg -loglevel error -y -i "$OUT/arondite-$look.mp4" -vf "fps=0.4,scale=270:-1,tile=6x5" -frames:v 1 "$OUT/sheet-$look.png"
done
# A few full-size stills from the pastel cut: map, deal page, a diagram, the take.
for t in 3 9 16 22 28 32 33 40 48 53 60; do
  ffmpeg -loglevel error -y -ss "$t" -i "$OUT/arondite-pastel.mp4" -frames:v 1 -vf scale=540:-1 "$OUT/pastel-$t.png"
done
ls -la "$OUT"
