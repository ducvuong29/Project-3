# C2 review — verify_dates, score_version_retrieval, eval_retrieval article mode

- Người review: C2
- Ngày: 2026-10-19
- Phạm vi: `tools/verify_dates.py` (mới), `tools/score_version_retrieval.py` (mới), `tools/eval_retrieval.py` (sửa: thêm mode `article`), `tools/tests/test_verify_dates.py`, `tools/tests/test_score_version_retrieval.py`, `tools/tests/test_eval_retrieval.py`, đối chiếu `questions/v3_work/reviews/C1-summary.md`.
- Tài liệu đối chiếu (bản đang có trong workspace): `questions/v3_work/backup_2026-10-18/docs/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md`, `questions/v3_work/backup_2026-10-18/docs/prds/prd-RAG-2026-10-14/addendum.md` và `prd.md`, `scripts/eval_v2/check_v3.py`, `questions/eval_v2/master.json`.
- **Verdict tổng: PASS-with-fixes.**

Lý do ngắn: ba lệnh bắt buộc đều đạt (96 test, verify_dates 3125 item/0 lỗi, check_v3 0 lỗi), logic lõi AD-18/FR-12 đúng trên dữ liệu thật. Tuy nhiên còn 1 lỗi mức high về chọn `stage` khi chấm top-k, 2 điểm lệch contract literal của AD-16/FR-37 (M1, M2), và vài lỗi im lặng có thể làm sai điểm khi input xấu (M3-M5). Không FAIL vì không có lỗi nào làm sai kết quả trên dữ liệu hiện tại với input đúng contract một stage; không PASS tuyệt đối vì H1/M1/M2 phải được quyết định trước khi dùng điểm số làm gate.

## 1. Kết quả các lệnh bắt buộc

Chạy tại `F:\RAG\work`, đặt `PYTHONIOENCODING=utf-8`:

```text
python -m pytest -q tools/tests
  → 96 passed in 1.72s, exit 0

python tools/verify_dates.py
  F:\RAG\work\questions\eval_v2\master.json: 1550 items, 0 errors
  F:\RAG\work\questions\eval_v2\dev.json: 524 items, 0 errors
  F:\RAG\work\questions\eval_v2\test.json: 1026 items, 0 errors
  F:\RAG\work\questions\eval_v2\smoke.json: 25 items, 0 errors
  checked 3125 items in 4 files, 0 errors, exit 0

python scripts/eval_v2/check_v3.py
  items 1550 no_date 0 quote_miss 0
  gold_not_in_force 0 []
  distractor_in_force 0 []
  unknown laws set()
  dates [('2025-06-01', 1501), ('2026-10-16', 13), ('2025-10-01', 7), ('2020-06-01', 5), ('2021-06-01', 4), ('2023-06-01', 3), ('2020-03-01', 2), ('2025-08-01', 1), ('2019-09-01', 1), ('2025-03-01', 1), ('2016-06-01', 1), ('2022-09-01', 1)]
  CF total 656
  unanswerable dev 16 test 24
  partial dev 15 test 23
  exception dev 9 test 13
  version dev 16 test 22
  compare dev 7 test 20
  everyday dev 21 test 42
  follow_up dev 15 test 28
  alqac dev 124 test 261
  all dev 524 test 1026
  exit 0
```

Kiểm tra thêm (không bắt buộc, dùng dữ liệu thật):
- 106 item có `retrieval_expectation`: 56 version, 27 everyday, 16 partial, 6 compare, 1 exception.
- 82 item dùng `must_include_topk`, 24 item legacy dùng `must_include`; `k=5` cho 82 item, `k=10` cho 24 item; không có must-list rỗng, không có unit thiếu `law_id`/`article_id`, `k` luôn dương.
- Run "perfect" dựng từ chính expectation: 56/56 version HIT, 0 miss, 0 vi phạm. Chèn thêm chunk/citation của luật bị cấm: 41 câu vi phạm/41 lượt (filter on và off), 15 câu clean, hit vẫn 56.
- `eval_retrieval --mode article` trên `master.json`: 1444 câu trả lời được, 1615 đơn vị vàng phân biệt; run perfect đạt hit=recall=MRR=nDCG@5=1.0. Trên split `test`: 963 câu, 1077 đơn vị. Con số 963 trong C1-summary là split test, không phải toàn master.
- Manifest: 49 dòng, `law_id` duy nhất, không dòng nào trống `effective_date`, không có `expiry_date < effective_date`, không có `replaced_by` mà thiếu `expiry_date`.

## 2. Findings

Bảng tóm tắt:

| ID | Mức | file:line | Tóm tắt |
|---|---|---|---|
| H1 | high | `tools/score_version_retrieval.py:93-108` (thêm `tools/eval_retrieval.py:100-115`) | Không chọn `stage`; trộn dense/sparse/fused/rerank rồi cắt top-k |
| M1 | medium | `tools/verify_dates.py:183-184` (docstring `:15-17`) | Miễn toàn bộ kiểm tra distractor cho item signal, trái AD-16/FR-37 literal |
| M2 | medium | `tools/verify_dates.py:164-170` | Chỉ kiểm ngày biên, không kiểm "successor" như FR-37 yêu cầu |
| M3 | medium | `tools/score_version_retrieval.py:123-154, 173-202, 225-240` | Must-list rỗng/hỏng tạo HIT ảo; kết quả thiếu vẫn có thể hit; k không hợp lệ bị bỏ qua |
| M4 | medium | `tools/verify_dates.py:97-106` | Thiếu dạng ngày không zero-padding (`1/1/2017`) |
| M5 | medium | `tools/score_version_retrieval.py:183-188, 218`; `tools/verify_dates.py:136` | `date_filter`/`version_note`/`depends_on_text_signal` nhận chuỗi/null sai kiểu |
| L1 | low | `tools/score_version_retrieval.py:111-117` | `citations: null` bị coi là danh sách rỗng thay vì lỗi input |
| L2 | low | `tools/score_version_retrieval.py:106-107, 162`; `tools/eval_retrieval.py:142` | Rank thiếu một phần thì không sort; `article_ids: null` che `article_id` |
| L3 | low | `tools/score_version_retrieval.py:123-222` | Bỏ qua các trường answer-level của 16 item version và 8 item legacy |
| L4 | low | `tools/verify_dates.py:211-263, 72-76` | File JSON/CSV hỏng gây traceback; không validate thứ tự ngày/trùng law_id |
| L5 | low | `tools/eval_retrieval.py:59-121, 227-286` | Thiếu validate input/gold; auto mode có thể chấm 0 im lặng |
| L6 | low | `tools/eval_retrieval.py:154-172` | nDCG là chunk-level nhưng IDCG là article-level; perfect run có thể < 1.0 |
| L7 | low | `tools/verify_dates.py:52-69` vs `tools/manifest.py:78-90` | Hai định nghĩa status song song, khác vocabulary và edge behavior |
| L8 | low | tests | Thiếu nhánh test cho các lỗi trên |

### H1 — [high] `tools/score_version_retrieval.py:93-108` — trộn stage khi chấm top-k

**Mô tả.** `ranked_chunks()` lấy mọi chunk trong result, sort theo `rank` nếu tất cả đều có rank, rồi `score_item()` cắt `[:k]`. Nhưng AD-15 (`ARCHITECTURE-SPINE.md:147`) nói debug event là "retrieved chunk list per stage", payload (`:256`) có trường `stage`, và addendum §E2 (`addendum.md:252`) yêu cầu báo cáo theo từng stage (dense, sparse, fused, rerank, context). Rank là 1-based trong từng stage, nên sort gộp sẽ trộn các stage: top-k có thể là dense#1, sparse#1, rerank#1... chứ không phải một ranking thật. Nếu `debug` là dict keyed by stage, `ranked_chunks()` chọn list đầu tiên (`:100-102`), tức dense hoặc rerank tùy thứ tự key, không có cơ sở ngữ nghĩa.

**Bằng chứng.** Cùng một item, `k=1`, gold là `GOLD#1`:
- chunks `[dense#1 OTHER, rerank#1 GOLD, dense#2 ...]` → `score_item` trả `hit=False`, `missing=['GOLD#1']`.
- chỉ giữ chunks `stage=rerank` → `hit=True`.
- `debug={"dense":[OTHER#1], "rerank":[GOLD#1]}` → chọn dense → `hit=False`.

Đây là lỗi im lặng: report vẫn in HIT/MISS trông hợp lệ, nhưng điểm sai. `eval_retrieval.load_run()` (`:100-115`) cũng bỏ qua `stage`; nếu runner ghi nhiều stage vào một run, metrics cũng trộn tương tự và không thể báo cáo per-stage.

**Proposed fix.**
1. Thêm `--stage {dense,sparse,fused,rerank,context,final_context}` cho `score_version_retrieval.py`. Nếu result item có chunk thuộc >1 stage mà không truyền `--stage`, trả lỗi input (exit 1), không đoán.
2. Nếu `debug` là dict keyed by stage, yêu cầu đúng key `--stage`; bỏ fallback "list đầu tiên".
3. Chốt stage mặc định cho version scoring trong docstring/contract (gợi ý `rerank`, hoặc `context` nếu chấm top-k sau cross-reference; phải ghi rõ). Cùng cơ chế cho `eval_retrieval.py`: mỗi run file là một stage, hoặc thêm `--stage` để filter.
4. Test: dense+rerank trộn (phải lỗi khi không chọn stage), chọn rerank (hit), chọn dense (miss), debug dict keyed by stage.

Nếu team quyết định runner luôn flatten đúng một stage vào mỗi result item thì vẫn phải thêm validation này; khi đó H1 có thể hạ xuống medium sau khi guard + doc được thêm.

### M1 — [medium] `tools/verify_dates.py:183-184` — miễn distractor cho item signal trái contract literal

**Mô tả.** AD-16 (`ARCHITECTURE-SPINE.md:152`) nói verify_dates fail "when a `distractor_evidence` Document is in force"; ngoại lệ `depends_on_text_signal` chỉ gắn với gold ("except items with `depends_on_text_signal`, whose key facts must carry the Version Note facts"). PRD FR-37 (`prd.md:562`) cũng vậy: "a script fails if a gold Document is not in force ..., or if a `distractor_evidence` Document is. Exception: items marked `depends_on_text_signal` may have a repealed gold Document; their key facts must then include the Version Note facts (expiry date and successor)." Ngoại lệ không bao phủ distractor. Code hiện tại `if signal: continue` bỏ toàn bộ kiểm tra status của distractor cho mọi item signal.

**Dữ liệu thật bị ảnh hưởng (4 item).**
- `civ-ver-013`, `civ-ver-014`, `civ-ver-015`: distractor là luật kế nhiệm đang còn hiệu lực (`91/2015/QH13`, `52/2014/QH13`) — hợp lý về ngữ nghĩa "luật hiện hành", nhưng trái literal AD-16/FR-37.
- `v2-ver-013` (`question_date=2017-12-01`): gold `01/VBHN-VPQH` chưa có hiệu lực (effective 2018-01-01); distractor `100/2015/QH13` có `effective_date=2016-07-01`, `expiry_date=2017-12-31` theo manifest nên được tính là in force. Notes của manifest nói bản gốc 100/2015 trên thực tế chưa từng có hiệu lực (bị hoãn đến 2018-01-01) và giữ cửa sổ 2016-07-01..2017-12-31 cho filter. Vì vậy exemption đang che một mâu thuẫn dữ liệu/contract thật, không chỉ che "replacement law".

Docstring `:15-17` giải thích "the distractor is the replacement law", nhưng với `v2-ver-013` distractor là văn bản gốc (predecessor), không phải replacement. Exemption toàn bộ cũng có thể che một distractor in-force không liên quan trong item signal tương lai.

**Bằng chứng.** Item signal tổng hợp có gold `33/2005/QH11` (hết hiệu lực) và distractor `45/2019/QH14` (in force, không liên quan) + key facts có ngày hết hiệu lực → `check_item` trả `[]` (pass).

**Proposed fix.** Chọn một hướng và ghi vào AD-16/FR-37:
1. Sửa dữ liệu: bỏ luật kế nhiệm đang hiện hành khỏi `distractor_evidence` của `civ-ver-013/014/015` (nó là luật hiện hành, không phải distractor), hoặc thêm field item-level `distractor_in_force_allowed: true` + lý do. Với `v2-ver-013`, đánh dấu rõ cửa sổ manifest tổng hợp bằng field máy đọc được (ví dụ `synthetic_window: true`/`date_note`) và chỉ cho phép đúng trường hợp đó, hoặc thay distractor bằng văn bản thực sự ngoài hiệu lực.
2. Sửa code: thay `if signal: continue` bằng allow-list hẹp — chỉ bỏ qua khi distractor là `replaced_by` của gold, hoặc item có field cho phép tường minh; mọi trường hợp khác vẫn báo `distractor_in_force` (kể cả khi status là `unknown`).
3. Sửa docstring cho đúng (không phải mọi distractor của signal item là replacement law).
4. Test: signal + distractor là successor in-force (được phép), signal + distractor in-force không liên quan (phải fail), signal + distractor có ngày manifest hỏng (không được bỏ qua im lặng).

Lưu ý: `check_v3.py:32-33` cũng có exemption này; nếu chỉ sửa `verify_dates.py` thì hai CI sẽ lệch nhau. Phải sửa cả hai hoặc sửa contract/dữ liệu trước.

### M2 — [medium] `tools/verify_dates.py:164-170` — thiếu kiểm tra "successor" của Version Note

**Mô tả.** PRD FR-37 (`prd.md:562`) yêu cầu key facts của item signal có "Version Note facts (expiry date and successor)". Tool chỉ kiểm ngày biên (`expiry_date` cho `replaced_repealed`, `effective_date` cho `not_yet_in_force`); không bao giờ kiểm luật kế nhiệm. Vì vậy một item có ngày hết hiệu lực nhưng thiếu "thay bằng luật nào" vẫn pass.

**Dữ liệu thật.** 52 item signal; 16 item có gold ngoài hiệu lực: 11 `replaced_repealed`, 5 `not_yet_in_force`. 11 item replaced đều có nêu successor bằng tên viết tắt hoặc số hiệu:
- `w3-ver-011/014/015/018`: "BLDS 2015";
- `w3-ver-012/013/016/017`: "Luật HNGĐ 2014";
- `civ-ver-013/014/015`: "Bộ luật Dân sự 2015 (91/2015/QH13)" / "Luật Hôn nhân và gia đình 2014 (52/2014/QH13)".
Vì vậy có thể thêm check mà không phải sửa dữ liệu, nếu có alias map. 5 item `not_yet_in_force` chỉ cần ngày hiệu lực (đúng như tool đang làm).

**Bằng chứng.** Item signal tổng hợp, gold `33/2005/QH11` (replaced), key facts chỉ có "BLDS 2005 hết hiệu lực sau ngày 31/12/2016" → `check_item` trả `[]`; thêm successor cũng `[]`. Tool không phân biệt.

**Proposed fix.**
1. Khi `status == "replaced_repealed"`, yêu cầu key facts chứa `replaced_by` law_id hoặc alias/title+year của successor. Thêm map nhỏ trong tool (hoặc cột manifest `short_name`/`aliases`), ví dụ `91/2015/QH13 → ["BLDS 2015", "Bộ luật Dân sự 2015"]`, `52/2014/QH13 → ["Luật HNGĐ 2014", "Luật Hôn nhân và gia đình 2014"]`.
2. Giữ check ngày hiện tại; với `not_yet_in_force` chỉ cần `effective_date`.
3. Nên gắn ngày/successor với đúng luật gold (theo tên hoặc vị trí gần trong cùng key fact), vì `mentions_boundary` hiện chỉ tìm substring trong toàn bộ key facts; một ngày của luật khác có thể làm pass.
4. Test: chỉ có ngày (fail), ngày + law_id (pass), ngày + alias (pass), `not_yet` + effective date (pass), ngày của luật khác (fail nếu áp dụng proximity).

### M3 — [medium] `tools/score_version_retrieval.py:123-154, 173-202, 225-240` — HIT ảo và bỏ qua input hỏng

**Mô tả.** `normalize_expectation()` bỏ im lặng unit không phải dict, unit thiếu `law_id`/`article_id`, field không phải list; `must_include_topk` là string sẽ bị lặp từng ký tự và bỏ. Nếu tất cả must unit bị bỏ, `spec["must"] == []`, dẫn tới `hit = not missing == True` ngay cả khi `result is None`. `score_all()` cũng bỏ im lặng item có `retrieval_expectation` không phải dict. `k` không hợp lệ bị đổi thành 5; `k <= 0` cắt top-k rỗng hoặc âm.

**Bằng chứng.**
- `retrieval_expectation={"k":5,"must_include_topk":[]}`, `result=None` → `hit=True`, `missing=[]`, `missing_result=True`, `error=None`; `summarize` đếm `hit=1, miss=0, missing_results=1`. CLI in "no result for this question (scored as a miss)" nhưng item vẫn là HIT.
- `must_include_topk=[{"law_id":"A"}]` (thiếu article) → `must=[]`, `hit=True` với `result=None`.
- `k=0`, must có 1 unit, result có chunk rank 1 → `hit=False` (top-k rỗng), không có lỗi input.

Dữ liệu thật hiện sạch (106 expectation, must non-empty, k 5/10, không unit hỏng), nên đây là lỗi phòng vệ/input tương lai; nhưng công cụ dùng để chấm điểm nên không được báo HIT ảo.

**Proposed fix.**
1. `normalize_expectation()` trả thêm `malformed` (hoặc raise lỗi có qid): unit không phải dict, thiếu law/article, field sai kiểu, `k` không phải int dương.
2. `score_item()` đặt `error` nếu expectation hỏng hoặc must rỗng (trừ khi có `allow_empty_must` tường minh); `hit = result is not None and not missing and act["error"] is None`.
3. `score_all()` đếm item có `retrieval_expectation` không phải dict là lỗi input, không bỏ im lặng.
4. Phát hiện result trùng qid (hiện `by_id` lấy bản cuối) và cảnh báo/lỗi.
5. Test: empty must, malformed unit, must là string, k=0/âm/không phải số, result None + empty must.

### M4 — [medium] `tools/verify_dates.py:97-106` — thiếu dạng ngày không zero-padding

**Mô tả.** `_date_forms()` chỉ sinh dạng số có zero-padding (`01/01/2017`) và dạng chữ có/không zero-padding (`ngày 1 tháng 1 năm 2017`), nhưng không sinh `1/1/2017`, `1-1-2017`, `1.1.2017` (có hoặc không có "ngày"). Văn bản pháp lý thực tế hay viết dạng không padding; item hợp lệ có thể bị CI báo `key_facts_missing_date` oan.

**Bằng chứng.** Với `d=2017-01-01`, `_date_forms` không có `1/1/2017`; `mentions_boundary("ngày 1/1/2017", ...)` → `False`; `"ngày 01/01/2017"` → `True`.

**Proposed fix.** Thêm `f"{d.day}/{d.month}/{d.year}"`, `f"{d.day}-{d.month}-{d.year}"`, `f"{d.day}.{d.month}.{d.year}"` và các biến thể có "ngày"; thêm test. Đồng thời `.strip()` giá trị ngày trong `load_manifest`/`_as_date` (manifest hiện sạch nhưng nên phòng vệ).

### M5 — [medium] `tools/score_version_retrieval.py:183-188, 218`; `tools/verify_dates.py:136` — xử lý kiểu boolean sai

**Mô tả.**
- `date_filter = bool(result.get("date_filter", default_date_filter))`: key có giá trị `null` → `False` (không dùng default), chuỗi `"false"` → `True`, chuỗi `"on"` → `True`, số `0` → `False`. Flag này chọn giữa luật top-k và luật citation, nên lỗi kiểu làm đổi hẳn cách chấm.
- `version_note` được kiểm bằng `not citation.get("version_note")`: chuỗi `"false"` là truthy → được coi là Version Note hợp lệ (bỏ qua vi phạm).
- `verify_dates` dùng `bool(item.get("depends_on_text_signal"))`: chuỗi `"false"` cũng là truthy → bật exemption signal.

**Bằng chứng.**
- `{"date_filter": null}` + filter mặc định on → `date_filter=False`, chuyển sang check citations.
- `{"date_filter": "false"}` → `date_filter=True`.
- `{"version_note": "false"}` trên citation luật cấm → `violations=[]` (được coi là có Version Note).

**Proposed fix.** Viết helper parse boolean chặt: `None` → default; `bool` → giữ; `"true"/"false"` (case-insensitive) → bool; kiểu khác → lỗi input. Dùng cho `date_filter`, `version_note`, `depends_on_text_signal`. Test các giá trị `None`, `"false"`, `"true"`, `0`, `1`, `{}`. Ghi rõ JSONL không mang được run-level `date_filter`; muốn filter off cho JSONL phải dùng `--date-filter off` (hoặc thêm metadata line).

### L1 — [low] `tools/score_version_retrieval.py:111-117` — `citations: null` bị coi là rỗng

**Mô tả.** `citations_of()` trả `[]` cho mọi giá trị không phải list, kể cả `null`, dict, string. Khi filter off, `score_item()` thấy `citations is not None` nên không báo lỗi và chấm sạch. Trong khi đó thiếu hẳn key `citations` lại là lỗi input (đúng theo docstring). Như vậy `null`/dict/string âm thầm vô hiệu hóa kiểm tra Version Note.

**Bằng chứng.** `citations=None/{}/"x"` → `error=None`, `violations=[]`; `citations` không có key → `error` được set.

**Proposed fix.** Trả `None` cho non-list (gồm `null` và dict/string) để `score_item` báo lỗi; chỉ list rỗng thật mới là "không có citation". Test 4 trường hợp.

### L2 — [low] `tools/score_version_retrieval.py:106-107, 162`; `tools/eval_retrieval.py:142` — rank thiếu một phần và `article_ids: null`

**Mô tả.**
- `ranked_chunks()` chỉ sort khi *mọi* chunk có rank hợp lệ. Nếu một chunk thiếu rank, toàn bộ danh sách giữ thứ tự file; top-k có thể chọn sai. Đây là edge case payload debug bị thiếu field.
- `chunk.get("article_ids", chunk.get("article_id"))` không fallback khi key `article_ids` tồn tại nhưng giá trị `null`; chunk có `article_ids: null, article_id: "15"` bị bỏ qua. Cùng lỗi ở `eval_retrieval.covers()`.

**Bằng chứng.** chunks `[OTHER rank2, GOLD rank1, X không rank]` → `ranked_chunks` giữ nguyên thứ tự; `k=1` → miss dù GOLD rank 1.

**Proposed fix.** Sort các chunk có rank hợp lệ trước (stable), chunk không rank xuống cuối, hoặc báo lỗi nếu thiếu rank; dùng `ids = chunk.get("article_ids") or chunk.get("article_id")` (lưu ý list rỗng sẽ fallback, đúng ý). Test partial rank và `article_ids: null` + `article_id`.

### L3 — [low] `tools/score_version_retrieval.py:123-222` — bỏ qua trường answer-level

**Mô tả.** 8 item version legacy `w3-ver-011..018` có `old_law_allowed_only_with_version_note: true` và `required_expired_flag` (law_id, effective_date, expiry_date, replaced_by, replaced_from); 3 item `civ-ver-013/014/015` có `answer_must_contain_one_of_each_group`; 13 item `v2-ver-008..020` có `answer_text_must_contain`. Tool chỉ chấm must top-k và forbidden law; không kiểm các trường này. Nếu người đọc coi "score retrieval_expectation" là chấm toàn bộ object thì điểm của 16/56 item version là chưa đầy đủ. Nếu đây là answer-level ngoài phạm vi retrieval-only thì cần nói rõ.

**Proposed fix.** Ghi rõ trong docstring/report: "chỉ chấm phần retrieval; các trường answer-level không được chấm" và đếm cảnh báo số item có trường bị bỏ qua. Hoặc khi có `citations`/answer text, implement thêm: old-law citation phải có `version_note`; citation của luật cũ khớp `required_expired_flag`; answer chứa nhóm bắt buộc. Không nên bỏ im lặng.

### L4 — [low] `tools/verify_dates.py:211-263, 72-76` — input validation và manifest sanity

**Mô tả.** `main()` chỉ kiểm tra file tồn tại; `load_manifest()` và `check_file()` không bọc try/except. File JSON `{}` (không có list) hoặc JSON hỏng, CSV thiếu cột, ngày manifest hỏng đều có thể in traceback thay vì `error:` + exit 1. Ngoài ra không validate `expiry_date >= effective_date`, `replaced_by` phải có `expiry_date`, và duplicate `law_id` trong manifest bị ghi đè im lặng (dict comprehension).

**Bằng chứng.** Gọi `verify_dates.main(["bad.json"])` với file chứa `{}` → `ValueError: ... JSON object has no list under data/items/questions` (không phải exit code sạch).

**Proposed fix.** Bọc `load_manifest`/`check_file` trong `try/except (OSError, ValueError, KeyError, json.JSONDecodeError)`, in `error:`, return 1. Thêm sanity check manifest (expiry >= effective, replaced_by kèm expiry) và cảnh báo/lỗi khi duplicate `law_id`. Test file hỏng và manifest thiếu cột.

### L5 — [low] `tools/eval_retrieval.py:59-121, 227-286` — thiếu validate input/gold

**Mô tả.**
- `load_qrels(mode="article")` chỉ đọc top-level `evidence`, không đọc `parts[].evidence` (trong khi `verify_dates` đọc cả hai). Dữ liệu hiện tại: 62 item có parts ở master, 0 đơn vị part-only; dev/test/smoke cũng 0, nên chưa ảnh hưởng, nhưng item tương lai có thể bị hụt denominator.
- Evidence thiếu id bị bỏ im lặng; item có `evidence` nhưng rỗng bị bỏ; nếu toàn bộ evidence hỏng thì item biến mất khỏi gold.
- `has_article_chunks()` trả True chỉ cần key `article_ids`/`article_id` tồn tại, kể cả giá trị rỗng/null; auto mode chọn article rồi chấm 0 thay vì fallback/error.
- `load_run()`: `ranked=None` → `TypeError`; `ranked` là dict → lặp key; qid trùng → bản cuối; TREC `int()` có thể raise.
- `main()`: auto article trên qrels `positives` → `ValueError` không bắt; `--run-b` với gold rỗng → `paired_bootstrap` assertion; `--json-out`/`--per-query` không tạo parent; `--k 0`/âm không bị chặn.

**Bằng chứng.** `ranked: null` → `TypeError: 'NoneType' object is not iterable`; qrels text + run article → `ValueError ... requested mode 'article' but the qrels are 'text'` (traceback, không phải exit 1).

**Proposed fix.** Validate kiểu và trả exit 1 với `error:`; gộp/cảnh báo evidence hỏng; yêu cầu ít nhất một article id không rỗng cho auto article; tạo parent cho output; validate `k > 0`; test các nhánh trên. Nếu muốn giữ PDF diagnostic, thêm `--mode pdf` rõ ràng khi chunk thiếu id.

### L6 — [low] `tools/eval_retrieval.py:154-172` — nDCG không nhất quán đơn vị

**Mô tả.** `dcg` cộng một gain cho mỗi rank có ít nhất một gold unit mới, nhưng `idcg` tính trên `min(k, len(gold))` đơn vị vàng. Vì vậy một chunk phủ nhiều Article chỉ được một gain, trong khi IDCG giả định mỗi Article một rank. Một ranking hoàn hảo về recall có thể có nDCG < 1.0.

**Bằng chứng.** Gold 2 Article, một chunk `article_ids:["1","2"]` → hit=recall=MRR=1.0 nhưng nDCG=0.6131; hai chunk mỗi chunk một Article → nDCG=1.0. Test `test_article_metrics_count_distinct_gold_articles` đang khẳng định hành vi một-gain-này.

**Proposed fix.** Chọn một định nghĩa và ghi rõ: (a) nếu muốn nDCG article-level, cộng gain cho từng gold unit mới tại rank đó và xây IDCG nhất quán (perfect covering chunk = 1.0); hoặc (b) giữ nDCG chunk-level, đổi tên/doc là "chunk-level nDCG" và không so sánh giữa các granularity chunk khác nhau. FR-12/addendum chỉ yêu cầu Recall@k và MRR, nên đây là metric phụ; nhưng report đang in nDCG nên phải định nghĩa rõ.

### L7 — [low] `tools/verify_dates.py:52-69` vs `tools/manifest.py:78-90` — hai định nghĩa status

**Mô tả.** `verify_dates.effective_status_at` trả `in_force`, `not_yet_in_force`, `replaced_repealed`, `unknown`; `manifest.status_on` dùng so sánh chuỗi ISO, coi `effective_date` trống là in force, và trả các label lưu sẵn (`expired`, `superseded_text`, `in_force*`). AD-18 (`ARCHITECTURE-SPINE.md:163`) yêu cầu "One pure function, `effective_status_at(doc, d)`"; AD-14 nói tools được promote, không fork. Đây là rủi ro drift, không phải lỗi C1 (manifest.py có trước), nhưng nên xử lý trước khi promote.

**Proposed fix.** Tách một helper dùng chung (hoặc cho `manifest.status_on` delegate sang `verify_dates.effective_status_at`), thống nhất vocabulary AD-18 và behavior khi thiếu ngày; thêm test đối chiếu hai hàm trên bảng ngày biên. Trong lúc chờ, ghi rõ `verify_dates` là canonical cho CI.

### L8 — [low] Test gaps

Các nhánh hiện chưa có test (đối chiếu 3 file test):
- `test_verify_dates.py`: expiry_date không hợp lệ; `not_yet_in_force` với ngày biên−1 (docstring nói hỗ trợ nhưng không test); dạng ngày không padding; ngày biên của luật khác; signal + distractor in-force không liên quan (phải fail); successor có/không; `depends_on_text_signal` là chuỗi; JSON hỏng qua CLI; duplicate `law_id`; `bad_item`.
- `test_score_version_retrieval.py`: trộn stage; `debug` keyed by stage; rank thiếu một phần; `date_filter` null/chuỗi; must rỗng/hỏng; `k=0`/âm/không phải số; `citations` null/dict/string; result trùng qid; `article_ids: null` + `article_id`; input JSONL và run-level `date_filter`; `--all-types` với non-version; empty must + missing result.
- `test_eval_retrieval.py`: evidence chỉ có trong `parts`; evidence hỏng; gold rỗng với `--run-b`; `ranked` null/dict; `article_ids: null` + singular; `article_ids: []` trong auto; qrels text + run article; nDCG multi-article; `k<=0`; parent của `--json-out`/`--per-query`.

## 3. Các điểm đã kiểm và thấy đúng (trọng tâm cho C3)

1. **AD-18 status semantics** (`tools/verify_dates.py:52-69`): `effective_date <= D`, `expiry_date` là ngày cuối còn hiệu lực (`D > expiry` mới out), `not_yet_in_force` ưu tiên trước expiry, expiry rỗng = không có ngày kết thúc, `effective_date` rỗng/không đọc được → `unknown`. Test biên 31/12/2020, 01/01/2021, 31/12/2016, 01/01/2017 đúng. So với `check_v3.py:10-13`, verify_dates chặt hơn ở chỗ coi `effective_date` trống là lỗi (`manifest_date`) và kiểm thêm key-facts date; `check_v3` vẫn chạy 0 lỗi.
2. **Fail conditions của verify_dates**: missing/invalid `question_date`; gold ngoài hiệu lực (non-signal); signal gold ngoài hiệu lực phải có ngày biên trong key facts (top-level + parts); law_id lạ ở gold và distractor; distractor in-force (non-signal); manifest date; bad_item. Dữ liệu thật: 3125 item/0 lỗi trên 4 file.
3. **Signal data**: 52 item signal; 16 item có gold ngoài hiệu lực (11 `replaced_repealed` + 5 `not_yet_in_force`); tất cả pass. 11 item replaced đều nêu successor (xem M2); 5 item not_yet nêu effective date. 4 item có distractor in-force (M1).
4. **Hit semantics**: một chunk phủ mọi Article trong `article_ids`; must unit được dedupe theo `(law_id, article_id)`; top-k lấy theo rank khi rank đầy đủ; missing result được coi là miss với must list không rỗng; filter on kiểm chunk top-k, filter off kiểm citations + `version_note`; legacy alias `must_include`/`must_not_appear_as_current`/`must_not_appear` hoạt động. Smoke độc lập: 56/56 HIT, 41 câu vi phạm/41 lượt khi chèn luật cấm, 15 clean, 0 lỗi.
5. **Master expectation semantics**: 82 item primary có `scoring` prose đúng bằng rule tool đang cài (hit theo `must_include_topk`; filter on → không chunk luật cấm trong top-k; filter off → không citation luật cấm trừ Version Note); 24 item legacy dùng alias; `k` 5/10; không must rỗng/hỏng. `scoring` là văn bản mô tả, không phải nhánh máy đọc, nên việc tool không đọc field này là chấp nhận được.
6. **eval_retrieval article mode**: gold là tập phân biệt `(law_id, article_id)`, dedupe, chuẩn hóa law/article, một chunk nhiều Article được tính cho tất cả; singular `article_id` hoạt động; auto chọn article khi run có debug chunks; PDF mode cũ giữ nguyên. Master 1444 câu/1615 đơn vị, test 963/1077; perfect run hit=recall=MRR=nDCG@5=1.0. PDF diagnostic perfect run nDCG < 1 do page chứa nhiều Article là hiện tượng đã biết, không dùng làm Recall@k.
7. **Code style/scope**: module docstring, argparse, chỉ stdlib, dùng `textutil` (`nfc`, `norm_law_id`, `norm_article_id`, `read_json_or_jsonl`), không thêm dependency; test cũ vẫn qua; không thấy dead code. `verify_dates` không import `check_v3`, nên không tạo coupling. Không có git repo nên tôi không diff toàn bộ được; trong các file đã đọc, không thấy thay đổi ngoài phạm vi, và `check_v3.py` vẫn cho cùng số item như C1 công bố.
8. **Edge case đã xử lý đúng**: unknown law → `unknown_law`; missing/invalid question_date → `missing_date`; expiry rỗng; duplicate gold law → báo một lần; chunk không có `article_ids` → không phủ gold (miss, không crash); result thiếu → miss (với must non-rỗng); top-k nhỏ hơn must list → miss đúng; filter on/off; JSON vs JSONL; alias tên field.

## 4. Thứ tự xử lý đề nghị

1. H1 + M5 + M3 (input contract và tính đúng của điểm) — trước khi chạy benchmark chính thức.
2. M1 + M2 (quyết định contract/dữ liệu AD-16/FR-37; nếu chọn exemption thì phải ghi vào tài liệu và sửa cả `check_v3.py`).
3. M4, L1-L7 (phòng vệ, test, tài liệu).
4. L8 (bổ sung test) — nên làm cùng các fix trên.

## 5. Ghi chú cho C3

- Trọng tâm kiểm lại: (a) H1 bằng một payload debug thật có ≥2 stage; (b) M1 bằng 4 item `civ-ver-013/014/015`, `v2-ver-013` và manifest `100/2015/QH13`; (c) M2 bằng 11 item replaced_repealed; (d) M3 bằng expectation rỗng/hỏng; (e) L6 bằng một chunk phủ 2 Article.
- Các con số C1 công bố: 96 test, 3125 item/0 lỗi, check_v3 0 lỗi, 56/56 hit — tôi xác nhận lại được. Riêng "963 gold query" là split `test` (master là 1444); C1 không nói rõ split trong summary, nên C3 ghi chú để tránh hiểu là toàn bộ master.
- Không có thay đổi nào ngoài `questions/v3_work/reviews/C2-review.md` được thực hiện bởi C2.
