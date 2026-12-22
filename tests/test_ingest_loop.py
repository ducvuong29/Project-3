"""scripts/ingest_loop.py: loop control with fakes (no database, network or sleeping)."""

from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("ingest_loop", ROOT / "scripts" / "ingest_loop.py")
assert _spec is not None and _spec.loader is not None
loop = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = loop
_spec.loader.exec_module(loop)


class Harness:
    def __init__(self, queue: list, codes: list[int] | None = None, stop_after_sleeps: int = 1):
        self.queue = list(queue)
        self.codes = list(codes or [])
        self.sleeps: list[float] = []
        self.logs: list[str] = []
        self.runs = 0
        self.stop_after = stop_after_sleeps

    def peek(self):
        if self.queue and isinstance(self.queue[0], Exception):
            raise self.queue.pop(0)
        return self.queue.pop(0) if self.queue else None

    def run_once(self) -> int:
        self.runs += 1
        return self.codes.pop(0) if self.codes else 0

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)

    def stopped(self) -> bool:
        return len(self.sleeps) >= self.stop_after

    def go(self, interval: float = 30.0) -> None:
        loop.run_loop(
            interval,
            self.peek,
            self.run_once,
            should_stop=self.stopped,
            sleep=self.sleep,
            log=self.logs.append,
        )


def test_runs_one_worker_call_per_queued_job_then_sleeps() -> None:
    a, b = uuid.uuid4(), uuid.uuid4()
    h = Harness([a, b])
    h.go()
    assert h.runs == 2
    assert h.logs == [f"ingest-loop: job {a} exit=0", f"ingest-loop: job {b} exit=0"]
    assert h.sleeps == [30.0]


def test_empty_queue_only_sleeps() -> None:
    h = Harness([])
    h.go(5.0)
    assert h.runs == 0 and h.logs == [] and h.sleeps == [5.0]


def test_failed_job_is_logged_and_waits_instead_of_spinning() -> None:
    a = uuid.uuid4()
    h = Harness([a, a], codes=[1])
    h.go()
    assert h.runs == 1
    assert h.logs == [f"ingest-loop: job {a} exit=1"]
    assert h.sleeps == [30.0]


def test_queue_check_error_is_logged_without_message_and_loop_survives() -> None:
    h = Harness([RuntimeError("postgres://user:secret@host/db")])
    h.go()
    assert h.logs == ["ingest-loop: queue check failed: RuntimeError"]
    assert "secret" not in "".join(h.logs)
    assert h.sleeps == [30.0]


def test_stop_requested_before_start_runs_nothing() -> None:
    h = Harness([uuid.uuid4()], stop_after_sleeps=0)
    h.go()
    assert h.runs == 0 and h.sleeps == []


def test_main_missing_variable_exits_2_naming_only_the_variable(capsys) -> None:
    def build(source):
        raise ValueError("QDRANT_URL is not set")

    assert loop.main([], {"DATABASE_URL": "postgres://u:pw@h/d"}, build_deps=build) == 2
    err = capsys.readouterr().err
    assert "QDRANT_URL is not set" in err and "pw" not in err


def test_main_rejects_non_positive_interval() -> None:
    assert loop.main(["--interval", "0"], {}) == 2


def test_main_runs_loop_with_injected_deps_and_stops(capsys) -> None:
    a = uuid.uuid4()
    h = Harness([a])
    code = loop.main(
        ["--interval", "3"],
        {"DATABASE_URL": "x"},
        build_deps=lambda source: object(),
        peek=h.peek,
        run_once=h.run_once,
        should_stop=h.stopped,
        sleep=h.sleep,
    )
    assert code == 0 and h.runs == 1
    out = capsys.readouterr().out
    assert "started, interval=3s" in out and f"job {a} exit=0" in out and "stopped" in out


def test_main_non_value_errors_print_only_the_exception_type(capsys) -> None:
    def build(source):
        raise RuntimeError("could not connect to postgres://user:hunter2@db/app")

    assert loop.main([], {"DATABASE_URL": "x"}, build_deps=build) == 2
    err = capsys.readouterr().err
    assert "RuntimeError" in err and "hunter2" not in err and "postgres" not in err


def test_main_stops_through_an_event_when_signalled(monkeypatch) -> None:
    handlers: dict = {}
    monkeypatch.setattr(loop.signal, "signal", lambda signum, fn: handlers.setdefault(signum, fn))
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        handlers[loop.signal.SIGINT](loop.signal.SIGINT, None)  # Ctrl+C during the wait

    code = loop.main(["--interval", "30"], {"DATABASE_URL": "x"}, build_deps=lambda s: object(),
                     peek=lambda: None, run_once=lambda: 0, sleep=sleep)
    assert code == 0 and sleeps == [1.0]  # one slice, then the event ends the loop
