# D1 — Tóm tắt soạn tài liệu (pha 1 + pha 2 + sửa D2, 2026-10-19)

Phạm vi: mục 3.3 của `HANDOFF-2026-10-18.md` — rà nhất quán sau v3, cập nhật OQ-4 (architecture), thêm entry `.memlog.md`, ghi changelog, đánh dấu OQ16 (PRD). Không thêm quyết định mới; không sửa đoạn lịch sử/changelog cũ.

Backup đã kiểm tra: `F:\RAG\work\questions\v3_work\backup_2026-10-18\docs\` (16 file, gồm PRD, addendum, architecture và `.memlog.md`).

## 1. File đã sửa và từng thay đổi

### 1.1. PRD — `F:\RAG\_bmad-output\planning-artifacts\prds\prd-RAG-2026-10-14\prd.md`

| Vị trí | Trước | Sau |
|---|---|---|
| §5.1 (dòng 187) | "The initial **47** Documents are seeded from `manifest.csv`." | "The initial **49** Documents are seeded from `manifest.csv`." |
| FR-37 (dòng 563) | "the **47** manifest rows carry `effective_date`, `expiry_date` and `replaced_by` ... Proposed values are in the currency audit §3." | "all **49** manifest rows carry `effective_date` and `domain`; `expiry_date` and `replaced_by` are filled where they apply (**32** rows have no known end, **17** name a successor) ... The dates were audited on 2026-10-18 against official and secondary sources (A1/A2 summaries) ... one nominal window (`100/2015/QH13`) is recorded in OQ5 and no item cites it." |
| OQ5 (dòng 790) | "proposes effective and expiry dates and `replaced_by` for all **47** rows; they are **not yet applied** to `manifest.csv`." | "these are now in `manifest.csv` for all **49** rows (`effective_date` on every row, `expiry_date` only where the Document has ended, `replaced_by` on **17** rows) and the dates were audited on 2026-10-18 (A1/A2 summaries). One recorded exception: `100/2015/QH13` keeps its nominal text window ... no evaluation item cites it." |
| OQ16 (dòng 801) | "Final question-set counts: the merge ... are **in progress** ... Fill every count placeholder ... when it exists. Owner: Vượng." | "Final question-set counts: **resolved 2026-10-18**. The v3 evaluation set is frozen (split manifest, schema validation and `FREEZE.sha256` under `work/questions/eval_v2/`). The counts per type, subtype, tier, source and domain are in `work/questions/README_eval_v2.md` (v3 update)." |
| §14 Changelog (đầu mục) | — | Thêm entry **2026-10-19 — corpus state and question-set status after v3**, ghi rõ các sửa 47→49, OQ5 exception, OQ16 resolved, không đổi quyết định. |
| Front matter (dòng 5) | `updated: 2026-10-18` | `updated: 2026-10-19`. |

### 1.2. Architecture — `F:\RAG\_bmad-output\planning-artifacts\architecture\architecture-RAG-2026-10-16\ARCHITECTURE-SPINE.md`

| Vị trí | Trước | Sau |
|---|---|---|
| AD-14 (dòng 142) | "Seeding reads `corpus/manifest.csv`; it **must gain** the columns `domain`, `expiry_date` and `replaced_by` (OQ-4); `effective_date` is already there and is checked against the currency audit." | "Seeding reads `corpus/manifest.csv`; it **carries** `domain`, `expiry_date` and `replaced_by` (OQ-4, **resolved 2026-10-18**), and its dates were audited on 2026-10-18 (A1/A2 summaries)." |
| OQ-4 (dòng 410) | "`corpus/manifest.csv` **has no** `domain`, `expiry_date` or `replaced_by`; the **47** rows must be filled before seeding. Proposed dates ... are **not yet applied** ..." | "**OQ-4 — resolved 2026-10-18 (one domain-value detail open).** `manifest.csv` now has the three columns; all **49** rows carry `domain` and `effective_date`, **17** carry `replaced_by`, **32** have no expiry date (open-ended). Dates audited on 2026-10-18 (A1/A2); corrections for `03/VBHN-VPQH`, `07/VBHN-VPQH`, `26/VBHN-VPQH` and the successor of `60/2014/QH13` are applied. Two caveats recorded: `100/2015/QH13` nominal window (`superseded_text`, no item cites it) and **13 domain values** (12 legal domains plus `khac`, 2 Documents) — confirm `khac` is seeded or mapped. `effective_status` remains a dated annotation no code reads." |
| Changelog (đầu mục) | — | Thêm entry **2026-10-19** ghi OQ-4 resolved, AD-14 cập nhật, hai caveat, không đổi hành vi AD. |
| Front matter (dòng 10) | `updated: '2026-10-18'` | `updated: '2026-10-19'`. |

### 1.3. Architecture memlog — `F:\RAG\_bmad-output\planning-artifacts\architecture\architecture-RAG-2026-10-16\.memlog.md`

- Front matter: `updated: 2026-10-18` → `updated: 2026-10-19`.
- Thêm bullet cuối file (đúng định dạng entry hiện có):
  `- (update 2026-10-19, docs consistency pass) ARCHITECTURE-SPINE.md: OQ-4 resolved after checking corpus/manifest.csv ... No AD behaviour changed; the 6 former scans stay replaced by text-layer copies and OCR stays out.`

### 1.4. Addendum — `F:\RAG\_bmad-output\planning-artifacts\prds\prd-RAG-2026-10-14\addendum.md`

Không sửa. Grep toàn file chỉ còn "47 files" ở **§A1 dòng 41**, nằm trong phần "The text below is the original record" của thiết kế BM25 đã bị superseded — là bản ghi lịch sử, giữ nguyên theo yêu cầu. Không còn câu nào mô tả hiện trạng scan / OCR / "not indexed" / "không có text layer".

## 2. Bằng chứng kiểm chứng OQ-4

Kiểm trực tiếp `F:\RAG\work\corpus\manifest.csv` (2026-10-19):

- **49 dòng**; các cột `domain`, `expiry_date`, `replaced_by` đều có mặt (cùng `effective_status`, `has_text_layer`).
- `domain`: 49/49 có giá trị. `effective_date`: 49/49 có giá trị. `replaced_by`: 17 dòng. `expiry_date`: 32 dòng để trống (open-ended). `has_text_layer = true`: 49/49.
- Phủ kiểm chứng: `A1_docs.json` (35 `law_id`) ∪ `A2_docs.json` (40 `law_id`) = **49/49 `law_id`** của manifest, không thiếu văn bản nào.
- Các sai lệch ngày mà A1/A2 nêu đã được vá trong manifest: `03/VBHN-VPQH` (2014-01-01), `07/VBHN-VPQH` (2017-01-01), `26/VBHN-VPQH` (2009-10-01), `60/2014/QH13` (expiry 2027-02-28, replaced_by `03/2026/QH16`).
- Còn lại: `100/2015/QH13` giữ cửa sổ danh nghĩa 2016-07-01 → 2017-12-31 với `effective_status = superseded_text`. A1/A2 kết luận bản gốc chưa từng có hiệu lực (hiệu lực thật 2018-01-01 theo Luật 12/2017/QH14); không item nào cite văn bản này nên không ảnh hưởng chấm tại mốc 2025-06-01.

## 3. Mâu thuẫn cần hỏi người dùng

1. **Giá trị domain `khac`:** manifest dùng 13 giá trị domain — 12 lĩnh vực luật cộng `khac` (2 văn bản). Architecture hiện ghi `domains` table có 12 seeded values. Cần xác nhận `khac` được seed như một giá trị lọc hợp lệ, hay phải map 2 văn bản này sang domain khác. Đây là điểm duy nhất trong OQ-4 còn để mở.
2. **`100/2015/QH13`:** giữ cửa sổ danh nghĩa như hiện tại, hay sửa theo đề xuất A1/A2 (khoảng rỗng, hoặc thêm cờ `never_in_force_text`)? Không ảnh hưởng item nào tại 2025-06-01, nhưng manifest sẽ chưa đúng về mặt pháp lý cho các mốc 2016–2017.

Ghi nhận, không phải mâu thuẫn cần sửa:

- `addendum.md` §A1 dòng 41 ("47 files") và PRD NFR-4 dòng 597 ("Measured 2026-10-15: 4,647 Articles") là các số đo/bản ghi lịch sử có mốc ngày, không phải mô tả hiện trạng, nên giữ nguyên.
- PRD OQ5 vẫn ghi `civil_review.xlsx` đang chờ — vẫn đúng theo HANDOFF (người dùng chưa duyệt).

## 4. Phần chờ pha 2 (chưa đụng trong pha 1)

> Đã thực hiện trong pha 2 — xem mục 6; các số 1.550/524/1.026/25/656 dưới đây là ước tính cũ trước v3b, nay đã thay bằng số đóng băng.

- Addendum §E5: bảng chi phí (đang theo 197 Dev / 306 Test) — tính lại theo bộ câu mới, phần gọi LLM chỉ trên Dân sự – Gia đình.
- PRD FR-34: tổng chi phí, nếu §E5 đổi.
- PRD OQ16 (phần số liệu chi tiết), FR-30, FR-33, FR-36: điền các chỗ trống số lượng; thêm cột "hiện có" vào bảng FR-36.
- Addendum §E1: bảng tier và các chỗ "see README_eval_v2".
- Mọi con số pha 2 phải ghi rõ mốc **"ước tính, tại 2026-10-18 trước v3b"** cho tới khi có kết quả pipeline cuối. Số tham chiếu hiện tại từ README (ước tính tại 2026-10-18 trước v3b): 1.550 câu, Dev 524 / Test 1.026 / smoke 25; phần Dân sự – Gia đình 656 câu. Nếu v3b thêm câu, các số này và README sẽ được cập nhật trước khi điền tài liệu.

## 5. Kiểm tra sau khi sửa

- `grep -nE "\b47\b"` trên PRD + addendum + architecture: chỉ còn (a) câu changelog mới của PRD nhắc "from 47 to 49", (b) §A1 dòng 41 của addendum (bản ghi lịch sử). Không còn mô tả hiện trạng "47".
- Không còn cụm "not yet applied", "must gain", "has no `domain`".
- Các chỗ "6 scanned"/"OCR"/"not indexed" còn lại đều là changelog lịch sử hoặc câu "resolved 2026-10-18"/upload-gate, đúng ngữ cảnh.
- Changelog: PRD §14 và architecture Changelog có entry 2026-10-19; architecture `.memlog.md` có bullet mới.
- Không sửa mã, manifest, dữ liệu eval; không thêm quyết định.

## 6. Pha 2 — số liệu chốt và bảng chi phí (2026-10-19)

Phạm vi: `HANDOFF-2026-10-18.md` mục 3 + 0b "D1 pha 2". Không thêm quyết định mới. Mọi số câu lấy từ bộ đã đóng băng (`master.json`/`dev.json`/`test.json`/`smoke.json`, `split_manifest.json`, `FREEZE.sha256`) và đã đối chiếu trực tiếp; mọi số chi phí đều ghi rõ là **ước tính**, giữ nguyên giả định token và đơn giá.

Backup trước khi sửa: `F:\RAG\work\questions\v3_work\backup_2026-10-19_phase2\` — `docs\prd.md`, `docs\addendum.md`, `docs\ARCHITECTURE-SPINE.md`, `docs\.memlog.md`, `README_eval_v2.md`.

### 6.1. PRD — `F:\RAG\_bmad-output\planning-artifacts\prds\prd-RAG-2026-10-14\prd.md`

| Vị trí | Thay đổi |
|---|---|
| FR-30 (dòng 496) | Thay phần "counts in progress" bằng **Frozen counts (2026-10-19)**: 1.566 câu — Dev **527**, Test **1.039**, smoke **24**; Civil–Family **672** (Dev **231**, Test **441**); phân bố theo loại Dev/Test: unanswerable 16/24, partial 15/23, exception 16/22, version 16/22, compare 9/18, everyday 20/43, follow-up 14/29, ALQAC 125/260; split trong `split_manifest.json`, đóng băng bằng `FREEZE.sha256`. |
| FR-33 (dòng 506–516) | Tier counts: Smoke **24**; Dev **527** (LLM 231); Retrieval gate **527** (thay câu "~780 questions" — con số không truy được về file nào); Test **1.039** (LLM 441). Bullet counts cập nhật 527/1.039/24. |
| FR-34 (dòng 527) | Ngân sách: ≈ **27–33 USD optimized** so với ≈ **60–75 USD unoptimized** (gồm B-thr/B-prompt), tính lại 2026-10-19 từ số đã đóng băng; ghi rõ "(estimates)". |
| FR-36 (dòng 538–552) | Thêm câu nêu cơ sở đếm; bảng target có thêm cột **Current (frozen 2026-10-19; Dev/Test)**: ALQAC 1.068 toàn bộ (343/725), Civil–Family 385 (125/260), 214 free-text có `key_facts` (70/144); everyday 63 (20/43); follow-up 43 (14/29); table 15 toàn bộ (5/10); partial 38 (15/23); version 38 (16/22); compare 27 (9/18); exception 38 (16/22) → compare+exception 65; unanswerable 40 CF (16/24) / 106 toàn bộ (43/63); paraphrase 58 toàn bộ (32 CF), đếm theo `paraphrase_of`. |
| FR-36 — key facts (dòng 551) | **Done 2026-10-19:** 214 ALQAC free-text Civil–Family items có `key_facts` (70 Dev / 144 Test trong split đóng băng; snapshot K1 trước split là 68/146). `alqac_0541` bị loại vì gold ("1 năm") mâu thuẫn Điều 232.1 BLDS 2015 ("01 tháng") — lỗi dữ liệu ALQAC, ghi nhận là limitation; item giữ nguyên, không dùng cho SM-12. |
| FR-36 — drafts (dòng 552) | 16 exception mới `e1-001…e1-008` (BLDS 2015) và `e2-001…e2-008` (HNGĐ/luật gia đình), `review_status: pending`; sheet `v3_review` **117 dòng** (101 cũ + 16 mới). |
| OQ16 (dòng 801) | Điền đầy đủ: 1.566 (527/1.039/24), Civil–Family 672 (231/441), phân bố theo loại, 214 `key_facts` (70/144). |
| NFR-3 (dòng 595) | Ngân sách cập nhật theo cùng tổng mới: ≈ **27–33 USD** gồm reserve 25%, so với ≈ **60–75 USD** unoptimized (addendum §E5, estimates). |
| §9.1 key-fact correctness (dòng 451) | Nêu phạm vi hiện tại: item tự viết + **214** ALQAC free-text Civil–Family đã có `key_facts`. |
| FR-37 (dòng 561) | Việc gán `question_date` cho ALQAC **đã hoàn tất trong bộ đóng băng**. |
| §13 Assumptions Index (dòng 803) | Giả định FR-33 cập nhật: smoke **24**, tier **527/1.039** (LLM **231/441**). |
| §14 Changelog (dòng 840–841) | Entry 2026-10-19 có thêm sub-bullet **Phase 2 (counts and cost)** tóm tắt các số trên; không đổi quyết định. Không tạo entry trùng. |

### 6.2. Addendum — `F:\RAG\_bmad-output\planning-artifacts\prds\prd-RAG-2026-10-14\addendum.md`

| Vị trí | Thay đổi |
|---|---|
| §E1 (dòng 222–248) | Bảng tier: Smoke **24** (ids frozen); Dev **527 retrieval / 231 LLM**; Retrieval gate **527**; Test **1.039 retrieval / 441 LLM**. Đoạn dưới bảng: retrieval chạy Dev 527/Test 1.039, LLM chỉ Civil–Family 672 (231/441); Test trust strata 24/23/22/22/18. Thay "Question set in progress (2026-10-18)" bằng **Frozen question set (2026-10-19)** với đầy đủ phân bố theo loại. |
| §E5 (dòng 322–342) | Viết lại phần dẫn: tính lại 2026-10-19, LLM chỉ Civil–Family Dev 231/Test 441, smoke 24, retrieval toàn bộ Dev 527; mọi giá trị là **estimate**, giả định token/đơn giá không đổi. Bảng mới: A 2,3/1,9; B **4,9/2,0**; C 15,2/5,0; D 14,0/4,5; E1 2,3/1,2; F 9,7/5,6; E2 2,9/1,4; W 3,5/2,7; P 0,7/0,3; BL 1,3/0,7; R 3,4/1,4; **Total 60,2/26,7**; **reserve 25% = 75,3/33,4**. Ghi chú "was 51.1/23.2" là bản ghi lịch sử có mốc. |
| Changelog (dòng 399) | Entry **2026-10-19 — frozen question-set counts and recalculated cost table**, nêu §E1/§E5 và "No decision changed". |

### 6.3. Architecture — `F:\RAG\_bmad-output\planning-artifacts\architecture\architecture-RAG-2026-10-16\ARCHITECTURE-SPINE.md`

| Vị trí | Thay đổi |
|---|---|
| OQ-8 (dòng 414) | "Resolved 2026-10-18; counts filled 2026-10-19": 1.566 items (Dev 527, Test 1.039, smoke 24); Civil–Family 672 (Dev 231, Test 441); trỏ README (v3 update). |
| Changelog (dòng 454–455) | Entry 2026-10-19 có sub-bullet **Phase 2 (counts)**; no AD behaviour changed. |

### 6.4. Architecture memlog — `...\architecture-RAG-2026-10-16\.memlog.md`

- Thêm bullet cuối file: `- (update 2026-10-19, phase 2 docs) ARCHITECTURE-SPINE.md: OQ-8 counts filled from the frozen question set (1,566 items: Dev 527, Test 1,039, smoke 24; Civil-Family 672: Dev 231, Test 441). No AD behaviour changed.`

### 6.5. README — `F:\RAG\work\questions\README_eval_v2.md`

| Vị trí | Thay đổi |
|---|---|
| Header (dòng 3) | Thêm chỉ dẫn: "final counts and checks: see 'v3 update (2026-10-19)' at the end". |
| `## v3 update (2026-10-19)` (dòng 258–270) | Viết lại toàn bộ: câu ghi đè bảng cũ; pipeline v3b (`apply_v3b.py --patch master_patch_all.json --new E_exception_final.json --manifest-patch manifest_patch_v3b.json` → split → verify → check → excel → freeze); ngày 2025-06-01 cho 1.517 câu + 49 câu khác; corpus 6 bản scan thay bằng text-layer, NQ 326/2016 kiểm vbpl.vn + Công báo 125+126 (28/28 trang, không đổi); tổng 1.566 (527/1.039/24), Civil–Family 672 (231/441), phân bố theo loại; smoke 24 (lý do: cụm exception mới làm đổi draw của stratum `follow_up`); key_facts 214 (70/144; K1 68/146), `alqac_0541` loại; NĐ 238/2025 6 item giữ đáp án/ngày 2025-10-01, chỉ sửa `date_rationale`; `w2-par-028` = 16.666.667 đ/người (A.II.1.3); checks 2026-10-19: schema 0 (4 file), `verify_split.py` PASSED (0 leak, **845** gold Articles), `check_v3.py` 0, `verify_dates.py` 0/3.156, `pytest` 161, sheet `v3_review` 117 dòng; chưa human-review: 117 pending + 7 `needs_human`. |
| "Still pending" mục 7 (dòng 248) | Từ "key_facts chưa split" → **đã split 2026-10-19** cho 214 item (70/144); `alqac_0541` loại; SM-12 báo cáo được trên các item còn lại + item tự viết. |

## 7. Điểm điều phối viên cần biết (pha 2)

1. **Split `key_facts` lệch nhẹ so với brief:** brief ghi K1 là 68 Dev + 146 Test; dữ liệu đóng băng thực tế là **70 Dev + 144 Test**. Nguyên nhân: snapshot K1 có trước lần re-split cuối; 16 item đổi phía (9 Dev→Test, 7 Test→Dev), tổng vẫn **214**. Tài liệu dùng số đóng băng 70/144 và ghi chú snapshot K1 68/146. Không cần quyết định; chỉ để đối chiếu khi báo cáo.
2. **Cách tính dòng B trong §E5:** sweep rerank trên **231 Civil–Family Dev** (nơi LLM/rerank thực sự chạy), gate V3 chạy **2 lần trên toàn bộ Dev 527**; thay cho gate 780 câu cũ. Nếu điều phối viên muốn sweep trên toàn bộ 527 thì dòng B và tổng tăng nhẹ (ước tính B ≈ 8,4/3,2; tổng ≈ 63,7/27,9), nhưng cách đang ghi trung thành với mô tả review gốc (rerank sample theo slice).
3. **Bảng cũ đầu README** (1.550 / 524 / 1.026 / smoke 25 / 828 gold) vẫn là snapshot 2026-10-18, được giữ làm lịch sử; header đã trỏ tới mục v3 update và mục này có câu "supersede the 2026-10-18 counts and tables above". Không viết lại toàn bộ README vì ngoài phạm vi mục 3; nếu muốn số cũ biến mất hoàn toàn thì cần một việc riêng.
4. **`alqac_0541`** là lỗi dữ liệu ALQAC (gold "1 năm" vs Điều 232.1 BLDS 2015 "01 tháng"), không sửa item; đã ghi là limitation trong PRD FR-36 và README. Vì vậy 214 chứ không phải 215.
5. **NFR-3 cũng được sửa** (ngoài FR-34) vì vẫn nêu ngân sách hiện tại 23–29/51–64; nay đồng bộ 27–33/60–75. Đây là sửa nhất quán, không phải quyết định mới.

## 8. Kiểm tra pha 2

- **Tổng chi phí:** A…R = **60,2** (unoptimized) và **26,7** (optimized); reserve 25% = **75,3/33,4** — khớp từng dòng và khớp bảng §E5; PRD FR-34/NFR-3 ghi ≈27–33/≈60–75 là làm tròn ra ngoài của hai mức có reserve.
- **Grep số cũ** trên PRD + addendum + architecture: chỉ còn các lần xuất hiện có ngữ cảnh lịch sử — PRD dòng 515 ("replaces the earlier ~780 questions"), changelog PRD dòng 851 (entry 2026-10-18), addendum dòng 329 ("replacing the former 780-question gate"), dòng 340 ("was 51.1 / 23.2 ... on the 2026-10-18 counts"), changelog addendum dòng 402. Không còn mô tả hiện trạng dùng số cũ.
- **Changelog:** PRD có một entry 2026-10-19 với sub-bullet pha 2; addendum một entry 2026-10-19; architecture một entry 2026-10-19 + sub-bullet; `.memlog.md` một bullet mới. Không có mục 2026-10-19 trùng lặp.
- **Số liệu câu:** đối chiếu trực tiếp `master.json`: 1.566 tổng, 527/1.039, CF 672 (231/441), 1.517 câu dùng 2025-06-01 + 49 câu khác, 845 cặp law/article gold, 58 paraphrase (32 CF), 214 key_facts (70/144), smoke 24.
- Chỉ sửa tài liệu; không đụng mã, dữ liệu, manifest. Các check ngày 2026-10-19 trong README là kết quả đã chạy trước đó (schema/verify_split/check_v3/verify_dates/pytest), không chạy lại trong pha 2 vì không có thay đổi dữ liệu.

## 9. Sửa sau D2 (2026-10-19)

D2 review (`F:\RAG\work\questions\v3_work\reviews\D2-review.md`) verdict **NEEDS-FIX**. Điều phối viên giao sửa đúng 6 lỗi; chỉ sửa các chỗ đó, cập nhật changelog và thêm mục này. Backup trước khi sửa: `F:\RAG\work\questions\v3_work\backup_2026-10-19_pre_d2fix\` (`prd.md`, `addendum.md`, `README_eval_v2.md`, `D1-summary.md`).

| D2 / việc | Vị trí | Trước | Sau |
|---|---|---|---|
| D2-01 / 1 | PRD FR-3 (D2 ghi dòng 214) | "Eval corpus = the current Corpus Documents. Freeze timing and the exact eval Document set: not yet decided (chưa chốt)" | Eval corpus = **all 49 manifest Documents** (decided 2026-10-18, OQ11/FR-39); v3 question set frozen 2026-10-19 (**1,566 items**, `FREEZE.sha256`); freeze date of a corpus version still open (OQ11). |
| D2-01 / 1 | Addendum §A3 (D2 ghi dòng 106) | "Freeze timing and the exact eval Document set: not yet decided (chưa chốt), PRD OQ11." | Eval Document set = all 49 manifest Documents (decided 2026-10-18); v3 question set frozen 2026-10-19 (1,566 items, `FREEZE.sha256`); corpus freeze date still open (PRD OQ11). |
| D2-02 / 2 | PRD FR-30 (D2 ghi dòng 491) | "It is enlarged to about 75–80 Questions. There are 39 existing ... (35 civil and 4 in `pdf_set.json`); about 40 more will be drafted ..." | Frozen v3 set: **106** unanswerable (Dev **43** / Test **63**); **40** in the Civil–Family LLM slice (Dev **16** / Test **24**); target 75–80 superseded, drafting complete. |
| D2-03 / 3 | PRD §13 (D2 ghi dòng 824) | "about 35 unanswerable items on the Test side ... about 60 paraphrases" | **63** unanswerable Test (**24** CF); paraphrase target ≈ 60; frozen **58** whole-set, **32** CF. |
| D2-04 / 4 | PRD SM-2 (D2 ghi dòng 734, 737) | Heading "≈ 75–80"; "Even at n ≈ 75–80, the CI is about ±9 points" | Heading: frozen 106 (43/63; 40 CF = 16/24). Development aim: CF Test **n = 24**, Wilson CI ≈ **±14** (descriptive only); alternative all **63** Test, CI ≈ ±9, requires LLM evaluation beyond FR-39 and a recost; **final SM-2 scope is a user decision (24 CF vs 63 Test), not chosen here**. |
| D2-04 / 4 | Addendum §E2 (D2 ghi dòng 290) | "Unanswerable at about 75–80 items gives a CI of about ±9 points ..." | Frozen 106 (43/63; 40 CF = 16/24); CF Test n = 24 CI ≈ ±14; alternative 63 Test CI ≈ ±9 with FR-39 scope/cost implications; scope left to the user. |
| D2-04 / 4 | PRD Glossary (D2 ghi dòng 131) | "the stratified set of about 75–80 Questions" | Target ≈ 75–80; frozen **106** whole-set (43/63), **40** CF (16/24). |
| D2-05 / 5 | README v3 update (D2 ghi dòng 270) | "the 117 items in `v3_review` (`review_status = pending`) and the 7 `needs_human` items" | **166** items `review_status = pending` in `master.json`; 117 in `v3_review`; **49 outside both review sheets** (table 15, version 14, follow-up 6, compare 6, unanswerable 4, ALQAC 4); plus 7 `needs_human`. Whether the 49 need review before freeze is a user decision. |
| D2-06 / 6 | Addendum §E5 row D (D2 ghi dòng 331) + new paragraph after the table | Note "24-question smoke; 60 runs retrieval-only or cached", inconsistent with 14.0/4.5 | Note states the two bases: unoptimized = **100 full LLM runs**, optimized = **60-run cached schedule**. New open-decision paragraph: if only 40 full runs (60 cached), D = **5.6 / 1.8**, total **51.8 / 24.0**, reserve **64.8 / 30.0** (estimates); **user decision, not chosen here**. |

**Changelog:** PRD §14 có thêm sub-bullet **Post-D2 review fixes** dưới entry 2026-10-19; addendum changelog có sub-bullet tương ứng; README sửa trực tiếp bullet trong mục v3 update (không có changelog riêng).

**Kiểm chứng số liệu trước khi sửa (trực tiếp `master.json` + `work/reports/civil_review.xlsx`):**

- `review_status = pending`: **166**; trong `v3_review`: **117**; ngoài cả `v3_review` và `v2_review_sample`: **49** (table 15, version 14, follow_up 6, compare 6, unanswerable 4, ALQAC 4); `needs_human`: **7** (trạng thái riêng, không nằm trong 166).
- Unanswerable: **106** toàn bộ (Dev 43 / Test 63); CF **40** (Dev 16 / Test 24).
- Paraphrase: **58** toàn bộ, **32** CF.
- Phương án row D: thay 14.0/4.5 bằng 5.6/1.8 → tổng 60.2 − 8.4 = **51.8** và 26.7 − 2.7 = **24.0**; reserve 25% = **64.8 / 30.0**. Khớp số điều phối viên đưa.

**Không sửa (ngoài 6 việc được giao):** các điểm còn lại của D2-06 (0,013 → 0,0127, base của R, basis A/B/E1/E2), D2-07 (ngân sách 20–30 USD vs reserve 33,4), D2-08 (collection 2 vs 3 segment), nửa PRD của D2-09 (câu "in the v3_review sheet"), D2-10 (`project-compass.md`), D2-11 (`.memlog.md` lịch sử). Riêng nửa README của D2-09 được xử lý kèm theo câu mới ("`review_status = pending` in `master.json`").
