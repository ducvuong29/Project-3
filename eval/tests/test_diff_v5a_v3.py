"""HTTP-only paired comparison with sanitized ID-only artifacts."""
import json
from pathlib import Path

import httpx
import pytest

from ask_client import parse_sse_text, stream_ask
import diff_v5a_v3 as diff
import week4_checkpoint as week4


def fixture(tmp_path):
    source = tmp_path / "dev.json"
    source.write_text(json.dumps([{"id": "q1", "split": "dev", "question": "private question"}]), encoding="utf-8")
    path = tmp_path / "dev20.json"
    path.write_text(json.dumps({"ids": ["q1"], "source": {
        "path": str(source), "git_blob_sha1": week4.git_blob_sha1(source)}}), encoding="utf-8")
    return path


def response(rung, *, changed=False, unchecked=False, git_commit=None):
    path = Path(__file__).parent / "fixtures" / "full_answer.sse"
    frames = parse_sse_text(path.read_text(encoding="utf-8"))
    frames[0].update(rung=rung, observe_only=rung == "V5a")
    if git_commit is not None:
        frames[0]["git_commit"] = git_commit
    claim = next(f for f in frames if f["type"] == "claim")
    claim["text"] = "draft B" if changed else "draft A"
    claim["verdict"] = "unchecked" if rung == "V3" or unchecked else "unsupported"
    for citation in claim["citations"]:
        citation["source"] = "generator" if rung == "V3" else "checker"
    return "".join(f"event: {frame['type']}\ndata: {json.dumps(frame)}\n\n" for frame in frames)


@pytest.mark.parametrize("changed,unchecked,expected", [(False, False, "matched"),
    (True, False, "draft_nondeterminism"), (False, True, "checker_failure")])
def test_mock_stream_pair_compares_only_matched_drafts(tmp_path, changed, unchecked, expected):
    seen = []
    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        assert request.url.path == "/v1/ask"
        return httpx.Response(200, text=response(body["rung"],
            changed=changed and body["rung"] == "V5a", unchecked=unchecked))
    with httpx.Client(base_url="http://ask.test", transport=httpx.MockTransport(handler)) as client:
        report = diff.run_diff(fixture_path=fixture(tmp_path), date="2026-11-08", base_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="test", eval_key="test"))
    assert [b["rung"] for b in seen] == ["V3", "V5a"]
    assert all(b["stage_cache"] is False for b in seen)
    row = report["items"][0]
    assert row["outcome"] == expected
    assert len(row["matched_claims"]) == (0 if changed else 1)
    serialized = json.dumps(report)
    assert all(text not in serialized for text in ("draft A", "draft B", "private question"))


def test_http_error_diagnostics_discard_untrusted_error_content(tmp_path):
    with httpx.Client(base_url="http://ask.test", transport=httpx.MockTransport(
            lambda request: httpx.Response(500, text="private question"))) as client:
        report = diff.run_diff(fixture_path=fixture(tmp_path), date="2026-11-08", base_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="test", eval_key="test"))
    assert report["items"][0]["outcome"] == "request_failure"
    assert "private question" not in json.dumps(report)


@pytest.mark.parametrize("change", ["hash", "split", "path"])
def test_loader_verifies_source_before_loading_and_rejects_test(tmp_path, change):
    path = fixture(tmp_path)
    data = json.loads(path.read_text())
    if change == "hash":
        data["source"]["git_blob_sha1"] = "0" * 40
    elif change == "path":
        data["source"]["path"] = str(tmp_path / "test.json")
    else:
        source = tmp_path / "dev.json"
        source.write_text(json.dumps([{"id": "q1", "split": "test", "question": "private"}]))
        data["source"]["git_blob_sha1"] = week4.git_blob_sha1(source)
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        diff.load_items(path)


def test_committed_dev20_hash_verifies_without_network():
    fixture_data, items = diff.load_items(week4.FIXTURES / "dev20.json")
    assert len(items) == 20 and [row["id"] for row in items] == fixture_data["ids"]


def test_cli_missing_credentials_is_sanitized(capsys):
    assert diff.main([], environ={}) == 2
    assert "invalid input" in capsys.readouterr().err


@pytest.mark.parametrize("base_url", ["http://user:password@ask.test", "http://ask.test?key=secret", "http://ask.test#secret"])
def test_sensitive_base_url_rejected_before_any_http(tmp_path, base_url):
    def unexpected_call(body):
        pytest.fail("must validate URL before HTTP")
    with pytest.raises(ValueError):
        diff.run_diff(call=unexpected_call, fixture_path=fixture(tmp_path), date="2026-11-08", base_url=base_url)


def test_draft_nondeterminism_does_not_hide_matched_checker_failure():
    def outcome(rung):
        frames = parse_sse_text(response(rung, unchecked=rung == "V5a"))
        claim = next(row for row in frames if row["type"] == "claim")
        extra = {**claim, "claim_id": "c2", "text": rung + " different"}
        frames.insert(-1, extra)
        for seq, row in enumerate(frames, start=1):
            row["seq"] = seq
        text = "".join(f"event: {row['type']}\ndata: {json.dumps(row)}\n\n" for row in frames)
        with httpx.Client(base_url="http://ask.test", transport=httpx.MockTransport(
                lambda request: httpx.Response(200, text=text))) as client:
            return stream_ask(client, {}, jwt="test", eval_key="test")
    row = diff.compare_outcomes(outcome("V3"), outcome("V5a"))
    assert row["outcome"] == "checker_failure"
    assert row["draft_nondeterminism"] and row["checker_failure"]
    assert len(row["matched_claims"]) == 1


def test_revision_mismatch_is_incomparable_and_cli_fails(tmp_path, monkeypatch):
    fixture_path = fixture(tmp_path)
    original = diff.load_items
    monkeypatch.setattr(diff, "load_items", lambda _: original(fixture_path))
    monkeypatch.setattr(week4, "RUNS", tmp_path)
    def handler(request):
        rung = json.loads(request.content)["rung"]
        return httpx.Response(200, text=response(rung, git_commit="a" * 40 if rung == "V3" else "b" * 40))
    def client_factory(base_url):
        return httpx.Client(base_url=base_url, transport=httpx.MockTransport(handler))
    assert diff.main(["--date", "2026-11-08"], environ={"EVAL_JWT": "test", "EVAL_KEY": "test"},
                     client_factory=client_factory) == 4
    artifact = json.loads((tmp_path / "v5a-v3-diff-2026-11-08.json").read_text())
    row = artifact["items"][0]
    assert row["outcome"] == "incomparable" and row["reason"] == "revision_mismatch"
    assert row["metadata"]["V3"]["git_commit"] != row["metadata"]["V5a"]["git_commit"]


@pytest.mark.parametrize("kind,status,code", [("auth", 401, "http_error"),
    ("malformed", 200, "invalid_stream"), ("transport", None, "transport_failure")])
def test_request_failure_preserves_status_without_raw_diagnostics(tmp_path, kind, status, code):
    def handler(request):
        if kind == "transport":
            raise httpx.ConnectError("private diagnostic secret", request=request)
        return httpx.Response(status, text="private diagnostic secret")
    with httpx.Client(base_url="http://ask.test", transport=httpx.MockTransport(handler)) as client:
        report = diff.run_diff(fixture_path=fixture(tmp_path), date="2026-11-08", base_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="test", eval_key="test"))
    row = report["items"][0]
    assert row["http_status"] == {"V3": status, "V5a": status}
    assert row["failures"] == {"V3": code, "V5a": code}
    assert "private diagnostic secret" not in json.dumps(report)


def test_cli_refuses_existing_destination_before_http(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(week4, "RUNS", tmp_path)
    destination = tmp_path / "v5a-v3-diff-2026-11-08.json"
    destination.write_text("existing report")
    def client_factory(base_url):
        pytest.fail("existing report must fail before client creation")
    assert diff.main(["--date", "2026-11-08"], environ={"EVAL_JWT": "test", "EVAL_KEY": "test"},
                     client_factory=client_factory) == 2
    assert destination.read_text() == "existing report"
    assert capsys.readouterr().err == "diff_v5a_v3: report already exists\n"
