"""Best-effort Cloud Run Jobs trigger for a queued ingest job (Story 2.6a).

The API inserts ``ingest_jobs(state='queued')`` and then asks Cloud Run to run the job.
The request carries **no overrides** — ``roles/run.invoker`` allows only a basic run, and
the worker's ``SKIP LOCKED`` claim makes overrides unnecessary (AD-11,
``reviews/review-tech-reality.md`` F4).

Failure never fails the HTTP request: the job row stays ``queued`` and
``scripts/run_pending_ingest.py`` drains it later. Every failure path is deliberately
swallowed and logged; the return value is only a diagnostic.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import httpx

RUN_API = "https://run.googleapis.com/v2/projects/{project}/locations/{location}/jobs/{job}:run"
CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
TRIGGER_TIMEOUT_SECONDS = 5.0

logger = logging.getLogger(__name__)


class _TransportResponse:
    """The ``status``/``headers``/``data`` shape ``google.auth`` refresh calls expect."""

    def __init__(self, status: int, headers: dict[str, str], data: bytes) -> None:
        self.status = status
        self.headers = headers
        self.data = data


class HttpxTransport:
    """Minimal ``google.auth.transport.Request`` over httpx (avoids the requests extra)."""

    def __init__(self, timeout: float = 10.0) -> None:
        self._timeout = timeout

    def __call__(
        self,
        url: str,
        method: str = "GET",
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> _TransportResponse:
        response = httpx.request(
            method,
            url,
            content=body,
            headers=headers,
            timeout=self._timeout if timeout is None else timeout,
        )
        return _TransportResponse(response.status_code, dict(response.headers), response.content)


def _adc_token() -> str | None:
    """A bearer token from Application Default Credentials (imported lazily)."""
    import google.auth  # noqa: PLC0415 - optional at import time; best-effort only

    credentials, _ = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    credentials.refresh(HttpxTransport())
    return credentials.token


def trigger_ingest(
    project: str | None,
    location: str,
    job_name: str,
    *,
    token_provider: Callable[[], str | None] | None = None,
    http_post: Callable[..., Any] | None = None,
    timeout: float = TRIGGER_TIMEOUT_SECONDS,
) -> bool:
    """Ask Cloud Run to run the ingest job once; True only on a 2xx response.

    ``token_provider``/``http_post`` are injection seams for tests. Any failure returns
    False (the caller keeps its 202 and the queued row is drained later).
    """
    if not project or not job_name:
        logger.warning(
            "ingest trigger skipped: GCP_PROJECT and INGEST_JOB_NAME are required "
            "(project=%r, job=%r)",
            project,
            job_name,
        )
        return False
    try:
        token = token_provider() if token_provider is not None else _adc_token()
        if not token:
            logger.warning("ingest trigger skipped: no Google access token")
            return False
        post = http_post or httpx.post
        response = post(
            RUN_API.format(project=project, location=location, job=job_name),
            headers={"Authorization": f"Bearer {token}"},
            json={},
            timeout=timeout,
        )
        status = int(getattr(response, "status_code", 0))
        if not 200 <= status < 300:
            logger.warning("ingest trigger failed: Run API returned HTTP %s", status)
            return False
        return True
    except Exception as exc:  # best-effort by contract: never fail the request
        logger.warning("ingest trigger failed: %s: %s", type(exc).__name__, exc)
        return False
