#!/usr/bin/env bash
# Lists files with their line counts and last line, so a file that did not get written (or was cut off) is obvious.
# Usage: bash scripts/check-files.sh path1 path2 ...
for f in "$@"; do
  if [ -s "$f" ]; then
    printf 'ok       %s (%s lines, last line: %s)\n' "$f" "$(wc -l < "$f")" "$(tail -n 1 "$f")"
  else
    echo "MISSING  $f"
  fi
done
