---
title: 'Story 2.5: Effective Status from Dates'
type: 'feature'
created: '2026-10-27'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
context: ['AGENTS.md']
baseline_commit: 'e5f8ca42d44122920a34128e3e05ce9fae3e360c'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No product code computes effective status today — the rule (before `effective_date` not yet in force; `expiry_date` is the last day in force; after it, repealed/replaced; `replaced_by` never expires) lives only in planning docs and `work/tools/verify_dates.py`. Every surface needing a badge would re-derive it by hand and risk divergent answers for the same document.

**Approach:** One canonical pure module `api/rag/effective.py`: `effective_status_at` maps `(effective_date, expiry_date)` at a date `d` to exactly `not_yet_in_force` / `in_force` / `replaced_repealed`, and `today_ict` resolves "today" in Asia/Ho_Chi_Minh (Indochina Time, ICT) from an injectable clock. Tests pin that nothing stores or indexes a status and that only this module computes status in product code.

## Boundaries & Constraints

**Always:**
- `effective_status_at` is pure: same dates + same `d` → same result. Takes only `effective_date` / `expiry_date` / `d` — never reads `role`, `replaced_by`, or any stored `effective_status`.
- In force at d iff `effective_date <= d` and (`expiry_date IS NULL` or `d <= expiry_date`); `expiry_date` is the last day in force. Possible results are exactly the three values above.
- Precondition: `expiry_date` is NULL or >= `effective_date` (DB CHECK 0005:39-40); the function raises `ValueError` on violated input.
- `replaced_by` never changes the result (legal succession; both documents stay usable).
- "Today" resolves in Asia/Ho_Chi_Minh from an injectable clock: `today_ict(now)` takes a timezone-aware datetime (raises `ValueError` on naive input) and returns the ICT date.
- Qdrant payload keeps exactly its current seven keys; among status/date fields only `effective_date` and `expiry_date` — never a status field.
- No migration: `documents.effective_date` is already NOT NULL (0005) and no `effective_status` column exists; guards pin both.
- The manifest's stored `effective_status` column is informational tooling metadata with a different vocabulary — never an expected-value oracle; expectations derive only from the dates.
- Request/response behavior — 422 when an admin request carries `effective_status`, a computed-only field in admin responses — ships with Stories 2.6a/2.6b, which call this module. `resolve_question_date()` is Epic 3 (Story 3.4) and will reuse `today_ict`.
- Single-implementation guard is scoped to `api/` product code (owner decision 2026-10-27): `work/tools/` tooling (`verify_dates.py`, `manifest.py`) keeps its own standalone computations and is untouched by this story.

**Never:** store or index an effective status; read `role` or the manifest `effective_status` column; duplicate the computation in another `api/` module; write into `work/`; change Qdrant payload keys.

</frozen-after-approval>

## Code Map

- `api/rag/effective.py` -- NEW canonical module. Signature: `effective_status_at(effective_date: date, expiry_date: date | None, d: date) -> EffectiveStatus`; `today_ict(now: datetime | None = None) -> date` (default `datetime.now(timezone.utc)`; naive `now` raises `ValueError`); `__all__ = ["effective_status_at", "today_ict", "EffectiveStatus"]`. Promote the rule from `work/tools/verify_dates.py:88-105` (module docstring, file lines 3-6, states AD-16/AD-18) — same three values, drop its tooling-only `unknown` branch. Style per `api/rag/text.py`: module docstring, `__all__`, typed pure functions. `EffectiveStatus(StrEnum)` (precedent: `QuestionDateSource` in `api/rag/contracts.py:123-125`); `zoneinfo.ZoneInfo("Asia/Ho_Chi_Minh")`.
- `api/pyproject.toml` -- add `tzdata==2026.5` to dependencies (lines 6-17). The lockfile is the workspace root `uv.lock` (root `pyproject.toml` `[tool.uv.workspace] members = ["api"]`; no `api/uv.lock` exists — `uv lock` updates the root file). tzdata 2026.5 is already in the lock as a win32-only transitive of psycopg; the direct dep removes the platform marker. Windows has no system TZ database, so `ZoneInfo("Asia/Ho_Chi_Minh")` raises without it; the pin supplies that fallback (a test clears `TZPATH` to exercise it), while Linux runners with a system zone database resolve the zone from it and never consult the package.
- `api/tests/test_effective.py` -- NEW: boundary matrix, one-day expiry, null-expiry, both replaced_by scenarios, precondition `ValueError`, clock ACs (naive raises; 2025-12-31T17:30Z → 2026-01-01; no-arg default equals `today_ict(datetime.now(timezone.utc))`; composed `effective_status_at(..., today_ict(clock))`), exact `__all__` (pattern `test_text.py:20`), golden table (rows below), distractor-row role proof, single-implementation guard. Import pattern `from rag.effective import ...` (`pythonpath = ["."]`, `api/pyproject.toml:32`).
- Single-implementation guard mechanics: scan every `api/**/*.py` production module — test files excluded (`tests/`, `integration_tests/`, `testing/`, `test_*.py`, `conftest.py`), and `effective.py` itself skipped as the canonical home; the three status value literals (string constants, matched with `ast` — member access such as `EffectiveStatus.in_force` is an import, not a literal) may appear only in `effective.py`; later stories (2.6a/2.6b, Epic 3) may import `EffectiveStatus` but never re-derive.
- `api/tests/test_corpus_schema.py` -- add: `effective_date=NULL` insert rejected by DB (0005 line 24); no `effective_status` column in `public.documents`.
- `api/tests/test_search_index.py` -- extend payload-shape test (`PAYLOAD_KEYS` line 34, seven-key assert lines 251-260) with explicit `"effective_status" not in record.payload`.
- DO NOT touch: `api/rag/ingest/stages.py` `run_index` payload (lines 591-599, already dates-only); `PointPayload` (`api/rag/ports.py:117-131`); `api/rag/index_sync.py` (union-key diff lines 210-230 — any payload change marks every point as changed); `api/rag/contracts.py` (admin models are 2.6a/2.6b).
- Golden fixtures from `corpus/manifest.csv`: data row 2 `01/VBHN-VPQH` eff 2018-01-01, no expiry → `in_force` at 2025-06-01; row 34 `100/2015/QH13` eff 2016-07-01, exp 2017-12-31, replaced_by → `replaced_repealed`; row 47 `33/2005/QH11` eff 2006-01-01, exp 2016-12-31 → `replaced_repealed`; row 49 `283/2026/NĐ-CP` eff 2026-09-10, no expiry → `not_yet_in_force`. Row 49 doubles as the stored-column disproof: manifest stored says `in_force` while the computed golden is `not_yet_in_force`. Role test row: `52/2010/QH12` (data row 40, file line 41; role=distractor, eff 2011-01-01, no expiry → `in_force` at 2025-06-01).

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/effective.py` -- NEW -- canonical status function + ICT today resolver.
- [x] `api/pyproject.toml` -- add `tzdata==2026.5` (root `uv.lock` updates).
- [x] `api/tests/test_effective.py` -- NEW -- boundary/golden/clock/role/guard tests.
- [x] `api/tests/test_corpus_schema.py` -- NULL-rejection + no-column assertions.
- [x] `api/tests/test_search_index.py` -- no-status-in-payload assertion.

**Acceptance Criteria:**
- Given eff=2024-01-01 exp=2024-12-31, when `effective_status_at` is called on the boundary days, then 2023-12-31 → `not_yet_in_force`, 2024-01-01 → `in_force`, 2024-12-31 → `in_force`, 2025-01-01 → `replaced_repealed`.
- Given eff=exp=2024-01-01, when called on that day and the next, then `in_force`, then `replaced_repealed`.
- Given no `expiry_date`, when called on a date after `effective_date`, then `in_force` at every later date — even with `replaced_by` set.
- Given `replaced_by` plus `expiry_date`, when called before and after expiry, then the result follows expiry exactly.
- Given `expiry_date` before `effective_date`, when the function is called, then it raises `ValueError` (mirrors DB CHECK 0005:39-40).
- Given the documents schema, when inserting a row with `effective_date=null`, then the DB rejects it by the NOT NULL constraint; `documents` has no `effective_status` column and the Qdrant payload has no status field.
- Given manifest data rows 2/34/47/49, when `effective_status_at` is called at 2025-06-01 with each row's dates, then the golden table is `in_force` / `replaced_repealed` / `replaced_repealed` / `not_yet_in_force`, including null-expiry rows (2 and 49).
- Given the manifest distractor row `52/2010/QH12` (in force at 2025-06-01), when its status is computed, then the result is `in_force` and the test proves `role` is never read.
- Given the injected clock at 2025-12-31T17:30:00Z, when "today" is resolved, then the date is 2026-01-01 in Asia/Ho_Chi_Minh; a naive `now` raises `ValueError`; and the composed call `effective_status_at(2026-01-02, None, today_ict(clock))` yields `not_yet_in_force` (today is already 2026-01-01 in ICT; a Document is in force on its effective day per the frozen rule).
- Given the codebase, when the single-implementation guard runs, then only `api/rag/effective.py` computes status in `api/`.

## Implementation Notes

- 2026-10-27, implementation round 1 (implementer agent, fresh context): all five tasks landed — `api/rag/effective.py` (canonical module, AD-16/AD-18 docstring, exact `__all__`, `ValueError` guards), `tzdata==2026.5` in `api/pyproject.toml` + root `uv.lock`, `api/tests/test_effective.py` (26 tests incl. the guard scan), schema NULL-rejection + no-column assertions, payload no-status assertion. The composed-clock AC as originally written (`effective_status_at(2026-01-01, None, today_ict(clock))` → `not_yet_in_force`) contradicted the frozen boundary rule (in force on the effective day); the implementer kept the frozen rule and used effective date 2026-01-02, and the AC above was corrected to match (planning-time error, not an intent change). Verification: api suite 737 passed / 298 skipped without DB, 1032 passed / 3 skipped with a temporary pgvector container; root suite 113 passed; `uv lock --check` exit 0.
- 2026-10-27, implementation round 2 (review pass 1 bad_spec loopback): code reverted to `baseline_commit` and re-derived from the amended spec — the single-implementation guard now scans every `api/**/*.py` production module (excluding `tests/`, `integration_tests/`, `testing/`, `test_*.py`, `conftest.py` and `effective.py`), with a second test proving the scan is non-vacuous. The re-derived `test_effective.py` collects 23 tests (round 1 collected 26, which accounts for the 737 → 734 suite delta). The three patch findings were applied during re-derivation: docstrings cite AD-18/AD-13/AD-14, the row-49 comment frames the stored label as a dated annotation, and sprint-status is synced to `review`. Verification: `uv lock --check` clean; api suite 734 passed / 298 skipped without DB, 1029 passed / 3 skipped with pgvector Postgres, 1032 passed with Postgres + Qdrant (455 s); root suite 113 passed; temporary containers stopped.
- 2026-10-27, review pass 2 patches (step-04): the guard now matches the status vocabularies as `ast` string constants, so `EffectiveStatus.<member>` imports are legal, with per-package scan assertions and positive/negative controls; added enum-wire-value, precondition-precedence, `utcoffset`-None, `TZPATH`-cleared tzdata fallback, frozen-clock default and golden-composition tests, and dropped `GOLDEN`'s unused `law_id`; corrected the `tzdata` rationale in `api/rag/effective.py` and in the Code Map/Design Notes, and the `pythonpath` reference to `:32`. Verification: `uv lock --check` clean; api suite 739 passed / 298 skipped without DB; root suite 113 passed; `test_effective.py` collects 28 tests. The DB-backed suite is unchanged since round 2 (1029 passed / 3 skipped with pgvector Postgres; 1032 with Postgres + Qdrant) — pass-2 edits touch no DB-backed module.

## Spec Change Log

- 2026-10-27 — review pass 1, bad_spec (BH-4/E-3/V-1): the single-implementation guard scanned only `api/rag/**/*.py` while the frozen boundary and the AC promise `api/` product code. Amended the Code Map's guard mechanics to scan every `api/**/*.py` production module (skipping `tests/`, `integration_tests/`, `testing/`, `test_*.py`, `conftest.py` and `effective.py` itself). Known-bad state avoided: a duplicate computation added under `api/app`, `api/adapters` or `api/config` would have passed the guard — the exact divergence this story exists to prevent. KEEP: the pure `EffectiveStatus` / `effective_status_at(effective_date, expiry_date, d)` / `today_ict(now=None)` module with its `ValueError` guards and `__all__`; the `tzdata==2026.5` direct dependency and root `uv.lock` update; the boundary, one-day-expiry, null-expiry, replaced_by and precondition tests; the manifest golden table at 2025-06-01 and the distractor-row proof; the clock tests (midnight crossing, before-crossing, any aware zone, naive rejection, composed call); the schema NULL-rejection + no-column tests; the payload no-status assertion; verification (1032 passed / 3 skipped with pgvector, root suite 113 passed, `uv lock --check` clean).

## Review Triage Log

Pass 1 (2026-10-27) — layers: blind-hunter (BH, 12 findings), edge-case-hunter (E, 3), verification-gap (V, 1 gap pre-verified + 3 other):

- BH-4/E-3/V-1 — the single-implementation guard scans only `api/rag/**/*.py` (`api/tests/test_effective.py:144`), while the frozen boundary and the AC promise `api/` product code — medium, pre-verified (V-1) and verified: a duplicate in `api/app`, `api/adapters` or `api/config` (e.g. a 2.6a route computing a badge) passes unseen; no module outside `api/rag` holds the literals today. → bad_spec (the Code Map's `api/rag` contradicts the frozen `api/` scope; amend the Code Map and re-derive).
- BH-1 — AD-18 pins the canonical function as `effective_status_at(doc, d)`; the module takes `(effective_date, expiry_date, d)` and no deviation is recorded — low, verified: spine line 163 vs `api/rag/effective.py`; the approved spec pins the dates signature and its rationale (Design Notes), so the gap is a stale AD, and AGENTS.md makes planning-doc edits owner-only. → defer (owner-side planning-doc sync: update AD-18's signature wording).
- BH-2 — AD-18's required unit test that `build_filter` and `effective_status_at` agree on boundary dates is neither delivered nor deferred — medium, verified: `build_filter` (`api/adapters/search_index/qdrant.py:73`) has no question-date window (`SearchFilter`, `api/rag/ports.py:167-173`); the window is Story 3-4, which could ship it without the agreement test and drift on expiry boundaries. → defer (assign the agreement test to Story 3-4).
- BH-3 — the new module docstrings cite AD-16 as the status rule; AD-16 is the eval protocol, while AD-18 defines the rule (AD-13 stores nothing, AD-14 keeps `role` out) — low, verified: `api/rag/effective.py:1`, `api/tests/test_effective.py:1`; the citation was copied from `work/tools/verify_dates.py:1`, where AD-16 does bind the CI check. → patch (correct both docstrings to AD-18/AD-13/AD-14).
- BH-5 — the row-49 comment says the stored `effective_status=in_force` contradicts the dates, but it is a dated annotation — the row is effective 2026-09-10 and was downloaded 2026-10-17, so `in_force` was correct when written and differs only at the 2025-06-01 question date (AD-14: a dated annotation no code reads) — low, verified: `api/tests/test_effective.py:84-86`, `corpus/manifest.csv` row 49. → patch (reword the comment; keep the golden value).
- BH-6/V-2 — the golden fixtures hardcode the manifest values instead of loading `corpus/manifest.csv` — false: golden tables are deliberately pinned in-test (the spec names the manifest as provenance); loading `work/` data at api-test runtime would couple the suite to mutable owner data, so hardcoding prevents the alleged drift rather than causing it.
- BH-7 — sprint-status says `in-progress` while the spec is `in-review` — low, verified: `sprint-status.yaml:56`; the tracker's own convention pins `review` during code-review. → patch (sync to `review`).
- BH-8 — the composed-clock AC correction is not in `## Spec Change Log` — false: it is recorded in `## Implementation Notes` (line 72); the Spec Change Log is the bad_spec loopback record, not a general changelog.
- BH-9/E-1/V-4 — `test_today_ict_default_clock_is_utc_now` reads the wall clock twice, so a run straddling 17:00 UTC can compare two different ICT dates — low, verified: `api/tests/test_effective.py:125`; the window is the microseconds between two `datetime.now()` calls, once per day, and a deterministic fix needs clock injection, more than a direct correction. → reject-low.
- BH-10 — the Verification section omits `uv lock --check` although `pyproject.toml` and `uv.lock` changed — low, verified: the implementation ran it (`uv lock --check` exit 0 in Implementation Notes); only future re-verification misses it, and the fix edits this build's spec. → reject (fix edits this build's spec).
- BH-11 — the guard proves literal absence, not that no other module computes status — false: any realistic duplicate returning the tri-value vocabulary names `EffectiveStatus.<member>` or the literal, and both contain the scanned literal, so it is caught; only contrived dynamic access escapes.
- BH-12 — `pythonpath` is cited at `api/pyproject.toml:31` but sits on line 32 (line 31 is `testpaths`) — low, verified; the fix edits this build's spec. → reject (fix edits this build's spec).
- E-2 — passing a `date` (or an aware `time`) as `now` raises `AttributeError`, not the documented `ValueError` — false: the contract is `datetime | None`, so a wrong type violates the type contract and fails loudly; the documented ValueError covers the reachable case (naive datetime) and no caller passes a date.
- V-3 — `test_search_index.py:261` repeats the key-set equality on line 256 — false: the assertion is implied by that equality and `test_stages_index.py:135`'s `SEVEN_KEYS`, but it is explicitly required by the spec's Code Map and pins the invariant by name; the redundancy costs one line and causes no defect.

Pass 2 (2026-10-27) — layers: blind-hunter (BH2, 17 findings), edge-case-hunter (E2, 2), verification-gap (V2, 2):

- BH2-1 — the Intent says the rule lives only in planning docs and `work/tools/verify_dates.py`, but `manifest.status_on()` (`work/tools/manifest.py:78-90`) is a second tooling computation used by `work/scripts/eval_v2/{currency_check,update_manifest}.py` — low, verified; the frozen Boundaries bullet (line 32) already records the owner decision exempting `work/tools/` tooling by name, so the operative scope is correct and only the frozen Intent sentence is stale. → reject-low (frozen text; the owner-decision bullet governs; the stale sentence is noted in the BH2-3 owner-side defer).
- BH2-2 — the frozen Never "duplicate the computation in another `api/` module" conflicts with AD-18's Filter rule (`ARCHITECTURE-SPINE.md:165`) and Story 3.4's AC (`epics.md:2295,2301-2303`), which require `build_filter` in `api/adapters` to encode the same date window — medium, verified: the successor story re-expresses the boundary as a filter the literal guard cannot see. → defer (owner-side wording reconciliation: narrow the Never to status classification; Story 3.4 already carries the 12-date agreement test).
- BH2-3 — the 2026-10-27 owner decision scoping the guard to `api/` product code is not reconciled with the planning docs: epic Story 2.5 requires "toàn bộ codebase" (`epics.md:1237-1239`), and AD-16 (`ARCHITECTURE-SPINE.md:152`) and AD-18's Scoring bullet (`:168`) say `verify_dates.py` calls `effective_status_at` of AD-18 — medium, verified. → defer (owner-side planning-doc sync: epic AC, AD-16, AD-18).
- BH2-4/V2-2 — the `tzdata` rationale "pinning locks the IANA version on CI Linux" is wrong: `zoneinfo` resolves from the system database first and only falls back to the `tzdata` package, and `Asia/Ho_Chi_Minh` is a fixed +07:00 zone with no DST, so version drift cannot change a result — verified in `api/rag/effective.py:19-20` and the spec's Code Map/Design Notes. → patch (code comment and spec wording corrected).
- BH2-11 — the new dependency's purpose is untested on Linux CI, where a system zone database always exists — verified. → patch (test clears `TZPATH` and re-resolves the zone through the package).
- BH2-5 — the round-1 note says `test_effective.py` carried 26 tests while the file collects 23 (737 → 734 suite delta) — low, verified; every KEEP-named case is present. → patch (record both counts in the Implementation Notes).
- BH2-6/V2-1 — the guard's non-vacuity test only proves `rag/text.py` is scanned; reverting the scan root to `rag/` — the exact known-bad state — still passes every assertion, so the round-2 widening is unpinned — medium, verified (V2-1 reproduced the narrowed scan). → patch (assert one real module per top-level package, plus positive/negative controls for the predicate).
- BH2-7 — the enum wire values are never asserted; a typo in a member value passes every identity test and silently changes the strings 2.6b and the web render — low, verified. → patch (`tuple(member.value ...) == STATUS_LITERALS`).
- BH2-8 — carried BH-9/E-1/V-4: the no-arg clock test reads the wall clock twice and cannot distinguish a UTC default from a local-date implementation outside the 17:00–24:00 UTC window — low, verified; re-opened because a deterministic fix now exists. → patch (freeze `rag.effective.datetime`, assert the UTC argument and the resulting ICT date).
- BH2-9 — "status" vs "effective status": `PointPayload` deliberately carries `lifecycle` and `documents.status` exists, so "never a status field" reads as false — low. → reject-low (the story and AD-18:163 use "status" for effective status; `lifecycle` predates this story and is not date-derived; the new payload assertion names `effective_status` explicitly).
- BH2-10 — the no-column schema test returns `(0,)` equally when `public.documents` is absent — verified as written but not a live gap: sibling tests in the same module insert into the table and the migration fixture creates it, so a missing table fails the suite loudly. → reject.
- BH2-12 — carried BH-12: the Code Map cites `pythonpath` at `api/pyproject.toml:31`; it is line 32 — low, verified. → patch now (the same Code Map paragraph is edited for BH2-4, so the correction is free; pass-1's edit-avoidance rationale no longer applies).
- BH2-13 — the pass-1 BH-2 row claims the `build_filter`/`effective_status_at` agreement test is "neither delivered nor deferred"; Story 3.4's AC already mandates it over a 12-date fixture (`epics.md:2301-2303`) — verified. → correction: the BH-2 defer is withdrawn; the residual wording issue is BH2-2.
- BH2-14 — the `ValueError` precondition is only exercised with `d` inside the window, so a `not_yet_in_force` shortcut would pass — low, verified. → patch (add a `d < effective_date` case).
- BH2-15 — `today_ict`'s second guard branch (`tzinfo` present, `utcoffset()` None) has no test — low, verified. → patch (custom `tzinfo` returning None).
- BH2-16 — the Code Map promises later stories "may import `EffectiveStatus`", but the substring guard flags `EffectiveStatus.in_force` — medium, verified: the allowance is unimplementable for any consumer that branches on a member. → patch (scan AST string constants — member access is an import, not a literal — with controls added in BH2-6). Pass-1 BH-11's rebuttal referred to the substring scan and is narrowed accordingly: hardcoded literals are still caught; member-name re-derivation is outside literal scope and remains forbidden by the Never and the AC.
- BH2-17 — `GOLDEN`'s `law_id` is never used by the test body, and the epic's composition requirement — at least one of each outcome plus a null-expiry row (`epics.md:1235`) — is not asserted — low, verified. → patch (drop the unused parameter; add the composition test).
- E2-1 — a `datetime` (a `date` subclass) passed for a date parameter silently compares times of day and can misreport the effective day — low; the annotation and Design Notes pin `date`, every source (DATE column, Pydantic `date`, manifest) yields `date`, and a runtime guard would need its own tests for a contract violation. → reject-low (revisit if 2.6a/3.4 ever pass datetimes).
- E2-2 — near `datetime.max`, `astimezone` raises `OverflowError` — low, verified; only a pathological injected clock reaches it, and the standard library's exception is loud. → reject-low.

Route summary: no new bad_spec or intent_gap, so no loopback; the patches were applied in place. Carried pass-1 items: BH-3/BH-5/BH-7 verified applied in the re-derived tree; BH-1 still a defer; BH-2 withdrawn (BH2-13); BH-9/E-1/V-4 re-opened and patched (BH2-8); the other rejections stand.

## Design Notes

- Signature takes explicit dates `(effective_date, expiry_date, d)`, typed `date` not `datetime` (callers convert via `.date()`); `effective_date` is non-optional, so None raises `TypeError` naturally — no `unknown` state in product. Decoupled from `IngestDocument` (`stages.py:130-140`) and the future admin Document model; 2.6b and Epic 3 pass their own fields.
- `ValueError` guards: naive `now` (machine-local zone would silently shift "today" off-ICT on dev/CI boxes) and `expiry_date < effective_date` (loud for 2.6a's in-memory upload validation).
- 2025-12-31T17:30Z is 2026-01-01T00:30 ICT (+07:00) — the clock ACs exercise the UTC→ICT midnight crossing, including the composed call that 2.6b's badges make. `tzdata` is the pure-Python IANA fallback used when no system zone database exists (Windows); it never overrides a system database on Linux, so a `TZPATH`-clearing test pins the fallback itself.

## Verification

**Skills to load before implementation:** `python-testing-patterns` (new api tests).

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- expected: green; re-derive the pass/skip baseline from a pre-change run (the 987/3 figure is stale). DB-backed schema tests need local pgvector Postgres via `DATABASE_URL` and skip without it — run them before claiming green (precondition per `story-2-4/runbook.md`).
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: green (root suite; unaffected).
