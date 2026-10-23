---
title: 'API Guards, Caller Matrix & Auth Fixtures (1.7a)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 45bc887a10aad3488199041b06356922ad65a5ca
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-1-5a-auth-data-profiles-role-hook.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `api/app/deps/auth.py` is a stub. No route can require a signed-in caller or an editor/admin, so Epic 2 upload/delete and Epic 3 ask routes have no backend access control.

**Approach:** Implement `require_user`/`require_admin` FastAPI dependencies that verify Supabase JWTs asymmetrically via JWKS (PyJWT `PyJWKClient`) and read the role from `app_metadata.user_role`. Failures return `{code, message_vi, retryable}`. Encode the public-route allowlist as a test. Prove the anonymous/user/editor/admin matrix with offline unit tests and against dev with idempotently seeded fixture users whose tokens are minted at test time.

## Decisions

- **Split (owner, 2026-10-23):** 1.7b (deferred-work) covers hook fail-closed `0004`, the RLS matrix, self-escalation, the signup-trigger regression and the service-role web scan. Story key `1-7` stays open until 1.7b ships. 1.7a adds no migration.
- **Header check:** check the unverified header first. `alg` must be `ES256` or `RS256`, so `HS256`/`none` are rejected before any JWKS fetch (dev's JWKS serves one ES256 key, verified 2026-10-23). The header must carry a `kid`.
- **Decode:**
  ```
  jwt.decode(token, key, algorithms=["ES256","RS256"], issuer=f"{SUPABASE_URL}/auth/v1",
             audience="authenticated", leeway=10,
             options={"require": ["exp","iat","sub","iss","aud"]})
  ```
  The 10 s leeway absorbs CI/Supabase clock skew. A token with `is_anonymous: true` is 401, because anonymous sign-in is not a signed-in caller. The top-level `role` claim is never read.
- **JWKS client:** `PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=False, lifespan=300, timeout=3)`. Keep the set cache. Never use `cache_keys=True`: its LRU has no TTL and would pin rotated keys. Guards are sync `def`, so the blocking fetch runs in the threadpool.
- **Exception mapping, caught in this order:**

  | Exception | Result |
  |---|---|
  | `PyJWKClientConnectionError` | 503 |
  | `PyJWKSetError` | 503 |
  | `PyJWKClientError` (unknown kid) | 401 |
  | `jwt.InvalidTokenError` | 401 |

- **Role:** `app_metadata.user_role` when it is one of `user|editor|admin`; a missing or unknown value is `user` (fail-closed). `require_admin` admits `editor` and `admin`. A changed role takes effect at the next token issue/refresh. A demoted editor keeps access until their token expires, which the story AC accepts.
- **Errors:**

  | Code | Status | `message_vi` | `retryable` | Note |
  |---|---|---|---|---|
  | `unauthorized` | 401 | "Chưa đăng nhập. Đăng nhập để tiếp tục." | false | + `WWW-Authenticate: Bearer` |
  | `forbidden` | 403 | "Bạn không có quyền thực hiện việc này." | false | |
  | `internal` | 503 | "Hệ thống đang gặp sự cố. Thử lại sau." | true | JWKS failure |
  | `internal` | 500 | same message | false | `SUPABASE_URL` unset, logged |

- **`SUPABASE_URL`:** dev and test may run without it; the app starts with a warning log, and `/healthz` stays public. `load_settings` raises when `APP_ENV=prod` and the URL is unset, so a prod revision without it fails the smoke and gets no traffic.
- **Public routes:** `/healthz`, `/v1/domains`, `/v1/articles/{chunk_id}` and FastAPI's built-in `/openapi.json`, `/docs`, `/docs/oauth2-redirect`, `/redoc` (the contract is public).
- **Fixtures:**
  - Four fixed users `rag-fixture-{a,b,editor,admin}@example.com`, outside the `it-%` sweep.
  - The session fixture depends on `dev_env` and holds a Postgres advisory lock for the whole seed.
  - For each user: look up the id by lowercased email in `auth.users`; admin-create it if missing (`email_confirm`), otherwise set a fresh random password through the admin API; set `profiles.role`; then log in immediately and keep only the in-memory token.
  - Nothing is committed or printed.

## Boundaries & Constraints

**Always:** one verifier object built in `create_app` and stored on `app.state` (a test can swap it). Parse the Bearer scheme case-insensitively; anything else is 401. The error body is a Pydantic model in `api/rag/contracts.py`, and its messages live in one registry module. `api/openapi.json` stays byte-identical, because no served route uses the guards yet. Pin `pyjwt[crypto]==2.15.1` as a direct `api` dependency.

**Never:** a migration or any DB/RLS change (1.7b); reading `profiles` from the API; HS256; network in `api/tests`; committing tokens or passwords; secrets in assertion reprs; probe routes in the served app.

## I/O & Edge-Case Matrix

| Scenario | Input | `require_user` | `require_admin` |
|---|---|---|---|
| Anonymous | no `Authorization` | 401 | 401 |
| Anon key only | `apikey` header, or Bearer = anon-key-like HS256 JWT | 401 | 401 |
| Malformed | `Bearer`, `Basic x`, `Bearer a.b`, no `kid` | 401 | 401 |
| Expired / bad signature / unknown kid | otherwise valid | 401 | 401 |
| Wrong or missing iss / aud / sub | signed by the JWKS key | 401 | 401 |
| `iat` 60 s ahead / 2 s ahead | valid otherwise | 401 / 200 | 401 / per role |
| `alg: HS256` / `none` | any; no JWKS fetch | 401 | 401 |
| `is_anonymous: true` | valid | 401 | 401 |
| user / no role claim / unknown role | valid | 200 | 403 |
| editor, admin | valid | 200 | 200 |
| JWKS connection / bad key set | fetch raises | 503 `internal` retryable | same |
| `SUPABASE_URL` unset | valid token | 500 `internal` | same |

</frozen-after-approval>

## Code Map

- `api/app/deps/auth.py` -- stub; becomes `Caller(user_id, role)`, `JwtVerifier(issuer, audience, signing_key_for)`, `require_user`, `require_admin`.
- `api/app/main.py:12-25` -- `create_app(settings)`; add the verifier on `app.state` and the auth-error exception handler. `FastAPI(...)` at `:15` keeps its docs routes (public by Decision).
- `api/config/settings.py` -- frozen `Settings` + `load_settings`. Add `supabase_url: str | None = None` from `SUPABASE_URL`: absolute https, or http only for `localhost`/`127.0.0.1`, trailing `/` stripped, prod requires it. The default keeps `scripts/export_openapi.py:27-29` working.
- `api/rag/contracts.py:148` -- `ErrorCode` is the SSE enum; add a separate HTTP `ApiErrorCode` (`unauthorized`, `forbidden`, `internal`) and an `ApiError` model; do not widen `ErrorCode`. `export_openapi.py:21-35` renders only app paths plus the hoisted `AskEvent`, so an unreferenced `ApiError` does not change `openapi.json`.
- `api/tests/test_api.py:13-15` `_client()` and `api/tests/test_config.py` -- test styles to reuse.
- `api/integration_tests/conftest.py` -- `DevEnv`, `dev_env`, the sweep, `test_user`, and the flat `from conftest import DevEnv` convention. `test_auth_dev.py:14-28` holds `_jwt_payload`/`_login`; move them to the conftest.
- `tests/test_ci_workflow.py:199` requires only the three existing secrets in the deploy skip guard; adding a fourth is compatible. `tests/test_repo_layout.py:50` `REQUIRED_FILES` is append-only.
- `.github/workflows/ci.yml:342-355` -- the deploy step's `env`, skip guard, `~` case and `ENV_VARS`.

## Tasks & Acceptance

**Execution:**
- [x] `api/pyproject.toml`, `uv.lock` -- pin `pyjwt[crypto]==2.15.1`; run `uv lock`.
- [x] `api/config/settings.py`, `api/tests/test_config.py` -- the setting, with tests for https, localhost http, a trailing slash, rejection of a non-localhost http URL, and prod requiring it.
- [x] `api/rag/contracts.py`, `api/app/errors.py` -- `ApiErrorCode`/`ApiError`; the registry; the `ApiErrorResponse` exception and its handler.
- [x] `api/app/deps/auth.py`, `api/app/main.py` -- the verifier and guards per Decisions.
- [x] `api/testing/__init__.py`, `api/testing/probe.py` -- `build_probe_app(settings, verifier=None)`: `create_app` plus `/probe/user` and `/probe/admin`. Both suites import it; the served app never does.
- [x] `api/tests/test_auth_guards.py` -- local P-256 keys and a stub `signing_key_for` that counts calls. One test per matrix row and guard; the HS256/`none` rows assert zero calls; error bodies are compared exactly.
- [x] `api/tests/test_public_routes.py` -- helper `unguarded_routes(app)`, which walks `route.dependant.dependencies` recursively (router-level dependencies count) against the allowlist. It asserts an empty result on the served app, plus a meta-test where an app with an unguarded `/v1/x` reports `/v1/x` by name. `/healthz` returns 200 without auth.
- [x] `api/integration_tests/conftest.py`, `api/integration_tests/test_caller_matrix_dev.py` -- the seed fixture, and the dev matrix through an in-process `TestClient` on `build_probe_app` (with `SUPABASE_URL=SUPABASE_DEV_URL`): anonymous, anon key, A, B, editor and admin on both probes.
  - Seed idempotency: running it twice leaves exactly one `auth.users` row per fixture email.
  - Role refresh: `test_user` logs in; its profile is set to `editor`; the `refresh_token` grant returns `editor`; `/probe/admin` admits the new token and rejects the old one with 403.
- [x] `tests/test_repo_layout.py` -- append `api/app/errors.py`, `api/testing/probe.py`, `api/tests/test_auth_guards.py`, `api/tests/test_public_routes.py` and `api/integration_tests/test_caller_matrix_dev.py`.
- [x] `.env.example`, `.github/workflows/ci.yml` -- document `SUPABASE_URL`. The deploy step:
  - adds `PROD_SUPABASE_URL` to its `env` and to the skip guard;
  - adds it to the `~` case;
  - appends `SUPABASE_URL=${PROD_SUPABASE_URL}` to `ENV_VARS`.

**Acceptance Criteria:**
- Given the offline suite, when `pytest api/tests` runs, then every matrix row passes for both guards, with exact error bodies.
- Given dev and the four secrets, when `integration` runs, then the seeded matrix, seed idempotency and role refresh pass, and nothing is skipped.
- Given a served route outside the allowlist with no guard, when `pytest api/tests` runs, then the public-routes test fails and names it.
- Given the export, when `export_openapi.py --check` runs, then `api/openapi.json` is unchanged.

## Verification

**Commands:**
- `DATABASE_URL=<local pg> uv run --locked --project api pytest -q -rs api/tests` -- pass, no skips (the DB is needed only by `test_migrations`).
- `uv run --locked --project api pytest -q -rs api/integration_tests` (four dev vars exported) -- pass.
- `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py --check` -- pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- pass.

## Implementation Notes

- 2026-10-23, implementation (subagent): pin `pyjwt[crypto]==2.15.1`; `SUPABASE_URL` setting (prod requires it); `ApiErrorCode`/`ApiError` in contracts; `app/errors.py` registry + handler; `JwtVerifier` + guards in `app/deps/auth.py`; verifier on `app.state` in `create_app`; `api/testing/probe.py`; offline matrix `test_auth_guards.py`; allowlist `test_public_routes.py`; dev seed (advisory lock, fresh password, in-memory token) + `test_caller_matrix_dev.py`; layout, `.env.example`, deploy env.
- Deviation: FastAPI 0.159 keeps `include_router` lazy (`_IncludedRouter` in `app.routes`), so the route walker reads `include_context` (private API; meta-tests cover the prefixed and router-level cases and will fail loudly on a FastAPI upgrade).
- Dev side effect: four `rag-fixture-*@example.com` users now exist on dev. Deploy now also needs a `PROD_SUPABASE_URL` secret (skips until set).
- Verification (orchestrator, local): `api/tests` 199 passed, 0 skipped (postgres 16 container); `export_openapi.py --check` OK; root suite 93 passed; `api/integration_tests` 8 passed against dev. Matrix audit: every row has a passing offline test.

## Spec Change Log

## Review Triage Log

Spec review (pre-approval, 2026-10-23, one subagent, 15 findings; A1 and A5 spot-checked in `jwt/jwks_client.py` and `check_contract.py:203`):
- **Applied:** A1 `cache_keys=False`; A2 exception mapping, 3 s timeout, sync guards; A3 pinned decode options and the header check before fetch; A4 10 s leeway plus `iat` rows; A5 `export_openapi.py --check` in place of `check_contract.py` without `--base`; A6 prod requires `SUPABASE_URL`; A7 the deploy `~` case and guard; A8 advisory lock and immediate login; A9 role-staleness decision; A10 seed-twice test, meta-test, recursive walk, docs routes public; A11 shared `api/testing/probe.py`; A12 `is_anonymous` → 401; A13 settings URL tests; A14 exact layout list and seed depending on `dev_env`; A15 `-rs`.
- **Not applied:** the key-rotation test from A1 is not added (low value, and `cache_keys=False` is the fix). A12's `role == "authenticated"` check is not added: the epic rule never reads the top-level `role` claim.

Pass 1 (2026-10-23): blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG).
- EC-1 / BH-1: an RS256-header token against the EC JWKS key raises `TypeError` ("Expecting a PEM-formatted key."); `InvalidKeyError` is not an `InvalidTokenError`; either way an unauthenticated caller gets a bare 500. Verdict medium, verified (reproduced against PyJWT 2.15.1). Route: patch (catch around `jwt.decode` → 401; RS256 tests).
- EC-2 / EC-5 / EC-claim-2 / BH-1: a non-JSON JWKS body makes `json.load` inside `fetch_data` raise `JSONDecodeError`, outside the `URLError`/`TimeoutError`/`HTTPException` catch, so the response is a bare 500. Verdict low, verified (`jwks_client.py` `fetch_data`). Route: patch (`ValueError` → 503; test row).
- VG-1 / BH-7a / EC-6: the `SUPABASE_URL` query, fragment, credentials and port rejections have no test, and a path is accepted, which silently gives a wrong issuer. Verdict low, verified (`test_config.py`, `_parse_supabase_url`). Route: patch (reject path; validate port; test cases).
- EC-7: the allowlist is path-only, so an unguarded POST on an allowlisted path passes. Verdict medium, verified (`unguarded_routes` ignores methods). Route: patch ((method, path) pairs; meta-test).
- BH-4a: the `ApiError` docstrings claim every HTTP failure, but FastAPI's `HTTPException`/`RequestValidationError` keep `{detail}`. Verdict low, verified. Route: patch (narrow the docstrings).
- BH-2 / EC-3 / VG-other: random `kid` values force a JWKS refetch per request. Verdict false: `get_signing_key` holds `_client_lock` and skips the forced refresh within `cooldown_duration` (30 s); the set cache lasts 300 s.
- BH-3 / EC-4: threadpool exhaustion while JWKS is down. Verdict low: it only happens after the 300 s set cache expires during an outage, when login is impossible anyway, and `/healthz` is async. The fix (circuit breaker) adds machinery. Rejected.
- BH-4b: `unavailable` and `misconfigured` share code `internal`; there are no 404/422/429 entries and no OpenAPI `responses`. Verdict false: the spec Decisions table fixes the codes; no served route uses the guards yet.
- BH-5: the prod check lives only in `load_settings`. Verdict low: `create_app()` always loads settings in prod; a hand-built `Settings` happens only in tests and the export script. Rejected.
- BH-6a: private FastAPI internals in the route walker. Verdict low: documented in the Implementation Notes; the meta-tests fail loudly on an upgrade. Rejected.
- BH-6b / EC-8: Mount or WebSocket sub-app routes are not inspected. Verdict false: a non-`APIRoute` with a path is yielded unguarded, so the mount itself is reported unless allowlisted.
- BH-7b: no `nbf` test, `is_anonymous` as a string, `iat` validation version. Verdict low/false: PyJWT 2.15.1 validates `iat` (the test passes), and Supabase emits a boolean `is_anonymous`. Rejected.
- EC-11: `is_anonymous` as `"true"` or `1`. Verdict low: GoTrue emits a JSON boolean, and the token is signed by Supabase, so a caller cannot choose its encoding. Rejected.
- BH-8a / EC-10: concurrent runs rotate each other's passwords. Verdict false: tokens are minted inside the advisory lock, and an admin password change does not invalidate already-issued access JWTs; CI is serialised by `integration-dev`.
- BH-8b / EC-9: fixture users are never cleaned up; soft-deleted or banned users break the seed. Verdict low: four fixed users is the design, and a broken user fails loudly. Rejected.
- BH-8c: `pg_advisory_unlock` on a broken connection masks the error. Verdict low, rare. Rejected.
- BH-8d: the old-token 403 assertion depends on expiry. Verdict false: the token lives about 1 h and the test runs in seconds.
- BH-9a: the integration job needs `SUPABASE_URL`/`api/testing` on its path. Verdict false: the test builds settings from `SUPABASE_DEV_URL`; `pythonpath=["."]` covers `api/`; 8 passed against dev.
- BH-9b: the deploy skip message does not name the missing secret, and the deploy now skips without `PROD_SUPABASE_URL`. Verdict low/false: prod deploy is already deferred and skips today. Rejected.
- BH-10: planning docs not updated; the staleness tradeoff is unrecorded. Verdict false: the error envelope is in ARCHITECTURE-SPINE :272, JWKS is in the epics AC, and staleness is in the spec Decisions (story AC :663).
- BH-11 / EC-12 / EC-13: duplicated role constants, `type: ignore`, merged except clauses, `Caller.role` as `str`, no enforcement that the app never imports `testing`, log flood on misconfiguration. Verdict low: cosmetic or unlikely. Rejected.
