# Migrations

Applied by `scripts/migrate.py --dir api/db/migrations`: files `NNNN_name.sql` in filename order,
each in its own transaction together with its `schema_migrations` row (so no `BEGIN`/`COMMIT`
inside a file).

Rules

- Forward-only and immutable once applied anywhere: fix mistakes with a new, higher-numbered file.
- Idempotent statements (`IF NOT EXISTS`), `public.`-qualified names, header comment saying why.
- Every new table: `ENABLE ROW LEVEL SECURITY` + `REVOKE ALL ... FROM anon, authenticated`
  (and the same for an identity sequence), no policies unless a story explicitly adds them.
- Extensions live in the `extensions` schema (`extensions.halfvec`, ...).

## Changing the embedder dimension (OQ-2 re-migration path)

`chunks.dense` is `extensions.halfvec(N)` with N a literal in `0005_corpus_schema.sql`, mirrored by
`api/config/models.yaml`. Never `ALTER` it in place and never edit 0005. Instead:

1. Add a new migration that drops and recreates `chunks.dense` at the new dimension
   (the old vectors are meaningless at the new size), then update `models.yaml` and the
   `halfvec(N)` assertions in the tests.
2. Re-embed every chunk with the new model.
3. Rebuild the Qdrant collections (the dense vector size is part of the collection config, so new
   collections are created; existing ones are never recreated in place).
