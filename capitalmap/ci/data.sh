#!/usr/bin/env bash
# Pipeline state (inbox, drafts, digest, ledger, tts-cache) lives on the capmap-data branch, mounted at capitalmap/data.
# tts-cache/ holds raw ElevenLabs mp3s and alignment JSON so a re-render does not buy the same line again.
# videos/ and episodes/ stay gitignored (large renders, not the bought audio).
#   capitalmap/ci/data.sh restore     check it out (creating the branch the first time)
#   capitalmap/ci/data.sh save MSG    commit and push whatever changed
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
case "$1" in
  restore)
    if git fetch --depth=1 origin capmap-data:capmap-data 2>/dev/null; then
      git worktree add capitalmap/data capmap-data
    else
      git worktree add --orphan -b capmap-data capitalmap/data
      printf 'videos/\nepisodes/\n' > capitalmap/data/.gitignore
    fi ;;
  save)
    cd capitalmap/data
    git add -A
    if git diff --cached --quiet; then echo "no data changes"; exit 0; fi
    git -c user.name="capmap-bot" -c user.email="capmap-bot@users.noreply.github.com" commit -qm "${2:-update}"
    git push -q origin capmap-data ;;
esac
