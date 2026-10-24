---
title: 'Story 2.1b: Legal-Structure Chunker'
type: 'feature'
created: '2026-10-24'
status: 'done'
baseline_commit: '6754556f1a5048bbe00784677487d7e877e31c40'
route: 'dispatch'
review_loop_iteration: 1
story_key: '2-1b-legal-structure-chunker'
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md', '{project-root}/_bmad-output/implementation-artifacts/story-2-1b/decision-record.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The ingest path (2.3a) and the seed (2.4) need Chunks for three layouts (`fixed`, `article`, `article_bc`) built from the 2.1a `ArticleIndex`, but no chunker exists; Part (Phần) and Subsection (Tiểu mục) headings are not detected, Section (Mục) membership and titles are discarded, and the signature block of every *Bộ luật* leaks into its last Article — so merges cannot respect the hierarchy and chunks would carry wrong text.

**Approach:** Add `api/rag/ingest/chunk.py` with one entry point `chunk(document, layout, config)`: hierarchical legal-structure chunks for `article`/`article_bc` (long Articles split Khoản → Điểm → overlapping token windows; tiny pieces and tiny Articles merged within one Part/Chapter/Section/Subsection with a `merge_record`), token windows for `fixed`, deterministic `uuid5` ids, thresholds from a required-key `api/config/chunking.yaml`. Extend the article index with the full hierarchy (Vietnamese layout per Luật 64/2025/QH15 Điều 7: Phần, Chương, Mục, Tiểu mục, Điều, Khoản, Điểm) and fix `RE_END` for *Bộ luật*.

## Boundaries & Constraints

**Always:**
- One implementation: every layout goes through `chunk(document, layout, config)`; no second chunker.
- `chunk_id = uuid5(doc_id, f"{layout}:{ordinal}")`, ordinals contiguous from 0 per (document, layout); same input → identical output.
- Every Chunk has ≥ 1 `article_id`. For `article`/`article_bc`, a Chunk with > 1 Article carries `merge_record = {reason, threshold, article_ids, chapter_ids}`; any merge carries one; `reason` ∈ {`tiny_clause`, `tiny_article`}. Merges never cross a Part, Chapter, Section or Subsection change. Every piece of a split Article keeps `article_ids=[id]`.
- No `article`/`article_bc` chunk exceeds `chunk.long_article_split_tokens` (body text, breadcrumb excluded).
- Chunks are built from `ArticleIndex.lines[start_line:end_line]` (line structure), so 2.1a cleaning holds end-to-end; `" ".join` of all pieces of an Article equals `Article.text` (windows: modulo overlap).
- Numbered lines inside quotes (`“…”`, straight `"`) never start a Khoản/Điểm (amendment text stays with its item). Khoản numbers need not be sequential.
- `fixed` is eval-only: token windows over the Articles' text in order, may span Articles, record every covered `article_id`, no `merge_record`.

**Owner decisions (2026-10-24):**
- Article title: the Article's heading line stays verbatim in its text; the title is stored in `chunks.article_title` and is not injected into any payload. Sole exception below (split pieces, `article_bc` only). The story AC "article_title … không nằm trong embedded text" is read accordingly.
- Breadcrumb (`article_bc`): document title > Part > Chapter > Section > Subsection (each with its title, absent levels skipped), then `"\n"`, then text. For a piece of a split Article not starting at the Article's heading, the breadcrumb also ends with `> Điều {id}. {title}`; for a Điểm piece not starting at its Khoản, additionally `> {Khoản lead-in}` (the Khoản text before its first Điểm). `article` layout carries no breadcrumb (keeps the V1a/V1b ablation clean).
- Split depth: Khoản → Điểm → overlapping token windows (`long_article_split_tokens` window, `split_overlap_tokens` overlap) — no oversized chunk.
- Placeholders: `long_article_split_tokens: 1200`, `tiny_clause_merge_tokens: 80`, `tiny_article_merge_tokens: 50` (owner: 200 would merge ~63% of corpus Articles, median 147), `fixed_window_tokens: 512`, `fixed_overlap_tokens: 64`, `split_overlap_tokens: 64`. Tuning deferred to week 3 (dev split only).
- 2.1a fixes in scope: `RE_END` gains "Bộ luật này (đã) được Quốc hội" and a standalone "CHỦ TỊCH QUỐC HỘI" line. VBHN footnote notes/glued footnote digits and the two absorbed Articles (BLDS 2005 Điều 710, NĐ 63/2011 Điều 6) are deferred to 2.4.

**Never:**
- No DB writes, embedding, `chunk_terms`, Qdrant payload or `doc_events` (2.2a/2.3a). No migrations, CI, `api/app/**`, `contracts.py` or `work/` changes. No threshold tuning.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LONG_ARTICLE | Article > split threshold, Khoản 1..4 | One piece per Khoản (heading + preamble attached to Khoản 1); pieces 2..n in `article_bc` carry `> Điều 5. Title` | N/A |
| LONG_CLAUSE | One Khoản > threshold with Điểm a)…e) | Split per Điểm; lead-in attached to a); `article_bc` breadcrumb of b)… ends with the lead-in | N/A |
| NO_STRUCTURE | Khoản/Điểm still > threshold, or no Khoản lines | Overlapping windows within that unit | N/A |
| TINY_PIECE | Split Article with a Khoản (or Điểm) < 80 | Joined with the next piece (last: previous); `reason='tiny_clause'` | N/A |
| QUOTED | Amendment item `1. Sửa đổi … như sau:` + `“a) … 2. …”` | Quoted lines never start a piece | N/A |
| TINY_ARTICLES | Adjacent Articles < 50 in one group | Merged greedily until ≥ 50; `reason='tiny_article'`; a lone tiny Article stays alone | N/A |
| BOUNDARY | Tiny neighbours across Chương/Mục/Tiểu mục/Phần | Not merged | N/A |
| REPEATED_PART | "Phần thứ hai" repeated after a page break | Not a new Part, not a span boundary | N/A |
| BOLUAT_END | "Bộ luật này đã được Quốc hội …" / "CHỦ TỊCH QUỐC HỘI" after the last Article | Excluded from the last Article | N/A |
| BAD_INPUT | layout `"foo"`; config missing key / non-int / ≤ 0 / overlap ≥ window | — | `ValueError` naming the layout/key |

</frozen-after-approval>

## Code Map

- `api/rag/ingest/article_index.py` -- `find_candidates` (~L204) emits article/chapter/section/appendix/end; `RE_CHAPTER`/`RE_SECTION` (~L48) already reject cross-refs like `Chương IX Phần này.` (no separator). Section titles are taken only from the same line, but corpus titles sit on the next line (use `_title_from_next` like chapters). `build_index` (~L337): accepted non-end candidates are span boundaries; `Article.chapter` = last preceding chapter. `_quote_delta` (~L184) is the quote tracker to reuse. `RE_END` (~L52).
- `api/rag/ingest/parse.py` -- `parse_pdf()` → `ParseResult(index, cleaned_lines, …)`; `_STRUCTURAL_HEADINGS` (~L70) footnote guard — add the new heading regexes.
- `api/tests/fixtures/make_synthetic_pdfs.py`, `api/tests/conftest.py` (`pdf_dir`) -- `luat_99_2024.pdf` (Chương I/II), `luat_100_2024_sua_doi.pdf` (quoted amendment) for end-to-end tests; unit fixtures via `index_lines(pages)`.
- `api/config/` -- package with `settings.py`; `chunking.yaml` lives here (`api/Dockerfile` copies `api/`). `pyyaml` is only transitive (6.0.3 in `uv.lock`).
- Corpus facts (survey 2026-10-24, 49 PDFs): Part lines only in BLDS 2005/2015, BLHS 2015 + VBHN — forms `Phần thứ nhất…bảy` / `PHẦN THỨ NHẤT…BẢY` alone on a line, title (caps) on the next line; Chương/Mục titles on the next line; `Tiểu mục N` in BLDS 2015 and Luật Giáo dục 2019; Khoản `^\d+\.\s+\S` (13,509), Điểm `^[a-zđ]\)\s` (12,309); 111 Articles non-sequential Khoản; clause starts glued mid-line ≈ 0.
- Spine `chunks` columns: `chunk_id, doc_id, layout, article_ids, breadcrumb, article_title, text, start_page, end_page` — mirror on `Chunk`.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/ingest/article_index.py` -- add `RE_PART` (`Phần|PHẦN` + `thứ|THỨ` + ordinal word(s), alone on the line or with `[.:–-] title`; OR `Phần|PHẦN` + a roman numeral ALONE on the line — a roman form followed by any text, e.g. form/exam lines `Phần I: Kiến thức chung…`, `Phần II. Tóm tắt…`, is never a heading) and `RE_SUBSECTION` (`Tiểu mục|TIỂU MỤC` + number) as candidate kinds `part`/`subsection`, titles from the same or next line (also for sections), and a next-line title is never borrowed from a structural heading line (apply the same `_heading_title` rule to chapters); a Part equal to the current Part is rejected (`reason="repeated part heading"`); both are span boundaries; `Article` gains `part`, `section`, `subsection` (last preceding accepted heading of that kind; a new Part resets chapter/section/subsection, a new Chapter resets section/subsection, a new Section resets subsection); `ArticleIndex` gains `headings` (ordered accepted part/chapter/section/subsection with `kind, number, title, line_idx`) for the breadcrumb; `RE_END` gains the two *Bộ luật* alternatives; update docstrings -- full hierarchy, no signature leak.
- [x] `api/rag/ingest/parse.py` -- add `RE_PART`, `RE_SUBSECTION` to `_STRUCTURAL_HEADINGS` -- footnote guard covers every heading.
- [x] `api/config/chunking.yaml` -- `chunk:` mapping with the six keys at the placeholder values + "placeholders, tuning deferred (week 3, dev split)" -- the config home.
- [x] `api/rag/ingest/chunk.py` -- `ChunkConfig` (frozen), `load_chunk_config(path=DEFAULT)` (strict: missing/unknown/non-int/≤0/overlap ≥ window → `ValueError`; an unreadable/missing file or malformed YAML is also re-raised as `ValueError` naming the path), `ChunkDocument(doc_id: UUID, title: str, index: ArticleIndex)`, `Chunk(chunk_id, doc_id, layout, ordinal, article_ids, chapter_ids, breadcrumb, article_title, text, start_page, end_page, merge_record)` + `embedded_text`, `count_tokens`, `LAYOUTS`, `chunk(document, layout, config) -> list[Chunk]` -- the single chunker.
- [x] `api/pyproject.toml` + `uv.lock` -- add `pyyaml==6.0.3`; `uv lock`.
- [x] `api/tests/test_chunk.py` -- every I/O-matrix row and AC; config tests (each key missing, bad values, shipped file = placeholders); determinism and id disjointness; a tiny Khoản next to a Khoản that was split by Điểm joins the adjacent Điểm piece when the sum fits the cap; tiny-article merging never exceeds the cap (config with `tiny_article_merge_tokens` close to the cap); an Article with Điểm but no Khoản splits per Điểm (lead-in = text after the heading); invariant sweep over all fixtures (incl. no chunk over the threshold); end-to-end `parse_pdf` → `chunk` on `luat_99`, `luat_100` and the 2.1a footnote fixture (footnote text in no chunk) -- pins the chunker.
- [x] `api/tests/test_article_index.py` -- Part (both cases, next-line title, roman form, repeated Part rejected, body/cross-ref lines like `Phần thứ hai của hợp đồng` and `Chương IX Phần này.` not headings, quoted Part rejected), Tiểu mục, section next-line title, hierarchy assignment and resets, Part/Tiểu mục as span boundaries, both `RE_END` additions, roman-with-text lines (`Phần I: Kiến thức chung, 60 câu hỏi`, `Phần II. Tóm tắt`) NOT headings while `PHẦN II` alone is, a Chapter with no title followed by `Mục 1` gets an empty title -- pins the index extension.
- [x] `api/tests/test_parse.py` -- extend the footnote heading-guard parametrization with `"Phần thứ hai"` and `"Tiểu mục 1"` -- the new guard entries are pinned.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- append: VBHN footnote notes + glued footnote digits and the two absorbed Articles → 2.4; "article_title not in Qdrant payload" check → 2.2a payload builder.

**Acceptance Criteria:**
- Given an `ArticleIndex` with Phần/Chương/Mục/Tiểu mục/Điều/Khoản/Điểm, when chunked as `article`, then each un-merged Chunk has exactly one `article_id` and its text lies inside that Article's span.
- Given all Chunks of every fixture, when the invariant runs, then no `article`/`article_bc` Chunk has > 1 Article without a `merge_record` and every merged Chunk's Articles share one (part, chapter, section, subsection).
- Given a Document, when chunked as `fixed`, then Chunks are windows of `fixed_window_tokens` stepping by `fixed_window_tokens - fixed_overlap_tokens` over the Articles' tokens, `article_ids` lists every covered Article in order, and the last window ends at the last token.
- Given the same Document, when chunked as `article` and `article_bc`, then the two have identical chunk count, `article_ids`, `text` and pages per ordinal; `article` has `breadcrumb == ""` and `embedded_text == text`; `article_bc` has `embedded_text == breadcrumb + "\n" + text`; `article_title` appears in an `article_bc` breadcrumb only for split pieces after the first.
- Given two parse + chunk runs, or two `doc_id`s with identical bytes, when compared, then ids are identical, respectively disjoint; ordinals are 0..n-1.
- Given the three layouts, when the chunker is called, then all go through `chunk()`.

## Implementation Notes

- 2026-10-24: implemented per spec; the implementation subagent's split of an Article with Điểm but no Khoản went straight to windows — fixed in verification to split by Điểm first (Design Notes recursion), with `test_article_without_khoan_splits_per_diem`.
- A rejected repeated Part heading (and its next-line title) stays inside the preceding Article's text (matrix: "not a new Part, not a span boundary"); removing such page furniture belongs with the 2.4 corpus-cleaning work.
- Tiny-piece joins are capped at `long_article_split_tokens` so the no-oversized-chunk rule always holds; a tiny piece next to a large one stays alone.
- Pass-1 verification (superseded by loopback 1): `uv run --locked --project api pytest -q api/tests` → 414 passed, 21 skipped (dev-env integration guards); root suite with the CI command (`--with pytest==9.1.1 --with fonttools==4.63.0`) → 104 passed, 1 skipped; `work/tools/tests` → 165 passed. Corpus smoke (49 manifest PDFs): 4,885 Articles; chunks fixed 2,610 / article 5,178 / article_bc 5,178; max article_bc chunk 1,200 tokens; 98 `tiny_clause` + 33 `tiny_article` merges; no last Article contains a signature block.
- 2026-10-24, loopback 1 re-derivation (code rebuilt from the amended spec): verification on my side — `api/tests` 436 passed / 21 skipped; root suite (CI command) 104 passed / 1 skipped; `work/tools/tests` 165 passed. Corpus smoke (49 PDFs): 4,885 Articles; chunks fixed 2,611 / article 5,176 / article_bc 5,176; max body 1,200 tokens; per layout 100 `tiny_clause` + 33 `tiny_article` merges; no roman Part accepted anywhere; NĐ 115/2020 inter-Article text back to 140 tokens (chapter heading lines only, was ~796); no signature in any last Article. Every I/O-matrix row has a passing test.- 2026-10-24, review pass 2 patches: split two-line heading skipped for Khoản/Điểm detection; canonical roman Part numerals (I–XXXIX) so PHẦN C/Phần D/Phần M are not headings; merged rticle_title joins non-empty titles; exact multi-page page tests (split, window, fixed, merged group across pages) and the tiny-middle-joins-previous case. Final: pi/tests 452 passed / 21 skipped; root 104 passed / 1 skipped; corpus smoke unchanged (4,885 Articles, max body 1,200 tokens).

## Spec Change Log

- 2026-10-24, loopback 1 — triggered by review pass 1 (bad_spec: R1 roman Part false positives, corpus-verified; folds E15/B1/V2 tiny-piece rule, E1/E14 tiny-article cap, B11/E7 config errors, E4 year-like Khoản, E11 chapter title borrowing, V1 footnote-guard test).
  - Amended: article_index task (roman Part only alone on its line; `_heading_title` for chapters too); chunk task + Design Notes (tiny-piece join governed only by the cap at every level; tiny-article cap; Điểm-only Articles; `\d{1,3}` Khoản regex; config IO/YAML errors → ValueError); test tasks (roman-with-text, chapter-title, sub-split neighbour join, tiny-article cap, Điểm-only Article, parse footnote guard).
  - Known-bad state avoided: NĐ 115/2020 Điều 9 truncated at `Phần I: Kiến thức chung…` (~800 tokens outside every Article, in no chunk) and the last Articles of TT 09/2020 / NĐ 81/2021 ending at form lines `Phần I.`/`Phần II:`; tiny chunks emitted beside sub-split Khoản contrary to the TINY_PIECE row; a tuned `tiny_article_merge_tokens` silently breaking the no-oversized-chunk rule.
  - KEEP (must survive re-derivation): module/API shape of `chunk.py` (`ChunkConfig` frozen dataclass with `__post_init__` validation incl. bool rejection, `load_chunk_config` with missing/unknown key checks, `ChunkDocument`, `Chunk` + `embedded_text`, `count_tokens`, `LAYOUTS`, `DEFAULT_CONFIG_PATH`, single `chunk()` dispatching to an articles path and a fixed path, `uuid5(doc_id, f"{layout}:{ordinal}")`); `_windows` (last window ends at the last token); `_quoted_flags` reusing `_quote_delta` with per-Article state; breadcrumb built from `hierarchy_at(index.headings, art.start_line)` with labels `Phần/Chương/Mục/Tiểu mục {number}. {title}`, split pieces ending `> Điều {id}. {title}` and Điểm pieces `> {lead-in}`; merge records `{reason, threshold, article_ids, chapter_ids}`; article_index additions (`_ORDINAL` word list up to mười + units, `RE_SUBSECTION`, repeated-Part rejection via `current_part`, `Heading` dataclass, `ArticleIndex.headings`, `hierarchy_at` with reset rules, `Article.part/section/subsection` as keyword fields, RE_END additions); `chunking.yaml` content; `pyyaml==6.0.3` pin; the test helpers `check_invariants`, `make_doc`, `words`, small `CFG = ChunkConfig(100, 10, 20, 50, 10, 10)`, and every pass-1 test (config, split, quotes, tiny, layouts, ids, end-to-end PDF incl. footnote and signature checks, article_index Part/Tiểu mục/reset/boundary/signature tests).

## Review Triage Log

Pass 1 (2026-10-24) — layers: blind-hunter (B), edge-case-hunter (E), verification-gap (V; gap findings pre-verified); R = orchestrator corpus re-check:

- R1 RE_PART roman alternative matches form/exam lines `Phần I: Kiến thức chung…` (NĐ 115/2020 inside Điều 9; TT 09/2020, NĐ 81/2021 after the last Article) — high, corpus-verified (~796 tokens fall between Articles in 115/2020). → bad_spec (task text allowed roman + same-line title).
- B1 tiny Khoản merges with a split sibling — false: `_merge_tiny` requires both pieces mergeable; sub-split pieces were unmergeable. Underlying gap kept via E15/V2.
- B2 Điểm-level vs Khoản-level merge rules differ by path — false: the no-Khoản path returns `_split_khoan` output with no second pass; no divergent outcome shown.
- B3 lead-in lost on forward merge — false: `_join` keeps the earlier piece's lead-in, which is the one the merged text starts under.
- B4 tiny_clause merge_record does not name merged clauses — reject: record shape is spec-defined (`{reason, threshold, article_ids, chapter_ids}`).
- B5/E13 window text normalizes internal whitespace — low, verified; display drift negligible (NFC'd lines, single spaces typical). → reject low.
- B6 `_windows` degenerate/redundant last window — false: the loop stops when `end == n`; every later window starts below the previous end and adds ≥ 1 new token.
- B7 `hierarchy_at` quadratic — low, verified; ~5k Articles × ≤ 400 headings is negligible. → reject low.
- B8 RE_PART ordinals > 19, roman short lines, `[:1] in "tT"` — low; corpus max is "bảy", group(1) is never empty; roman case covered by R1. → reject low (roman part folded into R1).
- B9 repeated-heading rejection only for Part — maybe-false low: corpus survey found repeats only for Part. → reject low.
- B10 Part I → II → I repeat accepted — low; impossible in a well-formed document. → reject low.
- B11/E7 config IO/YAML errors escape as raw exceptions — low, verified. → bad_spec fold (ValueError contract).
- B12 whitespace tokens vs model tokens — reject: owner-approved design (D8), re-check after 3.1 recorded.
- B13 merged title joined with "; " / page order — reject: spec-defined; pages are monotonic by construction.
- B14 fixed layout lacks title/breadcrumb — reject: spec-defined eval baseline.
- B15 appendices/preamble dropped — reject: spec-defined (D10).
- B16 RE_END mid-document — false: `build_index` keeps only the first end candidate after the last Article; quoted lines are rejected.
- B17 test gaps (exact-threshold, collection-time config load) — low. → reject low.
- B18/E5 breadcrumb + lead-in can push embedded_text past the embedder limit — medium, verified (cap applies to body only, by spec). → defer (embedder budget, Story 3.1).
- B19 deferred-work wording / planning-doc consistency — low; epics and context were updated with owner approval. → reject low.
- E1/E14 tiny-article merge ignores the cap — medium, verified (`total < 2 × tiny` can exceed the cap when tiny > cap/2). → bad_spec fold.
- E2 non-contiguous tiny Articles across a gap — low; only appendix/signature gaps, which follow the last Article. → reject low.
- E3 `_quoted_flags` lacks the max_quote_lines valve — low, verified; degrades to windows, still capped. → reject low.
- E4 RE_KHOAN matches wrapped years `2025. …` — low, verified by regex. → bad_spec fold (`\d{1,3}`).
- E6 empty piece yields zero windows — false: every Khoản/Điểm start line matches `\S`, every Article has its heading.
- E8 doc_id as str → AttributeError — false: loud failure on an input no caller produces.
- E9 bare wrapped `Phần thứ ba` cross-reference accepted as Part — maybe-false; corpus check found no such case (all accepted ordinal Parts are real). → reject low with note.
- E10 TOC-listed Part rejects the body Part — false: the corpus has no tables of contents; 2.1a quote/line rules unaffected.
- E11 chapter title borrows a following `Mục 1` line — low, verified by code. → bad_spec fold (`_heading_title` for chapters).
- E12 positional Article constructors shift fields — false: the only constructor call (`article_index.py` build_index) uses keywords.
- E15 TINY_PIECE matrix says joined unconditionally; sub-split neighbours kept tiny pieces alone — medium, verified (direct deviation from the matrix row). → bad_spec fold (cap-only rule).
- V1 footnote guard has no Phần/Tiểu mục case — pre-verified gap. → bad_spec fold (parse test task).
- V2 tiny Khoản next to a sub-split Khoản untested — pre-verified gap. → bad_spec fold (test under the new rule).
- V-other repeated Part after an appendix — low; Parts never follow appendices. → reject low.
Pass 2 (2026-10-24, loopback 1) — layers: blind-hunter (B2), edge-case-hunter (E2), verification-gap (V2; gap findings pre-verified):

- B2-1 tiny-article group key collides across Parts (repeated chapter numbers) — false: `_group_key` includes `part`; chapters repeating under another Part differ in the key.
- B2-2 / E2-3 non-adjacent repeated Part / roman Part alone inside an Article body — carried B10 (reject low); the alone-on-line roman rule is owner-approved D3, no corpus case.
- B2-3 `hierarchy_at` quadratic — carried B7 (reject low).
- B2-4 `Chunk` lacks part/section/subsection fields — reject: the `Chunk` field list is spec-defined (mirrors spine `chunks`).
- B2-5 split heading ("Điều" / "8. Tiêu đề") — the title line matches `_RE_KHOAN` at index 1 and starts a false Khoản; the Điểm lead-in offset includes it — low, verified by code (`find_candidates` accepts the two-line form). → patch (skip the heading's lines).
- B2-6 / E2-7 / E2-11 joined piece keeps the first piece's lead-in when the second starts another Khoản — reject: spec-defined (Design Notes: "A joined piece keeps the first piece's starts_article/lead-in"); the breadcrumb describes where the merged text starts.
- B2-7 / E2-10 last overlap window adds only a few new tokens — low, verified (n = size + 1 → second window is overlap + 1 tokens and the cap blocks its tiny-join); rare (window fallback only) and snapping would break the fixed-stride AC. → reject low.
- B2-8 whitespace tokens vs embedder limit — carried B12 (reject; owner D8, re-check after 3.1 deferred).
- B2-9 config: duplicate keys last-wins, YAML `true`, packaged default path — false/low: YAML `true` is covered by the bad-values parametrization; `package = false`, so `parents[2]` is the deployed layout; duplicate-key handling is pyyaml semantics. → reject low.
- B2-10 `to_dict()` omits `headings`, cached indexes cannot rebuild breadcrumbs — low; the chunker consumes the in-memory `parse_pdf` index, no product path chunks from a serialized index. → reject low.
- B2-11 page/stride/ordinal test gaps; brittle single-implementation test — page part grouped with V2-1; rest low. → reject low (pages → patch via V2-1).
- V2-1 exact `start_page`/`end_page` never asserted on multi-page input — pre-verified gap (four page mutations ship green). → patch (multi-page test).
- V2-2 tiny middle piece joining the previous piece untested — pre-verified gap. → patch (test).
- V2-other `work/tools/article_pages.py` not updated — reject: `work/` is frozen history (2.1a Always), the api copy is canonical.
- E2-1 wrapped cross-reference `Phần thứ hai` / `Tiểu mục 1` alone — carried E9 (reject; corpus check: every accepted ordinal Part and Tiểu mục is real).
- E2-2 roman class `[IVXLCDM]+` accepts single letters ("PHẦN C", "Phần D", "Phần M") used for lettered form sections — low, verified by regex. → patch (canonical roman numerals).
- E2-4 `_quoted_flags` lacks the max_quote_lines valve — carried E3 (reject low).
- E2-5 ArticleIndex without `lines` → IndexError / empty fixed — false: no caller builds a chunk input without lines; loud failure on an unreachable input.
- E2-6 merged `article_title` "A; ; C" with empty titles — low, verified. → patch (join non-empty titles).
- E2-8 tiny thresholds ≥ cap silently degenerate — low; only under an absurd config, guard is new surface. → reject low.
- E2-9 non-contiguous same-key tiny Articles — carried E2 (reject low).
- E2-12 claim "chunks are built from lines" vs unsplit Articles using `Article.text` — false: `Article.text == " ".join(lines[start:end])` (2.1a invariant), so both paths are the same text.
## Design Notes

- Token = whitespace token of the NFC text (`len(text.split())`): deterministic, exact text for windows (`" ".join(tokens)`), no `underthesea`. Model-tokenizer counts are higher; thresholds must be re-checked against the embedder max length after Story 3.1.
- Recursion: unit = Article → Khoản pieces (`^\s*\d{1,3}\.\s+\S` at line start — 1–3 digits so wrapped years like `2025. Chính phủ…` never start a Khoản — outside quotes; lines before the first Khoản join the first piece) → Điểm pieces (`^\s*[a-zđ]\)\s`, outside quotes; Khoản lead-in joins the first Điểm) → windows. Recurse only into units over the threshold. An Article with Điểm lines but no Khoản lines is split per Điểm directly (the unit is the Article body; lead-in = lines after the heading before the first Điểm). Tiny-piece rule (all levels, incl. pieces of a sub-split Khoản and windows): a piece < `tiny_clause_merge_tokens` joins the next piece, the last joins the previous, whenever the sum is ≤ `long_article_split_tokens`; the cap is the only thing that keeps a tiny piece alone. A joined piece keeps the first piece's `starts_article`/lead-in.
- Tiny-article merge applies only to unsplit Articles; accumulate consecutive tiny Articles in one group until the sum ≥ threshold, the group/tiny run ends, or adding the next Article would exceed `long_article_split_tokens`.
- `article_title`: the Article's title; merged Chunk: titles joined with `"; "`; `fixed`: `""`. `chapter_ids`: covered Articles' chapters, unique, ordered.
- Preamble, signature block and appendices are outside every Article span, so no layout covers them.
- Research basis: Luật 64/2025/QH15 Điều 7 (hierarchy); VLSP 2025 FPT hierarchical chunking (root→leaf path per chunk, window fallback); arXiv 2409.13699 (clause-first split, article-name metadata); "Chunking German Legal Code" (structure-aligned units beat fixed windows).

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` (repo root; Windows: `PYTHONUTF8=1`) -- expected: all pass.
- `uv run --locked --directory api python -c "from rag.ingest.chunk import load_chunk_config; print(load_chunk_config())"` -- expected: placeholder values.
- `cd work && PYTHONUTF8=1 python -m pytest -q tools/tests` -- expected: still green.

**Manual checks:**
- Corpus smoke (local PDFs, not CI): parse + chunk all 49 docs in all layouts; report chunk counts, max chunk tokens ≤ 1200, merge counts, and that the 4 *Bộ luật* last Articles no longer contain the signature.
