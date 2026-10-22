"""The API image records the trigger commit in its revision label and env."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REVISION = "test-revision"
TAG = "rag-api-test:git-commit"


def _docker(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], cwd=cwd, capture_output=True, text=True)


def _docker_available() -> bool:
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _docker_available(), reason="Docker daemon is not available")
def test_image_records_git_commit_label_and_environment():
    build = _docker(
        "build",
        "--build-arg",
        f"GIT_COMMIT={REVISION}",
        "-f",
        "api/Dockerfile",
        "-t",
        TAG,
        ".",
        cwd=ROOT,
    )
    assert build.returncode == 0, build.stderr[-4000:]
    try:
        inspect = _docker("inspect", TAG)
        assert inspect.returncode == 0, inspect.stderr
        config = json.loads(inspect.stdout)[0]["Config"]
        assert config["Labels"]["org.opencontainers.image.revision"] == REVISION
        assert f"GIT_COMMIT={REVISION}" in config["Env"]
    finally:
        _docker("image", "rm", "-f", TAG)
