#!/usr/bin/env bash
# Arondite test: Opus 5.6 writes the drawn beat for "Sifted reports the raise came just a week after ... an AI contract."
# Branch only (claude/opus-drawn-beats). Spends about $0.40 to $0.80 of Claude API (one call, one fix round at most);
# no ElevenLabs, nothing posted. Renders are free (Chromium and ffmpeg on the runner).
# Out: out/side-by-side.mp4 (what posts today | the hand-drawn beat | Opus 5.6), the piece, its stills and review,
# and out/costs.csv with what the calls cost.
set -uo pipefail
cd "$(dirname "$0")"
HERE="$PWD"; REPO="$(cd ../../.. && pwd)"; SK="$REPO/.claude/skills/animate"
OUT="$HERE/out"; PIECE="$HERE/arondite-opus56"; mkdir -p "$OUT"
export CAPMAP_COST_LOG="$OUT/costs.csv"

render() {  # build, render, review one piece; prints FAIL or WARN lines into $2 and returns 1 on any
  local p="$1" log="$2"
  if ! node "$SK/tools/build.mjs" "$p" > "$log" 2>&1; then return 1; fi
  if ! node "$SK/tools/export.mjs" "$p" --no-audio --workers 2 >> "$log" 2>&1; then return 1; fi
  node "$SK/tools/review.mjs" "$p" >> "$log" 2>&1 || true
  ! grep -Eq "^\s*(FAIL|WARN)" "$log"
}

( cd "$REPO/capitalmap" && python -m capmap.drawn "$HERE/arondite.json" "$PIECE" ) || exit 1
if ! render "$PIECE" "$OUT/review-1.txt"; then
  echo "first try had problems; one fix round"
  ( cd "$REPO/capitalmap" && python -m capmap.drawn "$HERE/arondite.json" "$PIECE" --fix "$OUT/review-1.txt" ) || exit 1
  render "$PIECE" "$OUT/review-2.txt" || echo "still problems after the fix round: the template diagram would stay"
fi
[ -f "$PIECE/renders/final.mp4" ] || { echo "no render"; exit 1; }
cp "$PIECE/renders/final.mp4" "$OUT/opus56-beat.mp4"
node "$SK/tools/still.mjs" "$PIECE" 0.5,2.0,3.5,5.0,6.5,7.6 "$OUT/opus56-stills.png" --scale 0.4 || true

# The hand-drawn beat from Dec 14 (4.5 s), for comparison.
render "$REPO/capitalmap/animate/pieces/arondite" "$OUT/review-hand.txt" || true
cp "$REPO/capitalmap/animate/pieces/arondite/renders/final.mp4" "$OUT/hand-beat.mp4"

# What posts today: the classic Arondite render from the pastel-look branch, 30.96 to 38.74 s (the template flow
# diagram on the deal page), with Simon's line. Both drawn beats play over the same audio, held on their last frame.
git -C "$REPO" fetch -q origin +refs/heads/claude/pastel-vector-look:refs/remotes/origin/claude/pastel-vector-look
git -C "$REPO" show origin/claude/pastel-vector-look:capitalmap/look-test/out/arondite-classic.mp4 > "$OUT/.classic.mp4"
D=7.78
ffmpeg -loglevel error -y -ss 30.96 -t $D -i "$OUT/.classic.mp4" -i "$OUT/hand-beat.mp4" -i "$OUT/opus56-beat.mp4" \
  -filter_complex "[0:v]scale=540:960,setsar=1,fps=24[a];\
[1:v]scale=540:960,setsar=1,fps=24,tpad=stop_mode=clone:stop_duration=$D,trim=duration=$D[b];\
[2:v]scale=540:960,setsar=1,fps=24,tpad=stop_mode=clone:stop_duration=$D,trim=duration=$D[c];\
[a][b][c]hstack=3[v]" -map "[v]" -map 0:a -t $D -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 160k "$OUT/side-by-side.mp4"
# The Opus beat alone with Simon's line, full size.
ffmpeg -loglevel error -y -i "$OUT/opus56-beat.mp4" -ss 30.96 -t $D -i "$OUT/.classic.mp4" -map 0:v -map 1:a -t $D \
  -c:v copy -c:a aac -b:a 160k "$OUT/opus56-with-voice.mp4"
rm -f "$OUT/.classic.mp4"
for t in 1 3 5 7; do
  ffmpeg -loglevel error -y -ss $t -i "$OUT/side-by-side.mp4" -frames:v 1 "$OUT/side-$t.png"
done
cat "$OUT/costs.csv" 2>/dev/null
ls -la "$OUT"
