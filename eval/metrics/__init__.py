"""Story 4.2a: scripted metrics and pre-registered paired comparisons (offline)."""

import sys
from pathlib import Path

# Make ``eval_retrieval`` (eval/tools) and ``rag`` (api) importable for ``python -m metrics`` from eval/.
for _path in (Path(__file__).resolve().parents[1], Path(__file__).resolve().parents[1] / "tools",
              Path(__file__).resolve().parents[2] / "api"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from .stats import mcnemar, paired_bootstrap, retrieval_metrics  # noqa: E402

__all__ = ["mcnemar", "paired_bootstrap", "retrieval_metrics"]
