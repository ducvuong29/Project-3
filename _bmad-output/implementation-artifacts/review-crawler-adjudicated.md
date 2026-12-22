# Adjudicated review findings — crawler/review queue (orchestrator, 2026-12-23)

Apply ALL items marked FIX. TDD: add/adjust a failing test first for each behavioural fix.

## Correctness
- C1 FIX `crawl_review._approve_one`: take `pg_advisory_xact_lock(hashtext(law_id))`; if any live non-ready
  (processing) document with that law_id exists → item error `document_exists`. Re-check inside the txn.
- C2 FIX approve request gains `replace: bool = false`. If a ready doc with the same law_id exists and
  replace is false → item error `requires_replace` (new code, Vietnamese message); replace=true → set
  replaces_doc_id. Web: when any selected/opened candidate has already_in_corpus, the approve dialog shows a
  checkbox "Thay thế văn bản đang có trong hệ thống" that sends replace=true. Regenerate openapi + api-types.
- C3 FIX `failed` not a dead end: approve accepts status in ('pending','failed'); crawler upsert reopens
  'failed' (like rejected) on portal change; store the worker failure code on the candidate (column
  `failure_code text` — add to migration 0017, which has never been applied to a shared environment;
  also ALTER the local DB by hand or re-apply) and expose it in summary/detail + show in UI.
- C4 FIX recheck: touch last_checked_at on every attempt (not dry-run); 404/410 → record outcome.
- C5 FIX scripts/crawl.py: exit 5 when fetched>0 and (fetch_failures+errors) >= fetched, or when every
  sitemap shard failed; document code; workflow propagates it.
- C6 FIX portal.flight_payload: wrap ValueError/JSONDecodeError as PortalParseError.
- C7 FIX approve dates: invalid only if expiry_date < effective_date.
- C8 FIX approve_candidates generic except: conn.rollback() before continuing.
- C9 FIX map UniqueViolation by constraint name (content hash → duplicate_content; ready law_id →
  document_exists; else internal).
- C10 FIX storage hygiene: put HTML only after successful upsert decision (compute sha first; skip put when
  UNCHANGED); after REFRESHED remove the previous content_storage_path; never leave orphan on DB failure.
- C11 FIX diagram optional: relations fetch failure (http or parse) → relations {} and continue.
- C12 FIX web: clamp page when total shrinks / show pagination in empty state; reset selection when
  listKey (filters) changes incl. Back/Forward.
- C13 FIX source-viewer: html without source_url → hide the action (no dead link).
- C14 FIX change detection: refresh when portal_updated_at differs OR content_sha256 differs.

## Security
- S1 REJECT (keep tag pins consistent with ci.yml; reported as follow-up).
- S2 FIX portal client: only https + exact host of base_url (incl. sitemap shard locs) else ForbiddenUrl.
- S3 FIX response byte caps (page 20 MB, sitemap shard 50 MB, diagram 5 MB) via streaming; no new deps.
- S4 FIX preview: cap object size (10 MB) before html_to_lines → preview_available=false beyond.
- S5 FIX approve: reject objects > MAX_FILE_BYTES (reuse constant) → item error `file_too_large`.
- S6 FIX ingest_loop: print type(exc).__name__, plus message only for ValueError (names a variable).
- S7, S8 REJECT.

## Maintainability
- M1 FIX (partial): html article-count check is self-referential; make the vocabulary consistent
  (`expected_source` = 'parsed' everywhere; verify event records `article_check: "self_parsed"`), document
  in stages docstring + AD-20 that crawled docs have no independent completeness gate (human review is it).
- M3 FIX split `run_crawl` into small functions (crawl_new / recheck / _record_error), counts dataclass.
- M5 FIX split pure `_validate(row)` out of `_approve_one` (no upload.py refactor).
- M6 FIX crawl_review rows → dict_row / name-based mapping, remove magic slice 20.
- M7 FIX single domain validation path using ApiErrorCode/ApiErrorResponse style.
- M8 FIX index comment wording (offset pagination); keep indexes.
- M9 FIX update spec + AD-20 + addendum: keyword-first then relation fallback.
- M10 FIX crawl.yaml loader validates domain keys ⊆ DOMAIN_LABELS; TITLE_WEIGHT into config.
- M11 FIX rename crawler_expected → expected_articles; source-kind constants/Literal instead of literals.
- M13 FIX dev.sh/dev.ps1: after start, check the loop is alive after ~3 s; if it exited, print
  "dev: ingest worker loop failed to start (missing variable?)" and continue serving.
- M14 FIX delete `crawler/` folder + its .gitignore lines; remove/redirect any test depending on it.
- M17 FIX compute already_in_corpus live in list/detail queries (EXISTS on documents ready law_id).
- M19 FIX ingest_loop uses threading.Event.
- M20 FIX web fetches use AbortController (cancel stale requests).
- M22 FIX README: mention app.ingest_deps entrypoint + dev.sh ingest loop.
- M23 FIX test: approve where copy succeeds but DB insert fails removes the copied object.
- M2 REPORT only (ci.yml entrypoint change). M4 merged into C10. M12/M15/M18 REJECT.
