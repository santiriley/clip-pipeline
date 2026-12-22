#!/usr/bin/env bash
# Free proof of the video side: the Arondite Short (classic look, Dec 18 Simon take) rendered with the Opus 5.6 drawn
# beat from the Dec 22 test in place of the template diagram on "Sifted reports the raise came just a week after...".
# No Claude, no ElevenLabs, nothing posted. Branch only.
set -euo pipefail
cd "$(dirname "$0")"
HERE="$PWD"; REPO="$(cd ../../../.. && pwd)"; VD="$REPO/capitalmap/video"; OUT="$HERE/out"; mkdir -p "$OUT"
git -C "$REPO" fetch -q origin +refs/heads/claude/pastel-vector-look:refs/remotes/origin/claude/pastel-vector-look
mkdir -p "$VD/public/look-test" "$VD/public/drawn"
git -C "$REPO" show origin/claude/pastel-vector-look:capitalmap/video/public/look-test/arondite-simon.mp3 > "$VD/public/look-test/arondite-simon.mp3"
cp "$HERE/../out/opus56-beat.mp4" "$VD/public/drawn/arondite-opus56.mp4"
cd "$VD"
npm ci --no-audit --no-fund
npx tsc --noEmit
npx remotion browser ensure
npx remotion render CapitalMap "$OUT/raw.mp4" --props="$HERE/arondite-drawn.json" --timeout=120000 --log=warn
ffmpeg -loglevel error -y -i "$OUT/raw.mp4" -c:v copy -af loudnorm=I=-14:TP=-2:LRA=11 -c:a aac -b:a 192k "$OUT/arondite-drawn.mp4"
rm "$OUT/raw.mp4"
# The drawn beat sits at about 30.96 to 38.74 s: a still every second from 29 to 40, and the whole video's contact sheet.
for t in 29 30 31 32 33 34 35 36 37 38 39 40; do
  ffmpeg -loglevel error -y -ss "$t" -i "$OUT/arondite-drawn.mp4" -frames:v 1 -vf scale=270:-1 "$OUT/at-$t.png"
done
ffmpeg -loglevel error -y -i "$OUT/arondite-drawn.mp4" -vf "fps=0.4,scale=270:-1,tile=6x5" -frames:v 1 "$OUT/sheet.png"
ls -la "$OUT"
