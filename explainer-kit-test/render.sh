#!/usr/bin/env bash
# Renders the Arondite kit test in three styles. Scratch only: touches nothing
# in the Capital Map pipeline. Needs node 20+, python3, ffmpeg and Chrome.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
KIT="${KIT_DIR:-$HERE/.kit}"
OUT="$HERE/out"; mkdir -p "$OUT"
if [ ! -d "$KIT" ]; then
  git clone https://github.com/doorlessai/explainer-video "$KIT"
  git -C "$KIT" checkout 47369c4
  (cd "$KIT" && npm ci --ignore-scripts)
fi
rm -rf "$KIT/capmap" && cp -r "$HERE/scenes/capmap" "$KIT/capmap"
for s in pastel-vector data-poster atlas-print; do
  (cd "$KIT" && node core/render/readcheck.mjs "capmap/$s/index.html" --aspect 9:16) > "$OUT/$s-readcheck.txt" 2>&1 || { echo "$s: readcheck flagged issues:"; tail -c 3000 "$OUT/$s-readcheck.txt"; }
  start=$(date +%s)
  (cd "$KIT" && node core/build-film.mjs "capmap/$s/index.html" --aspect 9:16 --fps 30 --no-voice --bgm none --skip-qa \
     --out "$OUT/$s-silent.mp4" --poster "$OUT/$s-poster.webp")
  # swap in the premixed Simon narration + kit music bed
  ffmpeg -loglevel error -y -i "$OUT/$s-silent.mp4" -i "$HERE/arondite-mix.m4a" -map 0:v -map 1:a -c:v copy -c:a copy -shortest "$OUT/arondite-$s.mp4"
  rm -f "$OUT/$s-silent.mp4"
  echo "$s rendered in $(( $(date +%s) - start ))s" | tee -a "$OUT/render-times.txt"
done
