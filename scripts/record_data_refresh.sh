#!/usr/bin/env bash
# Record a data refresh in the warehouse. Run after a data load, with the owner credentials from .env.
#   bash scripts/record_data_refresh.sh "short note (1-200 characters)"
set -euo pipefail
cd "$(dirname "$0")/.."
NOTE="${1:-}"
if [ -z "$NOTE" ] || [ "${#NOTE}" -gt 200 ]; then
  echo 'usage: bash scripts/record_data_refresh.sh "short note (1-200 characters)"'
  exit 1
fi
[ -f .env ] || { echo ".env not found in the repository root"; exit 1; }
get() { grep "^$1=" .env | tail -1 | cut -d= -f2-; }
export PGPASSWORD="$(get DB_PASSWORD)"
psql -h "$(get DB_HOST)" -p "$(get DB_PORT)" -U "$(get DB_USER)" -d "$(get DB_NAME)" \
  -v ON_ERROR_STOP=1 -v note="$NOTE" -f scripts/sql/data_refresh_log.sql
