#!/usr/bin/env bash
# One-time setup on macOS or Linux. Re-runnable.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)

say() { printf '\n==> %s\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1; }

say "Checking system tools"
OS=$(uname -s)
if ! need uv; then
  echo "Installing uv (Python manager)"; curl -LsSf https://astral.sh/uv/install.sh | sh; export PATH="$HOME/.local/bin:$PATH"
fi
if ! need ffmpeg || ! ffmpeg -hide_banner -filters 2>/dev/null | grep -qE ' (subtitles|ass) '; then
  if [ "$OS" = Darwin ]; then
    echo "Installing ffmpeg-full (Homebrew's default ffmpeg lacks libass, which AutoClip needs for captions)"
    brew install ffmpeg-full
  else
    sudo apt-get update && sudo apt-get install -y ffmpeg
  fi
fi
if ! need deno; then
  echo "Installing Deno (yt-dlp needs a JS runtime for YouTube since late 2025)"
  if [ "$OS" = Darwin ] && need brew; then brew install deno; else curl -fsSL https://deno.land/install.sh | sh -s -- -y; export PATH="$HOME/.deno/bin:$PATH"; fi
fi
need node || echo "WARNING: Node 20+ not found. Needed only to build AutoClip's web UI (brew install node)."
need docker || echo "WARNING: Docker not found. Needed to self-host Postiz (Docker Desktop or OrbStack on Mac)."

say "Pipeline venv (.venv)"
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

say "AutoClip (vendor/autoclip)"
mkdir -p vendor
if [ ! -d vendor/autoclip ]; then git clone https://github.com/artbyjazi/autoclip.git vendor/autoclip; else git -C vendor/autoclip pull --ff-only; fi
(
  cd vendor/autoclip
  uv venv --python 3.11 .venv
  EXTRAS="dev"
  if need nvidia-smi; then EXTRAS="dev,gpu"; echo "NVIDIA GPU found, installing GPU extras"; fi
  uv pip install --python .venv/bin/python -e ".[$EXTRAS]"
  if need npm; then (cd frontend && npm install && npm run build); fi
)
AUTOCLIP_BIN="$ROOT/vendor/autoclip/.venv/bin/autoclip"

say "Config files"
[ -f config.yaml ] || { cp config.example.yaml config.yaml; sed -i.bak "s#^  bin: autoclip .*#  bin: $AUTOCLIP_BIN#" config.yaml && rm -f config.yaml.bak; echo "created config.yaml"; }
[ -f .env ] || { cp .env.example .env; echo "created .env"; }

say "AutoClip self-check"
"$AUTOCLIP_BIN" doctor || true

cat <<MSG

Setup done. Next:
  1. LLM for clip picking (pick one):
       $AUTOCLIP_BIN config set-secret anthropic      # or openai / gemini
       or local + free: ollama pull llama3.1:8b       # weaker picks
  2. Postiz:  ./scripts/postiz-up.sh   (or use Postiz Cloud), then put the API key in .env
  3. Connect TikTok / YouTube / Instagram inside Postiz, then:
       .venv/bin/python -m clipper integrations      # copy ids into config.yaml
  4. Add a campaign source to config.yaml, then:
       .venv/bin/python -m clipper check
       .venv/bin/python -m clipper run
MSG
