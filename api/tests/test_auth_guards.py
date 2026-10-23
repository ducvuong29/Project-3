"""Caller matrix for require_user / require_admin, offline (local P-256 keys, no network)."""

from __future__ import annotations

import time
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError, PyJWKSetError

from app.deps.auth import JwtVerifier
from config.settings import load_settings
from testing.probe import build_probe_app

SUPABASE_URL = "https://abc.supabase.co"
ISSUER = f"{SUPABASE_URL}/auth/v1"
KID = "test-kid"
SUB = "11111111-1111-1111-1111-111111111111"

UNAUTHORIZED = {
    "code": "unauthorized",
    "message_vi": "Chưa đăng nhập. Đăng nhập để tiếp tục.",
    "retryable": False,
}
FORBIDDEN = {
    "code": "forbidden",
    "message_vi": "Bạn không có quyền thực hiện việc này.",
    "retryable": False,
}
UNAVAILABLE = {
    "code": "internal",
    "message_vi": "Hệ thống đang gặp sự cố. Thử lại sau.",
    "retryable": True,
}
MISCONFIGURED = {**UNAVAILABLE, "retryable": False}

KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())
PUBLIC_KEY = KEY.public_key()


def _pem(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


class StubKeys:
    """``signing_key_for`` stand-in that counts calls and can raise."""

    def __init__(self, key: Any = None) -> None:
        self.key = key if key is not None else PUBLIC_KEY
        self.calls = 0
        self.raises: Exception | None = None

    def __call__(self, token: str) -> Any:
        self.calls += 1
        if self.raises is not None:
            raise self.raises
        return self.key


def mint(
    *,
    key: ec.EllipticCurvePrivateKey = KEY,
    kid: str | None = KID,
    drop: tuple[str, ...] = (),
    **claims: Any,
) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": SUB,
        "iss": ISSUER,
        "aud": "authenticated",
        "iat": now,
        "exp": now + 600,
        "role": "authenticated",
        "app_metadata": {"user_role": "user"},
        **claims,
    }
    for name in drop:
        payload.pop(name)
    headers = {"kid": kid} if kid is not None else {}
    return jwt.encode(payload, _pem(key), algorithm="ES256", headers=headers)


RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def mint_rs256(**claims: Any) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": SUB, "iss": ISSUER, "aud": "authenticated", "iat": now, "exp": now + 600,
        "app_metadata": {"user_role": "admin"}, **claims,
    }
    return jwt.encode(payload, _pem(RSA_KEY), algorithm="RS256", headers={"kid": KID})


def with_role(role: Any) -> str:
    return mint(app_metadata={"user_role": role})


@pytest.fixture()
def keys() -> StubKeys:
    return StubKeys()


@pytest.fixture()
def client(keys: StubKeys) -> TestClient:
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})
    verifier = JwtVerifier(ISSUER, "authenticated", keys)
    return TestClient(build_probe_app(settings, verifier))


GUARDS = ["/probe/user", "/probe/admin"]


def get(client: TestClient, path: str, token: str | None = None, **headers: str) -> Any:
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return client.get(path, headers=headers)


def assert_401(response: Any) -> None:
    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("path", GUARDS)
class TestRejectedBeforeVerification:
    def test_anonymous(self, client: TestClient, keys: StubKeys, path: str) -> None:
        assert_401(get(client, path))
        assert keys.calls == 0

    def test_anon_key_only(self, client: TestClient, keys: StubKeys, path: str) -> None:
        assert_401(get(client, path, apikey="anon-key"))
        hs256 = jwt.encode({"role": "anon"}, "x" * 32, algorithm="HS256", headers={"kid": KID})
        assert_401(get(client, path, hs256))
        assert keys.calls == 0

    @pytest.mark.parametrize(
        "authorization", ["Bearer", "Bearer ", "Basic x", "Bearer a.b", "token", "Bearer a.b.c"]
    )
    def test_malformed(
        self, client: TestClient, keys: StubKeys, path: str, authorization: str
    ) -> None:
        assert_401(client.get(path, headers={"Authorization": authorization}))
        assert keys.calls == 0

    def test_no_kid(self, client: TestClient, keys: StubKeys, path: str) -> None:
        assert_401(get(client, path, mint(kid=None)))
        assert keys.calls == 0

    def test_hs256_never_fetches_keys(self, client: TestClient, keys: StubKeys, path: str) -> None:
        token = jwt.encode(
            {"sub": "x", "aud": "authenticated"}, "s" * 32, algorithm="HS256", headers={"kid": KID}
        )
        assert_401(get(client, path, token))
        assert keys.calls == 0

    def test_alg_none_never_fetches_keys(
        self, client: TestClient, keys: StubKeys, path: str
    ) -> None:
        token = jwt.encode({"sub": "x"}, None, algorithm="none", headers={"kid": KID})
        assert_401(get(client, path, token))
        assert keys.calls == 0


@pytest.mark.parametrize("path", GUARDS)
class TestInvalidTokens:
    def test_expired(self, client: TestClient, path: str) -> None:
        assert_401(get(client, path, mint(exp=int(time.time()) - 60)))

    def test_bad_signature(self, client: TestClient, path: str) -> None:
        assert_401(get(client, path, mint(key=OTHER_KEY)))

    def test_unknown_kid(self, client: TestClient, keys: StubKeys, path: str) -> None:
        keys.raises = PyJWKClientError("Unable to find a signing key that matches")
        assert_401(get(client, path, mint(kid="rotated")))
        assert keys.calls == 1

    @pytest.mark.parametrize(
        "claim,value", [("iss", "https://evil.example/auth/v1"), ("aud", "other")]
    )
    def test_wrong_claim(self, client: TestClient, path: str, claim: str, value: str) -> None:
        assert_401(get(client, path, mint(**{claim: value})))

    @pytest.mark.parametrize("claim", ["iss", "aud", "sub", "exp", "iat"])
    def test_missing_claim(self, client: TestClient, path: str, claim: str) -> None:
        assert_401(get(client, path, mint(drop=(claim,))))

    def test_empty_sub(self, client: TestClient, path: str) -> None:
        assert_401(get(client, path, mint(sub="")))

    def test_iat_far_ahead(self, client: TestClient, path: str) -> None:
        assert_401(get(client, path, mint(iat=int(time.time()) + 60)))

    def test_anonymous_sign_in(self, client: TestClient, path: str) -> None:
        assert_401(get(client, path, mint(is_anonymous=True)))

    def test_bearer_scheme_is_case_insensitive(self, client: TestClient, path: str) -> None:
        response = client.get(path, headers={"Authorization": f"bEaReR {with_role('admin')}"})
        assert response.status_code == 200


@pytest.mark.parametrize("path", GUARDS)
def test_rs256_token_against_ec_key_is_401(client: TestClient, path: str) -> None:
    assert_401(get(client, path, mint_rs256()))


@pytest.mark.parametrize("path", GUARDS)
def test_rs256_token_with_matching_rsa_key_passes(path: str) -> None:
    keys = StubKeys(RSA_KEY.public_key())
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})
    client = TestClient(build_probe_app(settings, JwtVerifier(ISSUER, "authenticated", keys)))
    assert get(client, path, mint_rs256()).status_code == 200


def test_iat_slightly_ahead_is_tolerated(client: TestClient) -> None:
    token = mint(iat=int(time.time()) + 2)
    assert get(client, "/probe/user", token).status_code == 200
    assert get(client, "/probe/admin", token).status_code == 403


class TestRoles:
    def test_user_role(self, client: TestClient) -> None:
        token = with_role("user")
        response = get(client, "/probe/user", token)
        assert response.status_code == 200
        assert response.json() == {"user_id": SUB, "role": "user"}
        denied = get(client, "/probe/admin", token)
        assert denied.status_code == 403
        assert denied.json() == FORBIDDEN

    @pytest.mark.parametrize(
        "token",
        [
            mint(drop=("app_metadata",)),
            mint(app_metadata={}),
            mint(app_metadata="admin"),
            mint(app_metadata={"user_role": "superuser"}),
            mint(app_metadata={"user_role": ["admin"]}),
            mint(role="admin", drop=("app_metadata",)),
            mint(user_metadata={"user_role": "admin"}, drop=("app_metadata",)),
        ],
    )
    def test_missing_or_unknown_role_is_user(self, client: TestClient, token: str) -> None:
        assert get(client, "/probe/user", token).json()["role"] == "user"
        denied = get(client, "/probe/admin", token)
        assert denied.status_code == 403
        assert denied.json() == FORBIDDEN

    @pytest.mark.parametrize("role", ["editor", "admin"])
    def test_editor_and_admin_pass_both(self, client: TestClient, role: str) -> None:
        token = with_role(role)
        for path in GUARDS:
            response = get(client, path, token)
            assert response.status_code == 200
            assert response.json()["role"] == role


@pytest.mark.parametrize("path", GUARDS)
@pytest.mark.parametrize("error", [PyJWKClientConnectionError("down"), PyJWKSetError("bad set"), ValueError("not json")])
def test_jwks_unavailable_is_retryable_503(
    client: TestClient, keys: StubKeys, path: str, error: Exception
) -> None:
    keys.raises = error
    response = get(client, path, with_role("admin"))
    assert response.status_code == 503
    assert response.json() == UNAVAILABLE
    assert "www-authenticate" not in response.headers


@pytest.mark.parametrize("path", GUARDS)
def test_unset_supabase_url_is_500(path: str) -> None:
    settings = load_settings({"APP_ENV": "test"})
    client = TestClient(build_probe_app(settings))
    response = get(client, path, with_role("admin"))
    assert response.status_code == 500
    assert response.json() == MISCONFIGURED
    assert_401(get(client, path))
    assert client.get("/healthz").status_code == 200
