# Evaluation question set v2 (`questions/eval_v2/`)

Status 2026-10-18 (final counts and checks: see "v3 update (2026-10-19)" at the end). This folder replaces `pdf_set.json` and the `civil/*` splits for evaluation. One master file holds
every usable question once; `dev.json`, `test.json` and `smoke.json` are exports of it. Nothing here has been
reviewed by a human yet (see "Still pending"). The folder is not a git repository yet; `FREEZE.sha256` is the interim
freeze record.

## File layout

| File | What it is |
|---|---|
| `eval_v2/master.json` | All 1550 questions, each once, with `split` (dev/test), `cluster_id`, `smoke` (bool) and `provenance` (source files, original id, ALQAC refs). |
| `eval_v2/dev.json`, `test.json` | 524 dev and 1026 test questions (filtered views of master). Tune only on dev. Test is run once (PRD FR-29). |
| `eval_v2/smoke.json` | 25 dev questions, stratified, one per cluster, no `needs_human` items, no paraphrases (ids below). |
| `eval_v2/split_manifest.json` | question id -> split, cluster id, smoke; seed, thresholds and the SHA-256 of every script. |
| `eval_v2/split_report.json`, `merge_report.json` | Cluster statistics and per-stratum targets; merge decisions, exclusions, anomalies. |
| `eval_v2/currency_check.csv` | Gold evidence that is not in force on the question date (informational, see below). |
| `eval_v2/FREEZE.sha256` | SHA-256 of master/dev/test/smoke/split_manifest, `corpus/manifest.csv`, schema/manifest tools and the scripts (`sha256sum -c` format, paths relative to `work/`). |
| `../../scripts/eval_v2/` | `build_master.py`, `update_manifest.py`, `cluster_lib.py`, `split_clusters.py`, `verify_split.py`, `currency_check.py`, `update_excel.py`, `freeze.py`, `make_readme.py`. |
| `../../tools/schema.py` | Validator (new question types and fields, `parts` rules, `paraphrase_of` checks). `tools/manifest.py` validates the manifest. |

## How it was built (exact commands)

Run from `F:\RAG\work`; on Windows set `PYTHONUTF8=1`. Python 3.14 with `pymupdf`, `openpyxl`, `pytest`.

```
python scripts/eval_v2/build_master.py      # 1. merge -> eval_v2/master.json (no split yet), merge_report.json
python scripts/eval_v2/update_manifest.py   # 2. manifest columns + 2 new decrees + caches (idempotent, run once)
python scripts/eval_v2/split_clusters.py    # 3. clusters, seed 42, dev/test/smoke, split_manifest.json
python scripts/eval_v2/verify_split.py      # 4. leakage checks (exit code 1 on failure)
python scripts/eval_v2/currency_check.py    # 5. gold in force on question date?  -> currency_check.csv
python scripts/eval_v2/update_excel.py      # 6. reports/civil_review.xlsx
python scripts/eval_v2/make_readme.py       # 7. this file
python scripts/eval_v2/freeze.py            # 8. FREEZE.sha256 (last, after any data change)
cd tools && python -m pytest -q tests && cd ..
for f in master dev test; do python tools/schema.py questions/eval_v2/$f.json; done
python tools/schema.py questions/eval_v2/smoke.json --no-refs
python tools/manifest.py validate corpus/manifest.csv --pdf-dir raw/pdfs
```

Validation just before this file was written:

```
master.json: 1550 questions, 0 errors
dev.json: 524 questions, 0 errors
test.json: 1026 questions, 0 errors
smoke.json: 25 questions, 0 errors
manifest: 49 rows, 0 errors
```

### Merge rules (`build_master.py`)

* Base is `pdf_set.json` (1,064 ALQAC + 27 self-written `sup-*`). The 385 ALQAC items in `civil/alqac_civil_{dev,test,smoke}.json` are
  exact copies (same id, same content, only `split` differs), so they map onto `pdf_set` by id; both files are listed in `provenance.files`.
* Civil self-written items (`civ-*`, `tbl-*`: 148 + 8) come from `civil_dev/test.json` and `probe_table.json`. `civil_smoke.json` copies dev items;
  `new_*.reviewed.json` and `new_version_table.json` were verified identical (modulo `split`), so the files that already carry the VERIFY page fixes are used.
* v2: the 203 kept drafts (`v2_drafts/*.json` except `dropped.json`), including the 7 `needs_human` items (kept, `review_status = needs_human`).
* Duplicates: merged by id (content must be identical or the build reports an anomaly; there were none). No question was removed for text duplication.
  Near-duplicates (token Jaccard >= 0.85) are 83 pairs; they have different answers or formats, so they stay and are forced into one cluster.
  Two pairs have identical text but different format/answer (`alqac_0238`/`0282` TF vs MC, `alqac_0793`/`1315` MC vs free text) and are kept for the same reason.
* Excluded: `on_hold.json` (3: sup-008, sup-021 need OCR, sup-023 may be answerable via NĐ 238/2025), v2 `dropped.json` (7),
  civil items rejected in `review_v1.json` (5), `alqac_unverified.json` (429, no evidence, not in the pool),
  `alqac_noncore.json` (364, outside the 12 core laws) and the 2 ALQAC items already removed as duplicates of the Zalo set (alqac_0089, alqac_0480).
* Normalisation: null values removed, `notes` defaulted to `""`, `domain` derived from the first evidence file (`khac` if none, e.g. the evidence-less civil `out_of_corpus` items).
  For `sup-*` and `civ-*`/`tbl-*`, which had no authorship fields, `author = claude-draft` and `created` = date of the source document (2026-10-09 for sup, 2026-10-12 for civil)
  were filled in (`provenance.created_basis`); `review_status` is `ai_verified` for civil items with an ok/fix verdict in `review_v1.json`, otherwise `pending`
  (version, table and sup items were never reviewed). ALQAC items carry no review fields.
* Table questions (15) are kept and split like all others. The old `probe` value is not a valid split; the table probe is simply `question_type == "table"`.

## Counts

By question type (`smoke` counts are a subset of dev):

| question_type | dev | test | total | dev % | smoke |
|---|---:|---:|---:|---:|---:|
| alqac | 346 | 722 | 1068 | 32 | 5 |
| everyday | 40 | 81 | 121 | 33 | 3 |
| follow_up | 17 | 32 | 49 | 35 | 2 |
| table | 5 | 10 | 15 | 33 | 0 |
| compare | 12 | 31 | 43 | 28 | 3 |
| exception | 12 | 18 | 30 | 40 | 2 |
| version | 24 | 32 | 56 | 43 | 3 |
| partial | 25 | 37 | 62 | 40 | 3 |
| unanswerable | 43 | 63 | 106 | 41 | 4 |
| **total** | 524 | 1026 | 1550 | 34 | 25 |

By subtype (ALQAC by answer type):

| type / subtype (alqac: answer_type) | dev | test | total | dev % |
|---|---:|---:|---:|---:|
| alqac / free_text | 182 | 376 | 558 | 33 |
| alqac / multiple_choice | 70 | 150 | 220 | 32 |
| alqac / true_false | 94 | 196 | 290 | 32 |
| everyday / - | 14 | 26 | 40 | 35 |
| everyday / coverage | 15 | 26 | 41 | 37 |
| everyday / paraphrase | 11 | 29 | 40 | 28 |
| follow_up / - | 17 | 32 | 49 | 35 |
| table / - | 5 | 10 | 15 | 33 |
| compare / - | 7 | 14 | 21 | 33 |
| compare / law_vs_decree | 1 | 1 | 2 | 50 |
| compare / paraphrase | 3 | 9 | 12 | 25 |
| compare / same_decree_two_articles | 1 | 1 | 2 | 50 |
| compare / same_law_two_articles | 0 | 6 | 6 | 0 |
| exception / exception_other_article | 4 | 13 | 17 | 24 |
| exception / exception_same_article | 8 | 5 | 13 | 62 |
| version / - | 6 | 8 | 14 | 43 |
| version / current | 2 | 3 | 5 | 40 |
| version / explicit_old_law | 4 | 4 | 8 | 50 |
| version / implicit_current | 4 | 6 | 10 | 40 |
| version / not_yet_in_force | 2 | 3 | 5 | 40 |
| version / past_date | 4 | 6 | 10 | 40 |
| version / replaced | 2 | 2 | 4 | 50 |
| partial / answerable_plus_gap | 25 | 37 | 62 | 40 |
| unanswerable / - | 2 | 2 | 4 | 50 |
| unanswerable / false_premise | 5 | 6 | 11 | 45 |
| unanswerable / multi_turn | 1 | 2 | 3 | 33 |
| unanswerable / near_miss | 18 | 27 | 45 | 40 |
| unanswerable / not_legal | 1 | 2 | 3 | 33 |
| unanswerable / out_of_corpus | 12 | 18 | 30 | 40 |
| unanswerable / out_of_scope_detail | 2 | 2 | 4 | 50 |
| unanswerable / paraphrase | 2 | 4 | 6 | 33 |
| **total** | 524 | 1026 | 1550 | 34 |

By source:

| source | dev | test | total | dev % |
|---|---:|---:|---:|---:|
| alqac_2022_training | 168 | 351 | 519 | 32 |
| alqac_2023_private_test | 31 | 43 | 74 | 42 |
| alqac_2023_public_test | 21 | 79 | 100 | 21 |
| alqac_2023_train | 30 | 69 | 99 | 30 |
| alqac_2024_private_test | 30 | 56 | 86 | 35 |
| alqac_2025_train | 65 | 121 | 186 | 35 |
| self_written: civil (civ-*, tbl-*) | 55 | 100 | 155 | 35 |
| self_written: supplementary (sup-*) | 54 | 74 | 128 | 42 |
| self_written: v2 drafts (v2-*) | 70 | 133 | 203 | 34 |
| **total** | 524 | 1026 | 1550 | 34 |

By domain:

| domain | dev | test | total | dev % |
|---|---:|---:|---:|---:|
| an_ninh_mang | 42 | 80 | 122 | 34 |
| cu_tru | 11 | 47 | 58 | 19 |
| dan_su | 177 | 274 | 451 | 39 |
| dien_anh | 31 | 17 | 48 | 65 |
| du_lich | 24 | 23 | 47 | 51 |
| giao_duc | 21 | 48 | 69 | 30 |
| hinh_su | 56 | 112 | 168 | 33 |
| hon_nhan_gia_dinh | 46 | 159 | 205 | 22 |
| khac | 17 | 26 | 43 | 40 |
| lao_dong | 40 | 96 | 136 | 29 |
| ma_tuy | 11 | 46 | 57 | 19 |
| trong_tai | 27 | 65 | 92 | 29 |
| vien_chuc | 21 | 33 | 54 | 39 |
| **total** | 524 | 1026 | 1550 | 34 |

By review status:

| review_status | dev | test | total | dev % |
|---|---:|---:|---:|---:|
| (ALQAC, none) | 345 | 719 | 1064 | 32 |
| ai_verified | 115 | 214 | 329 | 35 |
| needs_human | 1 | 6 | 7 | 14 |
| pending | 63 | 87 | 150 | 42 |
| **total** | 524 | 1026 | 1550 | 34 |

`question_date` (ISO date; missing = run date, effective status is computed relative to it): 1550 of 1550 questions carry one
(22 distinct dates; origin: alqac_2022_training, alqac_2023_private_test, alqac_2023_public_test, alqac_2023_train, alqac_2024_private_test, alqac_2025_train, self_written: civil (civ-*, tbl-*), self_written: supplementary (sup-*), self_written: v2 drafts (v2-*)).

| question_type | with question_date | without (= run date) | total |
|---|---:|---:|---:|
| alqac | 1068 | 0 | 1068 |
| everyday | 121 | 0 | 121 |
| follow_up | 49 | 0 | 49 |
| table | 15 | 0 | 15 |
| compare | 43 | 0 | 43 |
| exception | 30 | 0 | 30 |
| version | 56 | 0 | 56 |
| partial | 62 | 0 | 62 |
| unanswerable | 106 | 0 | 106 |
| **total** | 1550 | 0 | 1550 |

Needs-human items (7: v2-par-008, v2-par-009, v2-par-010, v2-un-005, v2-un-006, v2-un-007, v2-exc-005): 1 on dev, 6 on test. Report results with and without them if a number is close.

Smoke ids (25): alqac_0201, alqac_0291, alqac_0454, alqac_0506, alqac_1010, civ-cmp-013, civ-cmp-014, civ-conv03#4, civ-ver-013, civ-cmp-004, civ-ev-003, civ-ev-009, civ-ev-011, civ-conv08#2, w1-un-nm-09, w1-un-fp-07, w1-un-os-03, w1-un-mt-04, w3-ver-010, w3-ver-023, w2-par-007, w2-par-017, w2-par-021, w2-exc-001, w2-exc-012

## Split (`split_clusters.py`, seed 42)

* Clusters = union-find components over (a) shared gold `(law_id, article_id)` in `evidence`, `parts[].evidence` and `exception_article`,
  (b) `paraphrase_of`, (c) conversation id (prefix before `#`), (d) token Jaccard >= 0.85 on the question text, (e) same ALQAC original id,
  plus (f) the `alqac_*:ids` same-fact tags written by the v2 verifier (no effect: those links were already covered by (a)).
  Unanswerable items without evidence are singleton clusters unless linked by (b)-(d).
* 1550 questions form 764 clusters (sizes: 1x495, 2x147, 3x40, 4x22, 5x20, 6x8, 7x8, 8x6 ...; largest 42).
  Merges by edge kind (first edge that joined two groups): {'a_shared_gold_article': 761, 'c_conversation': 12, 'b_paraphrase_of': 6, 'd_near_duplicate_text': 7}.
* Strata: question type, plus subtype for `unanswerable`/`version`, plus answer type for `alqac`. Strata are filled from the smallest up; whole clusters go to dev
  while the stratum is below its target. Targets: 40% dev for partial, unanswerable, version and exception; the other strata use 31.9%
  so that the overall dev share is 1/3 (524/1550 = 33.8%).
* Domain is not a stratification variable, so the dev share per domain varies (13% for `trong_tai`, whose 86 ALQAC questions sit in a few large clusters, to 51% for `cu_tru`); see the domain table.
* Smoke: 25 dev questions (ALQAC 5, unanswerable 4, partial 3, version 3, everyday 3, exception 2, compare 2, follow-up 2, table 1), one per cluster,
  unanswerable and version spread over their subtypes.

Leakage checks (`verify_split.py`, recomputed from the question content, not from the cluster ids):

```
PASS  files: dev + test == master, disjoint                dev 524 + test 1026 = master 1550
PASS  every item has split dev|test                        ok
PASS  files match master split                             ok
PASS  smoke subset of dev                                  25 smoke questions, all in dev
PASS  gold Articles shared across dev/test                 0 of 828 gold Articles on both sides
PASS  paraphrase pairs across sides                        0 of 58 paraphrase pairs split
PASS  conversations split                                  0 of 18 conversations split
PASS  near-duplicate pairs (Jaccard >= 0.85) across sides  0 of 83 pairs split
PASS  same ALQAC original id across sides                  0 of 1617 original ids split
PASS  clusters split                                       0 of 764 clusters split
PASS  duplicate ids                                        ok
ALL CHECKS PASSED
```

## Currency of the gold evidence (`currency_check.py`)

Gold is checked against `corpus/manifest.csv` (`effective_date`, `expiry_date`) on the question date, or on the run date 2026-10-18 when there is none:

```
16 of 1550 questions cite gold that is not in force on the date used (question_date, else 2026-10-18)
by question_date present: {'with question_date': 16}
by type: {'version': 16}
by source group: {'self_written': 16}
by file: {'dist_33-2005-QH11_bo-l': 6, 'dist_22-2000-QH10_luat': 5, 'core_45-2019-QH14_bo-l': 1, 'core_01-VBHN-VPQH-2017': 1, 'core_68-2020-QH14_luat': 1, 'dist_116-2025-QH15_lua': 1, 'dist_129-2025-QH15_lua': 1}
```

* The 16 flagged items that carry a `question_date` (civ-ver-013, civ-ver-014, civ-ver-015, v2-ver-012, v2-ver-013, v2-ver-014, v2-ver-015, v2-ver-016, w3-ver-011, w3-ver-012, w3-ver-013, w3-ver-014, w3-ver-015, w3-ver-016, w3-ver-017, w3-ver-018) are the `not_yet_in_force` version stratum, whose gold is the new law's effectivity article. That is intended.
* The other flagged items cite a law that has expired since the question was written and have no `question_date`: ALQAC items by gold file {}
  (core_24 = Luật ANM 2018, core_73 = PCMT 2021, core_58 = Viên chức 2010), and 0 self-written items (). Scored literally on the run date, their gold is stale (the successor laws 116/2025, 120/2025, 129/2025 are in the corpus).
  Decision needed: anchor them with a `question_date` inside the old law's window (the v2 drafts use 2025-06-01 for these three laws) or accept "as of the dataset's year". Nothing was changed.

## Still pending

1. **Human review.** Nothing is `human_verified`. The 7 `needs_human` items and a 30-item spot check are in `reports/civil_review.xlsx` (sheets `needs_human`, `v2_review_sample`).
   Civil `version`/`table` items and `sup-*` are `pending` (never reviewed).
2. **Text-layer copies.** NĐ 28/2026 (`dist_28`, current drug-list decree) has no text layer; the same holds for NĐ 53/2022, NĐ 105/2021, TT 75/2022, NQ 326/2016 and NĐ 74/2024.
   Six `needs_human` items depend on them (absence claims cannot be proven inside an image-only PDF); `sup-007` (NĐ 57/2022) was replaced by NĐ 28/2026.
3. **question_date for the stale-gold items** listed above (decision, not yet applied).
4. **Dev/Test scope.** The split covers all 12 core laws (PRD OQ13 is still open); civil-only subsets can be filtered with `domain`.
5. **git.** `git init`, commit `eval_v2/`, `corpus/`, `tools/`, `scripts/eval_v2/`, then tag `freeze-test-v2` (FR-29, AD-15); re-run `freeze.py` first and compare with `FREEZE.sha256`.
6. Manifest: the three consolidated texts (`dist_03`, `dist_07`, `dist_26`) have no `effective_date`; `article_index` of NĐ 283/2026 lacks Điều 17 and 67 (signature stamps hide the headings; `fulltext_cache` has them);
   `source_url` of NĐ 259/2026 is only the Công báo site and that of NĐ 283/2026 only the portal folder (full paths were not recorded).
7. ALQAC free-text `key_facts` (FR-36): **split on 2026-10-19** for 214 Civil–Family items (70 Dev / 144 Test; see v3 update). `alqac_0541` is excluded because its gold contradicts Điều 232.1 BLDS 2015, so SM-12 can be reported on the remaining ALQAC items and the self-written ones.

## Old files (superseded for evaluation, kept for history)

* `pdf_set.json` (1,091; split by question, leaks 130 gold Articles), `pdf_set.unsplit.json`, `supplementary*.json`, `on_hold.json`, `alqac_*.json`:
  inputs of the merge. Their `split` fields are not valid for evaluation.
* `civil/civil_dev.json`, `civil_test.json` (README_civil calls it "FROZEN"), `civil_smoke.json`, `alqac_civil_*`, `probe_table.json`, `new_*`, `review_v1.json`:
  a second, contradictory split of the same questions (78 ALQAC items are dev there and test in `pdf_set`). Superseded by `eval_v2/`; do not tune on them.
* `v2_drafts/`: inputs of the merge; the reviews and `VERIFY-report.md` document how each item was checked.

## v3 update (2026-10-19)

*These figures supersede the 2026-10-18 counts and tables above.*

- **Legal reference date 2025-06-01 (PRD FR-39):** every item carries an explicit `question_date`; 1,517 items use 2025-06-01, 49 have another date with a `date_rationale` (version traps, NĐ 293/2025 and 238/2025 items, 5 Luật Viên chức items; the 16 new exception items use 2025-06-01).
- **Pipeline after build_master:** `apply_v3b.py --patch master_patch_all.json --new E_exception_final.json --manifest-patch manifest_patch_v3b.json` (legal patches v3b/v3c/v3d and the 16 new exception items) → `split_clusters.py` (strata carry a Civil–Family flag; smoke drawn from the Civil–Family Dev slice) → `verify_split.py` → `check_v3.py` / `verify_dates.py` → `add_v3_excel.py` → `freeze.py`. Sheet `v3_review` via `add_v3_excel.py`.
- **Corpus:** the 6 scanned PDFs stay replaced by text-layer copies (`swap_textcopies.py`; scans kept in `raw/pdfs/_scans_original/`); NQ 326/2016 was checked against vbpl.vn and the Công báo 125+126 scan (28/28 pages), and the text needed no change.
- **Totals:** 1,566 items (Dev 527, Test 1,039, smoke 24). Civil–Family slice 672 items (Dev 231, Test 441); Dev/Test per trust stratum: unanswerable 16/24, partial 15/23, exception 16/22, version 16/22, compare 9/18; everyday 20/43, follow-up 14/29, ALQAC 125/260.
- **Smoke:** 24 ids (was 25). The new exception clusters changed the draw of the `follow_up` stratum in `split_clusters.py`, so one follow-up item left the smoke set; smoke still comes from the Civil–Family Dev slice.
- **Key facts (PRD FR-36, SM-12):** 214 ALQAC free-text Civil–Family items have `key_facts` (70 Dev / 144 Test in the frozen split; K1's pre-split patch counted 68/146). `alqac_0541` was left out because its gold ("1 năm") contradicts Điều 232.1 BLDS 2015 ("01 tháng") — an ALQAC data error; the item is unchanged and is not used for SM-12.
- **Legal verification:** the 6 NĐ 238/2025 items keep their answers and `question_date` 2025-10-01, only `date_rationale` was corrected; `w2-par-028` confirmed at 16,666,667 đ/person (article id corrected to A.II.1.3).
- **Checks (2026-10-19):** schema 0 errors (4 files); `verify_split.py` ALL CHECKS PASSED (0 leakage, 845 gold Articles); `check_v3.py` 0 errors (0 missing dates, 0 quote mismatches, 0 gold out of force, 0 distractors in force); `verify_dates.py` 0 errors / 3,156 items; `pytest` 161 passed; sheet `v3_review` 117 rows (101 earlier + 16 new).
- **Not yet human-reviewed:** **166** items with `review_status = pending` in `master.json` — 117 listed in `v3_review` and **49 outside both review sheets** (`v3_review`, `v2_review_sample`: table 15, version 14, follow-up 6, compare 6, unanswerable 4, ALQAC 4) — plus the 7 `needs_human` items. Whether the 49 need human review before freeze is a user decision; if they were approved in an earlier round, record the reason. Process notes: `questions/v3_work/` (RULES, drafts, reviews, final, legal_verify).
