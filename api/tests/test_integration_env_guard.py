"""The dev integration suite fails, naming the variable, when a secret is missing."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = (
    "DEV_DATABASE_URL",
    "SUPABASE_DEV_URL",
    "SUPABASE_DEV_ANON_KEY",
    "SUPABASE_DEV_SERVICE_ROLE_KEY",
)


def test_missing_secret_fails_and_names_it() -> None:
    env = {k: v for k, v in os.environ.items() if k not in REQUIRED}
    env.update({name: "x" for name in REQUIRED if name != "SUPABASE_DEV_ANON_KEY"})
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "api/integration_tests"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "missing required environment variable(s): SUPABASE_DEV_ANON_KEY" in output
