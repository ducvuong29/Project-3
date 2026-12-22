"""scripts/crawl.py: argument and variable handling, exit codes, summary output."""

from __future__ import annotations

import importlib.util
import json
from contextlib import nullcontext
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "crawl.py"
spec = importlib.util.spec_from_file_location("crawl_script", SCRIPT)
crawl_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crawl_script)

FULL = {"DATABASE_URL": "postgresql://x", "SUPABASE_URL": "http://s", "SUPABASE_SERVICE_ROLE_KEY": "k"}


def test_missing_database_url_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert crawl_script.main([], {}) == 2
    assert "DATABASE_URL" in capsys.readouterr().err


def test_missing_storage_variables_exit_2_unless_dry_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert crawl_script.main([], {"DATABASE_URL": "x"}) == 2
    assert "SUPABASE_URL" in capsys.readouterr().err


def test_negative_caps_exit_2() -> None:
    assert crawl_script.main(["--max-new", "-1"], FULL) == 2


def test_summary_is_printed_and_args_are_forwarded(monkeypatch, capsys) -> None:
    seen = {}

    def fake_run(**kwargs):
        seen.update(kwargs)
        return {"new_candidates": 1, "dry_run": kwargs["dry_run"]}

    monkeypatch.setattr(crawl_script, "run_crawl", fake_run)
    code = crawl_script.main(
        ["--ids", "1", "2", "--max-new", "3", "--dry-run"],
        {"DATABASE_URL": "postgresql://x"},
        open_db=lambda dsn: nullcontext(object()),
        make_client=lambda config: nullcontext(object()),
    )
    assert code == 0
    assert json.loads(capsys.readouterr().out) == {"dry_run": True, "new_candidates": 1}
    assert seen["ids"] == ["1", "2"] and seen["max_new"] == 3 and seen["dry_run"] is True
    assert seen["max_fetch"] is None  # falls back to crawl.yaml inside run_crawl


def test_database_failure_exits_4_without_leaking_details(capsys) -> None:
    import psycopg

    def broken(dsn):
        raise psycopg.OperationalError("password authentication failed for user hunter2")

    code = crawl_script.main(["--dry-run"], {"DATABASE_URL": "postgresql://x"}, open_db=broken)
    assert code == 4
    err = capsys.readouterr().err
    assert "OperationalError" in err and "hunter2" not in err


@pytest.mark.parametrize(
    "summary,code",
    [
        ({"fetched": 4, "new_candidates": 1, "fetch_failures": 1, "errors": 1}, 0),
        ({"fetched": 0, "new_candidates": 0}, 0),  # nothing new is not a failure
        ({"fetched": 3, "fetch_failures": 3, "errors": 0}, 5),
        ({"fetched": 3, "fetch_failures": 1, "errors": 2}, 5),
        ({"fetched": 0, "sitemap_failed": 1}, 5),
    ],
)
def test_a_night_where_nothing_could_be_read_exits_5_but_still_prints_the_summary(
    monkeypatch, capsys, summary, code
) -> None:
    monkeypatch.setattr(crawl_script, "run_crawl", lambda **kwargs: summary)
    result = crawl_script.main(
        ["--dry-run"], {"DATABASE_URL": "postgresql://x"},
        open_db=lambda dsn: nullcontext(object()), make_client=lambda config: nullcontext(object()),
    )
    assert result == code
    assert json.loads(capsys.readouterr().out) == summary
