#!/bin/sh
# Run from the backend build directory. Only distribution bootstrap is retried;
# dependency resolution, compilation and tests remain separate build steps.
set -eu

attempt=1
while :; do
  if timeout 120s env MVNW_VERBOSE=true ./mvnw -B -v; then
    exit 0
  else
    status=$?
  fi

  if [ "$attempt" -ge 3 ]; then
    printf 'Maven bootstrap failed after %s attempts (last exit %s).\n' "$attempt" "$status" >&2
    exit "$status"
  fi

  delay=$((attempt * 5))
  printf 'Maven bootstrap attempt %s/3 failed (exit %s); retrying in %ss.\n' "$attempt" "$status" "$delay" >&2
  sleep "$delay"
  attempt=$((attempt + 1))
done
