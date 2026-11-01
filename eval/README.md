# eval/

Evaluation harness for the Vietnamese legal RAG system. `tools/` holds the
promoted copies of `work/tools/` (never duplicates) and `runner/` calls
`POST /v1/ask` only, never the pipeline.

| Path | Holds |
| --- | --- |
| `runner/` | Tier runner against the product endpoint |
| `tools/eval_retrieval.py` | Promoted scorer; `retrieval_metrics(run, gold, k=5)` scores article mode, pdf mode is diagnostic only |
| `tools/fixture_index.py` | In-memory BM25 fixture over `work/data/fulltext_cache` + `work/data/article_index` for Dev trials |
| `tools/` (later) | `build_split.py`, `verify_split.py` |
| `grading/` | Grading sample and agreement tooling |
| `runs/` | Run records and results; `model-selection-<date>.{md,json}` holds the pinned model selection |
| `questions/` | Question sets and split manifests |

Tests run with `uv run --locked --project api pytest -q eval/tests`. The
Story 3.1 selection record is `eval/runs/model-selection-2026-11-01.md`; pin
`api/config/models.yaml` from it with `python scripts/bakeoff.py --pin`.
