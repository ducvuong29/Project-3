#!/usr/bin/env python3
"""Placeholder for the generated-contract diff check (Story 1.3 replaces this).

The real check exports OpenAPI from ``api/rag/contracts.py``, regenerates
``web/lib/api-types.ts`` and fails on a diff. Until that wiring exists, any
contract artifact appearing in the repository means the placeholder has been
overtaken: fail and name the file so it cannot merge unwired.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_ARTIFACTS = (
    "api/rag/contracts.py",
    "api/openapi.json",
    "openapi.json",
    "web/lib/api-types.ts",
)
PLACEHOLDER = (
    "CONTRACT PLACEHOLDER — api/rag/contracts.py and openapi.json are absent; "
    "the generated-contract diff check arrives with Story 1.3."
)


def unexpected_artifacts(root: Path = ROOT) -> list[str]:
    """Contract files that exist without the generated diff wiring."""
    return [relative for relative in CONTRACT_ARTIFACTS if (root / relative).exists()]


def main(root: Path = ROOT) -> int:
    found = unexpected_artifacts(root)
    if found:
        print(
            "FAIL — contract artifact(s) exist without the generated-contract diff: "
            + ", ".join(found)
            + " (Story 1.3 replaces this placeholder; do not merge the file unwired)",
            file=sys.stderr,
        )
        return 1
    print(PLACEHOLDER)
    return 0


if __name__ == "__main__":
    sys.exit(main())
