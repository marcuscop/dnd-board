#!/usr/bin/env bash
# Mirror the two test jobs in .github/workflows/ci.yml using installed dependencies.
set -u

backend() {
  local status=0
  npm run audit && npm run test:campaign || status=1
  # CI runs pytest even when the audit or campaign fails.
  poetry run pytest -n "${DND_TEST_WORKERS:-6}" --dist=worksteal -vv --durations=25 || status=1
  return "$status"
}

backend &
backend_pid=$!
frontend_status=0
npm run build && npm run test:e2e || frontend_status=1
backend_status=0
wait "$backend_pid" || backend_status=$?

printf '\nLocal exit codes — backend %s, frontend %s\n' "$backend_status" "$frontend_status"
exit "$((backend_status || frontend_status))"
