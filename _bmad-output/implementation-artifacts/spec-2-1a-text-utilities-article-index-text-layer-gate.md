---
title: 'Story 2.1a: Text Utilities, Article Index & Text-Layer Gate'
type: 'feature'
created: '2026-10-24'
status: 'done'
baseline_commit: '9023af02de1f2ca0eaa0a63a9d9a1246f3176869'
route: 'dispatch'
review_loop_iteration: 3
story_key: '2-1a-text-utilities-article-index-text-layer-gate'
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every later ingest stage (chunking, tokenizing, indexing, seeding) needs one canonical implementation of text normalization, article indexing, and the PDF text-layer gate. Today that logic exists only as frozen `work/` tooling with no tokenizer, no line spans on `Article`, and no gate — and `api/` has neither `underthesea` nor `pymupdf` as dependencies.

**Approach:** Promote `work/tools/{textutil,article_pages,check_pdf}.py` into `api/rag/` as the canonical copies (`work/` stays untouched), add a new `tokenize()` with golden I/O tests, give `Article` line spans into the cleaned stream, and define the redefined text-layer + 50 MB gate in `parse.py` — with the work/ test suite moved along and a boundary test enforcing the import rules (AD-7).

## Boundaries & Constraints

**Always:**
- `work/` is frozen history — never modify, move, or repackage anything under it; `work/tools/verify_dates.py` keeps its local `textutil`.
- Pinned stack versions: `underthesea==9.5.0`, `pymupdf==1.28.2` added to `api/pyproject.toml`; regenerate `uv.lock` (CI runs `--locked`).
- Only `api/rag/text.py` imports `underthesea`/`unicodedata`; no product module imports `work/`.
- Gate: accept iff ≥ 90% of non-blank pages have a text layer; truly blank pages (no non-whitespace text AND no images) are excluded from the denominator; image-only pages count as non-blank exactly like any page without a text layer (purely ratio-based, no veto); size limit 52,428,800 bytes checked before parse.
- `no_text_layer`, `file_too_large`, `no_articles_found` are job failure codes (string constants in `parse.py`), never HTTP codes; UI strings are Story 2.7's.
- Canonical `norm_article_id` additionally strips a trailing clause reference (`khoản N`) so `"Điều 5 khoản 2"` → `"5"` (story AC); the frozen `work/` copy keeps its old behavior.

**Never:**
- Do not touch `api/rag/contracts.py` beyond the owner-approved `_nfc` delegation to `rag.text.nfc` (decision 2026-10-24); do not touch `api/app/**`, `api/db/migrations/`, CI workflows, or `tests/` at repo root.
- No CLI entry points in promoted modules (`check_pdf.main`/`write_reports`, `article_pages.main`/`dump` stay in `work/`).
- No chunking, ingest jobs, or contract additions — those are Stories 2.1b/2.3a/2.6a.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| HAPPY_PATH | 10 non-blank pages, 9 with text layer | Accepted; result lists the 1 page without text | N/A |
| BELOW_RATIO | 10 non-blank pages, 8 with text | Rejected | `no_text_layer`, reason "không đủ 90% trang không trắng có lớp chữ" |
| BLANK_EXCLUDED | 2 truly blank + 8 text pages | Accepted with ratio 8/8 (blank pages not in denominator) | N/A |
| IMAGE_ONLY_PAGE | 8 text pages + 1 image-only page + 1 other page without text (10 non-blank total) | Rejected — the image page is counted as non-blank, sinking the ratio to 8/10 | `no_text_layer` |
| ALL_BLANK | PDF whose every page is blank | Rejected | `no_text_layer` |
| ZERO_PAGES | 0-page PDF | Rejected | `no_articles_found` |
| SIZE_EDGE | Exactly 52,428,800 bytes | Accepted (parsed normally) | N/A |
| SIZE_OVER | Any size above the limit (limit + 1 byte) | Rejected before parse | `file_too_large`, detail `{size_bytes, limit_bytes}` |

</frozen-after-approval>

## Code Map

- `work/tools/textutil.py` — source for `nfc`/`norm_law_id`/`norm_article_id` (incl. `_LOOKALIKES` Ð→Đ, ð→đ). Promote behavior verbatim except the clause-stripping extension to `norm_article_id` (story AC). Do NOT promote `read_json_or_jsonl`/`write_json_or_jsonl`.
- `work/tools/article_pages.py` — source for `Line`, `Article`, `Chapter`, `ArticleIndex`, `extract_page_lines`, `remove_headers_footers(edge=2, min_ratio=0.5)`, `find_candidates`, `build_index`, `index_pdf`. Change: import `nfc`/`norm_article_id` from `rag.text`; add `start_line`/`end_line`/`text` to `Article`; CLI `main`/`dump` stay in `work/`.
- `work/tools/check_pdf.py` — source for `PageInfo`, `PdfReport`, `check_page(min_chars=200)`, `check_pdf(scanned_file_ratio=0.30)`, `check_folder`. Drop `main`/`write_reports`. Semantics unchanged (diagnostic tooling); the ingest gate lives only in `parse.py`.
- `work/tools/tests/` — `test_article_pages.py` (11 tests), `test_check_pdf.py`, `conftest.py` (`pdf_dir` session fixture) + `make_synthetic_pdfs.py` generate synthetic PDFs per session; `FONT_CANDIDATES` already lists Linux/Mac paths before Windows arial, but CI determinism needs a vendored font. Adapt into `api/tests/`, do not delete the originals.
- `api/rag/` and `api/rag/ingest/` — exist as empty package placeholders (spine layout pins `text.py` in `api/rag/`, `parse.py`+`article_index.py` in `api/rag/ingest/`); add the four modules there (`check_pdf.py` joins `ingest/` — closest sibling of its future consumers, verify/seed stages).
- `api/pyproject.toml` — runtime deps currently lack `underthesea` and `pymupdf`; add the two pinned versions; `uv lock` to refresh the workspace lockfile.
- `api/tests/` — pytest config `testpaths=["tests"]`, `pythonpath=["."]`; tests import via top-level packages (`from rag.text import ...`); no shared conftest yet (2.1a adds one for the `pdf_dir` fixture). Vietnamese literals are fine inline.
- `api/rag/contracts.py` — only the `/v1/ask` stream contract; do not add ingest types here.
- `.github/workflows/ci.yml` — `unit` job runs `uv run --locked --project api pytest -q api/tests`; new tests are picked up automatically, no CI change.
- `_bmad-output/implementation-artifacts/epic-2-context.md` — epic-level constraints (ingest path, frozen stack, boundary rule).

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/text.py` -- new module: promote `nfc`/`norm_law_id`/`norm_article_id` from `work/tools/textutil.py`, with the clause-stripping extension to `norm_article_id` (also when followed by `,`/`;`: `"Điều 5 khoản 2,"` → `"5"`), + new `tokenize(text, tokenizer) -> list[str]` (lazy `underthesea` import; `word` = underthesea word units, `syllable` = regex `[0-9a-zà-ỹđ]+`, both after NFC + lowercase) -- canonical text utils (AD-7).
- [x] `api/rag/ingest/article_index.py` -- promote `work/tools/article_pages.py` (library only) with `start_line`/`end_line` on `Article` and `text` = `" ".join(cleaned_lines[start:end])`; `index_pdf` accepts a `file=` kwarg without a TypeError; docstrings document every boundary kind that truncates a span (article/chapter/section/appendix/end, incl. `Candidate.kind == "end"`) and point ingest callers at `parse_pdf`; the `candidates` field comment states that `to_dict()` omits debugging fields -- line spans anchor every Article into the cleaned stream.
- [x] `api/rag/ingest/parse.py` -- new module owning the gate: size check (on the same opened handle that is parsed) → page count → text-layer check → line extraction → cleaning (page markers `^=====PAGE \d+=====$`, footnote blocks first, then headers/footers) → `ArticleIndex`; returns `ParseResult(index, cleaned_lines, pages_without_text, detail)`; raises `IngestFailure(failure_code, reason, detail)`; constants `no_text_layer`/`file_too_large`/`no_articles_found`; zero articles after indexing → `no_articles_found`; missing, unreadable, encrypted (`needs_pass`), or page-iteration-failing PDFs all raise `IngestFailure` — no raw exception escapes the entry point; derive `NO_TEXT_LAYER_REASON` from `MIN_TEXT_PAGE_PERCENT`; single sorted extraction with per-page classification from that extraction using `MIN_TEXT_LAYER_CHARS` (200, non-whitespace chars, constant defined once in `check_pdf.py` and imported); `no_articles_found` `detail` carries a stable `cause` discriminator (`encrypted`/`zero_pages`/`unreadable`/`no_headings`/`internal` for unexpected non-PyMuPDF exceptions); success `detail` includes `footnote_lines_removed`, `header_footer_lines_removed` (computed in `parse.py` from line totals — no change to the promoted function's signature), and gate stats (`text_pages`, `non_blank_pages`); docstrings state the true order (classification from the extracted lines, cleaning after the gate decision) -- the single parse entry point later stages call.
- [x] `api/rag/ingest/check_pdf.py` -- promote library functions of `work/tools/check_pdf.py` (no CLI, semantics unchanged); define `MIN_TEXT_LAYER_CHARS = 200` here (next to `min_chars`) for `parse.py` to import; docstrings note the diagnostics keep the frozen 30%-scanned semantics and that the ingest gate lives only in `parse.py` (their `has_text_layer` can disagree with the gate on stamped PDFs) -- page-level text/image/table facts for verify/seed diagnostics.
- [x] `api/pyproject.toml` + `uv.lock` -- add `underthesea==9.5.0`, `pymupdf==1.28.2`; run `uv lock` -- api gains the pinned text/PDF deps.
- [x] `api/tests/fixtures/` + `api/tests/conftest.py` -- copy + adapt `make_synthetic_pdfs.py` and the `pdf_dir` session fixture from `work/tools/tests/conftest.py`; vendor a free Vietnamese-capable font (e.g. DejaVu Sans) under `fixtures/fonts/` and prepend it to `FONT_CANDIDATES`; the font binary must be git-tracked with the change and a test must assert `find_font()` selects the vendored path -- synthetic-PDF tests pass on any CI runner.
- [x] `api/tests/test_text.py` -- golden I/O table for `tokenize` (both tokenizers) + the `nfc`/`norm_law_id`/`norm_article_id` AC cases incl. `"Điều 5 khoản 2"` → `"5"`, `"Điều 5 khoản 2,"` → `"5"` and `"Điều 5, khoản 2"` → `"5"`, plus a subprocess test asserting `import rag.text` leaves `underthesea` out of `sys.modules`; write U+200B as an `​` escape in source and tests (no invisible literals) -- pins the tokenizer and normalization contracts.
- [x] `api/tests/test_article_index.py` -- adapt `work/tools/tests/test_article_pages.py` (11 tests) to `rag.ingest.article_index` + non-tautological line-span assertions, plus: signature block excluded from the last Article's text with its `end_line` pinned before it, for the `Luật này...Quốc hội`, `Nơi nhận:`, `TM.` and `KT.` alternatives; a `RE_SECTION` boundary case; the `max_quote_lines=400` quote-reset case; the final Article's `end_line == len(stream)`; weak-candidate tests for rejection (terminal cross-reference) AND acceptance (prev_num and prev_num+1 continuations, reason asserted); a synthetic doc with articles 3, 3a, 3b, 4 (order, spans, `get("3a")`); end-candidate cases (one before the last article + one after; two signature-like lines after the last article); straight double-quote tests (quoted headings rejected; valve reset with straight quotes); `Chapter.title` and chapter-I assignment assertions; a multi-appendix `end_page` test; a `to_dict` serialization-shape test; a `remove_headers_footers` boundary test (second edge line repeated on exactly half the pages) -- behavior parity with frozen work/.
- [x] `api/tests/test_check_pdf.py` -- adapt `test_check_folder` -- behavior parity.
- [x] `api/tests/test_parse.py` -- unit tests for every I/O-Matrix row + cleaning (markers, headers/footers, footnotes) + line-span invariant + `IngestFailure` payload contract, plus: corrupt/truncated, missing-path, and encrypted-PDF failure tests pinning the exact `failure_code`/`reason`/`detail`; a multi-page fixture with a repeated footnote separator; the trailing-separator case; hyphen-separator, top-half-separator-never-cuts, only-line-separator, numbered-form-rows-below-rule (not cut), and heading-below-separator parametrized cases incl. `"Điều 9"` and `"Điều"` (bare/split forms); stamp-only pages and an all-image-with-stamps PDF (no false text layer); a marker-only page excluded from the gate counts; a single-page marker cleaning test; threshold-boundary tests at exactly 200 and 199 non-whitespace chars; monkeypatch tests for page-count/page-iteration failures and the entry-point handler (`cause: internal`); literal pins for `52_428_800`, the three failure codes and the Vietnamese reason text; gate stats asserted in success `detail`; parse-path integration tests over `luat_99_2024.pdf`, `luat_100_2024_sua_doi.pdf` (accepted, chapters/appendices present) and `scanned_nghi_dinh.pdf` (`no_text_layer`) -- gate is fully pinned.
- [x] `api/tests/test_boundary.py` -- AST scan of `api/**` (excl. the specific test roots `api/tests`/`api/integration_tests` and dot-directories): only `api/rag/text.py` imports `underthesea`/`unicodedata`; no module imports `work`; `importlib.import_module` and `__import__` string literals naming a forbidden module are flagged too (negative test); the scan uses the shared `FORBIDDEN_ROOTS` constant (no hardcoded duplicate sets) -- enforces AD-7 boundary.
- [x] `api/rag/contracts.py` + `api/tests/test_stream_contract.py` -- delegate `_nfc` to `rag.text.nfc` (remove the module's `unicodedata` import) with a comment stating the full semantics; narrow the docstring to the fields that actually use the alias (`message_vi` stays a plain `str`); add one contract test pinning the canonical normalization (look-alike `Ð`→`Đ`, NBSP→space) through `NfcStr` on at least two text fields -- the owner-approved delegation is pinned, not just implied.

**Acceptance Criteria:**
- Given `work/tools/{textutil,article_pages,check_pdf}.py`, when promoted, then `api/rag/text.py` exports exactly `nfc`, `norm_law_id`, `norm_article_id`, `tokenize`; `api/rag/ingest/article_index.py` exports `Article` (with `start_line`/`end_line`) and `ArticleIndex`; `api/rag/ingest/parse.py` owns the text-layer gate; all promoted tests pass.
- Given a golden fixture table, when `tokenize(text, tokenizer)` runs, then output matches exactly for `word` (underthesea word units) and `syllable` (`[0-9a-zà-ỹđ]+`), applied after NFC and lowercase.
- Given a NFD string, when `nfc()` runs, then the result is composed NFC and compares equal to the precomposed form; given `" 52/2014/QH13 "` and `"52/2014/qh13"`, when `norm_law_id` runs, then both yield the same normalized id; given `"Điều 5a"` and `"Điều 5 khoản 2"`, when `norm_article_id` runs, then results are `"5a"` and `"5"`.
- Given a fixture with repeating headers/footers and `=====PAGE n=====` markers, when parse runs, then the cleaned stream contains neither the markers nor the repeating header/footer lines.
- Given a fixture with a footnote block at a page bottom, when parse + `ArticleIndex` run, then footnote text appears in no `Article.text` and the removed line count is recorded in `ParseResult.detail`; chunk-text absence is verified end-to-end in Story 2.1b (chunk text derives from `Article.text`).
- Given any `Article` in a fixture, when its span is checked, then `Article.text == " ".join(cleaned_lines[start_line:end_line])`, the title line sits at `start_line`, spans are monotonic and non-overlapping, and each `end_line` ends at the nearest boundary (next Article, structural heading, or end of stream) — equal to the next Article's `start_line` whenever no structural heading intervenes.
- Given a size-gate rejection, when the failure is raised, then `IngestFailure` carries `failure_code="file_too_large"` and `detail == {size_bytes, limit_bytes}` — the payload contract Story 2.3a persists into `ingest_jobs` rows (job rows are not written in 2.1a).
- Given a missing, corrupt, truncated, or encrypted PDF path, when `parse_pdf` runs, then an `IngestFailure` with a job failure code is raised — no raw exception escapes the entry point.
- Given the product import graph, when the boundary test runs, then only `api/rag/text.py` imports `underthesea`/`unicodedata` and no product module imports `work/`.
- Given the whole suite, when `uv run --locked --project api pytest -q api/tests` runs, then every new and existing api test passes, and the untouched `work/tools/tests` still pass in the work/ environment.

## Implementation Notes

- 2026-10-24 (owner-approved): `api/rag/contracts.py` `_nfc` now delegates to `rag.text.nfc` so the AD-7 boundary (only `rag/text.py` imports `unicodedata`) holds repo-wide; its `unicodedata` import was removed and `test_boundary.py` asserts the strict rule. Contract tests re-verified green.
- 2026-10-24 (owner-approved): line-span AC amended — `end_line` ends at the nearest boundary (next Article, structural heading, or end of stream), equal to the next Article's `start_line` only when no structural heading intervenes.
- `test_parse.py` covers the IMAGE_ONLY matrix row with 8 text + 2 image-only pages (same 8/10 semantics as the matrix's 8 text + 1 image + 1 other-no-text composition).

## Spec Change Log

- 2026-10-24, loopback 1 — triggered by review pass 1 (bad_spec: footnote heuristic, findings V2/E4/B6/B2; failure contract, findings E1/E2/B7/V3; verification gaps V1/B11).
  - Amended: Design Notes footnote heuristic (remove BEFORE header/footer removal; trailing separator removed; refuse cut when a structural heading follows); parse.py task (missing/unreadable/encrypted/page-failure inputs raise `IngestFailure`, reason derived from threshold constant); article_index/text/fixtures/test tasks (file= kwarg, docstring accuracy, clause punctuation, font tracking + selection test, signature-block/RE_SECTION/max_quote_lines/final-end_line assertions, corrupt/encrypted/missing-path tests, multi-page footnote fixture, boundary root matching, contracts normalization pin).
  - Known-bad state avoided: footnotes leaking into `Article.text` on multi-page documents with a repeated separator; raw exceptions escaping `parse_pdf`; the signature block entering the last Article's text.
  - KEEP (must survive re-derivation): text.py structure, `__all__`, lazy `underthesea` import, `_LOOKALIKES`, clause-ref regex approach, and the golden table incl. NFD+case parametrization; the `Article` line-span design (start_line/end_line/text) and the amended span AC wording; the parse gate order and `ParseResult`/`IngestFailure` shapes and failure-code constants; the library-only `check_pdf` promotion with unchanged semantics; the AST boundary-test approach; the synthetic fixture generator + `EXPECTED` and vendored-font-first `FONT_CANDIDATES`; the `contracts.py` delegation to `rag.text.nfc`; all eight I/O-matrix tests; pinned deps `underthesea==9.5.0`/`pymupdf==1.28.2` + regenerated `uv.lock`.

- 2026-10-24, loopback 2 — triggered by review pass 2 (bad_spec: gate classification B2-1, footnote-shaped requirement B2-5; pre-verified gaps V2-1..V2-4; folds B2-6/8/9/11-16, E2-5).
  - Amended: Design Notes gate (shared `check_page` classification, 200-char text-layer threshold, true order wording) and footnote heuristic (footnote-shaped requirement, no-rule limitation); parse/test tasks (failure-code pins, rich-fixture parse tests, stamp/marker gate tests, separator parametrization, weak-candidate and RE_END-alternative assertions, `cause` discriminator, importlib boundary, lazy-import subprocess test, `to_dict`/docstring accuracy, chapter/appendix assertions).
  - Known-bad state avoided: page-number stamps counted as a text layer (scanned PDFs with stamps passing the gate and failing as `no_articles_found`); fill-in form rules cutting legitimate content; phantom articles from terminal wrapped cross-references; untested gate/cleaning branches shipping green.
  - KEEP (must survive re-derivation): everything logged in loopback 1's KEEP, plus: the round-2 footnote order (markers → footnotes → headers/footers), heading guard, trailing-separator removal and failure-contract wrappers (`_file_size`/`_open_pdf`/`_page_count`/`_extract_pages`); the `_CLAUSE_REF` regex covering `"Điều 5 khoản 2,"` and `"Điều 5, khoản 2"`; the contracts delegation + pinning test; the vendored font + `find_font` selection test + license file; all matrix-row tests.


- 2026-10-24, loopback 3 — triggered by review pass 3 (bad_spec: classification B3-1/B3-2/B3-11, footnote form-cut B3-3; pre-verified gaps V3-1..V3-5; folds B3-6..10/12-14/17/18, E3-2/E3-3).
  - Amended: Design Notes gate (single sorted extraction, constant defined once in `check_pdf.py`, non-whitespace counting, size on the opened handle) and footnote heuristic (colon-based form refusal, only-line separator); parse/check_pdf/contracts/test tasks as listed in the triage rows.
  - Known-bad state avoided: whitespace-only pages passing the 200-char threshold; numbered form rows cut as footnotes; the gate classifying text different from the indexed text; internal defects mislabeled `unreadable`; threshold/guard/handler boundaries drifting with a green suite.
  - KEEP (must survive re-derivation): everything logged in loopbacks 1-2's KEEP, plus: the `cause` discriminator set, the `_FOOTNOTE_MARKER` approach, the single-entry-point wrapper structure, and the rich-fixture parse tests.

## Review Triage Log

Pass 1 (2026-10-24) — layers: blind-hunter (B), edge-case-hunter (E), verification-gap (V; gap findings pre-verified, "other" items O1-O3 merge into V2/B1/E1):

- E1 parse.py:127 stat() outside try — medium, verified: raw FileNotFoundError escapes the IngestFailure contract. → bad_spec fold (failure-contract completion).
- E2 parse.py encrypted PDF — medium, verified: pymupdf.open accepts encrypted files; page_count/page access raises raw ValueError. → bad_spec fold.
- E3 check_pdf.py check_folder aborts on one bad PDF — low, verified; pre-existing frozen work/ parity behavior. → defer.
- E4 parse.py:102 trailing separator (cut+1<len) keeps separator in Article.text — medium, verified by code. → bad_spec (footnote group).
- E5 text.py clause-ref followed by "," ";" not stripped — low, verified: "Điều 5 khoản 2," → "5 khoản 2,". → fold (rstrip punctuation).
- E6 article_index.py index_pdf(**kwargs) file= kwarg → TypeError — low, verified. → fold (pop file kwarg).
- E7 article_index.py bare-number edge lines dropped as page numbers — low, verified; frozen work/ heuristic. → defer.
- E8 test_boundary.py scans dot-dirs (.venv) — low, verified (no api/.venv today); hypothetical false-failure. → fold (skip dot-dirs, match specific roots).
- E9 split-heading title at start_line+1 vs frozen AC wording — rejected: fix would edit the frozen AC; no behavioral defect (test pins single-line headings).
- B1 DejaVuSans.ttf untracked/absent from diff — low, verified (git status ??); vendoring promise undelivered at commit. → fold (track font + find_font selection test).
- B2 remove_footnote_blocks cuts headings below separator — medium, verified by code: structural heading after a separator would be dropped. → bad_spec (footnote group, heading guard).
- B3 index_pdf/extract_page_lines public bypass of gate/cleaning — low, verified: exported surface could anchor chunks to text parse_pdf removes; no current caller. → fold (docstring points to parse_pdf).
- B4 _is_continuation too broad drops articles after numbering gap — medium, verified: frozen work/ heuristic; parity-bound. → defer.
- B5 remove_headers_footers deletes repeated body lines on 2-page docs — low, verified: frozen work/ behavior. → defer.
- B6 trailing separator retained (docstring contradiction) — medium, same defect as E4. → bad_spec (footnote group).
- B7 parse failure paths incomplete + raw pymupdf text in detail — medium, verified: same family as E1/E2. → bad_spec fold.
- B8 no page-count bound for 50 MiB PDFs — rejected low: unlikely in everyday use; a cap is new surface/decision not in intent.
- B9 contracts _nfc now does lookalike/NBSP/ZWSP for all fields, untested/under-documented — low, verified: owner-approved delegation; needs a pinning test + accurate comment. → fold.
- B10 article_index docstring understates boundary kinds; Candidate.kind omits "end" — low, verified. → fold (docstring accuracy).
- B11 fixture-built boundary cases untested (signature block, RE_SECTION, max_quote_lines, final end_line) — medium, verified (superseded by V1). → fold.
- B12 heading regexes reject uppercase suffixes "15A" — low, verified: frozen work/ regex; changing breaks index parity with frozen corpus artifacts. → defer.
- B13 nfc leaves BOM/soft hyphen — low, verified: frozen work/ normalization; parity-bound. → defer.
- B14 tokenize format="list" relies on underthesea no-op — false: default list return is the intended behavior; golden tests pin output; no harm.
- B15 NO_TEXT_LAYER_REASON hardcodes "90%" separate from MIN_TEXT_PAGE_PERCENT — low, verified: drift risk. → fold (derive from constant).
- B16 boundary scan skips any "tests" segment — low, verified: future api/rag/tests would escape. → fold (match specific roots).
- B17 50 MiB test writes real payload each run — rejected low: works correctly; monkeypatching would stop testing the real constant.
- B18 to_dict/mean_chars/scanned_ratio/detect_tables=False untested — rejected low: thin dataclass surface, no demonstrated defect; adding tests is scope creep.
- V1 last Article's end boundary unpinned; signature block can enter Article.text — medium, pre-verified (RE_END disabled → all 25 tests still pass; signature lines enter Article 8 text). → fold (assertions).
- V2 footnote verified only on single page; repeated separator consumed as footer first — medium, pre-verified (two-page reproduction: count 0, footnote in Article.text). → bad_spec (footnote group, root cause).
- V3 unreadable-PDF failure path untested — medium, pre-verified (no test supplies corrupt input to parse_pdf). → bad_spec fold (failure contract + tests).
- O1 vendored font missing from change — same as B1. → grouped.
- O2 multi-page footnote removal unreliable — same root as V2. → grouped.
- O3 missing path not mapped to IngestFailure — same as E1. → grouped.


Pass 2 (2026-10-24, loopback 1) — layers: blind-hunter (B2), edge-case-hunter (E2), verification-gap (V2; gap findings pre-verified):

- B2-1 parse.py gate counts page furniture (page-number stamps) as a text layer — medium, verified (reproduced with stamped image-only PDFs; code counts any non-marker line). → bad_spec (gate classification: shared 200-char threshold via check_page).
- B2-2/E2-4 check_pdf lets raw PyMuPDF errors escape on encrypted PDFs during page iteration — carried from pass-1 E3 (defer): same location and claim, code unchanged. No re-processing.
- B2-3 header/footer removal deletes real structural headings repeated as running headers — low, verified (reproduced); frozen work/ heuristic. → defer.
- B2-4 RE_END misses standalone signature titles (CHỦ TỊCH QUỐC HỘI without the promulgation sentence) — low, verified (reproduced); frozen work/ RE_END. → defer.
- B2-5 footnote cut can remove real form content below a fill-in rule; no-rule footnotes unhandled — medium, verified (reproduced). → bad_spec fold (footnote-shaped requirement + documented no-rule limitation).
- B2-6 corrupt/truncated failure tests assert only code membership — low, verified. → fold (pin exact code/reason/detail).
- B2-7 no corpus-level parity test on a real PDF — low, verified (CI cannot reach gitignored corpus data); round-1 manual real-PDF parity check is recorded in Implementation Notes; automated corpus parity belongs to Story 2.4. → reject low (fix requires committing corpus data).
- B2-8 parse_pdf never exercised on the rich synthetic fixtures — low, verified. → fold (parse-path tests over luat_99/100/scanned).
- B2-9 to_dict drops candidates despite the "debugging/dumps" comment; untested — low, verified. → fold (comment fix + serialization test).
- B2-10 Section/Part structure detected then discarded; 2.1b needs the hierarchy — medium, verified; story AC requires only Article/ArticleIndex. → defer (handoff note for 2.1b planning).
- B2-11 boundary test bypassable via importlib.import_module strings — low, verified. → fold (handle importlib string literals).
- B2-12 lazy underthesea import unverified — low, verified. → fold (subprocess test).
- B2-13 nfc docstring overstates invisible-char handling — low, verified (BOM/soft-hyphen behavior deferred in pass 1; docstring must match). → fold (narrow docstring).
- B2-14 parse docstrings contradict code order/cleaning claims — low, verified. → fold (docstring accuracy).
- B2-15 no_articles_found overloaded across failure causes — low, verified; 2.3a retry/UI needs a stable discriminator. → fold (detail gains a cause key).
- B2-16 chapter titles and chapter-I assignment untested — low, verified. → fold (assertions).
- B2-17 appendices untyped + multi-appendix end_page untested — low, verified (dataclass refactor rejected as scope creep/parity). → fold (multi-appendix test only).
- E2-1 uppercase suffix ĐIỀU 15A — carried from pass-1 B12 (defer): same location and claim. No re-processing.
- E2-2 quote chars ‘ ’ ‹ › untracked in quoted-amendment detection — low, verified; frozen work/ OPEN_QUOTES. → defer.
- E2-3 blank pages dilute the header-repeat ratio — low, verified; frozen work/ behavior. → defer.
- E2-5 spec/design-notes order (ratio before extraction) contradicts the code — low, verified (gate decision order is correct; wording only). → fold (spec wording fix).
- V2-1 weak-candidate rejection untested; terminal cross-reference ships as a phantom article — medium, pre-verified (mutation: suite stays green, phantom article 5 appears). → fold (test with terminal cross-reference input).
- V2-2 page-marker filtering masked by header/footer removal — medium, pre-verified (never-matching _PAGE_MARKER: suite green; marker survives on single-page PDFs; marker-only pages count as text). → fold (single-page marker test + marker-only gate test).
- V2-3 signature test covers one RE_END alternative only — medium, pre-verified (narrowed RE_END: suite green; Nơi nhận: block enters Article 2 text). → fold (Nơi nhận:/TM./KT. assertions).
- V2-4 footnote separator variants untested (hyphen, top-half, each structural-heading kind) — medium, pre-verified (three mutations ship green). → fold (parametrized tests).
- V2-other starts_quoted branch vacuously tested — low, verified; no behavior gap (inside-quote rejection pinned elsewhere). → reject low.


Pass 3 (2026-10-24, loopback 2) — layers: blind-hunter (B3), edge-case-hunter (E3), verification-gap (V3; gap findings pre-verified):

- B3-1 check_pdf counts internal spaces/newlines toward the text-layer chars — medium, verified (probe: 101 single-char lines yield chars=201 and pass the gate); deviates from the spec's "non-whitespace". → bad_spec (classification rework).
- B3-2 MIN_TEXT_LAYER_CHARS=200 duplicated in parse.py and never passed to check_page — low, verified; drift with no failing test. → bad_spec fold (constant defined once in check_pdf, imported by parse).
- B3-3 numbered form rows below a rule are cut as footnotes — medium, verified (probe: "1. Họ và tên: ..." rows removed); the footnote-shaped rule is too permissive. → bad_spec (colon-based form refusal).
- B3-4 norm_article_id extended forms (clause+point, reversed order) unresolved; ArticleIndex.get("Dieu 5") misses diacritic-free headings; heading-form ids pinned weirdly — low, verified; beyond the story AC; frozen work/ parity. → defer.
- B3-5 _title_from_next borrows headings/numbers as titles — low, verified (probes); frozen work/ behavior. → defer.
- B3-6 weak-ACCEPTED branch (num == prev_num or prev_num+1) untested — low, verified. → fold (acceptance tests).
- B3-7 lettered articles (3a/3b) never accepted-path tested — low, verified. → fold (synthetic doc with 3, 3a, 3b, 4).
- B3-8 second/later end-candidate rejection branch unpinned — low, verified. → fold (before/after-last-article end cases).
- B3-9 externally visible literals (52_428_800, failure codes, reason text) never pinned — low, verified. → fold (literal pins).
- B3-10 catch-all mislabels internal defects as cause="unreadable" — medium, verified (any index/cleaning bug reported as unreadable PDF). → fold (cause="internal" for unexpected non-PyMuPDF exceptions + test).
- B3-11 page text extracted twice (gate count on unsorted text, index on sorted text); 2x cost up to 50 MiB — medium, verified. → bad_spec (single sorted extraction; classification from that text).
- B3-12 ApiError.message_vi bypasses NfcStr; docstring overstates — low, verified. → fold (narrow docstring; extend field coverage in the contract test).
- B3-13 test_boundary FORBIDDEN_ROOTS unused; __import__("underthesea") bypasses the scan — low, verified. → fold (use the constant; handle __import__ strings; negative test).
- B3-14 check_pdf diagnostics (has_text_layer, scanned_ratio) disagree with the ingest gate — low, verified (stamp-only PDF: diagnostics true, gate no_text_layer). → fold (document the divergence in check_pdf docstrings; diagnostics keep frozen semantics).
- B3-15 syllable regex [0-9a-zà-ỹđ]+ matches non-Vietnamese scripts (Greek) — rejected: the exact regex is pinned by the frozen story AC; changing it would edit the frozen block.
- B3-16 tests/test_repo_layout.py not extended with the new modules and dep pins — low, verified; the frozen Never forbids touching root tests/. → defer (owner-approved follow-up).
- B3-17 success detail lacks gate statistics and the header/footer removal count — low, verified; 2.3a job records need them. → fold (detail gains footnote_lines_removed, header_footer_lines_removed, text_pages, non_blank_pages).
- B3-18 literal U+200B in text.py and test_text.py instead of an escape — low, verified. → fold (escape it).
- E3-1 check_pdf encrypted PDF page-iteration crash — carried from pass-1 E3 (defer): same location and claim, code unchanged. No re-processing.
- E3-2 size gate TOCTOU between path.stat() and pymupdf.open — low, verified; a file grown in between bypasses file_too_large. → fold (size checked on the same opened handle that is parsed).
- E3-3 a separator that is the page's only line survives (top-half skip wins) — low, verified. → fold (trailing-separator check before the top-half rule).
- V3-1 text-layer threshold boundary (200/199) unpinned; >= vs > drift ships green — medium, pre-verified (MIN_TEXT_LAYER_CHARS=201 or >=→>: suite green). → fold (boundary tests).
- V3-2 entry-point handlers for page-count/page-iteration failures untested — medium, pre-verified (deleting handlers: suite green). → fold (monkeypatch tests).
- V3-3 footnote heading-guard exercises 4 of 6 regexes (RE_ARTICLE_BARE, RE_DIEU_ALONE untested) — medium, pre-verified (removing either: suite green; heading line dropped). → fold (parametrize "Điều 9" and "Điều").
- V3-4 remove_headers_footers edge=2/min_ratio=0.5 boundary untested — medium, pre-verified (edge=1 / 0.75 / >: suite green). → fold (half-page second-line header test).
- V3-5 straight double-quote tracking never exercised — medium, pre-verified (deleting the branches: suite green; quoted headings accepted). → fold (straight-quote tests + valve case).


Pass 4 (2026-10-24, loopback 3) — layers: blind-hunter (B4, corpus-verified), edge-case-hunter (E4), verification-gap (V4; gap findings pre-verified):

- B4-1 gazette headers never removed: _shape() keeps page numbers/whitespace, ratio never reaches 0.5 on real corpus (1,607/4,885 articles in 41/49 PDFs carry CÔNG BÁO/Số) — medium, corpus-verified; frozen work/ heuristic, parity-bound. → defer (corpus-accuracy work belongs to Story 2.4).
- B4-2 Part headings are not span boundaries; "Phần thứ" lines leak into Article.text (15 corpus articles) — medium, corpus-verified; frozen work/ behavior; same root family as pass-2 B2-10. → defer (2.4 + 2.1b handoff).
- B4-3 RE_END misses Bộ luật prefix, VBHN verification blocks and unaccented Noi nhan (9/49 PDFs last articles absorb them) — carried from pass-2 B2-4 (defer): same location, extended claim with corpus evidence. No re-processing.
- B4-4 page-marker/footnote stages no-ops on real PDFs; footnote digits glued to headings/titles (Điều 426. ...408) — carried from pass-2 B2-5 (defer): the spec documents no-rule footnotes as out of scope. No re-processing.
- B4-5 gate counts long furniture (200+ chars) despite the "furniture never counts" note — rejected low: realistic furniture is far below 200 chars; a cover page with a long title legitimately has a text layer.
- B4-6 check_pdf counts internal whitespace while its constant/docstring say non-whitespace — low, verified; frozen diagnostics semantics must stay; fix the comments + pin with a whitespace test (grouped with V4-3). → patch.
- B4-7 inner wrappers catch all exceptions, labeling internal defects unreadable; _unreadable discards the exception — medium, verified; the spec's cause contract already says internal for non-PyMuPDF exceptions, the implementation deviated; trivial narrowing fix. → patch.
- B4-8 no_text_layer failure detail drops pages_without_text — low, verified. → patch.
- B4-9 FILE_TOO_LARGE_REASON says "50 MB" for a 50 MiB limit — low, verified. → patch.
- B4-10 zip(pages, image_counts) without strict silently truncates — low, verified; Python floor 3.12. → patch.
- B4-11 norm_law_id/norm_article_id coerce arbitrary objects via str() — low, verified; contract: accept str|int, raise TypeError otherwise. → patch.
- B4-12 text.py docstring cites a nonexistent scripts/validate_bm25.py — low, verified. → patch.
- B4-13 synthetic fixtures do not reproduce the corpus forms the ACs imply — low, verified; fixtures for the deferred heuristics (gazette header, Phần, VBHN, Bộ luật) would fail until 2.4. → defer.
- B4-14 AD-7 scan bypassable via aliased imports (import_module as im); docstring overstates scope — low, verified. → patch (track aliases; narrow docstring to api/).
- E4-1 _title_from_next borrows structural headings as titles — carried from pass-3 B3-5 (defer). No re-processing.
- E4-2 RE_END misses Bộ luật/chủ tịch lines — carried from pass-2 B2-4 (defer); same as B4-3. No re-processing.
- E4-3 check_pdf encrypted page-iteration crash — carried from pass-1 E3 (defer). No re-processing.
- E4-4 check_folder misses uppercase .PDF on POSIX — low, verified; frozen work/ glob semantics. → defer.
- E4-5 title-line-at-start_line claim for split headings — carried from pass-1 E9 (reject: fix would edit the frozen AC). No re-processing.
- V4-1 sorted reading-order extraction unobserved by any test — medium, pre-verified (sort=False: suite green). → patch.
- V4-2 file-size guard not pinned to the opened handle — medium, pre-verified (path-based stat: suite green). → patch.
- V4-3 check_page whitespace-counting parity claimed but unobserved — medium, pre-verified (non-whitespace count: suite green). → patch (grouped with B4-6).

## Design Notes

- `tokenize` is the shared word/syllable seam for 2.1b's `chunk_terms`; keep it pure (no IO) and import `underthesea` lazily so `api` startup stays fast. Unknown tokenizer mode raises `ValueError`.
- Gate order matters: size in bytes (checked on the same opened file handle that is parsed — no stat/open race) → 0 pages → `no_articles_found` → single sorted extraction → per-page classification from that extraction (blank = no non-whitespace text AND no images; a text layer = at least `MIN_TEXT_LAYER_CHARS` (200) non-whitespace characters counted from the extracted text) → `non_blank == 0` → `no_text_layer` → ratio `text_pages / non_blank >= 0.9`; the accepted result still lists `pages_without_text`; after index build, zero articles → `no_articles_found`. `MIN_TEXT_LAYER_CHARS` is defined once in `check_pdf.py` (next to its `min_chars`, same value) and imported by `parse.py` — no duplicated constant. Page furniture (page-number stamps, markers) never counts as a text layer. Image-only pages are non-blank pages without a text layer, purely ratio-based (owner-confirmed 2026-10-24). Cleaning happens only after the gate decision.
- Footnote heuristic: a separator row (`_{3,}` or `-{3,}`, optionally spaced) in the bottom half of a page starts a footnote block — the separator and every line below it are excluded from `Article.text` but remain in the original PDF; the removed line count goes to `detail` (policy per story notes). The cut applies only when the separator is the page's last line (checked before the top-half rule, so a separator that is the page's only line is removed too), or when at least one line below it is footnote-shaped (starts with a footnote marker: digits + `.`/`)`, or `*`/`†`), no structural heading (Điều/Chương/Mục/Phụ lục) appears below it, and no line below it contains `:` (form rows are `label: value`) — a fill-in rule above form content is not a footnote cut. Footnote removal runs BEFORE header/footer removal so a separator repeating on many pages is not consumed as a footer first. No-rule footnotes are out of scope (documented limitation). Tests cover single-page, multi-page (repeated-separator), hyphen-separator, top-half-separator, only-line-separator, numbered-form-rows, and heading-below-separator fixtures.
- `check_pdf` target path `api/rag/ingest/check_pdf.py` is not enumerated in the spine file list; it is additive (the AC requires the promotion) and sits with its future consumers. Its old scanned-ratio semantics stay as diagnostics — there is exactly one ingest gate, in `parse.py`.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` (repo root; on Windows prefix `PYTHONUTF8=1`) -- expected: all pass, including the new test modules.
- `uv run --locked --directory api python -c "import rag.text, rag.ingest.parse, rag.ingest.article_index, rag.ingest.check_pdf"` -- expected: imports succeed with pinned deps.
- `cd work && PYTHONUTF8=1 python -m pytest -q tools/tests` -- expected: all 165 tests still pass, proving `work/` is untouched.
