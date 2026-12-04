#!/usr/bin/env bash
# Starts a local Postiz using the official compose repo. For real posting you'll want it on a VPS
# with a public HTTPS domain, because TikTok/Meta/Google OAuth callbacks need a reachable URL.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p vendor
if [ ! -d vendor/postiz-docker-compose ]; then
  git clone https://github.com/gitroomhq/postiz-docker-compose.git vendor/postiz-docker-compose
else
  git -C vendor/postiz-docker-compose pull --ff-only
fi
cd vendor/postiz-docker-compose
echo "Review docker-compose.yaml (JWT_SECRET, MAIN_URL, FRONTEND_URL) before first start."
docker compose up -d
echo "Postiz UI: http://localhost:4007   Temporal UI: http://localhost:8080"
echo "Create an account, go to Settings > Public API, copy the key into .env as POSTIZ_API_KEY."
