"""Token provider: password login, refresh near expiry, fallback, 401 retry, no secrets in errors."""

from __future__ import annotations

import argparse
import base64
import json
from types import SimpleNamespace

import httpx
import pytest
from conftest import ENVIRON, FakeServer
from runner import auth, runner
from runner.client import Unauthorized, ask
from runner.errors import RunAborted

NOW = 1_800_000_000.0
ENV = {"EVAL_EMAIL": "eval@example.test", "EVAL_PASSWORD": "pw-secret-fake", "SUPABASE_URL": "http://sb.test",
       "SUPABASE_ANON_KEY": "anon-secret-fake", "EVAL_KEY": "k", "DATABASE_URL": "postgresql://unused"}
SECRETS = ("pw-secret-fake", "anon-secret-fake")


def fake_jwt(exp: float) -> str:
    seg = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return f"h.{seg}.sig-fake"


class FakeAuth:
    """Supabase ``/auth/v1/token`` stand-in; every issued access token lives ``ttl`` seconds."""

    def __init__(self, ttl: float = 3600, refresh_status: int = 200, login_status: int = 200) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.headers: list[httpx.Headers] = []
        self.ttl, self.refresh_status, self.login_status = ttl, refresh_status, login_status
        self.issued = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        grant = request.url.params["grant_type"]
        self.calls.append((grant, json.loads(request.content)))
        self.headers.append(request.headers)
        status = self.login_status if grant == "password" else self.refresh_status
        if status != 200:
            return httpx.Response(status, json={"msg": "pw-secret-fake"})
        self.issued += 1
        return httpx.Response(200, json={"access_token": fake_jwt(NOW + self.ttl) + f".{self.issued}",
                                         "refresh_token": f"refresh-{self.issued}"})

    def grants(self) -> list[str]:
        return [g for g, _ in self.calls]


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> float:
        return self.now


def make(fake: FakeAuth, clock: Clock | None = None) -> auth.SupabaseSession:
    client = httpx.Client(transport=httpx.MockTransport(fake))
    return auth.token_source(ENV, client=client, clock=clock or Clock())


def test_password_login_sends_apikey_and_credentials_once():
    fake = FakeAuth()
    source = make(fake)

    first, second = source.token(), source.token()

    assert first == second and fake.grants() == ["password"]
    assert fake.calls[0][1] == {"email": "eval@example.test", "password": "pw-secret-fake"}
    assert fake.headers[0]["apikey"] == "anon-secret-fake"


def test_fresh_token_is_not_refreshed():
    fake, clock = FakeAuth(), Clock()
    source = make(fake, clock)
    source.token()

    clock.now += 3600 - auth.REFRESH_MARGIN_S - 1

    source.token()
    assert fake.grants() == ["password"]


def test_token_within_five_minutes_of_expiry_is_refreshed():
    fake, clock = FakeAuth(), Clock()
    source = make(fake, clock)
    old = source.token()

    clock.now += 3600 - auth.REFRESH_MARGIN_S + 1
    new = source.token()

    assert fake.grants() == ["password", "refresh_token"] and new != old
    assert fake.calls[1][1] == {"refresh_token": "refresh-1"}


def test_failed_refresh_falls_back_to_password_login():
    fake, clock = FakeAuth(refresh_status=400), Clock()
    source = make(fake, clock)
    source.token()

    clock.now += 3600
    source.token()

    assert fake.grants() == ["password", "refresh_token", "password"]


def test_login_failure_names_only_the_status():
    source = make(FakeAuth(login_status=400))

    with pytest.raises(RunAborted) as exc:
        source.token()

    assert "400" in str(exc.value) and not any(s in str(exc.value) for s in SECRETS)


def test_transport_error_text_has_no_secrets():
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connect to http://sb.test with pw-secret-fake failed")

    source = auth.token_source(ENV, client=httpx.Client(transport=httpx.MockTransport(boom)))

    with pytest.raises(RunAborted) as exc:
        source.token()

    assert not any(s in str(exc.value) for s in SECRETS) and exc.value.__cause__ is None


def test_static_jwt_is_used_when_login_vars_are_absent():
    source = auth.token_source(ENVIRON)

    assert source.token() == "jwt-for-tests" and not source.refreshable


def test_partial_login_set_falls_back_to_static_jwt():
    partial = {**ENVIRON, "EVAL_EMAIL": "e@example.test"}

    assert auth.token_source(partial).token() == "jwt-for-tests"


@pytest.mark.parametrize("environ,ok", [
    ({}, False), ({"EVAL_JWT": "j"}, True), ({k: ENV[k] for k in auth.LOGIN_NAMES}, True),
    ({k: ENV[k] for k in auth.LOGIN_NAMES if k != "EVAL_PASSWORD"}, False),
])
def test_credentials_available_accepts_either_form(environ, ok):
    assert auth.credentials_available(environ) is ok


def test_unreadable_token_counts_as_expired():
    assert auth.token_expiry("not-a-jwt") == 0.0


# --- runner wiring ---------------------------------------------------------------------------


class Flaky(FakeServer):
    """401 on the listed call numbers, otherwise the recorded stream; records bearer tokens."""

    def __init__(self, unauthorized: set[int]) -> None:
        super().__init__()
        self.unauthorized = unauthorized
        self.bearers: list[str] = []

    def __call__(self, request):
        self.bearers.append(request.headers["authorization"])
        if len(self.bearers) in self.unauthorized:
            return httpx.Response(401, json={"code": "expired"})
        return super().__call__(request)


def test_ask_raises_unauthorized_on_401():
    with pytest.raises(Unauthorized):
        ask(Flaky({1}).client(), {"question": "q"}, jwt="j", eval_key="k")


def _run_items(monkeypatch, server, source):
    """Drive ``runner.execute`` with one stub item; record building is stubbed out."""
    monkeypatch.setattr(runner, "build_record", lambda *a, **k: {"meta": {"config_hash": "h"}})
    monkeypatch.setattr(runner, "result_columns", lambda *a, **k: {})
    store = SimpleNamespace(set_config_hash=lambda *a: None, insert_result=lambda *a: None, results=lambda rid: [0])
    item = SimpleNamespace(question_id="q0", body={"question": "q", "stop_after": "retrieve"},
                           history_sent=0, history_missing=0, stop_after="retrieve")
    return runner.execute(SimpleNamespace(items=[item]), "rid", store, server.client(), source, "k")


def test_401_forces_one_refresh_and_retries_the_item(monkeypatch):
    fake, server = FakeAuth(), Flaky({1})

    status, failure = _run_items(monkeypatch, server, make(fake))

    assert (status, failure) == ("completed", None)
    assert fake.grants() == ["password", "refresh_token"] and len(server.bearers) == 2
    assert server.bearers[0] != server.bearers[1]


def test_second_401_fails_the_run_without_looping(monkeypatch):
    fake, server = FakeAuth(), Flaky({1, 2})

    status, failure = _run_items(monkeypatch, server, make(fake))

    assert status == "failed" and "401" in failure
    assert len(server.bearers) == 2 and fake.grants() == ["password", "refresh_token"]


def test_401_with_a_static_jwt_is_not_retried(monkeypatch):
    server = Flaky({1})

    status, failure = _run_items(monkeypatch, server, auth.StaticToken("jwt-for-tests"))

    assert status == "failed" and "401" in failure and len(server.bearers) == 1


def test_run_accepts_login_vars_instead_of_eval_jwt(repo, store, server, tmp_path, monkeypatch):
    monkeypatch.setattr(runner.auth, "token_source", lambda environ: auth.StaticToken("t"))
    args = argparse.Namespace(tier="dev", rung="V3", corpus_version="corpus-v1", retrieval_only=False,
                              sm2_override=False, scope="civil_family", base_url="http://ask.test", stage_cache=False)

    code = runner.run(args, environ=ENV, store=store, client=server.client(),
                      repo_root=repo, runs_dir=tmp_path / "runs")

    assert code == 0


class TimesOut(Flaky):
    """Raises ``ReadTimeout`` on the listed call numbers (1-based), else answers normally."""

    def __init__(self, timeouts: set[int]) -> None:
        super().__init__(set())
        self.timeouts = timeouts

    def __call__(self, request):
        self.bearers.append(request.headers["authorization"])
        if len(self.bearers) in self.timeouts:
            raise httpx.ReadTimeout("slow", request=request)
        return super(Flaky, self).__call__(request)


def test_ask_raises_transient_on_timeout():
    from runner.client import Transient
    with pytest.raises(Transient):
        ask(TimesOut({1}).client(), {"question": "q"}, jwt="j", eval_key="k")


def test_a_timeout_retries_the_item_and_the_run_completes(monkeypatch):
    server = TimesOut({1, 2})

    status, failure = _run_items(monkeypatch, server, auth.StaticToken("jwt-for-tests"))

    assert (status, failure) == ("completed", None) and len(server.bearers) == 3


def test_persistent_timeouts_fail_the_run_after_the_retry_budget(monkeypatch):
    server = TimesOut({1, 2, 3, 4})

    status, failure = _run_items(monkeypatch, server, auth.StaticToken("jwt-for-tests"))

    assert status == "failed" and "ReadTimeout" in failure
    assert len(server.bearers) == runner.TRANSIENT_RETRIES + 1
