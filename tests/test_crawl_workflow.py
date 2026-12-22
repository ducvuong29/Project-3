"""Guard for ``.github/workflows/crawl.yml`` (nightly crawler, spec decision 7).

Stdlib text assertions, like ``test_ci_workflow.py`` (the root suite runs without PyYAML).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CRAWL = ROOT / ".github" / "workflows" / "crawl.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"


def crawl_text() -> str:
    return CRAWL.read_text(encoding="utf-8")


def run_blocks(text: str) -> list[str]:
    """Bodies of every ``run:`` entry (block scalars and one-liners)."""
    blocks: list[str] = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)run:\s*(.*)$", line)
        if not match:
            continue
        indent, rest = len(match.group(1)), match.group(2)
        if rest.strip() not in ("|", ">", "|-", ">-"):
            blocks.append(rest)
            continue
        body: list[str] = []
        for sub in lines[index + 1 :]:
            if sub.strip() and len(sub) - len(sub.lstrip()) <= indent:
                break
            body.append(sub)
        blocks.append("\n".join(body))
    return blocks


def uses(text: str) -> set[str]:
    return set(re.findall(r"^\s*(?:- )?uses:\s*(\S+)", text, re.MULTILINE))


def test_name_and_triggers():
    text = crawl_text()
    assert text.startswith("name: Crawl phapluat.gov.vn\n")
    assert re.search(r"^on:\n  schedule:\n(?:    #.*\n)*    - cron: \"0 19 \* \* \*\"", text, re.MULTILINE)
    assert re.search(r"^  workflow_dispatch:\n    inputs:", text, re.MULTILINE)
    for name in ("max_new", "max_fetch", "lookback_days", "ids"):
        assert re.search(rf"^      {name}:\n", text, re.MULTILINE), name
    assert not re.search(r"^  (push|pull_request):", text, re.MULTILINE)


def test_single_job_with_timeout_serialized_and_least_privilege():
    text = crawl_text()
    assert re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", text.split("\njobs:\n", 1)[1], re.MULTILINE).__len__() >= 1
    jobs = re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", text.split("\njobs:\n", 1)[1], re.MULTILINE)
    assert len(jobs) == 1, jobs
    assert "    runs-on: ${{ vars.CRAWL_RUNNER || 'ubuntu-latest' }}" in text
    assert "    timeout-minutes: 30" in text
    assert re.search(r"concurrency:\n      group: crawl\n      cancel-in-progress: false", text)
    assert re.search(r"^permissions:\n  contents: read\n", text, re.MULTILINE)


def test_actions_are_pinned_consistently_with_ci():
    ci_uses = uses(CI.read_text(encoding="utf-8"))
    crawl_uses = uses(crawl_text())
    assert {"actions/checkout@v7", "astral-sh/setup-uv@v10.3.2", "nick-fields/retry@v4"} <= crawl_uses
    assert crawl_uses <= ci_uses, crawl_uses - ci_uses
    assert 'python-version: "3.12"' in crawl_text()


def test_dependencies_are_installed_locked_under_retry():
    text = crawl_text()
    step = text.split("Install api dependencies", 1)[1].split("\n      - name:", 1)[0]
    assert "nick-fields/retry@v4" in step and "max_attempts: 2" in step
    assert "command: uv sync --locked --project api" in step
    for line in text.splitlines():
        if re.search(r"\buv (sync|run)\b", line):
            assert "--locked" in line, line


def test_secrets_are_mapped_to_the_crawler_environment():
    text = crawl_text()
    for name, secret in (
        ("DATABASE_URL", "DEV_DATABASE_URL"),
        ("SUPABASE_URL", "SUPABASE_DEV_URL"),
        ("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_DEV_SERVICE_ROLE_KEY"),
    ):
        assert f"{name}: ${{{{ secrets.{secret} }}}}" in text, name
    assert 'PYTHONUTF8: "1"' in text
    header = text.split("\njobs:\n", 1)[1].split("    steps:", 1)[0]
    assert "secrets." not in header, "secrets must be step-scoped"


def test_missing_secrets_fail_clearly():
    text = crawl_text()
    assert "continue-on-error" not in text
    assert "SKIP" not in text, "a crawler without secrets is useless: fail, do not skip"
    assert "::error::" in text and "exit 2" in text


def test_dispatch_inputs_never_reach_a_run_script_directly():
    text = crawl_text()
    for body in run_blocks(text):
        assert "${{ inputs" not in body and "${{inputs" not in body, body
        assert "github.event.inputs" not in body, body
    # inputs enter only through env, then are validated in bash
    for name in ("MAX_NEW", "MAX_FETCH", "LOOKBACK_DAYS", "IDS"):
        assert re.search(rf"{name}: \${{{{ inputs\.\w+ }}}}", text), name
    assert "^[0-9]+$" in text, "numeric inputs must be validated"
    assert "--dry-run" not in text.split("workflow_dispatch:", 1)[0]


def test_summary_is_written_to_step_summary_and_crawler_exit_code_propagates():
    text = crawl_text()
    assert "scripts/crawl.py" in text
    assert "$GITHUB_STEP_SUMMARY" in text
    assert "pipefail" in text or "status=$?" in text or "rc=$?" in text


def test_runner_is_configurable_and_the_nightly_cron_waits_for_one():
    """phapluat.gov.vn answers 403 to GitHub-hosted runners (datacenter IPs): until the owner sets
    CRAWL_RUNNER (a self-hosted runner in Vietnam) the schedule must do nothing, not fail."""
    header = crawl_text().split("\njobs:\n", 1)[1].split("    steps:", 1)[0]
    assert "    if: github.event_name != 'schedule' || vars.CRAWL_RUNNER != ''" in header
    assert "403" in header, "explain the IP block next to the runner choice"
