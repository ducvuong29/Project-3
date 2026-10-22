"""wake_services behavior (matrix: mock 200s, partial FAIL incl. timeout, env file).

Stdlib-only; loads ``scripts/wake_services.py`` by path. Network fixtures bind
to ephemeral localhost ports so the suite never touches a real service.
"""

from __future__ import annotations

import contextlib
import importlib.util
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "wake_services.py"

_spec = importlib.util.spec_from_file_location("wake_services", SCRIPT)
assert _spec is not None and _spec.loader is not None
wake = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = wake
_spec.loader.exec_module(wake)


class _OkHandler(BaseHTTPRequestHandler):
    requests: list[tuple[str, dict[str, str]]] = []

    def do_GET(self):  # noqa: N802 - http.server naming
        _OkHandler.requests.append((self.path, dict(self.headers)))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def _serving(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@contextlib.contextmanager
def ok_server():
    _OkHandler.requests = []
    with _serving(_OkHandler) as base:
        yield base


@contextlib.contextmanager
def status_server(code: int):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - http.server naming
            self.send_response(code)
            self.end_headers()

        def log_message(self, *args):
            pass

    with _serving(Handler) as base:
        yield base


@contextlib.contextmanager
def hanging_server():
    """Accepts connections but never answers, so the client times out."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    try:
        yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    finally:
        sock.close()


def _env(base: str) -> dict[str, str]:
    return {
        "SUPABASE_URL": base,
        "SUPABASE_ANON_KEY": "anon",
        "QDRANT_URL": base,
        "QDRANT_API_KEY": "key",
        "API_URL": base,
    }


def test_all_dependencies_ok_report_one_line_each(capsys):
    with ok_server() as base:
        assert wake.run(_env(base), timeout=2) == 0
    assert capsys.readouterr().out.splitlines() == ["OK supabase", "OK qdrant", "OK api"]


def test_hung_dependency_times_out_but_the_others_are_still_checked(capsys):
    with ok_server() as ok_base, hanging_server() as hang_base:
        env = _env(ok_base)
        env["QDRANT_URL"] = hang_base
        started = time.monotonic()
        assert wake.run(env, timeout=0.3) == 1
        elapsed = time.monotonic() - started

    assert capsys.readouterr().out.splitlines() == [
        "OK supabase",
        "FAIL qdrant: timeout",
        "OK api",
    ]
    assert elapsed < 5.0


def test_missing_url_is_a_fail_with_reason(capsys):
    closed = {"QDRANT_URL": "http://127.0.0.1:1", "API_URL": "http://127.0.0.1:1"}
    assert wake.run(closed, timeout=1) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "FAIL supabase: URL not set"
    assert lines[1].startswith("FAIL qdrant: ")
    assert lines[2].startswith("FAIL api: ")


def test_env_file_supplies_urls(tmp_path, monkeypatch, capsys):
    with ok_server() as base:
        env_file = tmp_path / "wake.env"
        env_file.write_text(
            "\n".join(
                [
                    "# local demo readiness",
                    f'SUPABASE_DEV_URL="{base}"',
                    "SUPABASE_DEV_ANON_KEY='anon'",
                    f"QDRANT_URL={base}",
                    "QDRANT_API_KEY=key",
                    f"API_URL={base}",
                ]
            ),
            encoding="utf-8",
        )
        for name in (
            "SUPABASE_URL",
            "SUPABASE_ANON_KEY",
            "SUPABASE_DEV_URL",
            "SUPABASE_DEV_ANON_KEY",
            "QDRANT_URL",
            "QDRANT_API_KEY",
            "API_URL",
            "API_BASE_URL",
        ):
            monkeypatch.delenv(name, raising=False)
        assert wake.main(["--env-file", str(env_file)]) == 0

    assert capsys.readouterr().out.splitlines() == ["OK supabase", "OK qdrant", "OK api"]


def test_process_environment_wins_over_env_file(tmp_path, monkeypatch, capsys):
    with ok_server() as base:
        env_file = tmp_path / "wake.env"
        env_file.write_text(
            "\n".join(
                [
                    "SUPABASE_DEV_URL=http://127.0.0.1:1",
                    "SUPABASE_DEV_ANON_KEY=anon",
                    "QDRANT_URL=http://127.0.0.1:1",
                    "QDRANT_API_KEY=key",
                    "API_URL=http://127.0.0.1:1",
                ]
            ),
            encoding="utf-8",
        )
        for name in (
            "SUPABASE_URL",
            "SUPABASE_ANON_KEY",
            "SUPABASE_DEV_URL",
            "SUPABASE_DEV_ANON_KEY",
            "QDRANT_URL",
            "QDRANT_API_KEY",
            "API_BASE_URL",
        ):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setenv("API_URL", base)
        assert wake.main(["--env-file", str(env_file)]) == 1

    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("FAIL supabase: ")
    assert lines[1].startswith("FAIL qdrant: ")
    assert lines[2] == "OK api"


def test_auth_and_health_requests_use_the_expected_paths_and_headers():
    with ok_server() as base:
        assert wake.run(_env(base), timeout=2) == 0
        recorded = [
            (path, {key.lower(): value for key, value in headers.items()})
            for path, headers in _OkHandler.requests
        ]

    assert [path for path, _ in recorded] == ["/auth/v1/health", "/collections", "/healthz"]
    assert recorded[0][1]["apikey"] == "anon"
    assert recorded[1][1]["api-key"] == "key"
    assert not {"apikey", "api-key", "authorization"} & recorded[2][1].keys()


def test_http_error_status_is_a_fail_with_the_status(capsys):
    with ok_server() as ok_base, status_server(503) as bad_base:
        env = _env(ok_base)
        env["API_URL"] = bad_base
        assert wake.run(env, timeout=2) == 1

    assert capsys.readouterr().out.splitlines() == [
        "OK supabase",
        "OK qdrant",
        "FAIL api: HTTP 503",
    ]


def test_malformed_url_is_a_fail_not_a_crash():
    assert wake.ping(wake.Dependency("api", "not-a-url")).startswith("FAIL api: ")


def test_missing_env_file_is_reported(tmp_path, capsys):
    assert wake.main(["--env-file", str(tmp_path / "absent.env")]) == 1
    assert "FAIL env-file:" in capsys.readouterr().out


def test_env_file_that_is_not_utf8_is_reported(tmp_path, capsys):
    env_file = tmp_path / "bad.env"
    env_file.write_bytes(b"\xff\xfebad")
    assert wake.main(["--env-file", str(env_file)]) == 1
    assert "FAIL env-file:" in capsys.readouterr().out
