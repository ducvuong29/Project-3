"""Tier runner for the product endpoint (Story 4.1).

HTTP client of ``POST /v1/ask`` only: nothing here imports ``api.rag.pipeline`` or
``api.rag.stages`` (``tests/test_boundary.py`` enforces it).
"""

from __future__ import annotations

import sys
from pathlib import Path

_EVAL = Path(__file__).resolve().parents[1]
# The eval suite sets ``pythonpath = . ../api tools``; a direct CLI run does not.
for _path in (_EVAL / "tools", _EVAL.parent / "api"):
    if str(_path) not in sys.path:
        sys.path.append(str(_path))
