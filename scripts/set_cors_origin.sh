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
echo "CORS_ALLOWED_ORIGINS is now: $VALUE"
