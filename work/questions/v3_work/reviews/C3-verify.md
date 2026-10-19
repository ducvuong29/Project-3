# C3 verify — verify_dates, score_version_retrieval, eval_retrieval article mode

- Người verify: C3 (độc lập với C1/C2)
- Ngày: 2026-10-19
- Phạm vi: `tools/verify_dates.py`, `tools/score_version_retrieval.py`, `tools/eval_retrieval.py`, `tools/tests/test_verify_dates.py`, `tools/tests/test_score_version_retrieval.py`, `tools/tests/test_eval_retrieval.py`
- Dữ liệu thật: `questions/eval_v2/{master,dev,test,smoke}.json`, `corpus/manifest.csv`
- Đối chiếu: `questions/v3_work/reviews/C2-review.md` (14 finding) và mục "Sửa sau C2" trong `questions/v3_work/reviews/C1-summary.md`
- Môi trường: `F:\RAG\work`, mọi lệnh Python đặt `PYTHONIOENCODING=utf-8`, Console Windows.
- C3 không sửa code; chỉ ghi file báo cáo này.

## 1. Kết quả các lệnh

| # | Lệnh | Kết quả | Exit |
|---|---|---|---|
| 1 | `python -m pytest -q tools/tests` | **161 passed in 1.90s** (không skip/fail) | 0 |
| 2 | `python tools/verify_dates.py` (mặc định 4 file) | master 1550 items/0 lỗi; dev 524/0; test 1026/0; smoke 25/0; **checked 3125 items in 4 files, 0 errors** | 0 |
| 3 | `python tools/verify_dates.py questions/eval_v2/master.json` | 1550 items, 0 errors | 0 |
| 4 | `python tools/verify_dates.py questions/eval_v2/dev.json` | 524 items, 0 errors | 0 |
| 5 | `python tools/verify_dates.py questions/eval_v2/test.json` | 1026 items, 0 errors | 0 |
| 6 | `python tools/verify_dates.py questions/eval_v2/smoke.json` | 25 items, 0 errors | 0 |
| 7 | `python tools/verify_dates.py --json-out <temp>/dates.json` | JSON ghi đúng; totals `items=3125, errors=0`, đủ 8 category đều 0 | 0 |
| 8 | `python scripts/eval_v2/check_v3.py` | `items 1550 no_date 0 quote_miss 0`; `gold_not_in_force 0 []`; `distractor_in_force 0 []`; `unknown laws set()`; dev 524/test 1026 | 0 |
| 9 | `score_version_retrieval --results perfect.json --stage rerank` | **56 items, hit=56, miss=0, violations=0, clean=56, missing_results=0, errors=0, unscored_answer_fields=21** | 0 |
| 10 | `score_version_retrieval --results mixed.json` (dense+rerank, không `--stage`) | 56 ERROR: `chunks span stages ['dense', 'rerank']; pass --stage to select one` | 1 |
| 11 | `score_version_retrieval --results mixed.json --stage rerank` | 56 HIT, 0 miss, 0 vi phạm | 0 |
| 12 | `score_version_retrieval --results mixed.json --stage dense` | hit=0, miss=56 (toàn bộ chunk dense là luật trung tính), 0 vi phạm | 0 |
| 13 | `score_version_retrieval --results mixed.json --stage context` | 56 ERROR: `no chunk at stage 'context'` | 1 |
| 14 | `score_version_retrieval --results keyed.json` (`debug` dict theo stage, không `--stage`) | 56 ERROR: `chunks are keyed by stage; pass --stage to select one` | 1 |
| 15 | `score_version_retrieval --results keyed.json --stage rerank` | 56 HIT, 0 lỗi | 0 |
| 16 | `score_version_retrieval --results no_stage.json` (legacy không có stage) | 56 HIT (nhận là single-stage legacy) | 0 |
| 17 | `score_version_retrieval --results no_stage.json --stage rerank` | 56 ERROR: `chunks carry no stage; cannot select --stage 'rerank'` | 1 |
| 18 | **Case âm — chèn luật cấm**: `neg_forbidden.json` (civ-ver-002 thêm `33/2005/QH11` rank 2) | hit=56, **violations=1 question/1 occurrence**, clean=55; in đúng `civ-ver-002 ... violation: 33/2005/QH11 in topk rank=2` | 0 |
| 19 | **Case âm — bỏ gold**: `neg_missing.json` (civ-ver-003 bỏ chunk gold) | **hit=55, miss=1**; in đúng `civ-ver-003 MISS ... missing: 91/2015/QH13#429` | 0 |
| 20 | `partial_stage.json` (một item có chunk thiếu stage lẫn chunk có stage, không `--stage`) | 55 HIT + 1 ERROR (civ-ver-002): `some chunks have no stage while others do; pass --stage` | 1 |
| 21 | `partial_rank.json` (civ-ver-002: chunk gold rank 5 đứng sau chunk sai không rank) | 56 HIT; chunk có rank được sort trước, chunk không rank xuống cuối | 0 |
| 22 | `score_version_retrieval --date-filter off` trên perfect không có `citations` | 56 ERROR: `date_filter is off but the result item has no list-valued 'citations'` | 1 |
| 23 | Như #22 nhưng thêm `citations: []` cho mọi item | 56 HIT, 0 vi phạm | 0 |
| 24 | `eval_retrieval --qrels master.json --run perfect_run.jsonl` (auto) | **`mode=article (gold unit: (law_id, article_id)), 1444 gold queries, 0 missing`**; @1 hit=1.0 recall=0.9481 mrr=1.0 ndcg=1.0; @5/@10 recall=mrr=ndcg=1.0 | 0 |
| 25 | `eval_retrieval --mode article` (ép tường minh, master) | `mode=article`, 1444 gold queries; @5 hit=recall=mrr=ndcg=1.0 | 0 |
| 26 | `eval_retrieval --split test --mode article` | `mode=article`, **963 gold queries**, @5 hit=recall=mrr=ndcg=1.0 | 0 |
| 27 | Đếm đơn vị vàng article mode | Master **1444 query / 1615 đơn vị phân biệt**; dev 481/538; test 963/1077; 62 item có `parts[].evidence`, **0 đơn vị part-only**; `load_qrels` union = 1615 | — |
| 28 | `eval_retrieval` run trộn stage, không `--stage` | `error: run chunks span stages ['dense', 'rerank']; pass --stage to select one` | 1 |
| 29 | `eval_retrieval` run trộn stage, `--stage rerank` | `mode=article`, 1444 query, @5 tất cả 1.0 | 0 |
| 30 | Validate input eval_retrieval | evidence thiếu `article_id`/non-object/thiếu item id → `ValueError`; `ranked: null`/dict → `ValueError`; qid trùng → `ValueError`; TREC rank hỏng → `ValueError` | — |
| 31 | `eval_retrieval --k 0` | `error: --k must be positive` | 1 |
| 32 | `eval_retrieval --mode text` trên qrels evidence | `error: ... requested mode 'text' but the qrels are 'pdf'` (không traceback) | 1 |
| 33 | `eval_retrieval --split nosuch --run-b ...` (gold rỗng) | `error: no gold queries selected` (không assertion bootstrap) | 1 |
| 34 | `eval_retrieval --json-out <temp>/nested/deep/r.json` | File được tạo, parent tự tạo | 0 |

Ghi chú về fixture: `perfect.json`, `mixed.json`, `keyed.json`, `no_stage.json`, `neg_forbidden.json`, `neg_missing.json`, `partial_stage.json`, `partial_rank.json` được sinh **từ chính 56 item version thật trong `master.json`** (mỗi must unit một chunk, `stage=rerank`, rank tăng dần; luật trung tính cho case âm là `54/2010/QH12`, không xuất hiện trong bất kỳ must/forbidden nào của 56 câu). File fixture nằm trong thư mục temp của hệ thống, không ghi vào repo.

## 2. Đối chiếu 14 finding của C2

| ID | Mức | Trạng thái sau sửa | Bằng chứng ngắn |
|---|---|---|---|
| H1 | high | **Fixed** | `ranked_chunks()` lọc đúng một stage trước khi cắt top-k; mixed dense+rerank không `--stage` → 56 ERROR exit 1; `--stage rerank` → 56 HIT; `--stage dense` → 56 MISS; `debug` keyed-by-stage bắt buộc `--stage`; `eval_retrieval.filter_run_stage()` chặn trộn stage tương tự (#10–#17, #28–#29). |
| M1 | medium | **Fixed** (còn lệch có chủ đích với `check_v3.py`) | Bỏ `if signal: continue`; chỉ miễn khi `gold.replaced_by == distractor` hoặc `distractor.replaced_by == gold`. 4 item thật `civ-ver-013/014/015`, `v2-ver-013` pass; item tổng hợp signal + distractor in-force không liên quan (`54/2010/QH12`) báo đúng `distractor_in_force`; distractor là successor được miễn. `check_v3.py` vẫn exemption rộng nhưng dữ liệu hiện 0 lỗi (xem mục 4.1). |
| M2 | medium | **Fixed** | 11 item `replaced_repealed` thật đều pass; item tổng hợp chỉ có ngày hết hiệu lực, thiếu successor → `key_facts_missing_successor`; item `not_yet_in_force` chỉ cần `effective_date` → pass. Giới hạn substring/proximity còn lại được C1 ghi nhận, C2 xếp là "nên", không chặn. |
| M3 | medium | **Fixed** | Expectation không phải object, must rỗng, must là string, unit thiếu article, `k=0`, `k=True` đều trả `hit=False` + `error`; empty must + result None → ERROR (không HIT ảo); result trùng qid → ERROR. |
| M4 | medium | **Fixed** | `mentions_boundary` nhận `ngày 1/1/2017`, `1-1-2017`, `1.1.2017`; ngày biên `31/12/2020` cho `not_yet_in_force` đúng. |
| M5 | medium | **Fixed** | `_bool_field`/`parse_bool`: `None` → default; `true/false` (kể cả `" FALSE "`) → bool; `0`, `1`, `{}`, `"yes"` → lỗi input. `version_note: "false"` không còn được coi là Version Note; `date_filter` sai kiểu thành ERROR. |
| L1 | low | **Fixed** | `citations_of`: `null`, `{}`, `"x"`, list chứa non-object → `None`; `[]` hợp lệ; filter off + `citations: null` → ERROR. |
| L2 | low | **Fixed** | Sort chunk có rank hợp lệ trước, chunk thiếu rank xuống cuối (partial_rank 56 HIT); `article_ids: null` fallback `article_id` ở cả `covered_units` và `eval_retrieval.covers`. |
| L3 | low | **Fixed theo hướng ghi nhận + chấm phần có thể** | `unscored_answer_fields` liệt kê và đếm đúng **21 item** (10 `answer_text_must_contain` non-empty, 3 group, 8 `required_expired_flag`); legacy `required_expired_flag` được kiểm qua citations khi filter off: thiếu Version Note → violation, có Version Note → clean. Phần answer text/group không chấm vì tool không có answer text — đã ghi rõ trong docstring. |
| L4 | low | **Fixed** | JSON hỏng/`{}` → `error:` + exit 1 (không traceback); manifest thiếu cột, trùng `law_id`, `effective_date` hỏng, `expiry < effective`, `replaced_by` thiếu `expiry` đều exit 1 với thông báo rõ. |
| L5 | low | **Fixed** | Evidence thiếu id/non-object → `ValueError`; `parts[].evidence` được đưa vào gold; `ranked: null`/dict, qid trùng, TREC rank hỏng → `ValueError`; `has_article_chunks` chỉ True khi id không rỗng; `--k <= 0`, mode mismatch, gold rỗng + `--run-b` đều exit 1 sạch; `--json-out` tạo parent. |
| L6 | low | **Accepted counter-note (đã tài liệu hóa)** | Giữ nDCG chunk-level; docstring nói rõ và khuyến nghị Recall@k/MRR cho FR-12. Kiểm lại: 1 chunk phủ 2 Article → hit=recall=MRR=1.0 nhưng nDCG=0.6131; 2 chunk riêng → nDCG=1.0. Đây là lựa chọn (b) của C2 và phù hợp vì FR-12/addendum chỉ yêu cầu Recall@k/MRR. |
| L7 | low | **Accepted counter-note (đã tài liệu hóa, follow-up)** | `manifest.status_on()` vẫn khác vocabulary (`expired/superseded_text`) và coi `effective_date` trống là in-force, trong khi `verify_dates.effective_status_at()` là canonical cho CI. C1 không sửa `manifest.py` (ngoài phạm vi, tránh phá pipeline cũ); đã ghi rõ trong summary. Rủi ro drift còn lại, không ảnh hưởng dữ liệu hiện tại. |
| L8 | low | **Fixed** | Test tăng 96 → **161**; đủ nhánh C2 liệt kê: stage trộn/keyed, rank một phần, date_filter/version_note/depends_on_text_signal sai kiểu, must rỗng/hỏng/k sai, citations null/dict/string, qid trùng, `article_ids: null` + singular, parts evidence, ranked null/dict, gold rỗng + `--run-b`, `k<=0`, parent `--json-out`/`--per-query`. Danh sách test thực tế khớp (33 test verify_dates, 49 score_version, 20 eval_retrieval). |

## 3. Phong cách code và phạm vi

- Cả 3 tool đều có module docstring mô tả contract, ví dụ CLI và hành vi lỗi; dùng `argparse`; không có dependency mới (chỉ stdlib + `textutil` nội bộ: `nfc`, `norm_law_id`, `norm_article_id`, `read_json_or_jsonl`).
- `verify_dates.py` không import `check_v3.py`; không tạo coupling với pipeline cũ.
- `eval_retrieval.py` giữ nguyên hành vi pdf/text cũ; article mode là mode chính theo docstring và CLI help (`article=(law_id, article_id) [primary]`), auto chọn article khi run có id Article (đã kiểm #24).
- Không thấy thay đổi ngoài phạm vi `tools/`, `tools/tests/` và file summary (workspace không có git nên không diff toàn bộ được; kiểm bằng nội dung file và các lệnh trên).
- `check_v3.py` không bị sửa: vẫn cho cùng số item và 0 lỗi như C1/C2 công bố.

## 4. Lưu ý cho báo cáo cuối

1. **`check_v3.py` vẫn exemption distractor rộng cho item signal** (`scripts/eval_v2/check_v3.py:32-33`), nên `verify_dates.py` hiện chặt hơn `check_v3.py`. Dữ liệu thật hiện không có trường hợp lệch (4 item signal đều có quan hệ manifest hợp lệ; cả hai tool đều 0 lỗi). Khi có quyền sửa pipeline, nên hợp nhất logic hoặc thêm field dữ liệu tường minh.
2. **nDCG trong article mode là chunk-level**, không phải article-level. Báo cáo chính thức nên dùng **Recall@k và MRR** cho FR-12; không so sánh nDCG giữa các granularity chunk khác nhau.
3. **Hai định nghĩa status song song**: `verify_dates.effective_status_at()` là canonical cho CI theo AD-18; `manifest.status_on()` vẫn dùng vocabulary khác. Nên hợp nhất trong một thay đổi riêng có test đối chiếu trước khi promote.
4. **Exit code của `score_version_retrieval.py`**: chỉ trả 1 khi có lỗi input (expectation hỏng, thiếu `--stage`, thiếu `citations` khi filter off...). Miss và vi phạm vẫn exit 0 (đã kiểm case âm #18/#19). Nếu dùng làm CI gate cho chất lượng retrieval, phải parse dòng summary (`miss`, `violations`) chứ không chỉ dựa vào exit code.
5. **`--date-filter off` yêu cầu mọi item có `citations` dạng list** (kể cả `[]`), nếu thiếu trường là lỗi input. Bộ sinh result của benchmark phải xuất `citations` (có thể rỗng) khi định chấm nhánh này.
6. **`unscored_answer_fields=21`** là các trường answer-level không chấm được vì tool chỉ có retrieval result, không có answer text: 10 `answer_text_must_contain` non-empty, 3 `answer_must_contain_one_of_each_group`, 8 legacy `required_expired_flag` (phần Version Note của legacy đã được chấm qua citations khi filter off). Con số này không ảnh hưởng điểm retrieval.
7. **`v2-ver-013`** dùng cửa sổ manifest tổng hợp cho `100/2015/QH13` (2016-07-01..2017-12-31); exemption hiện dựa trên quan hệ predecessor `100/2015/QH13 -> 01/VBHN-VPQH` (gold). Nên nêu rõ bối cảnh dữ liệu này trong báo cáo cuối để tránh hiểu nhầm là luật gốc từng có hiệu lực thực tế.
8. **M2 dùng substring trên toàn bộ key facts**, chưa gắn vị trí với đúng luật gold. Dữ liệu hiện sạch và tool vẫn fail được trường hợp thiếu ngày/thiếu successor; nếu mở rộng dữ liệu nên cân nhắc kiểm proximity.
9. **Con số "963 gold query" trong C1-summary là split `test`**, không phải toàn master. Master là **1444 query / 1615 đơn vị vàng**; dev 481/538; test 963/1077.

## 5. Verdict

**ĐẠT.**

- Không còn lỗi mức high: H1 đã được sửa và kiểm độc lập trên payload nhiều stage (mixed và keyed-by-stage), cả `score_version_retrieval.py` lẫn `eval_retrieval.py`.
- Toàn bộ test qua: **161 passed**, exit 0.
- Dữ liệu thật sạch: `verify_dates.py` **3125 item / 0 lỗi** trên 4 file; `check_v3.py` **0 lỗi**; perfect run **56/56 HIT, 0 miss, 0 vi phạm**; article mode **1444 query / 1615 đơn vị**, perfect run @5 đạt 1.0.
- Các finding medium M1–M5 đã sửa đúng và có bằng chứng độc lập; các finding low đã sửa hoặc được counter-note hợp lý, có tài liệu hóa (L6, L7).
- Các lưu ý còn lại ở mục 4 là rủi ro/ghi chú vận hành, không phải lỗi chặn nhóm việc 4.
