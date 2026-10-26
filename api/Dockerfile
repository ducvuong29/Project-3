# syntax=docker/dockerfile:1
# Build context: repository root (uv.lock lives there).
#   docker build -f api/Dockerfile .
FROM ghcr.io/astral-sh/uv:0.11.0 AS uv

FROM python:3.12-slim

ARG GIT_COMMIT=unknown
LABEL org.opencontainers.image.revision="${GIT_COMMIT}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON=3.12 \
    GIT_COMMIT="${GIT_COMMIT}" \
    PYTHONPATH=/app/api \
    PATH="/app/.venv/bin:$PATH"

COPY --from=uv /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY api/pyproject.toml ./api/pyproject.toml

RUN uv sync --frozen --no-dev --project api

COPY api/ ./api/
COPY corpus/expectations/ ./corpus/expectations/

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir api --host 0.0.0.0 --port ${PORT:-8080}"]
