#!/usr/bin/env bash
# Start the API (FastAPI, :8000) and the web UI (Next.js, :3000) for a local demo.
#
#   bash scripts/dev.sh
#
# The launcher, not the app, loads the repo .env: the API keeps reading os.environ only, so
# tests and Cloud Run are unaffected. APP_ENV is forced to prod after loading, because only prod
# may read the live__ collections. No variable value is ever printed. Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "dev: .env not found at the repo root (copy .env.example)" >&2; exit 2; }
[ -d web/node_modules ] || { echo "dev: run 'npm ci' in web/ first" >&2; exit 2; }
# A leftover server would answer the health check and hide a failed start.
for port in 8000 3000; do
  if curl -s -o /dev/null -m 2 "http://127.0.0.1:$port/"; then
    echo "dev: port $port is already in use; stop the old server first" >&2
    exit 2
  fi
done

set -a
# shellcheck disable=SC1091
source .env
set +a
export APP_ENV=prod PYTHONUTF8=1
GIT_COMMIT="$(git rev-parse HEAD)"
export GIT_COMMIT

api_pid=""
stop_api() {
  [ -n "$api_pid" ] || return 0
  # On Git Bash, kill the native Windows process tree (uv -> python); elsewhere a plain kill.
  if [ -r "/proc/$api_pid/winpid" ] && command -v taskkill >/dev/null 2>&1; then
    taskkill //PID "$(cat "/proc/$api_pid/winpid")" //T //F >/dev/null 2>&1 || true
  else
    kill "$api_pid" 2>/dev/null || true
  fi
}
loop_pid=""
stop_loop() {
  [ -n "$loop_pid" ] || return 0
  if [ -r "/proc/$loop_pid/winpid" ] && command -v taskkill >/dev/null 2>&1; then
    taskkill //PID "$(cat "/proc/$loop_pid/winpid")" //T //F >/dev/null 2>&1 || true
  else
    kill "$loop_pid" 2>/dev/null || true
  fi
}
stop_all() { stop_loop; stop_api; }
trap stop_all EXIT

(cd api && exec uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000) &
api_pid=$!

# Local ingest worker: approved crawler candidates become answerable without Cloud Run.
(exec uv run --locked --project api python scripts/ingest_loop.py) &
loop_pid=$!
# The loop exits at once when a variable is missing; say so, but keep serving the API and web.
sleep 3
if kill -0 "$loop_pid" 2>/dev/null; then
  echo "dev: ingest worker loop running"
else
  echo "dev: ingest worker loop failed to start (missing variable?)" >&2
  loop_pid=""
fi

echo "dev: waiting for the API on http://127.0.0.1:8000/healthz ..."
for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1; then break; fi
  kill -0 "$api_pid" 2>/dev/null || { echo "dev: the API exited during startup" >&2; exit 1; }
  sleep 1
done
curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1 || { echo "dev: the API did not answer in 60 s" >&2; exit 1; }
echo "dev: API ready; starting the web UI on http://localhost:3000"

cd web
npm run dev
