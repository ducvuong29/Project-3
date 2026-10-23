"""scripts/check_service_role.py against synthetic trees and env (fake JWTs, arbitrary signature)."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_service_role.py"


def _jwt(role: str) -> str:
    def seg(obj: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

    return f"{seg({'alg': 'HS256', 'typ': 'JWT'})}.{seg({'iss': 'supabase', 'role': role})}.c2ln"


SERVICE_JWT = _jwt("service_role")
ANON_JWT = _jwt("anon")
SB_SECRET = "sb_secret_" + "A1b2C3d4E5f6G7h8"


def _run(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    base = {k: v for k, v in os.environ.items() if not k.startswith("NEXT_PUBLIC_")}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        env={**base, **(env or {})},
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    )


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return tmp_path


def test_service_role_jwt_in_build_fails_and_names_the_file_not_the_value(tmp_path: Path) -> None:
    build = _tree(tmp_path / ".next", {"static/chunks/app.js": f'var k="{SERVICE_JWT}";'})
    result = _run("--build", str(build))
    assert result.returncode == 1
    assert "app.js" in result.stderr and "jwt" in result.stderr
    assert SERVICE_JWT not in result.stdout + result.stderr


def test_sb_secret_in_build_fails(tmp_path: Path) -> None:
    build = _tree(tmp_path / ".next", {"server/page.js": f"x='{SB_SECRET}'"})
    result = _run("--build", str(build))
    assert result.returncode == 1
    assert "page.js" in result.stderr and "sb_secret" in result.stderr
    assert SB_SECRET not in result.stdout + result.stderr


def test_next_public_env_var_with_service_role_jwt_fails(tmp_path: Path) -> None:
    build = _tree(tmp_path / ".next", {"a.js": "ok"})
    result = _run("--build", str(build), env={"NEXT_PUBLIC_X": SERVICE_JWT})
    assert result.returncode == 1
    assert "NEXT_PUBLIC_X" in result.stderr and SERVICE_JWT not in result.stderr


def test_next_public_value_in_env_file_fails(tmp_path: Path) -> None:
    build = _tree(tmp_path / ".next", {"a.js": "ok"})
    env_file = tmp_path / "prod.env"
    env_file.write_text(f'# c\nNEXT_PUBLIC_KEY="{SERVICE_JWT}"\nOTHER=1\n', encoding="utf-8")
    result = _run("--build", str(build), "--env-file", str(env_file))
    assert result.returncode == 1
    assert "NEXT_PUBLIC_KEY" in result.stderr and SERVICE_JWT not in result.stderr


def test_service_role_identifier_in_source_fails(tmp_path: Path) -> None:
    src = _tree(tmp_path / "web", {"lib/supabase.ts": "const k = process.env.SUPABASE_SERVICE_ROLE_KEY"})
    result = _run("--source", str(src))
    assert result.returncode == 1
    assert "supabase.ts" in result.stderr and "identifier" in result.stderr


def test_identifier_is_ignored_in_build_output(tmp_path: Path) -> None:
    build = _tree(tmp_path / ".next", {"a.js": "SERVICE_ROLE_KEY"})
    assert _run("--build", str(build)).returncode == 0


def test_clean_inputs_pass(tmp_path: Path) -> None:
    build = _tree(
        tmp_path / ".next",
        {
            "a.js": f'var anon="{ANON_JWT}";',
            "cache/webpack.pack": SERVICE_JWT,  # .next/cache is not deployed
        },
    )
    src = _tree(tmp_path / "web", {"node_modules/x.js": "SERVICE_ROLE_KEY", "app.ts": "// service-role note"})
    env_file = tmp_path / "prod.env"
    env_file.write_text(f"NEXT_PUBLIC_ANON={ANON_JWT}\nSECRET_KEY={SERVICE_JWT}\n", encoding="utf-8")
    result = _run(
        "--build", str(build), "--source", str(src), "--env-file", str(env_file),
        env={"SERVER_ONLY": SERVICE_JWT},
    )
    assert result.returncode == 0, result.stderr


def test_missing_paths_exit_2(tmp_path: Path) -> None:
    assert _run("--build", str(tmp_path / "nope")).returncode == 2
    assert _run("--source", str(tmp_path / "nope")).returncode == 2
    assert _run("--env-file", str(tmp_path / "nope.env")).returncode == 2


def test_real_web_source_is_clean() -> None:
    result = _run("--source", str(ROOT / "web"))
    assert result.returncode == 0, result.stderr


def test_no_target_arguments_exit_2() -> None:
    assert _run().returncode == 2


def test_tree_with_no_files_exits_2(tmp_path: Path) -> None:
    empty = tmp_path / "out"
    empty.mkdir()
    assert _run("--build", str(empty)).returncode == 2
    assert _run("--source", str(empty)).returncode == 2
