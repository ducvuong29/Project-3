#!/usr/bin/env bash
# Run the phapluat.gov.vn crawler from this machine against the configured (cloud) project.
#
#   bash scripts/crawl_local.sh [--max-new N] [--dry-run] ...
#
# phapluat.gov.vn answers HTTP 403 to GitHub-hosted runners (datacenter IPs), so the crawl must
# run from a machine in Vietnam. The launcher loads the repo .env like scripts/dev.sh; no
# variable value is ever printed, only the NAME of a missing one. Arguments go to crawl.py.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "crawl_local: .env not found at the repo root (copy .env.example)" >&2; exit 2; }

set -a
# shellcheck disable=SC1091
source .env
set +a
export PYTHONUTF8=1

# --dry-run writes nothing, so only DATABASE_URL is needed (mirrors crawl.py).
required=(DATABASE_URL)
case " $* " in
  *" --dry-run "*) ;;
  *) required+=(SUPABASE_URL SUPABASE_SERVICE_ROLE_KEY) ;;
esac
for name in "${required[@]}"; do
  if ! [ -n "${!name:-}" ]; then
    echo "crawl_local: $name is not set in .env" >&2
    exit 2
  fi
done

exec uv run --locked --project api python scripts/crawl.py "$@"
