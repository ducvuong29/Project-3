#!/usr/bin/env python3
"""Write (or check) ``api/openapi.json``, the exported ``/v1/ask`` contract.

    PYTHONPATH=api uv run --project api python scripts/export_openapi.py [--check]

``api/`` is a source directory, not an installed package, so it must be on
``PYTHONPATH``. The output is deterministic: sorted keys, LF, no timestamps.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "api" / "openapi.json"


def build_openapi() -> dict:
    from app.main import create_app
    from app.routes import contract_docs
    from config.settings import DEFAULT_CORS_ORIGINS, Settings
    from rag.contracts import SCHEMA_VERSION

    app = create_app(
        Settings(app_env="dev", cors_origins=DEFAULT_CORS_ORIGINS, cors_preview_regex=None)
    )
    app.include_router(contract_docs.router)
    app.separate_input_output_schemas = False
    schema = contract_docs.hoist_event_schemas(app.openapi())
    schema["info"]["version"] = str(SCHEMA_VERSION)
    return schema


def render(schema: dict) -> str:
    return json.dumps(schema, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 on drift or missing file")
    args = parser.parse_args(argv)
    try:
        text = render(build_openapi())
    except ModuleNotFoundError as exc:
        if (exc.name or "").split(".")[0] not in {"app", "rag", "config"}:
            raise
        print(f"FAIL — cannot import {exc.name!r}; run with PYTHONPATH=api", file=sys.stderr)
        return 2
    if args.check:
        if not OUTPUT.is_file():
            print(f"FAIL — {OUTPUT.relative_to(ROOT)} is missing; run the export", file=sys.stderr)
            return 1
        if OUTPUT.read_bytes() != text.encode("utf-8"):
            print(f"FAIL — {OUTPUT.relative_to(ROOT)} is out of date; run the export", file=sys.stderr)
            return 1
        print("OK — api/openapi.json is up to date")
        return 0
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
