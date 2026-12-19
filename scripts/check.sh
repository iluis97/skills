#!/usr/bin/env bash
# Run every check that must pass before a change is done.
set -u

cd "$(dirname "$0")/.." || exit 1

failed=()

run_check() {
  local name="$1"
  shift
  echo "==> $name"
  if ! "$@"; then
    failed+=("$name")
  fi
}

run_check "validate skills" python3 scripts/validate_skills.py .
run_check "unit tests" python3 -m unittest discover -s tests

if [ "${#failed[@]}" -gt 0 ]; then
  echo "Failed: ${failed[*]}" >&2
  exit 1
fi

echo "All checks passed."