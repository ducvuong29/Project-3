"""demo_snapshot: snapshot layout and cleanup, checksum verify, restore drill (Story 4.7a).

Docker, Storage and the HTTP smoke call are replaced by fakes; the script is loaded by path.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("demo_snapshot", ROOT / "scripts" / "demo_snapshot.py")
snap = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = snap
_spec.loader.exec_module(snap)

MOMENT = datetime(2026, 12, 17, 8, 0, 0, tzinfo=timezone.utc)
LOCAL_DSN = "postgresql://postgres:pw@127.0.0.1:54322/postgres"
ENV = {"DATABASE_URL": "postgresql://u:pw@db.example.com:5432/postgres",
       "SUPABASE_URL": "https://x.example.com", "SUPABASE_SERVICE_ROLE_KEY": "role"}


class FakeStore:
    def __init__(self, files: dict[str, bytes], fail_on: str | None = None):
        self.files, self.fail_on = files, fail_on

    def list(self, prefix):
        return [type("O", (), {"name": name})() for name in self.files]

    def download(self, path):
        if path == self.fail_on:
            raise RuntimeError("storage unavailable")
        return self.files[path]


def fake_dump(source: str, dest: Path) -> None:
    dest.write_text("-- dump\n", encoding="utf-8")


@pytest.fixture
def manifest(tmp_path):
    path = tmp_path / "manifest.csv"
    path.write_text("doc_id,file\n1,a.pdf\n", encoding="utf-8")
    return path


def make_snapshot(tmp_path, manifest, files=None, **kwargs):
    out = tmp_path / "snaps"
    store = FakeStore(files if files is not None else {"documents/a.pdf": b"%PDF-a", "documents/b.pdf": b"%PDF-b"},
                      kwargs.pop("fail_on", None))
    code = snap.take_snapshot(out, ENV, store=store, dump=kwargs.pop("dump", fake_dump), now=lambda: MOMENT,
                              manifest=manifest, git_head=lambda: "abc123")
    return code, out / "2026-12-17"


def test_snapshot_writes_dump_pdfs_manifest_provenance_and_sums(tmp_path, manifest):
    code, target = make_snapshot(tmp_path, manifest)
    assert code == 0
    assert sorted(p.name for p in target.iterdir()) == ["SHA256SUMS", "app_tables.sql", "manifest.csv",
                                                        "pdfs", "snapshot.json"]
    assert sorted(p.name for p in (target / "pdfs").iterdir()) == ["a.pdf", "b.pdf"]
    info = json.loads((target / "snapshot.json").read_text(encoding="utf-8"))
    assert info["created_utc"] == "2026-12-17T08:00:00Z" and info["git_head"] == "abc123"
    assert info["pdf_count"] == 2 and "auth" not in " ".join(info["tables"])
    assert snap.verify_snapshot(target) == []


def test_snapshot_failure_deletes_the_partial_directory(tmp_path, manifest, capsys):
    code, target = make_snapshot(tmp_path, manifest, fail_on="documents/b.pdf")
    assert code == 1
    assert not target.exists()
    assert "snapshot failed" in capsys.readouterr().err


def test_dump_failure_deletes_the_partial_directory(tmp_path, manifest):
    def broken(source, dest):
        dest.write_text("partial")
        raise snap.StepError("pg_dump failed")

    code, target = make_snapshot(tmp_path, manifest, dump=broken)
    assert code == 1 and not target.exists()


def test_snapshot_refuses_an_output_inside_the_repo_and_an_existing_target(tmp_path, manifest):
    assert snap.take_snapshot(ROOT / "reports" / "x", ENV, store=FakeStore({}), dump=fake_dump,
                              now=lambda: MOMENT, manifest=manifest) == 2
    assert make_snapshot(tmp_path, manifest)[0] == 0
    assert make_snapshot(tmp_path, manifest)[0] == 2  # same UTC day: never overwrite


def test_snapshot_without_credentials_is_a_usage_error(tmp_path, manifest):
    assert snap.take_snapshot(tmp_path / "o", {}, store=FakeStore({}), dump=fake_dump, now=lambda: MOMENT,
                              manifest=manifest) == 2


def test_verify_names_the_tampered_file_and_exits_1(tmp_path, manifest, capsys):
    _, target = make_snapshot(tmp_path, manifest)
    (target / "pdfs" / "a.pdf").write_bytes(b"changed")
    assert snap.cmd_verify(target) == 1
    assert "FAIL pdfs/a.pdf: checksum mismatch" in capsys.readouterr().out


def test_verify_reports_a_missing_file_and_a_missing_sums_file(tmp_path, manifest):
    _, target = make_snapshot(tmp_path, manifest)
    (target / "manifest.csv").unlink()
    assert snap.verify_snapshot(target) == ["manifest.csv: missing"]
    (target / "SHA256SUMS").unlink()
    assert snap.verify_snapshot(target) == ["SHA256SUMS missing"]


def test_verify_rejects_a_path_that_escapes_the_snapshot(tmp_path, manifest):
    _, target = make_snapshot(tmp_path, manifest)
    (target / "SHA256SUMS").write_text("0" * 64 + "  ../outside.txt\n", encoding="utf-8")
    assert "../outside.txt: bad path" in snap.verify_snapshot(target)


# --------------------------------------------------------------------------- drill
class Recorder:
    def __init__(self, counts=None, codes=(0, 0), smoke="final"):
        self.calls: list[str] = []
        self.counts = list(counts or [{"documents": 0}, {"documents": 49}])
        self.codes, self.smoke_result = list(codes), smoke

    def row_counts(self):
        return self.counts.pop(0)

    def restore(self, dump):
        self.calls.append("restore")

    def script(self, args, env):
        self.calls.append(" ".join(args))
        return self.codes.pop(0), "boom"

    def smoke(self, env, url, body):
        self.calls.append("smoke")
        assert body["corpus_version"] == "test"
        return self.smoke_result

    def ops(self):
        return snap.Ops(self.row_counts, self.restore, self.script, self.smoke)


def run_drill(tmp_path, manifest, rec, env=None):
    _, target = make_snapshot(tmp_path, manifest)
    smoke_file = tmp_path / "smoke.json"
    smoke_file.write_text(json.dumps([{"id": "q1", "question": "Q?", "question_date": "2025-06-01"}]),
                          encoding="utf-8")
    report = tmp_path / "report.md"
    code = snap.drill(target, {"DATABASE_URL": LOCAL_DSN} if env is None else env, api_url="http://x",
                      report=report, ops=rec.ops(), smoke_file=smoke_file, now=lambda: MOMENT)
    return code, report


def test_drill_runs_every_step_in_order_and_reports_pass(tmp_path, manifest):
    rec = Recorder()
    code, report = run_drill(tmp_path, manifest, rec)
    assert code == 0
    assert rec.calls == ["restore", "scripts/rebuild_index.py --version test",
                         "scripts/sync_check.py --version test", "smoke"]
    text = report.read_text(encoding="utf-8")
    assert "- result: PASS" in text and "- UTC: 2026-12-17T08:00:00Z" in text
    assert "PASS smoke question: terminal event: final" in text


def test_drill_stops_at_the_failing_step_and_names_it(tmp_path, manifest):
    rec = Recorder(codes=(0, 1))
    code, report = run_drill(tmp_path, manifest, rec)
    assert code == 1
    assert "smoke" not in rec.calls
    text = report.read_text(encoding="utf-8")
    assert "FAIL sync_check --version test: StepError: exit 1 (boom)" in text and "- result: FAIL" in text


def test_drill_fails_when_the_smoke_stream_has_no_final_event(tmp_path, manifest):
    code, report = run_drill(tmp_path, manifest, Recorder(smoke="error"))
    assert code == 1 and "FAIL smoke question" in report.read_text(encoding="utf-8")


def test_drill_refuses_a_non_local_database(tmp_path, manifest):
    rec = Recorder()
    code, report = run_drill(tmp_path, manifest, rec, env={"DATABASE_URL": ENV["DATABASE_URL"]})
    assert code == 2 and rec.calls == [] and not report.exists()


def test_drill_refuses_to_restore_over_a_populated_local_db(tmp_path, manifest):
    rec = Recorder(counts=[{"documents": 3}])
    code, report = run_drill(tmp_path, manifest, rec)
    assert code == 1 and rec.calls == []
    assert "already hold rows" in report.read_text(encoding="utf-8")


def test_drill_stops_on_a_tampered_snapshot_before_touching_the_database(tmp_path, manifest):
    _, target = make_snapshot(tmp_path, manifest)
    (target / "app_tables.sql").write_text("tampered", encoding="utf-8")
    rec = Recorder()
    code = snap.drill(target, {"DATABASE_URL": LOCAL_DSN}, api_url="http://x", report=tmp_path / "r.md",
                      ops=rec.ops(), now=lambda: MOMENT)
    assert code == 1 and rec.calls == []


def test_is_local_dsn():
    assert snap.is_local_dsn(LOCAL_DSN) and snap.is_local_dsn("postgresql://u:p@localhost:5432/x")
    assert not snap.is_local_dsn(ENV["DATABASE_URL"]) and not snap.is_local_dsn("")


# --------------------------------------------------------------------------- review follow-ups
def test_snapshot_with_an_empty_bucket_fails_and_leaves_nothing(tmp_path, manifest):
    code, target = make_snapshot(tmp_path, manifest, files={})
    assert code == 1 and not target.exists()


def test_snapshot_keeps_same_basename_objects_from_different_folders(tmp_path, manifest):
    code, target = make_snapshot(tmp_path, manifest, files={"documents/a/x.pdf": b"1", "documents/b/x.pdf": b"2"})
    assert code == 0
    assert (target / "pdfs" / "a" / "x.pdf").read_bytes() == b"1"
    assert (target / "pdfs" / "b" / "x.pdf").read_bytes() == b"2"


def test_ctrl_c_during_snapshot_removes_the_partial_directory(tmp_path, manifest):
    def interrupted(source, dest):
        dest.write_text("partial")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        make_snapshot(tmp_path, manifest, dump=interrupted)
    assert not (tmp_path / "snaps" / "2026-12-17").exists()


def test_verify_flags_unlisted_files_and_unlisted_required_files(tmp_path, manifest):
    _, target = make_snapshot(tmp_path, manifest)
    (target / "pdfs" / "extra.pdf").write_bytes(b"x")
    assert snap.verify_snapshot(target) == ["pdfs/extra.pdf: not listed in SHA256SUMS"]
    (target / "pdfs" / "extra.pdf").unlink()
    sums = (target / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    (target / "SHA256SUMS").write_text("\n".join(line for line in sums if "app_tables.sql" not in line) + "\n",
                                       encoding="utf-8")
    assert "app_tables.sql: not listed in SHA256SUMS" in snap.verify_snapshot(target)


def test_verify_accepts_uppercase_digests_and_reports_unreadable_sums(tmp_path, manifest):
    _, target = make_snapshot(tmp_path, manifest)
    lines = []
    for line in (target / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        lines.append(f"{digest.upper()}  {name}")
    (target / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert snap.verify_snapshot(target) == []
    (target / "SHA256SUMS").write_bytes(b"\xff\xfe\x00bad")
    assert snap.verify_snapshot(target) == ["SHA256SUMS unreadable"]


def test_is_local_dsn_rejects_host_overrides_and_multi_host():
    assert not snap.is_local_dsn("postgresql://u@127.0.0.1/db?host=remote.example.com")
    assert not snap.is_local_dsn("postgresql://u@127.0.0.1,remote.example.com/db")


class _Completed:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def test_local_row_counts_parses_psql_output_and_maps_failure(monkeypatch):
    monkeypatch.setattr(snap.subprocess, "run", lambda *a, **k: _Completed(0, "domains|0\ndocuments|49\n"))
    assert snap.local_row_counts() == {"domains": 0, "documents": 49}
    monkeypatch.setattr(snap.subprocess, "run", lambda *a, **k: _Completed(1))
    with pytest.raises(snap.StepError):
        snap.local_row_counts()


def test_run_script_returns_scrubbed_last_stderr_line_and_maps_os_errors(monkeypatch):
    err = "noise\nconnect failed postgresql://u:pw@h:5432/db password=hunter2\n"
    monkeypatch.setattr(snap.subprocess, "run", lambda *a, **k: _Completed(4, stderr=err))
    code, note = snap.run_script(["scripts/x.py"], {})
    assert code == 4 and "pw@h" not in note and "hunter2" not in note

    def boom(*a, **k):
        raise FileNotFoundError("uv")

    monkeypatch.setattr(snap.subprocess, "run", boom)
    assert snap.run_script(["scripts/x.py"], {}) == (127, "FileNotFoundError")


def test_docker_dump_and_restore_map_failures_to_step_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(snap.subprocess, "run",
                        lambda *a, **k: _Completed(1, stderr=b"pg_dump: postgresql://u:pw@h/db"))
    with pytest.raises(snap.StepError) as dump_err:
        snap.docker_dump("postgresql://u:pw@h/db", tmp_path / "d.sql")
    assert "pw@h" not in str(dump_err.value)
    (tmp_path / "d.sql").write_text("x")
    with pytest.raises(snap.StepError):
        snap.docker_restore(tmp_path / "d.sql")


def test_main_dispatches_subcommands_and_checks_the_snapshot_dir(tmp_path, manifest):
    _, target = make_snapshot(tmp_path, manifest)
    assert snap.main(["verify", str(target)], {}) == 0
    (target / "manifest.csv").write_text("tampered", encoding="utf-8")
    assert snap.main(["verify", str(target)], {}) == 1
    assert snap.main(["drill", str(tmp_path)], {"DATABASE_URL": LOCAL_DSN}) == 2  # no SHA256SUMS here
    assert snap.main(["snapshot", "--out", str(ROOT / "reports" / "x")], dict(ENV)) == 2


def test_main_drill_uses_documented_defaults(tmp_path, manifest, monkeypatch):
    _, target = make_snapshot(tmp_path, manifest)
    seen = {}

    def fake_drill(directory, settings, *, api_url, report, **kw):
        seen.update(api_url=api_url, report=report)
        return 0

    monkeypatch.setattr(snap, "drill", fake_drill)
    assert snap.main(["drill", str(target)], {}) == 0
    assert seen["api_url"] == "http://localhost:8080"
    assert seen["report"].parent == ROOT / "reports" and seen["report"].name.startswith("demo-drill-")
    snap.main(["drill", str(target), "--api-url", "http://x:9/"], {"API_URL": "http://y"})
    assert seen["api_url"] == "http://x:9"
    snap.main(["drill", str(target)], {"API_URL": "http://y"})
    assert seen["api_url"] == "http://y"
