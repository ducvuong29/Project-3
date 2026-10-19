# C1: công cụ chấm/kiểm tra eval (verify_dates, score_version_retrieval, eval_retrieval article mode)

## File thêm/sửa

**Thêm**
- `tools/verify_dates.py` — kiểm tra ngày hiệu lực của câu hỏi theo `corpus/manifest.csv` (AD-16, AD-18).
- `tools/score_version_retrieval.py` — chấm `retrieval_expectation` của câu version, không dùng LLM.
- `tools/tests/test_verify_dates.py` — test cho `verify_dates.py`.
- `tools/tests/test_score_version_retrieval.py` — test cho `score_version_retrieval.py`.

**Sửa**
- `tools/eval_retrieval.py` — thêm mode `article` với đơn vị vàng `(law_id, article_id)` (FR-12, addendum §E2) làm mode chính; `--mode auto` tự chọn article khi chunk của run có `article_ids`/`article_id`, ngược lại giữ pdf như cũ; thêm `--mode {auto,article,pdf,text}`, hàm `covers`, `has_article_chunks`, `load_qrels(mode=...)`.
- `tools/tests/test_eval_retrieval.py` — thêm 4 test cho article mode/auto-detect, không đổi test cũ.

Không sửa `questions/eval_v2/*.json`, `corpus/manifest.csv`, `scripts/eval_v2/check_v3.py` hay tài liệu.

## Mô tả ngắn từng tool

### `tools/verify_dates.py`
- Mặc định kiểm 4 file `questions/eval_v2/{master,dev,test,smoke}.json`; nhận đường dẫn file bất kỳ qua argv.
- Trạng thái hiệu lực tại D: `effective_date <= D` và (`expiry_date` rỗng hoặc `D <= expiry_date`) — `expiry_date` là ngày cuối còn hiệu lực.
- Exit 1 và in lỗi khi: thiếu/`question_date` không phải ISO; gold (gồm `evidence` và `parts[].evidence`) không còn hiệu lực tại D; `law_id` lạ không có trong manifest; `distractor_evidence` vẫn còn hiệu lực.
- Ngoại lệ `depends_on_text_signal: true`: gold được phép ngoài hiệu lực nhưng `key_facts` (cả ở `parts`) phải nêu ngày biên — `expiry_date` nếu đã hết hiệu lực, `effective_date` nếu chưa có hiệu lực. Chấp nhận các dạng `YYYY-MM-DD`, `dd/mm/yyyy`, `dd-mm-yyyy`, `dd.mm.yyyy`, `ngày dd tháng m năm yyyy`, và ngày liền kề cùng nghĩa (`hết hiệu lực từ 01/01/2017`, `chưa có hiệu lực đến hết 31/12/2020`).
- Với item signal, distractor chỉ được miễn khi có quan hệ manifest với gold (gold.replaced_by = distractor, hoặc distractor.replaced_by = gold); distractor in-force không liên quan vẫn là lỗi. Xem mục "Sửa sau C2".
- Có `--manifest` và `--json-out`; không import từ `check_v3.py` nên không đụng pipeline cũ.

### `tools/score_version_retrieval.py`
- Ghép file câu hỏi (mặc định `questions/eval_v2/master.json`) với file kết quả retrieval theo `question_id`/`qid`/`id`.
- Input result theo shape event `debug` của ARCHITECTURE-SPINE: `chunks[{chunk_id, file, law_id, article_ids, start_page, end_page, rank, score, stage}]`; khi lọc ngày tắt cần `citations[{chunk_id, law_id, article_id, version_note?}]` theo shape event `claim`.
- Hit khi mọi `(law_id, article_id)` trong `must_include_topk` được phủ bởi chunk trong top-k (một chunk phủ mọi Article trong `article_ids`).
- Lọc ngày bật: vi phạm khi có chunk của luật trong `must_not_be_current_in_topk_law_ids` nằm trong top-k.
- Lọc ngày tắt: vi phạm khi citation của luật đó xuất hiện mà không có `version_note: true`; top-k không bị kiểm. Thiếu hẳn trường `citations`, hoặc `citations` không phải list / chứa phần tử không phải object, là lỗi input (exit 1), không coi là sạch.
- Đọc được các biến thể legacy: `must_include`, `must_not_appear_as_current`, `must_not_appear`.
- Mặc định chỉ chấm `question_type == "version"`; `--all-types` để chấm mọi item có expectation; `--split dev|test`, `--date-filter on|off`, `--stage {dense,sparse,fused,rerank,context,final_context}`, `--json-out`.

### `tools/eval_retrieval.py` (phần thêm)
- `--mode article`: gold là tập phân biệt `(law_id, article_id)`; chunk khớp khi cùng `law_id` (đã chuẩn hoá) và Article nằm trong `article_ids`/`article_id`. Không tính điểm hai lần cho cùng một đơn vị vàng.
- `auto`: text nếu qrels có `positives`; article nếu run có `article_ids`/`article_id` không rỗng; còn lại giữ pdf (file + overlap trang) như hành vi cũ. Ép `--mode text|article` sai loại qrels sẽ báo lỗi. Run nhiều stage phải chọn `--stage`, không trộn rank.
- In `mode=article (gold unit: (law_id, article_id))` để thấy mode đang dùng.

## Cách chạy

```bash
cd F:/RAG/work
# Windows: đặt PYTHONIOENCODING=utf-8 cho mọi lệnh Python

# 1) Kiểm ngày, mặc định 4 file
PYTHONIOENCODING=utf-8 python tools/verify_dates.py
PYTHONIOENCODING=utf-8 python tools/verify_dates.py questions/eval_v2/test.json --json-out reports/dates.json

# 2) Chấm câu version từ file kết quả retrieval
PYTHONIOENCODING=utf-8 python tools/score_version_retrieval.py \
    --results runs/v3_debug.json --json-out reports/version.json
PYTHONIOENCODING=utf-8 python tools/score_version_retrieval.py \
    --questions questions/eval_v2/test.json --results runs/v3_debug.json --split test
# Ép kiểm theo nhánh lọc ngày tắt (cần citations trong result):
PYTHONIOENCODING=utf-8 python tools/score_version_retrieval.py \
    --results runs/v3_debug.json --date-filter off

# 3) Retrieval metrics theo Điều (article mode)
PYTHONIOENCODING=utf-8 python tools/eval_retrieval.py \
    --qrels questions/eval_v2/master.json --run runs/v3_debug.jsonl --k 1 5 10
```

Ví dụ một item result tối thiểu:

```json
{"date_filter": true,
 "questions": [
   {"question_id": "civ-ver-002",
    "chunks": [{"chunk_id": "c1", "file": "core_91-2015-QH13_bo-luat-dan-su.pdf",
                "law_id": "91/2015/QH13", "article_ids": ["623"],
                "start_page": 154, "end_page": 154, "rank": 1, "score": 0.91,
                "stage": "rerank"}],
    "citations": [{"chunk_id": "c1", "law_id": "91/2015/QH13",
                   "article_id": "623", "version_note": false}]}
 ]}
```

## Kết quả kiểm tra (bản trước C2)

- `PYTHONIOENCODING=utf-8 python -m pytest -q tools/tests` → **96 passed** (trước C1 là 42 test; toàn bộ test cũ vẫn qua).
- `PYTHONIOENCODING=utf-8 python tools/verify_dates.py`:
  - `master.json`: 1550 items, 0 lỗi
  - `dev.json`: 524 items, 0 lỗi
  - `test.json`: 1026 items, 0 lỗi
  - `smoke.json`: 25 items, 0 lỗi
  - `checked 3125 items in 4 files, 0 errors`, **exit 0**.
- `PYTHONIOENCODING=utf-8 python scripts/eval_v2/check_v3.py` → vẫn 0 lỗi (`gold_not_in_force 0`, `distractor_in_force 0`, `unknown laws set()`), exit 0. Không sửa file này.
- Smoke `score_version_retrieval.py` trên `master.json` thật: 56 câu version đều có expectation và được chấm; với run giả chứa đúng gold: hit=56, miss=0, vi phạm=0. Với run giả lọc ngày tắt có citation luật cũ không Version Note: 41 câu vi phạm / 42 lượt.
- Smoke `eval_retrieval.py` trên dữ liệu thật: auto chọn `mode=article`, 963 gold query; đây chỉ là kiểm tra chạy được, không phải kết quả benchmark chính thức.

## Điểm cần reviewer C2 chú ý

1. **Ngoại lệ distractor cho item `depends_on_text_signal`**: `verify_dates.py` bỏ kiểm tra "distractor còn hiệu lực" cho các item này vì dữ liệu thật dùng luật thay thế làm distractor và nó đương nhiên còn hiệu lực. Đây là quy tắc giống `check_v3.py`; nếu C2 muốn chặt hơn thì phải sửa dữ liệu trước, không chỉ sửa tool.
2. **Ngày trong `key_facts`**: với gold đã hết hiệu lực, tool đòi đúng `expiry_date` (hoặc ngày kế tiếp nếu viết "hết hiệu lực từ ..."); với gold chưa có hiệu lực, đòi `effective_date` (hoặc ngày trước đó nếu viết "chưa có hiệu lực đến hết ..."). Các item thật hiện đều qua; nếu thêm item mới, viết ngày theo các dạng trong `_date_forms`.
3. **`verify_dates.py` gộp lỗi theo `law_id`** trong từng item (nhiều Điều cùng một luật chỉ báo một lỗi) — đủ để CI fail, nhưng không liệt kê từng Article.
4. **`score_version_retrieval.py` mặc định chỉ chấm câu `version`**; expectation của 50 item loại khác chỉ được chấm khi có `--all-types`. Khi lọc ngày tắt mà result không có `citations`, tool trả exit 1 có chủ đích — bộ sinh result phải xuất citation list (kể cả rỗng) để chấm đúng.
5. **Tool chấp nhận alias** (`chunks`/`retrieved`/`ranked`, `citations`/`cited`, `question_id`/`qid`/`id`) để dùng được với cả event debug/claim lẫn file run cũ; nếu pipeline đổi tên trường khác nữa thì báo C1.
6. **`eval_retrieval.py` auto-detect**: chỉ chọn article khi qrels có `evidence` và chunk run có id Article. Run chỉ có `file`/`page` vẫn chạy pdf như trước, nên các script benchmark cũ không đổi hành vi. Muốn bắt buộc chấm theo Điều thì truyền `--mode article`.
7. Recall@k của article mode tính trên đơn vị `(law_id, article_id)` phân biệt; một chunk nhiều Article được tính cho tất cả Article đó, nhưng không lặp điểm cho chunk trùng.

---

## Sửa sau C2

Phạm vi lần sửa: chỉ `tools/`, `tools/tests/` và file summary này. Không sửa `questions/eval_v2/*.json`, `corpus/manifest.csv`, `scripts/eval_v2/check_v3.py` hay tài liệu.

### H1 (high) — chọn stage, không trộn rank

- `score_version_retrieval.py`: `ranked_chunks(result, stage)` lọc đúng một stage trước khi cắt top-k.
  - `chunks`/`debug` là dict keyed by stage: bắt buộc `--stage`; thiếu key thì báo lỗi, không lấy list đầu tiên.
  - list phẳng có >1 stage: bắt buộc `--stage`; có chunk thiếu stage lẫn chunk có stage: báo lỗi.
  - list chỉ có một stage: tự nhận stage đó; list không có stage: coi là payload legacy một stage.
  - rank thiếu một phần: chunk có rank hợp lệ được sort trước (stable), chunk không rank xuống cuối.
- CLI thêm `--stage {dense,sparse,fused,rerank,context,final_context}`; docstring ghi rõ báo cáo chính thức chạy một lần cho mỗi stage, thường là `--stage rerank` (hoặc `context` nếu chấm sau cross-reference).
- `eval_retrieval.py`: thêm `run_stages()`/`filter_run_stage()` và `--stage`; run nhiều stage mà không chọn stage là lỗi input, không gộp rank. Mỗi run file một stage vẫn chạy như cũ, không cần cờ.
- Test: trộn dense+rerank (lỗi khi không chọn stage; rerank HIT; dense MISS), `debug` keyed by stage, single-stage auto, `--stage` khi chunk không có stage, partial rank.

### M1 (medium) — chỉ exempt distractor có quan hệ manifest

- Bỏ hoàn toàn `if signal: continue`. Distractor vẫn được kiểm tra status cho mọi item.
- Chỉ miễn `distractor_in_force` khi item là signal **và** có đúng một quan hệ manifest:
  - `gold.replaced_by == distractor` (distractor là luật kế nhiệm của gold), hoặc
  - `distractor.replaced_by == gold` (distractor là văn bản gốc được gold thay thế).
- Distractor in-force không liên quan vẫn lỗi; distractor có status `unknown` cũng lỗi (`manifest_date`), không bị bỏ qua.
- 4 item thật được xử lý đúng mà không sửa dữ liệu:
  - `civ-ver-013`, `civ-ver-015`: gold `33/2005/QH11` có `replaced_by = 91/2015/QH13` = distractor.
  - `civ-ver-014`: gold `22/2000/QH10` có `replaced_by = 52/2014/QH13` = distractor.
  - `v2-ver-013`: distractor `100/2015/QH13` có `replaced_by = 01/VBHN-VPQH` = gold.
- Test: successor distractor được phép; distractor in-force không liên quan phải fail; distractor ngày manifest hỏng không được bỏ qua; predecessor relation của `v2-ver-013`.

### M2 (medium) — successor trong Version Note facts (FR-37)

- Với gold `replaced_repealed` của item signal, sau khi kiểm ngày `expiry_date`, tool kiểm tiếp:
  - manifest phải có `replaced_by` và luật kế nhiệm phải có trong manifest;
  - `key_facts` (top-level + `parts[].key_facts`) phải nêu successor bằng law_id, hoặc title+year lấy từ manifest (`issued_date`/`effective_date`), hoặc alias ngắn đã biết (`BLDS 2015`, `Luật HNGĐ 2014`, ...).
- Thêm category `key_facts_missing_successor`. Item `not_yet_in_force` vẫn chỉ cần ngày hiệu lực, không đòi successor.
- 11 item thật có gold replaced đều qua (4 item dùng "BLDS 2015", 4 item dùng "Luật HNGĐ 2014", 3 item civ dùng tên đầy đủ + law_id).
- Giới hạn còn lại (accepted): việc dò ngày/successor là substring trên toàn bộ key facts, chưa gắn theo vị trí với đúng luật gold. C2 đề xuất proximity là "nên", không bắt buộc; dữ liệu hiện tại sạch và verify_dates vẫn fail được các trường hợp thiếu ngày/thiếu successor.

### M3 (medium) — không còn HIT ảo với expectation hỏng

- `normalize_expectation()` trả danh sách `errors`: expectation không phải object; must-list thiếu/rỗng/không phải list; unit không phải object hoặc thiếu `law_id`/`article_id`; forbidden list sai kiểu; `k` không phải int dương (bool bị loại).
- `score_item()` set `error` nếu expectation hỏng; `hit` chỉ True khi `error is None`, có kết quả và không thiếu unit. Empty must + `result=None` giờ là ERROR, không phải HIT.
- `score_all()` giữ item có `retrieval_expectation` không phải object và báo lỗi; phát hiện result trùng qid và biến item đó thành ERROR. `load_results()` cũng báo lỗi khi một result item không phải object thay vì lặng lẽ bỏ (tránh MISS ảo).
- Test: empty must, malformed unit, must là string, k=0/âm/chuỗi/bool, expectation không phải object, result trùng qid, empty must + missing result.

### M4 (medium) — ngày không zero-padding

- `_date_forms()` thêm `d/m/yyyy`, `d-m-yyyy`, `d.m.yyyy` và các biến thể có "ngày"; `_as_date()` strip khoảng trắng trước khi parse.
- Test `1/1/2017`, `1-1-2017`, `1.1.2017`, `ngày 1/1/2017`, và ngày biên `31/12/2020` cho `not_yet_in_force`.

### M5 (medium) — parse boolean chặt

- `score_version_retrieval.py`: helper `parse_bool` dùng cho `date_filter` và `version_note`.
  - `None` → default; `true`/`false` kiểu bool → giữ; chuỗi `"true"`/`"false"` (không phân biệt hoa thường, có strip) → bool; kiểu khác (`0`, `1`, `{}`, `"yes"`) → lỗi input.
  - `version_note: "false"` không còn được coi là Version Note; `version_note: 0` là lỗi.
- JSONL không mang được run-level `date_filter`: mặc định là `true`; muốn tắt phải dùng `--date-filter off`.
- `verify_dates.py`: `_bool_field` dùng cho `depends_on_text_signal`; `"false"` không còn truthy, `1`/`{}` là `bad_item`.
- Test: `None`, `"false"`, `"true"`, `0`, `1`, `{}`, `"yes"` cho cả hai tool.

### L1–L5, L8

- **L1**: `citations_of()` trả `None` cho `citations: null`, dict/string, hoặc list chứa phần tử không phải object → lỗi input khi lọc ngày tắt. List rỗng thật vẫn hợp lệ (không có citation).
- **L2**: sort chunk có rank hợp lệ trước, chunk thiếu rank xuống cuối; `article_ids: null`/`[]` fallback sang `article_id` ở cả `score_version_retrieval.covered_units()` và `eval_retrieval.covers()`.
- **L3**: các trường answer-level (`answer_text_must_contain`, `answer_must_contain_one_of_each_group`, `required_expired_flag`) được liệt kê trong `unscored_answer_fields` của từng item và đếm ở summary (`items_with_unscored_answer_fields`), không bỏ im lặng. Với legacy `old_law_allowed_only_with_version_note`, khi lọc ngày tắt, citation của `required_expired_flag.law_id` phải có `version_note: true`; đã implement và test. Phần `answer_text_must_contain`/group không chấm vì tool không có answer text — xem counter_note.
- **L4**: `verify_dates.main()` bắt `OSError/ValueError/json.JSONDecodeError/csv.Error` và in `error:` + exit 1; `load_manifest()` validate header bắt buộc, duplicate `law_id`, `effective_date` hợp lệ, `expiry_date` hợp lệ và `>= effective_date`, `replaced_by` phải có `expiry_date`. Test file JSON hỏng, manifest thiếu cột/sai ngày/trùng luật.
- **L5**: `load_qrels(article)` đọc thêm `parts[].evidence`; evidence không phải object hoặc thiếu `law_id`/`article_id` là lỗi; `load_run()` validate object/qid/`ranked` là list và bắt lỗi TREC rank; `has_article_chunks()` chỉ True khi có id Article không rỗng; `main()` bắt lỗi qrels/run và trả exit 1; `--k <= 0` bị chặn; gold rỗng được kiểm trước khi chạy `--run-b` (không còn assertion của bootstrap); tạo parent cho `--json-out` và `--per-query`.
- **L8**: bổ sung các nhánh test trên; tổng test tăng từ 96 lên 161.

### L6 — counter_note (giữ nguyên có chủ đích)

Không đổi công thức nDCG. Trong article mode, nDCG hiện là **chunk-level**: một chunk phủ nhiều Article chỉ nhận một gain, trong khi IDCG giả định mỗi rank một Article. Đã ghi rõ trong docstring và khuyến nghị dùng Recall@k/MRR cho FR-12; không so sánh nDCG giữa các granularity chunk khác nhau. Lý do không đổi: FR-12/addendum chỉ yêu cầu Recall@k và MRR; đổi sang article-level sẽ làm IDCG vượt chuẩn khi một chunk phủ nhiều Article và phá kỳ vọng của test/metric hiện có. Đây là metric phụ, đã được định nghĩa rõ thay vì sửa ngầm.

### L7 — counter_note (không sửa `manifest.py`)

`manifest.status_on()` là code có trước, nằm ngoài phạm vi C1 và có vocabulary khác (`expired`, `superseded_text`, ...). Lần này không sửa để tránh phá các tool/pipeline đang dùng nó. `verify_dates.effective_status_at()` được chốt là canonical cho CI theo AD-18; nếu promote, nên cho `manifest.status_on` delegate sang hàm này trong một thay đổi riêng có test đối chiếu.

### Counter_note về M1 và `check_v3.py`

`scripts/eval_v2/check_v3.py` (dòng 32–33) vẫn giữ exemption distractor rộng cho item signal. Theo phạm vi được giao, C1 không sửa file này. Vì vậy `verify_dates.py` hiện **chặt hơn** `check_v3.py`: một item signal có distractor in-force không liên quan sẽ fail ở `verify_dates.py` nhưng vẫn qua `check_v3.py`. Dữ liệu thật hiện không có trường hợp như vậy (4 item đều có quan hệ manifest ở trên), và `check_v3.py` vẫn 0 lỗi. Khi có quyền sửa pipeline, nên cho `check_v3.py` dùng chung logic/allow-list với `verify_dates.py` hoặc thêm field dữ liệu tường minh.

### Kết quả các lệnh sau khi sửa (chạy tại `F:\RAG\work`, `PYTHONIOENCODING=utf-8`)

```text
python -m pytest -q tools/tests
  → 161 passed in 1.83s, exit 0

python tools/verify_dates.py
  master.json: 1550 items, 0 errors
  dev.json: 524 items, 0 errors
  test.json: 1026 items, 0 errors
  smoke.json: 25 items, 0 errors
  checked 3125 items in 4 files, 0 errors, exit 0

python scripts/eval_v2/check_v3.py
  items 1550 no_date 0 quote_miss 0
  gold_not_in_force 0 []
  distractor_in_force 0 []
  unknown laws set()
  ... all dev 524 test 1026
  exit 0
```

Smoke `score_version_retrieval.py` trên dữ liệu thật (run dựng đúng từ 56 expectation, mỗi unit một chunk `stage=rerank`, `--stage rerank`):

```text
retrieval_expectation: 56 items, hit=56, miss=0, violations=0 question(s)/0 occurrence(s),
clean=56, missing_results=0, errors=0, unscored_answer_fields=21
exit 0
```

`unscored_answer_fields=21` là các item có trường answer-level (10 item `answer_text_must_contain` có nội dung, 3 item `answer_must_contain_one_of_each_group`, 8 item legacy `required_expired_flag`; ba item `v2-ver-009/010/011` có `answer_text_must_contain` rỗng nên không tính) — đã được liệt kê rõ, không ảnh hưởng điểm retrieval.
