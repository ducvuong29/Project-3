"""Scaffold guard: required paths and exact pins.

Stdlib-only by design so it runs under ``uv run --with pytest`` without the API
environment. Every check names the offending path or pin when it fails.
"""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DIRS = (
    "web/app",
    "web/lib",
    "web/components",
    "web/tests",
    "web/e2e",
    "api/app",
    "api/app/routes",
    "api/app/deps",
    "api/rag",
    "api/rag/stages",
    "api/rag/ingest",
    "api/adapters",
    "api/config",
    "api/prompts",
    "api/db/migrations",
    "api/tests",
    "api/tests/fixtures",
    "eval",
    "eval/runner",
    "eval/metrics",
    "eval/tools",
    "eval/grading",
    "eval/runs",
    "eval/questions",
    "scripts",
    "corpus",
    "work",
    # work/ is not repackaged; its key inputs must still be there.
    "work/tools",
    "work/tools/tests",
    "work/scripts/eval_v2",
    "work/questions/eval_v2",
)

REQUIRED_FILES = (
    "pyproject.toml",
    "uv.lock",
    ".env.example",
    ".github/workflows/ci.yml",
    "tests/test_repo_layout.py",
    "tests/test_check_contract.py",
    ".gitattributes",
    "tests/test_wake_services.py",
    "tests/test_ci_workflow.py",
    "tests/test_check_fonts.py",
    # api
    "api/pyproject.toml",
    "api/Dockerfile",
    "api/app/__init__.py",
    "api/app/main.py",
    "api/app/routes/__init__.py",
    "api/app/routes/healthz.py",
    "api/app/routes/contract_docs.py",
    "api/rag/contracts.py",
    "api/openapi.json",
    "api/tests/test_stream_contract.py",
    "api/app/deps/__init__.py",
    "api/app/deps/auth.py",
    "api/config/__init__.py",
    "api/config/settings.py",
    "api/config/ingest.py",
    "api/config/ingest.yaml",
    "api/rag/ingest/stages.py",
    "api/rag/ingest/worker.py",
    "api/db/migrations/0001_bootstrap.sql",
    "api/db/migrations/0002_alter_bootstrap.sql",
    "api/db/migrations/0003_profiles.sql",
    "api/integration_tests/conftest.py",
    "api/integration_tests/test_auth_dev.py",
    "api/tests/test_api.py",
    "api/tests/test_config.py",
    "api/tests/test_migrate_unit.py",
    "api/tests/test_migrations.py",
    "api/tests/test_integration_env_guard.py",
    "api/tests/fixtures/9999_bad.sql",
    "api/app/errors.py",
    "api/testing/probe.py",
    "api/tests/test_auth_guards.py",
    "api/tests/test_public_routes.py",
    "api/integration_tests/test_caller_matrix_dev.py",
    "api/db/migrations/0004_hook_fail_closed_ledger_rls.sql",
    "api/db/migrations/0006_ingest_jobs_doc_events.sql",
    "api/db/migrations/0007_doc_search_checks.sql",
    "api/rag/ingest/expectations.py",
    "corpus/expectations/article_counts.csv",
    "api/integration_tests/test_rls_matrix_dev.py",
    "api/integration_tests/test_self_escalation_dev.py",
    "scripts/check_service_role.py",
    "scripts/seed_corpus.py",
    "scripts/capacity_report.py",
    "tests/test_check_service_role.py",
    "tests/test_corpus_manifest.py",
    "api/testing/rls_matrix.py",
    "scripts/migrate.py",
    "scripts/check_contract.py",
    "scripts/export_openapi.py",
    "scripts/wake_services.py",
    "scripts/demo_snapshot.py",
    "scripts/demo-runbook.md",
    "api/tests/test_demo_snapshot.py",
    # web
    "web/package.json",
    "web/package-lock.json",
    "web/tsconfig.json",
    "web/next.config.ts",
    "web/postcss.config.mjs",
    "web/app/layout.tsx",
    "web/app/page.tsx",
    "web/app/globals.css",
    "web/lib/app.ts",
    "web/lib/api-types.ts",
    "web/eslint.config.mjs",
    "web/tests/contract-lint.test.ts",
    "web/vitest.config.mts",
    "web/tests/app.test.ts",
    "web/tests/page.test.tsx",
    "web/tests/deps.test.ts",
    "web/playwright.config.ts",
    "web/e2e/platform.spec.ts",
    "web/e2e/requests.ts",
    "web/tests/e2e-requests.test.ts",
    "web/README.md",
    "web/components/.gitkeep",
    "web/components.json",
    "web/lib/utils.ts",
    "web/scripts/lint-tokens.mjs",
    "web/scripts/check_fonts.py",
    "web/tests/tokens.test.ts",
    "web/tests/contrast.test.ts",
    "web/tests/lint-tokens.test.ts",
    "web/tests/layout.test.ts",
    "web/components/ui/button.tsx",
    "web/components/ui/input.tsx",
    "web/components/ui/label.tsx",
    "web/components/ui/alert.tsx",
    "web/lib/supabase/client.ts",
    "web/lib/auth/validate.ts",
    "web/lib/auth/strings.ts",
    "web/lib/auth/pending-email.ts",
    "web/components/auth/auth-card.tsx",
    "web/components/auth/form-field.tsx",
    "web/components/auth/password-toggle.tsx",
    "web/components/auth/resend-button.tsx",
    "web/components/auth/alert-message.tsx",
    "web/lib/auth/redirect.ts",
    "web/app/auth/register/page.tsx",
    "web/app/auth/register/register-form.tsx",
    "web/app/auth/verify-email/page.tsx",
    "web/app/auth/verify-email/verify-email-panel.tsx",
    "web/tests/setup.ts",
    "web/tests/auth/validate.test.ts",
    "web/tests/auth/register.test.tsx",
    "web/tests/auth/verify-email.test.tsx",
    "web/tests/auth/primitives.test.tsx",
    "web/.env.example",
    "web/proxy.ts",
    "web/lib/supabase/server.ts",
    "web/lib/auth/draft.ts",
    "web/lib/auth/landing.ts",
    "web/lib/auth/use-resend-countdown.ts",
    "web/components/auth/sign-out-button.tsx",
    "web/app/auth/confirm/route.ts",
    "web/app/auth/login/page.tsx",
    "web/app/auth/login/login-form.tsx",
    "web/app/admin/page.tsx",
    "web/tests/auth/login.test.tsx",
    "web/tests/auth/draft.test.ts",
    "web/tests/auth/landing.test.ts",
    "web/tests/auth/proxy.test.ts",
    "web/tests/auth/confirm-route.test.ts",
    "web/tests/auth/sign-out.test.tsx",
    "web/tests/supabase-client.test.ts",
    "web/tests/auth/admin-page.test.tsx",
    "web/app/auth/forgot-password/page.tsx",
    "web/app/auth/forgot-password/forgot-password-form.tsx",
    "web/app/auth/reset-password/page.tsx",
    "web/app/auth/reset-password/reset-password-form.tsx",
    "web/tests/auth/forgot-password.test.tsx",
    "web/tests/auth/reset-password.test.tsx",
    # eval + corpus placeholders
    "eval/README.md",
    "eval/pytest.ini",
    "eval/scripts/make_fixture.py",
    "eval/tests/test_contract.py",
    "eval/tests/fixtures/full_answer.sse",
    "eval/tests/fixtures/stop_after_retrieve.sse",
    "eval/tests/fixtures/clarify.sse",
    "eval/tests/fixtures/meta_error.sse",
    "eval/tests/fixtures/full_answer_debug.sse",
    "api/db/migrations/0012_eval_runs_results.sql",
    "api/db/migrations/0013_stage_cache.sql",
    "api/db/migrations/0014_pipeline_log_shadow_verdicts.sql",
    "api/db/migrations/0015_eval_runs_frozen_files.sql",
    "api/db/migrations/0016_crawl_candidates.sql",
    "api/db/migrations/0017_crawl_bookkeeping.sql",
    "eval/runner/__init__.py",
    "eval/runner/runner.py",
    "eval/runner/errors.py",
    "eval/runner/plan.py",
    "eval/runner/gate.py",
    "eval/runner/client.py",
    "eval/runner/record.py",
    "eval/runner/cost.py",
    "eval/cost_latency.py",
    "eval/latency.py",
    "eval/scripts/make_stage_key_golden.py",
    "eval/fixtures/cache/key.golden.json",
    "api/rag/stage_keys.py",
    "api/rag/stage_codecs.py",
    "eval/runner/store.py",
    "eval/fixtures/runner/request-dev.json",
    "eval/fixtures/runner/record-dev.json",
    "eval/fixtures/runner/record-clarify.json",
    "eval/fixtures/runner/record-error.json",
    "eval/tests/conftest.py",
    "eval/tests/test_boundary.py",
    "eval/tests/test_runner_plan.py",
    "eval/tests/test_runner_client.py",
    "eval/tests/test_runner_run.py",
    "eval/metrics/__init__.py",
    "eval/metrics/__main__.py",
    "eval/metrics/load.py",
    "eval/metrics/stats.py",
    "eval/metrics/retrieval.py",
    "eval/metrics/answer.py",
    "eval/metrics/citations.py",
    "eval/metrics/compare.py",
    "eval/metrics/graded.py",
    "eval/metrics/parts.py",
    "eval/metrics/report.py",
    "eval/grading/__init__.py",
    "eval/grading/grades.py",
    "eval/fixtures/metrics/merged-article.json",
    "eval/fixtures/metrics/retrieval-stages.json",
    "eval/fixtures/metrics/answers-3x3.json",
    "eval/fixtures/metrics/citations.json",
    "eval/fixtures/metrics/bootstrap.json",
    "eval/fixtures/metrics/golden.metrics.json",
    "eval/fixtures/metrics/parts.json",
    "eval/fixtures/metrics/report.golden.md",
    "eval/fixtures/metrics/report.graded.golden.md",
    "eval/fixtures/metrics/grades/sample-1/key.csv",
    "eval/fixtures/metrics/grades/sample-1/grades/ai_judge_test-model.csv",
    "eval/fixtures/metrics/grades/sample-1/grades/human_vuong.csv",
    "eval/fixtures/metrics/grades/sample-1/keyfacts/ai_judge_test-model.csv",
    "eval/fixtures/metrics/grades/sample-1/keyfacts/human_vuong.csv",
    "eval/tests/metrics_fixtures.py",
    "eval/tests/test_metrics_stats.py",
    "eval/tests/test_metrics_retrieval.py",
    "eval/tests/test_metrics_answer.py",
    "eval/tests/test_metrics_citations.py",
    "eval/tests/test_metrics_compare.py",
    "eval/tests/test_metrics_cli.py",
    "eval/tests/test_metrics_graded.py",
    "eval/tests/test_metrics_parts.py",
    "eval/tests/test_metrics_report.py",
    "api/integration_tests/test_eval_runs_dev.py",
    "eval/runner/.gitkeep",
    "eval/tools/.gitkeep",
    "eval/grading/.gitkeep",
    "eval/runs/.gitkeep",
    "eval/questions/.gitkeep",
    "corpus/.gitkeep",
    "corpus/manifest.csv",
    # work inputs (left in place; not repackaged)
    "work/.python-version",
    "work/pyproject.toml",
    "work/corpus/manifest.csv",
    "work/questions/eval_v2/master.json",
    "work/scripts/eval_v2/verify_split.py",
)

API_PINS = {
    "fastapi": "0.159.1",
    "uvicorn": "0.54.0",
    "pydantic": "2.14.1",
    "qdrant-client": "1.20.0",
    "supabase": "2.33.0",
    "psycopg": "3.3.6",
    "httpx": "0.28.1",
    "google-auth": "2.62.0",
}

WEB_PINS = {
    "next": "16.4.6",
    "react": "19.3.1",
    "react-dom": "19.3.1",
    "sonner": "2.0.8",
    "tailwindcss": "4.3.3",
    "@tailwindcss/postcss": "4.3.3",
    "openapi-typescript": "7.13.0",
    "eslint": "10.13.0",
    "typescript-eslint": "8.72.0",
    "vitest": "5.0.5",
    "class-variance-authority": "0.7.1",
    "clsx": "2.1.1",
    "tailwind-merge": "3.7.0",
    "lucide-react": "1.61.0",
    "tw-animate-css": "1.4.0",
    "@axe-core/playwright": "4.14.0",
    "@playwright/test": "1.64.1",
    "@supabase/ssr": "0.12.7",
    "@supabase/supabase-js": "2.118.0",
    "radix-ui": "1.8.1",
    "jsdom": "30.1.3",
    "@testing-library/react": "16.3.3",
    "@testing-library/dom": "10.4.2",
    "@testing-library/user-event": "14.6.8",
    "@testing-library/jest-dom": "7.0.1",
}

_EXACT_DEP = re.compile(
    r"^(?P<name>[A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==(?P<version>[0-9][0-9A-Za-z.*+!-]*)$"
)
OS_JUNK_NAMES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})


def _read_toml(relative: str) -> dict:
    with (ROOT / relative).open("rb") as handle:
        return tomllib.load(handle)


def _read_text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def _read_json(relative: str) -> dict:
    return json.loads(_read_text(relative))


def _exact_dependencies(entries: list[str], source: str) -> dict[str, str]:
    pins: dict[str, str] = {}
    for entry in entries:
        match = _EXACT_DEP.fullmatch(entry)
        assert match, f"{source}: dependency is not an exact 'name==version' pin: {entry!r}"
        pins[match.group("name").lower()] = match.group("version")
    return pins


def test_required_paths_exist() -> None:
    missing = [
        f"{relative}/" for relative in REQUIRED_DIRS if not (ROOT / relative).is_dir()
    ]
    missing += [
        relative for relative in REQUIRED_FILES if not (ROOT / relative).is_file()
    ]
    assert not missing, "missing required scaffold paths: " + ", ".join(missing)


def test_root_workspace_is_python_312() -> None:
    project = _read_toml("pyproject.toml")
    requires_python = project["project"]["requires-python"]
    assert requires_python.startswith("==3.12"), requires_python
    assert project["tool"]["uv"]["workspace"]["members"] == ["api"]
    assert project["tool"]["uv"]["package"] is False


def test_api_manifests_have_exact_pins() -> None:
    project = _read_toml("api/pyproject.toml")
    assert project["project"]["requires-python"].startswith("==3.12")
    dependencies = _exact_dependencies(
        project["project"]["dependencies"], "api/pyproject.toml"
    )
    for name, version in API_PINS.items():
        assert dependencies.get(name) == version, (
            f"api/pyproject.toml: expected {name}=={version}, "
            f"found {dependencies.get(name)!r}"
        )
    dev = _exact_dependencies(
        project["dependency-groups"]["dev"], "api/pyproject.toml [dev]"
    )
    assert dev.get("pytest"), "api/pyproject.toml: pytest dev dependency missing"


def test_lockfile_holds_the_api_pins() -> None:
    lock = _read_toml("uv.lock")
    versions = {package["name"]: package["version"] for package in lock["package"]}
    for name, version in API_PINS.items():
        assert versions.get(name) == version, (
            f"uv.lock: expected {name} {version}, found {versions.get(name)!r}"
        )
    assert versions.get("psycopg-binary") == "3.3.6"


def test_web_manifest_and_lockfile_hold_exact_pins() -> None:
    package = _read_json("web/package.json")
    declared = {**package["dependencies"], **package["devDependencies"]}
    for name, version in WEB_PINS.items():
        assert declared.get(name) == version, (
            f"web/package.json: expected {name} {version}, "
            f"found {declared.get(name)!r}"
        )
    for name, version in declared.items():
        assert version[0].isdigit(), f"web/package.json: {name} is not an exact pin"

    vite = declared.get("vite")
    assert vite is not None, "web/package.json: vite devDependency missing"
    vite_major, vite_minor = (int(part) for part in vite.split(".")[:2])
    assert (vite_major, vite_minor) >= (6, 4), vite

    lock = _read_json("web/package-lock.json")
    locked = lock["packages"]
    for name, version in declared.items():
        entry = locked.get(f"node_modules/{name}")
        assert entry is not None, f"web/package-lock.json: {name} is not locked"
        assert entry["version"] == version, (
            f"web/package-lock.json: expected {name} {version}, "
            f"found {entry['version']!r}"
        )


def test_dockerfile_builds_the_frozen_api_environment() -> None:
    dockerfile = _read_text("api/Dockerfile")
    assert "python:3.12" in dockerfile, "api/Dockerfile must use a Python 3.12 base"
    assert "ghcr.io/astral-sh/uv:0.11.0" in dockerfile, (
        "api/Dockerfile must pin the uv image"
    )
    assert "COPY pyproject.toml uv.lock ./" in dockerfile, (
        "api/Dockerfile must copy the root workspace manifest and uv.lock"
    )
    assert "COPY api/ ./api/" in dockerfile, "api/Dockerfile must copy api/"
    assert "COPY corpus/expectations/ ./corpus/expectations/" in dockerfile, (
        "api/Dockerfile must ship the frozen article-count expectations CSV"
    )
    assert "uv sync --frozen --no-dev --project api" in dockerfile, (
        "api/Dockerfile must sync the frozen lock without dev dependencies"
    )
    assert "ARG GIT_COMMIT" in dockerfile, (
        "api/Dockerfile must accept the trigger commit as a build argument"
    )
    assert 'LABEL org.opencontainers.image.revision="${GIT_COMMIT}"' in dockerfile, (
        "api/Dockerfile must record the commit in the OCI revision label"
    )
    assert 'GIT_COMMIT="${GIT_COMMIT}"' in dockerfile, (
        "api/Dockerfile must expose the commit in the runtime environment"
    )
    assert "uvicorn app.main:app" in dockerfile
    assert "PORT" in dockerfile and "8080" in dockerfile
    assert "PYTHONPATH=/app/api" in dockerfile, (
        "api/Dockerfile must set PYTHONPATH so the ingest job can run python -m app.ingest_deps"
    )


def test_web_shell_serves_the_root_route() -> None:
    page = _read_text("web/app/page.tsx")
    layout = _read_text("web/app/layout.tsx")
    assert re.search(r"export default (?:async )?function", page)
    assert "CitizenHome" in page
    assert "<html lang=\"vi\">" in layout
    assert '@import "tailwindcss";' in _read_text("web/app/globals.css")


def test_healthz_route_file_is_wired() -> None:
    source = _read_text("api/app/routes/healthz.py")
    assert '@router.get("/healthz")' in source


def test_real_migrations_directory_is_well_formed() -> None:
    migrations = ROOT / "api/db/migrations"
    for required in ("0001_bootstrap.sql", "0002_alter_bootstrap.sql", "0003_profiles.sql"):
        assert (migrations / required).is_file(), f"missing migration {required}"
    assert not (migrations / "9999_bad.sql").exists()
    for path in migrations.glob("*.sql"):
        assert re.fullmatch(r"\d{4}_.+\.sql", path.name), (
            f"api/db/migrations: bad migration filename {path.name!r}"
        )


def test_gen_types_script_and_generated_files_are_pinned() -> None:
    scripts = _read_json("web/package.json")["scripts"]
    assert scripts["gen:types"] == (
        "openapi-typescript ../api/openapi.json -o lib/api-types.ts "
        "--root-types --root-types-no-schema-prefix"
    )
    assert scripts["lint"] == "eslint ."
    attributes = _read_text(".gitattributes").splitlines()
    assert "api/openapi.json text eol=lf" in attributes
    assert "api/config/models.yaml text eol=lf" in attributes
    assert "web/lib/api-types.ts text eol=lf" in attributes


def test_generated_contract_files_use_lf_endings() -> None:
    for relative in ("api/openapi.json", "web/lib/api-types.ts"):
        assert b"\r" not in (ROOT / relative).read_bytes(), f"{relative} has CR"


def test_freeze_manifest_artifacts_are_gitignored() -> None:
    """The freeze clean-repo gate must never see its own evidence files (Story 2.9b)."""
    for name in ("freeze_manifest.json", "freeze_manifest.json.tmp"):
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--", name],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f".gitignore does not ignore {name}"


def test_eval_and_corpus_placeholders_exist() -> None:
    # These dirs may gain real content in Story 1.3 / Epic 2/4; only the marker
    # is required. OS junk files are ignored so desktop artifacts cannot fail it.
    relative_dirs = (
        "corpus",
        "eval/runner",
        "eval/tools",
        "eval/grading",
        "eval/runs",
        "eval/questions",
    )
    for relative in relative_dirs:
        directory = ROOT / relative
        assert directory.is_dir(), f"missing {relative}/"
        names = {path.name for path in directory.iterdir()} - OS_JUNK_NAMES
        assert ".gitkeep" in names, f"{relative}/.gitkeep missing"


def test_secret_files_are_gitignored_and_none_are_tracked() -> None:
    """`.env*` files, keys and certificates stay out of git; examples assign no secrets."""
    for name in (".env", ".env.local", ".env.production", "service.key", "cert.pem"):
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--", name],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f".gitignore does not ignore {name}"
    examples = subprocess.run(
        ["git", "check-ignore", "-q", "--", ".env.example"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert examples.returncode == 1, ".env.example must stay trackable"
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    secret_like = [
        path
        for path in tracked
        if Path(path).name.startswith(".env") or path.endswith((".key", ".pem"))
    ]
    assert secret_like == [".env.example", "web/.env.example"], secret_like
    for relative in secret_like:
        for line in _read_text(relative).splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            name, _, value = stripped.partition("=")
            if name.endswith(("_KEY", "_TOKEN", "_SECRET", "_PASSWORD")):
                assert value == "", f"{relative} assigns a value to {name}"


def test_dev_launchers_report_a_dead_ingest_loop_and_keep_serving():
    message = "dev: ingest worker loop failed to start (missing variable?)"
    for name in ("dev.sh", "dev.ps1"):
        text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
        assert message in text, name


def test_crawl_local_launchers_load_the_env_quietly_and_exec_the_crawler():
    """The crawler must run from a Vietnamese IP (the portal blocks datacenters): the launchers
    load the repo env file like dev.sh/dev.ps1, never print a value, and hand over to crawl.py."""
    sh = (ROOT / "scripts" / "crawl_local.sh").read_text(encoding="utf-8")
    assert "set -a" in sh and "set +a" in sh and "export PYTHONUTF8=1" in sh
    assert 'exec uv run --locked --project api python scripts/crawl.py "$@"' in sh
    assert "[ -n \"${" in sh, "required names are checked for emptiness, not echoed"
    for name in ("crawl_local.sh", "crawl_local.ps1"):
        text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
        assert "crawl.py" in text, name
        for line in text.splitlines():
            if re.search(r"(echo|printf|Write-Host|Write-Output|Write-Error)", line):
                assert not re.search(r"\$\{?(DATABASE_URL|SUPABASE_\w+|STORAGE_BUCKET)|\$env:", line), line
