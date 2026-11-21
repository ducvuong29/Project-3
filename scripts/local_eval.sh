#!/usr/bin/env bash
# Run a command against the local eval stack (supabase/ config) instead of the cloud project,
# so eval runs cost no Supabase egress. Qdrant and the model providers stay as configured.
#
#   bash scripts/local_eval.sh <command...>
#   e.g. bash scripts/local_eval.sh uv run --locked --project api python eval/runner/runner.py run ...
#
# Loads the repo .env (EVAL_KEY, Qdrant, model keys), then overrides the database and auth
# variables with the local stack's values from `supabase status`. Refuses to run when the
# resulting DATABASE_URL is not on localhost. Exit 2 when the stack is not running.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! status="$(supabase status -o env 2>/dev/null)"; then
  echo "local_eval: local stack not running; start Docker Desktop, then 'supabase start'" >&2
  exit 2
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

local_value() { printf '%s\n' "$status" | sed -n "s/^$1=\"\{0,1\}\([^\"]*\)\"\{0,1\}$/\1/p"; }
DATABASE_URL="$(local_value DB_URL)"
SUPABASE_URL="$(local_value API_URL)"
SUPABASE_ANON_KEY="$(local_value ANON_KEY)"
SUPABASE_SERVICE_ROLE_KEY="$(local_value SERVICE_ROLE_KEY)"
EVAL_EMAIL="${LOCAL_EVAL_EMAIL:-eval@local.test}"
EVAL_PASSWORD="${LOCAL_EVAL_PASSWORD:-local-eval-only-pw}"
export DATABASE_URL SUPABASE_URL SUPABASE_ANON_KEY SUPABASE_SERVICE_ROLE_KEY EVAL_EMAIL EVAL_PASSWORD
unset EVAL_JWT

case "$DATABASE_URL" in
  *@127.0.0.1:*|*@localhost:*) ;;
  *) echo "local_eval: refusing to run, DATABASE_URL is not local" >&2; exit 2 ;;
esac

exec "$@"
