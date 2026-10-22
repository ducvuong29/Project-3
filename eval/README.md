# eval/

Evaluation harness for the Vietnamese legal RAG system. Empty placeholders
until Epic 4; `tools/` receives the promoted copies of `work/tools/` (never
duplicates) and `runner/` calls `POST /v1/ask` only, never the pipeline.

| Path | Eventually holds |
| --- | --- |
| `runner/` | Tier runner against the product endpoint |
| `tools/` | Promoted `work/tools/` plus `build_split.py`, `verify_split.py` |
| `grading/` | Grading sample and agreement tooling |
| `runs/` | Run records and results |
| `questions/` | Question sets and split manifests |
