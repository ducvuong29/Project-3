#!/usr/bin/env python3
"""Seed the local eval stack once: copy the corpus tables from the cloud and create the eval user.

    supabase start
    DATABASE_URL=<local> uv run --locked --project api python scripts/migrate.py --dir api/db/migrations
    set -a; source .env; set +a      # DATABASE_URL = the cloud source
    uv run --locked --project api python scripts/local_eval_seed.py

Copies the data (not the schema) of the corpus tables plus ``stage_cache`` with ``pg_dump`` run
inside the local DB container, so chunk ids match the Qdrant points. The source URL is passed to
the container by name only and never printed. History tables (``eval_results``, ``pipeline_log``,
``conversations``) are not copied. Then it creates the local eval user (an existing user is
fine) used by ``scripts/local_eval.sh``.

Exit codes: 0 done, 1 copy or user creation failed, 2 bad environment (no source URL, local
stack not running, or local tables already hold rows).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import httpx

DB_CONTAINER = "supabase_db_rag-eval"
TABLES = ("domains", "documents", "chunks", "chunk_terms", "vocab",
          "corpus_versions", "corpus_version_docs", "stage_cache")
EVAL_EMAIL = os.environ.get("LOCAL_EVAL_EMAIL", "eval@local.test")
EVAL_PASSWORD = os.environ.get("LOCAL_EVAL_PASSWORD", "local-eval-only-pw")


def fail(code: int, message: str) -> None:
    print(f"local_eval_seed: {message}", file=sys.stderr)
    sys.exit(code)


def scrub(text: str) -> str:
    text = re.sub(r"postgres(?:ql)?://\S+", "<db-url>", text)
    return re.sub(r"(?i)(password\S*\s*[=:]\s*)\S+", r"\1<redacted>", text)


def local_psql(sql: str) -> str:
    out = subprocess.run(["docker", "exec", DB_CONTAINER, "psql", "-U", "postgres", "-d", "postgres",
                          "-Atc", sql], capture_output=True, text=True)
    if out.returncode != 0:
        fail(2, "local DB not reachable; is 'supabase start' running?")
    return out.stdout.strip()


def copy_tables(source_url: str) -> None:
    counts = local_psql(" union all ".join(f"select count(*) from public.{t}" for t in TABLES))
    if any(int(n) for n in counts.split()):
        fail(2, "local corpus tables already hold rows; run 'supabase db reset' + migrate first")
    tflags = " ".join(f"-t public.{t}" for t in TABLES)
    cmd = ("set -o pipefail; "
           f'pg_dump "$SRC" --data-only --disable-triggers --no-owner --no-privileges {tflags} '
           "| psql -v ON_ERROR_STOP=1 -q -U supabase_admin -d postgres >/dev/null")
    out = subprocess.run(["docker", "exec", "-e", "SRC", DB_CONTAINER, "bash", "-c", cmd],
                         env=dict(os.environ, SRC=source_url), capture_output=True, text=True)
    if out.returncode != 0:
        fail(1, f"copy failed: {scrub(out.stderr)[-800:]}")
    rows = local_psql(" union all ".join(f"select '{t}='||count(*) from public.{t}" for t in TABLES))
    print("copied:", ", ".join(rows.split()))


def ensure_eval_user() -> None:
    status = subprocess.run(["supabase", "status", "-o", "json"], capture_output=True, text=True)
    if status.returncode != 0:
        fail(2, "supabase status failed; is the local stack running?")
    st = json.loads(status.stdout)
    key = st["SERVICE_ROLE_KEY"]
    resp = httpx.post(f"{st['API_URL']}/auth/v1/admin/users",
                      headers={"apikey": key, "Authorization": f"Bearer {key}"},
                      json={"email": EVAL_EMAIL, "password": EVAL_PASSWORD, "email_confirm": True})
    if resp.status_code == 200:
        print("eval user: created")
    elif resp.status_code == 422 and "already" in resp.text.lower():
        print("eval user: exists")
    else:
        fail(1, f"eval user creation failed with HTTP {resp.status_code}")


def main() -> None:
    source_url = os.environ.get("DATABASE_URL", "")
    if not source_url or re.search(r"@(127\.0\.0\.1|localhost):", source_url):
        fail(2, "DATABASE_URL must be the cloud source (load .env first)")
    copy_tables(source_url)
    ensure_eval_user()


if __name__ == "__main__":
    main()
