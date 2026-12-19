#!/usr/bin/env bash
# Look test: renders the Arondite episode in the pastel look and the classic look, from the Dec 18 Simon take.
# Branch only. Spends nothing: no Claude calls, no ElevenLabs, nothing posted.
set -euo pipefail
cd "$(dirname "$0")"
OUT="$PWD/out"; mkdir -p "$OUT"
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
for t in 3 9 16 22 28 33 40 48 53 60; do
  ffmpeg -loglevel error -y -ss "$t" -i "$OUT/arondite-pastel.mp4" -frames:v 1 -vf scale=540:-1 "$OUT/pastel-$t.png"
done
ls -la "$OUT"
