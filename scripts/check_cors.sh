#!/usr/bin/env bash
# Check that the API allows browser requests from one origin.
# Usage:  bash scripts/check_cors.sh https://your-app.lovable.app [http://127.0.0.1:8002]
set -u
ORIGIN="${1:?usage: check_cors.sh ORIGIN [BASE_URL]}"
BASE="${2:-http://127.0.0.1:8002}"
header=$(curl -si -H "Origin: $ORIGIN" "$BASE/api/clv/?limit=1" | grep -i '^access-control-allow-origin' | tr -d '\r')
if [ "$header" = "access-control-allow-origin: $ORIGIN" ]; then
  echo "ok   $ORIGIN is allowed ($header)"
else
  echo "FAIL $ORIGIN is not allowed (got: '${header:-no CORS header}')"
  echo "     Add it to CORS_ALLOWED_ORIGINS and restart the API."
  exit 1
fi
