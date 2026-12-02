#!/usr/bin/env bash
# Fail if licensed data (or tables derived from it) is staged or tracked.
# Usage: check-no-data.sh [--all]   (default: staged paths; --all: every tracked path)
set -euo pipefail
shopt -s nocasematch

if [[ "${1:-}" == "--all" ]]; then
  list=(git ls-files -z)
else
  list=(git diff --cached --name-only --diff-filter=ACMR -z)
fi

# List into a file first so a failing git command aborts the script (fail closed).
paths=$(mktemp)
trap 'rm -f "$paths"' EXIT
"${list[@]}" > "$paths"

bad=0
while IFS= read -r -d '' path; do
  base="${path##*/}"
  if [[ "$path" =~ \.(zst|jsonl|parquet|sqlite|duckdb)(\.|-|$) ]] \
    || [[ "$path" == *stl-hackathon-2026-grid-starter* ]] \
    || [[ "$base" =~ ^(series|games|rosters|players|teams|tournaments|characters)\.csv$ ]]; then
    printf '%s\n' "$path"
    bad=1
  fi
done < "$paths"

if [[ $bad -ne 0 ]]; then
  echo "check-no-data: licensed data files must not be committed (listed above)." >&2
  exit 1
fi
