#!/usr/bin/env bash
# Set the allowed browser origin(s) in .env.docker, then restart the container.
# Several origins are comma-separated.  Usage:
#   bash scripts/set_cors_origin.sh https://preview-one.lovable.app,https://my-app.lovable.app
set -eu
cd "$(dirname "$0")/.."
VALUE="${1:?usage: set_cors_origin.sh ORIGIN[,ORIGIN...]}"
case "$VALUE" in
  *" "*|*"*"*|*"/,"*|*"/") echo "Use exact origins (scheme and host only, no trailing slash, no wildcard, no spaces)"; exit 1;;
esac
sed -i '/^CORS_ALLOWED_ORIGINS=/d' .env.docker
echo "CORS_ALLOWED_ORIGINS=$VALUE" >> .env.docker
docker compose up -d --force-recreate
echo "Waiting for the API to be ready..."
ready=0
for _ in $(seq 1 120); do
  if curl -s -o /dev/null http://127.0.0.1:8002/healthz; then ready=1; break; fi
  sleep 1
done
[ "$ready" = 1 ] || { echo "The API did not become ready; check: docker compose logs api | tail -30"; exit 1; }
echo "CORS_ALLOWED_ORIGINS is now: $VALUE"
