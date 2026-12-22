"""Workflow semantics verification for ``.github/workflows/ci.yml``.

Parses the YAML by indentation (stdlib only, no PyYAML) and asserts the frozen
contract: six CI jobs, both deploy jobs gated on all six and on refs/heads/main
(independently of each other), and retries confined to network install steps.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
REQUIRED_JOBS = {"unit", "contract", "data-gates", "index-sync", "retrieval-gate", "integration"}
DEPLOY_JOBS = {"deploy-api", "deploy-web"}
NETWORK_TOKENS = ("uv sync", "uv python install", "npm ci", "npm install", "playwright install")
NEVER_RETRIED = (
    "pytest",
    "npm test",
    "npm run typecheck",
    "npm run e2e",
    "gcloud ",
    "vercel pull",
    "vercel build",
    "vercel deploy",
    "curl ",
    "migrate.py",
    "docker build",
    "docker push",
)


def workflow_text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def job_sections(text: str) -> dict[str, list[str]]:
    """Map job id -> raw lines, using the 2-space keys under ``jobs:``."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    in_jobs = False
    for line in text.splitlines():
        if line == "jobs:":
            in_jobs = True
            continue
        if not in_jobs:
            continue
        match = re.fullmatch(r"  ([A-Za-z0-9_-]+):", line)
        if match:
            current = match.group(1)
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return sections


def job_needs(lines: list[str]) -> set[str]:
    for index, line in enumerate(lines):
        inline = re.match(r"^    needs:\s*(.+)$", line)
        if inline:
            raw = inline.group(1).strip()
            return {item.strip() for item in raw.strip("[]").split(",") if item.strip()}
        if re.fullmatch(r"    needs:\s*", line):
            needs: set[str] = set()
            for sub in lines[index + 1 :]:
                item = re.fullmatch(r"      - (\S+)", sub)
                if item:
                    needs.add(item.group(1))
                elif sub.strip():
                    break
            return needs
    return set()


def job_if(lines: list[str]) -> str | None:
    for line in lines:
        match = re.match(r"^    if:\s*(.+)$", line)
        if match:
            return match.group(1).strip()
    return None


def job_steps(lines: list[str]) -> list[str]:
    """One raw text block per list entry under ``steps:``."""
    groups: list[list[str]] = []
    current: list[str] | None = None
    for line in lines:
        if re.match(r"^      - ", line):
            current = [line]
            groups.append(current)
        elif current is not None:
            if line.strip() and not line.startswith("        "):
                current = None
            elif line.strip():
                current.append(line)
    return ["\n".join(group) for group in groups]


def step_name(step: str) -> str:
    first = step.splitlines()[0]
    match = re.match(r'^      - name: "?(.*?)"?$', first)
    return match.group(1) if match else ""


def job_header(lines: list[str]) -> str:
    """Job-level lines before the first step; secrets here leak to every step."""
    end = next(
        (index for index, line in enumerate(lines) if line.startswith("      - ")),
        len(lines),
    )
    return "\n".join(lines[:end])


def test_triggers_push_and_pull_requests_into_develop_and_main():
    text = workflow_text()
    assert re.search(
        r"^on:\n  push:\n    branches: \[develop, main\]", text, re.MULTILINE
    )
    assert re.search(
        r"^  pull_request:\n    branches: \[develop, main\]", text, re.MULTILINE
    )


def test_exactly_the_six_ci_jobs_and_two_deploy_jobs():
    sections = job_sections(workflow_text())
    assert set(sections) == REQUIRED_JOBS | DEPLOY_JOBS


def test_deploy_jobs_need_all_six_and_run_only_on_main():
    sections = job_sections(workflow_text())
    for job in DEPLOY_JOBS:
        assert job_needs(sections[job]) == REQUIRED_JOBS, f"{job} must need all six jobs"
        assert job_if(sections[job]) == "github.ref == 'refs/heads/main'", job


def test_deploy_jobs_are_independent_of_each_other():
    sections = job_sections(workflow_text())
    assert "deploy-web" not in job_needs(sections["deploy-api"])
    assert "deploy-api" not in job_needs(sections["deploy-web"])


def test_deploy_jobs_serialize_concurrent_deploys():
    sections = job_sections(workflow_text())
    for job in DEPLOY_JOBS:
        deploy = "\n".join(sections[job])
        assert "concurrency:" in deploy, job
        assert f"group: {job}" in deploy, job
        assert "cancel-in-progress: false" in deploy, job


EXPECTED_TIMEOUTS = {
    "unit": 30,
    "contract": 15,
    "data-gates": 15,
    "index-sync": 15,
    "retrieval-gate": 5,
    "integration": 15,
    "deploy-api": 30,
    "deploy-web": 20,
}


def test_every_job_has_a_timeout():
    sections = job_sections(workflow_text())
    for job, minutes in EXPECTED_TIMEOUTS.items():
        assert f"    timeout-minutes: {minutes}" in sections[job], job


DEPLOY_ACTION_STEPS = {
    "deploy-api": (
        "Ensure the api service account exists",
        "Install api dependencies",
        "Run migrations before deploy",
        "Build image with GIT_COMMIT",
        "Push image",
        "Deploy service without traffic",
        "Deploy ingest job",
        "Grant the api service account run.invoker on the ingest job",
        "Resolve smoke revision and URL",
        "Smoke /healthz on the tagged revision",
        "Promote the smoke revision",
    ),
    "deploy-web": (
        "Pull production environment",
        "Build prebuilt output",
        "Service-role isolation check",
        "Deploy prebuilt to production",
        "Assert production deployment SHA",
    ),
}


def test_every_deploy_action_skips_with_a_reason_when_secrets_are_absent():
    sections = job_sections(workflow_text())
    for job, names in DEPLOY_ACTION_STEPS.items():
        by_name = {step_name(step): step for step in job_steps(sections[job])}
        for name in names:
            step = by_name[name]
            assert "SKIP — " in step and "exit 0" in step, f"{job}/{name}: missing guard"
            if job == "deploy-api":
                for secret in ("GCP_SA_KEY", "PROD_DATABASE_URL"):
                    assert secret in step, f"{name}: guard must include {secret}"
                if name in (
                    "Deploy ingest job",
                    "Grant the api service account run.invoker on the ingest job",
                ):
                    assert "PROD_SUPABASE_URL" in step, f"{name}: guard must include PROD_SUPABASE_URL"
                else:
                    assert "PROD_CORS_ORIGINS" in step, f"{name}: guard must include PROD_CORS_ORIGINS"
                    if name in (
                        "Deploy service without traffic",
                        "Resolve smoke revision and URL",
                        "Smoke /healthz on the tagged revision",
                        "Promote the smoke revision",
                    ):
                        for secret in ("PROD_SUPABASE_URL", "PROD_QDRANT_URL"):
                            assert secret in step, f"{name}: guard must include {secret}"
            else:
                assert "VERCEL_TOKEN" in step, name


def test_deploy_secrets_are_scoped_to_consuming_steps():
    sections = job_sections(workflow_text())
    for job in DEPLOY_JOBS:
        assert "secrets." not in job_header(sections[job]), f"{job}: job-wide secret"


def test_retry_only_wraps_network_install_steps():
    sections = job_sections(workflow_text())
    retried: list[str] = []
    for job, lines in sections.items():
        for step in job_steps(lines):
            is_retry = "nick-fields/retry@v4" in step
            has_network_token = any(token in step for token in NETWORK_TOKENS)
            if is_retry:
                assert re.search(r"max_attempts:\s*2\b", step), f"{job}: one retry only"
                assert re.search(r"timeout_minutes:\s*\d+", step), f"{job}: retry needs a timeout"
                assert has_network_token, f"{job}: retry wraps a non-network step"
                retried.append(step)
            else:
                assert not has_network_token, f"{job}: network install outside retry"
            for forbidden in NEVER_RETRIED:
                if forbidden in step:
                    assert not is_retry, f"{job}: {forbidden!r} must never retry"
    retried_text = "\n".join(retried)
    for token in NETWORK_TOKENS:
        assert token in retried_text, f"no retried step installs via {token!r}"


def test_unit_job_runs_three_interpreters_against_postgres():
    unit = "\n".join(job_sections(workflow_text())["unit"])
    assert "pgvector/pgvector:0.8.7-pg16" in unit
    assert "qdrant/qdrant:v1.19.2" in unit
    assert "QDRANT_URL: http://localhost:6333" in unit
    assert "DATABASE_URL: postgresql://app:p@localhost:5432/app" in unit
    assert 'python-version: "3.12"' in unit
    assert "uv run --locked --project api pytest -q api/tests" in unit
    assert "uv python install 3.14" in unit
    assert "uv run --locked --with pytest==9.1.1 --with pymupdf -- python -m pytest -q tools/tests" in unit
    assert "uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests" in unit
    assert 'node-version: "22.23.4"' in unit
    assert "uv run --locked --project api pytest -q eval/tests" in unit
    assert "npm run typecheck" in unit
    assert "npm run lint" in unit
    assert "npm run build" in unit
    assert "npm test -- --run" in unit


def test_unit_job_runs_e2e_after_the_build_with_a_retried_browser_install():
    unit = "\n".join(job_sections(workflow_text())["unit"])
    build = unit.index("npm run build")
    install = unit.index("playwright install")
    e2e = unit.index("npm run e2e")
    assert build < install < e2e, "e2e needs the build, and the browser before it"
    install_step = next(
        step for step in job_steps(job_sections(workflow_text())["unit"])
        if "playwright install" in step
    )
    assert "nick-fields/retry@v4" in install_step


def test_unit_job_gates_tokens_and_fonts_around_the_web_build():
    unit = "\n".join(job_sections(workflow_text())["unit"])
    lint = unit.index("npm run lint:tokens")
    build = unit.index("npm run build")
    fonts = unit.index("web/scripts/check_fonts.py")
    assert lint < build < fonts, "token lint must precede the build; font check must follow it"
    assert "--with fonttools==4.63.0 --with brotli==1.2.1" in unit


def test_every_uv_sync_and_run_is_locked():
    for line in workflow_text().splitlines():
        if re.search(r"\buv (sync|run)\b", line):
            assert "--locked" in line, line


def test_data_gates_verify_frozen_hashes_at_head():
    data_gates = "\n".join(job_sections(workflow_text())["data-gates"])
    assert "uv run --locked python scripts/eval_v2/verify_freeze.py" in data_gates
    assert "scripts/eval_v2/verify_split.py" in data_gates
    assert "tools/verify_dates.py" in data_gates


def _contract_steps() -> dict[str, str]:
    return {step_name(step): step for step in job_steps(job_sections(workflow_text())["contract"])}


def test_contract_job_fetches_full_history():
    checkout = _contract_steps()["Checkout"]
    assert "fetch-depth: 0" in checkout


def test_contract_job_regenerates_then_gates_in_order():
    names = list(_contract_steps())
    export = names.index("Export OpenAPI")
    types = names.index("Generate TypeScript types")
    committed = names.index("Generated files are committed")
    base = names.index("Resolve contract base")
    gate = names.index("Breaking-change and version gate")
    assert export < types < committed < base < gate


def test_contract_job_exports_and_generates_with_locked_tools():
    steps = _contract_steps()
    assert "scripts/export_openapi.py" in steps["Export OpenAPI"]
    assert "uv run --locked --project api" in steps["Export OpenAPI"]
    assert "uv sync --locked --project api" in steps["Install api dependencies"]
    assert "npm ci" in steps["Install web dependencies"]
    assert "npm run gen:types" in steps["Generate TypeScript types"]


def test_contract_job_fails_on_any_porcelain_output_for_both_generated_files():
    step = _contract_steps()["Generated files are committed"]
    assert "git status --porcelain -- api/openapi.json web/lib/api-types.ts" in step
    assert 'if [ -n "$changed" ]' in step and "exit 1" in step


def test_contract_job_installs_a_checksummed_oasdiff():
    step = _contract_steps()["Install oasdiff 1.34.1"]
    assert "v1.34.1/oasdiff_1.34.1_linux_amd64.tar.gz" in step
    assert re.search(r"[0-9a-f]{64}  .*oasdiff\.tar\.gz", step) and "sha256sum -c" in step


def test_contract_base_is_pr_base_push_before_or_merge_base():
    step = _contract_steps()["Resolve contract base"]
    assert "github.event.pull_request.base.sha" in step
    assert 'git merge-base "$PR_BASE_SHA" HEAD' in step
    assert "github.event.before" in step
    assert "0000000000000000000000000000000000000000" in step
    assert "git merge-base HEAD origin/main" in step
    gate = _contract_steps()["Breaking-change and version gate"]
    assert "scripts/check_contract.py --base" in gate and "steps.base.outputs.sha" in gate


def _deploy_api_steps() -> list[str]:
    return job_steps(job_sections(workflow_text())["deploy-api"])


def test_deploy_api_migrates_builds_smokes_and_promotes_in_order():
    steps = _deploy_api_steps()
    names = [step_name(step) for step in steps]
    migrations = names.index("Run migrations before deploy")
    build = names.index("Build image with GIT_COMMIT")
    smoke = names.index("Smoke /healthz on the tagged revision")
    promote = names.index("Promote the smoke revision")
    ingest = names.index("Deploy ingest job")

    assert migrations < build < smoke < promote < ingest
    update_steps = [index for index, step in enumerate(steps) if "update-traffic" in step]
    assert update_steps == [promote]


def test_deploy_ingest_job_runs_the_worker_with_env_secrets_and_no_retries():
    step = {step_name(step): step for step in _deploy_api_steps()}["Deploy ingest job"]
    assert "--command=python" in step
    assert "--args=-m,app.ingest_deps" in step
    assert (
        'ENV_VARS="APP_ENV=prod~DATABASE_URL=${PROD_DATABASE_URL}'
        '~SUPABASE_URL=${PROD_SUPABASE_URL}~STORAGE_BUCKET=rag-corpus-store"'
    ) in step
    assert '--set-env-vars "^~^${ENV_VARS}"' in step
    assert '--set-secrets "SUPABASE_SERVICE_ROLE_KEY=prod-supabase-service-role:latest"' in step
    assert "--max-retries=0" in step
    assert "--task-timeout=900s" in step
    assert "--memory=1Gi" in step
    assert 'case "${PROD_DATABASE_URL}${PROD_SUPABASE_URL}" in' in step
    assert "exit 1" in step
    assert "PROD_SUPABASE_URL" in step
    assert "PYTHONPATH=" not in step, "the Dockerfile ENV is the single PYTHONPATH source"


def test_deploy_service_stages_traffic_allows_public_access_and_rejects_tilde():
    deploy = {step_name(step): step for step in _deploy_api_steps()}[
        "Deploy service without traffic"
    ]
    assert "--no-traffic" in deploy
    assert "--tag smoke" in deploy
    assert "--allow-unauthenticated" in deploy
    assert "must not contain '~'" in deploy


def test_deploy_service_runs_as_api_runner_with_the_upload_settings():
    deploy = {step_name(step): step for step in _deploy_api_steps()}[
        "Deploy service without traffic"
    ]
    assert (
        "STORAGE_BUCKET=rag-corpus-store~GCP_PROJECT=${GCP_PROJECT}"
        "~GCP_LOCATION=asia-southeast1~INGEST_JOB_NAME=ingest"
    ) in deploy
    assert '--service-account="api-runner@${GCP_PROJECT}.iam.gserviceaccount.com"' in deploy
    assert "SUPABASE_ACCESS_TOKEN=prod-supabase-access-token:latest" in deploy
    assert "QDRANT_URL=${PROD_QDRANT_URL}" in deploy
    assert "QDRANT_API_KEY=prod-qdrant-api-key:latest" in deploy


def test_api_runner_gets_secret_access_then_the_job_invoker_role_after_deploy():
    steps = _deploy_api_steps()
    by_name = {step_name(step): step for step in steps}
    ensure = by_name["Ensure the api service account exists"]
    assert "gcloud iam service-accounts create api-runner" in ensure
    for secret in (
        "prod-supabase-service-role",
        "prod-supabase-access-token",
        "prod-model-api-keys",
        "prod-eval-key",
        "prod-qdrant-api-key",
    ):
        assert secret in ensure, secret
    assert "roles/secretmanager.secretAccessor" in ensure

    grant = by_name["Grant the api service account run.invoker on the ingest job"]
    assert "roles/run.invoker" in grant and "api-runner@" in grant
    names = [step_name(step) for step in steps]
    assert names.index("Deploy ingest job") < names.index(
        "Grant the api service account run.invoker on the ingest job"
    )


def test_authentication_is_gated_by_the_secret_check_output():
    auth = {step_name(step): step for step in _deploy_api_steps()}[
        "Authenticate to Google Cloud"
    ]
    assert "steps.secrets.outputs.present == 'true'" in auth


def test_deploy_api_project_and_repository_are_configurable():
    deploy_api = "\n".join(job_sections(workflow_text())["deploy-api"])
    assert "${{ vars.GCP_PROJECT || 'rag-project3' }}" in deploy_api
    assert "${{ vars.ARTIFACT_REPO || 'rag-images' }}" in deploy_api


def test_deploy_web_asserts_the_sha_with_the_team_scope():
    deploy_web = "\n".join(job_sections(workflow_text())["deploy-web"])
    assert "?teamId=$VERCEL_ORG_ID" in deploy_web


def test_integration_job_migrates_dev_before_testing_with_step_scoped_secrets():
    lines = job_sections(workflow_text())["integration"]
    steps = job_steps(lines)
    names = [step_name(step) for step in steps]
    migrate = names.index("Migrate dev database")
    tests = names.index("Dev integration tests")
    assert migrate < tests
    assert "secrets." not in job_header(lines), "integration: job-wide secret"
    header = job_header(lines)
    assert "group: integration-dev" in header and "cancel-in-progress: false" in header
    assert "scripts/migrate.py --dir api/db/migrations" in steps[migrate]
    assert "DATABASE_URL: ${{ secrets.DEV_DATABASE_URL }}" in steps[migrate]
    assert "pytest -v -o faulthandler_timeout=120 api/integration_tests" in steps[tests]
    assert 'PGCONNECT_TIMEOUT: "20"' in steps[tests]
    for secret in (
        "DEV_DATABASE_URL",
        "SUPABASE_DEV_URL",
        "SUPABASE_DEV_ANON_KEY",
        "SUPABASE_DEV_SERVICE_ROLE_KEY",
        "DEV_QDRANT_URL",
        "DEV_QDRANT_API_KEY",
    ):
        assert f"{secret}: ${{{{ secrets.{secret} }}}}" in steps[tests], secret
    install = steps[names.index("Install api dependencies")]
    assert "nick-fields/retry@v4" in install and "uv sync --locked --project api" in install


def test_integration_job_never_skips_or_continues_on_error():
    text = "\n".join(job_sections(workflow_text())["integration"])
    assert "continue-on-error" not in text
    assert "if: secrets" not in text and "SKIP" not in text
    assert not re.search(r"^\s+if:", text, re.MULTILINE)


def test_service_role_scan_runs_after_the_web_build_and_the_prebuilt_output():
    sections = job_sections(workflow_text())
    unit = job_steps(sections["unit"])
    names = [step_name(step) for step in unit]
    assert names.index("Web build") < names.index("Service-role isolation check")
    scan = unit[names.index("Service-role isolation check")]
    assert "python scripts/check_service_role.py --build web/.next --source web" in scan

    deploy = job_steps(sections["deploy-web"])
    names = [step_name(step) for step in deploy]
    assert names.index("Build prebuilt output") < names.index("Service-role isolation check")
    assert names.index("Service-role isolation check") < names.index("Deploy prebuilt to production")
    step = deploy[names.index("Service-role isolation check")]
    assert (
        "scripts/check_service_role.py --build .vercel/output --env-file .vercel/.env.production.local"
        in step
    )


def test_index_sync_job_rebuilds_then_requires_a_clean_sync_and_never_skips():
    lines = job_sections(workflow_text())["index-sync"]
    text = "\n".join(lines)
    assert "SKIP" not in text and "continue-on-error" not in text
    assert not re.search(r"^\s+if:", text, re.MULTILINE)
    assert "pgvector/pgvector:0.8.7-pg16" in text and "qdrant/qdrant:v1.19.2" in text
    assert 'python-version: "3.12"' in text and "APP_ENV: test" in text
    steps = job_steps(lines)

    def position(fragment: str) -> int:
        return next(i for i, step in enumerate(steps) if fragment in step)

    ready, migrate = position("/readyz"), position("scripts/migrate.py")
    seed, rebuild, check = position("testing.index_fixture seed"), position("scripts/rebuild_index.py"), position("scripts/sync_check.py")
    assert ready < rebuild and migrate < seed < rebuild < check
    assert "--version test" in steps[rebuild] and "--version test" in steps[check]
    assert "secrets." not in text, "index-sync needs no secrets"
