#!/usr/bin/env bash
# Checks the API the way a public deployment would run it: debug off, a small rate limit and
# one allowed browser origin. Run from the repo root with the virtual environment active:
#   bash scripts/check_public_mode.sh
set -u
cd "$(dirname "$0")/../backend" || exit 1
PORT="${PORT:-8001}"
BASE="http://127.0.0.1:$PORT"
LOG=/tmp/runserver_public.log
ALLOWED_ORIGIN="https://my-demo.lovable.app"
OTHER_ORIGIN="https://demo.lovable.app"
URL="$BASE/api/clv/summary/"

DJANGO_DEBUG=False \
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
CORS_ALLOWED_ORIGINS="$ALLOWED_ORIGIN" \
API_THROTTLE_RATE=10/min \
python manage.py runserver --noreload "$PORT" > "$LOG" 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null' EXIT

echo "Waiting for the server..."
ready=0
for _ in $(seq 1 60); do
  # The root path is not an API view, so these polling requests do not use up the rate limit.
  if curl -s -o /dev/null "$BASE/"; then ready=1; break; fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
  sleep 1
done
if [ "$ready" != 1 ]; then
  echo "FAIL: the server did not start. Log:"; tail -40 "$LOG"; exit 1
fi

fail=0
expect() {  # expect LABEL ACTUAL EXPECTED
  if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1 (got '$2', expected '$3')"; fail=1; fi
}

H=$(curl -si -H "Origin: $ALLOWED_ORIGIN" "$URL")
expect "the allowed origin gets a CORS header" "$(printf '%s' "$H" | grep -ci "^access-control-allow-origin: $ALLOWED_ORIGIN")" 1
expect "responses are JSON with debug off" "$(printf '%s' "$H" | grep -ci '^content-type: application/json')" 1
expect "an unlisted Lovable origin is refused" "$(curl -si -H "Origin: $OTHER_ORIGIN" "$URL" | grep -ci '^access-control-allow-origin')" 0
expect "an unexpected Host header is rejected" "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: evil.example.com' "$URL")" 400
expect "the admin site is not exposed" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/admin/")" 404

first_blocked=0
for i in $(seq 1 15); do
  code=$(curl -s -o /tmp/public_body.json -D /tmp/public_headers.txt -w '%{http_code}' "$URL")
  if [ "$code" = 429 ]; then first_blocked=$i; break; fi
done
if [ "$first_blocked" -gt 0 ]; then
  echo "ok   the rate limit blocks a client after repeated requests"
  expect "the throttled response uses the common error format" "$(python -c "import json; print(json.load(open('/tmp/public_body.json')).get('code'))")" throttled
  expect "the throttled response says when to retry" "$(grep -ci '^retry-after:' /tmp/public_headers.txt)" 1
else
  echo "FAIL the rate limit never triggered"; fail=1
fi

echo
if [ "$fail" = 0 ]; then
  echo "ALL PUBLIC-MODE CHECKS PASSED"
else
  echo "SOME CHECKS FAILED. Last lines of the server log:"; tail -30 "$LOG"
fi
exit "$fail"
