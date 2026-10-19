# 02 — Kiểm toán sẵn sàng đánh giá (Trust / Accuracy / Latency) và kế hoạch eval tối ưu chi phí
Ngày 2026-10-16. Nguồn đọc: prd.md, addendum.md, ARCHITECTURE-SPINE.md, research.md (model), `work/tools/eval_retrieval.py`, `work/tools/README.md`, `work/questions/*`. Ký hiệu: D = đã định nghĩa, T = có target, M = có phương pháp đo/log; `[U]` = chưa xác minh.

## 0. Kết luận nhanh
1. Log tốt (FR-24/26, `pipeline_log`, `usage{timings_ms,tokens}`) nhưng **chưa có công cụ eval nào ngoài `eval_retrieval.py`** (chỉ retrieval, chấm theo file + trang). `eval/metrics.py`, `eval/grading/` mới là kế hoạch.
2. Khoảng trống lớn nhất:
   - `eval_retrieval.py` chấm theo **trang**, PRD chấm theo **(law_id, article_id)**, nên Recall bị thổi phồng khi nhiều Điều chung trang.
   - **Thiếu gold** cho SM-7, SM-10, SM-11, SM-12 và nhãn "partly answerable".
   - **Latency**: chỉ có NFR-2 (p50 ≤20 s `[ASSUMPTION]`); không có p95, ngân sách theo stage, cold start, quy tắc đo.
   - "Retrieval-only / không LLM" **chưa tồn tại** trong contract: `split_parts` là lệnh gọi LLM đứng trước retrieve, và `/v1/ask` không có cách dừng sớm.
   - Chưa có stage cache, bảng giá, `cost_usd` trong `eval_runs`.
3. Ngân sách: không tối ưu ≈ **50 USD (62,6 USD gồm dự phòng 25%)**, vượt mức 20–30 USD của PRD. Với cache + off-peak + phân tầng smoke: **≈ 22,6 USD (28,3 USD gồm dự phòng)**: vừa nhưng sát trần.
4. Embedding và rerank gần như miễn phí; chi phí chính là generator, grounding, RAGAS/judge, và giảm mạnh được bằng cache.

## 1. Kiểm toán sẵn sàng

### 1a. TRUST / độ tin cậy
| Metric | D | T | Đo/log | Công cụ | Đánh giá, GAP và đề xuất |
|---|---|---|---|---|---|
| SM-1 unsupported-claim (theo Claim) | Có | ≤5% | Người chấm mù theo Claim so với text Điều nguồn (FR-28) + judge họ thứ 3 | Chưa có (`eval/grading/` là kế hoạch) | **GAP**: chưa có rubric (supported / partial / unsupported / contradicted) và công cụ xuất mẫu ẩn Rung + verdict. Cỡ mẫu: cận trên Wilson ≤5% khi quan sát ~2,7% cần ≥ ~400 Claim (8/300 cho cận trên ~5,1%). 100 câu × ~5 Claim = 500 đủ; 50 câu (~250 Claim) thì không. Thêm `eval/grading/sample.py` (seed công bố, phân tầng theo Answer Status, CSV mù) và rubric vào addendum §E |
| SM-12 claim recall | Có | Không | Cần gold fact | Chưa | **GAP**: ALQAC gold là nguyên văn luật, không có danh sách fact. Câu tự viết cần cột `gold_facts[]` (3–5 fact/câu). Đặt target (vd ≥70% ở V5b và giảm ≤10 điểm so V5a) để ràng buộc SM-1 |
| SM-2 từ chối đúng (~60 câu) | Có | ≥85% (aim, mô tả) | Ma trận 3×3 từ `final.answer_status` | Script (kế hoạch) | **GAP**: Dev chỉ có 18 câu unanswerable (Test 17; 35 câu đã duyệt, 25 câu mới chưa viết). Dev quá nhỏ để chỉnh ngưỡng (CI ±15 điểm). Chốt chia 25 câu mới (khuyến nghị 12/13 cho Dev/Test) và giữ 4 tầng trong cả hai |
| SM-C1 từ chối nhầm | Có | ≤10% | Cùng ma trận | Script | **GAP**: `schema.py` chưa có nhãn gold `answerability ∈ {answerable, partial, unanswerable}` (chỉ có `question_type`) |
| SM-11 false gap | Có | Không | Gap theo Part so với gold part | Chưa | **GAP**: cần gold parts (`answerable` từng phần) cho câu nhiều phần. Đề xuất target ≤10% cùng C1; báo cùng Recall vì đo hậu quả của retrieval miss |
| Gap Statement nêu đúng phần thiếu | Một phần (FR-17) | Không | `gap{kind, part_id}` | Chưa | **GAP**: thêm SM-13 "gap precision" (người chấm ~50 gap) |
| Nhãn Answer Status hiệu chuẩn (SM-8, SM-C2) | Có | Không | `answer_status` | Script | Báo P(đúng \| ✅/⚠️/❌) kèm CI, kiểm tra đơn điệu; SM-C2 thêm ngưỡng cảnh báo (vd >40% ⚠️) |
| Độ khớp checker–người (đổi `gpt-5.4-nano` nếu lệch >~15%) | Có | 15% | FR-28 | Chưa | **GAP**: tách **false-pass** (ảnh hưởng SM-1) khỏi **false-fail** (ảnh hưởng SM-12/C1). n=100 Claim cho sai số ±7 điểm; cần ≥150 Claim gắn nhãn ở tuần 2 |
| Độ tin cậy vận hành (JSON hỏng, retry, `grounding_unavailable`, degraded, DeepSeek content rỗng) | Rải rác (FR-16, FR-23) | Không | Có `error`, `degraded` | Chưa | **GAP**: thêm `usage.retries`, `usage.json_fail`; metric R-1 tỉ lệ error/degraded với target đề xuất error <2%, degraded <5% |
| SM-6 trích luật hết hiệu lực | Có | 0 | Đối chiếu Citation với `effective_status` | Chưa | Gần như tầm thường vì `build_filter` chặn. Thêm SM-6b: chọn đúng phiên bản trên tầng version (15 câu: Dev 8, Test 7). Phụ thuộc OQ-4 (manifest chưa có `effective_status`, `domain`) |

### 1b. ACCURACY
| Metric | D | T | Đo/log | Công cụ | Đánh giá, GAP |
|---|---|---|---|---|---|
| Recall@k, MRR theo `(law_id, article_id)` | Có (FR-12) | SM-4: Recall@5 ≥0,80 và > V0 | `debug` event + `eval_retrieval.py` | Có, nhưng chấm theo **file + trùng khoảng trang** | **GAP chính**: chunk debug mang `start_page,end_page` (AD-14), trang chứa nhiều Điều làm Điều lân cận bị tính trúng. Thêm chế độ `article` vào `eval_retrieval.py` (gold unit = `(law_id, article_id)`, chunk phủ qua `article_ids`), giữ chế độ trang để đối chiếu. Thêm breakdown theo `question_type`, Wilson CI cho 1 run, và Recall theo stage (dense / sparse / fused / rerank / **context sau xref + budget**) để chỉnh pool |
| Cổng retrieval ~780 câu | FR-33 | Dùng SM-4 | Cùng tool | Có | **GAP**: 780 không truy được tới file nào (`pdf_set` = 1091: dev 360 + test 731; tập civil: dev 197, smoke 50, test 306). Cần danh sách id cố định. **Rủi ro rò Test**: nếu 780 gồm câu Test và dùng để chỉnh nhiều lần thì vi phạm FR-29; chỉ dùng Dev + pool không thuộc Test |
| Smoke ~20 | FR-33 | Không | — | — | `civil_smoke.json` có 50 câu (30 alqac). Đóng băng 20 id phân tầng: 8 alqac, 3 unanswerable, 2 version, 2 compare, 3 everyday, 2 follow-up |
| Đúng/Sai, trắc nghiệm (EM) | FR-27 | Không (SM-8 chỉ báo cáo) | `final.eval.choice` | Script kế hoạch | Thiếu target; đề xuất báo kèm so B0 |
| Free-text ngắn (token overlap) / dài (judge họ thứ 3) | FR-27 | Không | — | Chưa | Ngưỡng ngắn/dài "đặt sau V0". Cần kiểm judge với người (kappa ≥0,6 `[U]`) trước khi dùng |
| SM-5 chính xác Citation | Có | ≥90% | Người chấm mức Khoản | Chưa | Chưa nêu cỡ mẫu Citation (đề xuất ≥150); Citation recall chưa có tool |
| SM-7 bỏ sót ngoại lệ | Có | Không | Cần gold ngoại lệ | Chưa | **GAP**: chỉ 15 câu compare (Dev 8, Test 7), chưa có gold ngoại lệ; CI rất rộng, báo mô tả |
| SM-10 tách phần / gán Claim | Có | Không | Log parts/claims | Chưa | Cần gold parts (chung file với SM-11) |
| SM-9 delta ghép cặp | Có | — | McNemar + bootstrap | `eval_retrieval.py` đã có (hit nhị phân, bootstrap) | Chưa có cho metric mức câu (EM, SM-1); cần bootstrap theo câu cho Claim như addendum §C |

### 1c. LATENCY
| Metric | D | T | Đo/log | Công cụ | GAP, đề xuất |
|---|---|---|---|---|---|
| Time-to-first-status | Có (NFR-2) | <3 s | `status` event + `seq` | Chưa | Cần timestamp server cho mỗi event |
| End-to-end p50 | Có (`[ASSUMPTION]`) | ≤20 s | `usage.timings_ms` | Chưa | Ước tính của tôi `[U]`: split 1,0 + embed 0,25 + Qdrant 0,15 + hydrate 0,1 + rerank 0,5 + generate 6 (450 token ở ~75 tok/s) + ground 4 ≈ **12 s**. p50 ≤20 s khả thi |
| p95 / p99 | **Không** | **Không** | — | — | **GAP**: đặt p95 ≤35 s (đề xuất); báo p50/p90/p95 với n ≥100 |
| Theo stage (segmentation, embed, Qdrant, rerank, generate, ground) | Chỉ "per-step timings" (FR-24) | Không | Khóa `timings_ms` chưa liệt kê | Chưa | **GAP**: liệt kê trong `contracts.py`: `lang_check, split, tokenize, embed, qdrant, hydrate, xref, rerank, context, generate, ground, compose, total`, kèm `tokens_in/out` và `cache_hit` |
| TTFT của generator | Không áp dụng | — | Đáp án không stream (AD-4) | — | Thay bằng "time-to-first-claim" (≈ end-to-end); ghi rõ trong báo cáo |
| Cold start Cloud Run | NFR-7 chỉ nêu min-instances=1 khi demo | Không | `/healthz` | Chưa | **GAP**: đo 10 lần cold (scale 0), target đề xuất ≤8 s; loại khỏi p50/p95, báo riêng |
| Quy tắc đo | Không | — | — | — | Đo tuần tự (concurrency 1) trên Cloud Run đã deploy, **cache tắt**, ghi giờ UTC (peak DeepSeek), loại request lỗi/degraded khỏi phân vị |
| Độ trễ mỗi Rung (SM-9) | Có | — | Có | Chưa | Bảng Δ latency / Δ token / Δ USD từ một công cụ `eval/cost_latency.py` |

**Sửa theo ưu tiên:** (1) `eval_retrieval.py` chế độ article-id + breakdown tầng; (2) thêm cột gold vào `schema.py` (`answerability`, `parts[]`, `gold_facts[]`, `gold_exceptions[]`); (3) enum `timings_ms` + `cache_hit`; (4) `eval/prices.yaml` (có ngày) + `eval_runs.cost_usd`; (5) cờ `stop_after` và stage cache (mục 2, 6).

## 2. Chia việc eval: không LLM và có LLM
| Nhóm | Việc | Trả phí? | Chạy khi nào |
|---|---|---|---|
| **A. Không LLM** | tokenization (underthesea), BM25 (V2a/V2b), dense, hybrid RRF, Recall/MRR, quét `k1,b`, RRF k, pool size (tính lại trên top-N đã cache) | Embedding câu hỏi: ≈0,0005 USD cho 780 câu (780×1,5 Part×40 token×0,01/1M), cache một lần | Mọi lần chỉnh, cổng retrieval |
| A' | Rerank (V3) | Có, rẻ: Cohere Rerank 4 Fast 2,00 USD/1000 search = 0,002/câu; Jina v3 ≈0,0009/câu `[U]` | Cache theo (query, danh sách doc id, model); chỉ trả khi pool đổi |
| A'' | **`split_parts` (là LLM)** | Có, 0,00029 USD/câu (peak) | Retrieve chạy theo từng Part nên phụ thuộc split. Cache một lần theo (câu, prompt, model) vì không đổi theo Rung; hoặc preset retrieval-only đặt `split_parts=off` |
| **B. Có LLM** | generation (B0, B2, V0–V3), grounding (V5a; V5b phát lại), judge câu dài, judge mức Claim cho SM-1, RAGAS | Có | Smoke có chọn lọc, mốc Rung, hằng tuần, cổng |
| C. Người | SM-1, SM-5, SM-13, kappa | Không tốn API | Hằng tuần (FR-28) |

**Thiếu trong contract:** tham số eval-only `stop_after ∈ {retrieve, rerank, context}` (cùng cổng `X-Eval-Key`, chỉ cắt pipeline, không đổi logic) để chạy nhóm A không tốn generate/ground mà vẫn đi qua một đường duy nhất (đúng AD-15).

## 3. Giá mô hình và giả định token
| Mô hình | Input miss / cache (USD/1M) | Output | Nguồn |
|---|---|---|---|
| deepseek-flash (V4.1) peak | 0,30 / 0,006 | 1,20 | Đã xác minh trên trang chính thức https://api-docs.deepseek.com/quick_start/pricing (khớp research.md) |
| deepseek-flash off-peak (−50%) | 0,15 / 0,003 | 0,60 | Cùng trang. Peak = 01–04 và 06–10 UTC, thứ 2–6 (≈08–11 và 13–17 giờ VN); mọi giờ khác là off-peak. Không có Batch API |
| deepseek-v4-pro peak / off-peak | 1,32 / 0,66 | 3,96 / 1,98 | Cùng trang |
| gpt-5.4-nano | 0,20 / 0,02 | 1,25 | https://developers.openai.com/api/docs/models/gpt-5.4-nano và research.md; Batch −50% (0,10 / 0,625) theo tổng hợp bên thứ ba `[U]` |
| gpt-5-mini | 0,25 / 0,025 | 2,00 | research.md |
| Cohere Rerank 4 Fast / Pro | 2,00 / 2,50 USD mỗi 1000 search (≤100 doc) | — | https://developer.puter.com/tutorials/cohere-api-pricing/ `[U]` (bên thứ ba) |
| Jina reranker v3 | 0,05 | — | https://aisa.one/models/jina-reranker-v3 `[U]`; giấy phép CC-BY-NC |
| Qwen3-Embedding-8B / BGE-M3 | 0,01 | — | research.md (DeepInfra) |
| text-embedding-3-large | 0,13 | — | research.md |
| Gemini 2.5 Flash-Lite (judge họ thứ 3) | 0,10 | 0,40 | https://www.morphllm.com/gemini-api-pricing `[U]` (tổng hợp) |

**Giả định token/câu (`[U]`, đo thật ở tuần 4):** Điều trung bình 239 âm tiết ≈ **450 token**; context cố định **4000 token** (OQ-5 chưa chốt); prompt hệ thống 800; câu hỏi 100; ~1,5 Part/câu; ~6 Claim/câu (~50 token/Claim); không bật thinking.
- split: 500 vào / 120 ra. generate: 5000 vào / 450 ra (B0: 900 / 450). ground (một lệnh batch): 5000 vào (instruction + Claim + context) / 400 ra. Rerank: 40 chunk × 450 token.

**Chi phí mỗi câu (token × giá):**
| Rung | Phép tính (peak, niêm yết) | USD/câu niêm yết | USD/câu tối ưu (off-peak) |
|---|---|---|---|
| B0 / B2 | split 500×0,30e-6+120×1,2e-6 = 0,000294; gen 900×0,30e-6+450×1,2e-6 = 0,00081 | 0,0011 | 0,00055 |
| V0–V2b | 0,000294 + (5000×0,30e-6+450×1,2e-6 = 0,00204) | 0,00233 | 0,00117 |
| V3 | 0,00233 + rerank Cohere 0,002 | 0,00433 (Jina 0,00323) | 0,00317 |
| V5a trên nháp V3 | ground nano: 5000×0,20e-6+400×1,25e-6 | +0,0015 | +0,0015 |
| V5b (phát lại nháp + verdict từ cache) | 0 | 0 (không cache: 0,00583) | 0 |
| V5 chạy trọn từ đầu | 0,00433 + 0,0015 | 0,00583 | 0,00467 |
| RAGAS (gpt-5-mini; 5500 vào / 600 ra) | 5500×0,25e-6+600×2e-6 | 0,0026 | 0,0013 (batch) |
| Judge Claim SM-1 (Flash-Lite `[U]`; 2500 / 400) | 2500×0,10e-6+400×0,40e-6 | 0,0004 | 0,0002 (batch) |
| Judge câu dài (1000 / 100) | 0,0001 + 0,00004 | 0,00014 | 0,00007 |

## 4. Chi phí mỗi lần chạy theo tầng (USD; niêm yết / tối ưu)
| Tầng (số câu) | Chỉ retrieval, trước V3 | Retrieval V3 (Cohere) | 1 Rung sinh V0–V2b | V3 sinh | V5 chạy trọn | Thang 11 cấu hình* |
|---|---|---|---|---|---|---|
| Smoke (20) | ≈0 (split 0,006 một lần) | 0,04 | 0,047 / 0,023 | 0,087 / 0,063 | 0,117 / 0,093 | 0,44 / 0,26 |
| Dev (197) | 0,06 một lần, sau đó 0 | 0,39 | 0,46 / 0,23 | 0,85 / 0,62 | 1,15 / 0,92 | **4,34 / 2,52** |
| Cổng retrieval (780) | 0,23 một lần (+0,0005 embedding) | 1,56 (Jina 0,70) | — | — | — | — |
| Test (306) | — | — | 0,71 / 0,36 | 1,33 / 0,97 | 1,78 / 1,43 | **6,74 / 3,91** |

*11 cấu hình = B0, B2, V0, V1a, V1a_nofeat, V1b, V2a, V2b, V3 (V5a chỉ thêm ground, V5b phát lại). Mỗi câu: 2×0,0011 + 6×0,00233 + 0,00433 + 0,0015 = 0,0220 (niêm yết); 0,01277 (tối ưu). Dev: 197×0,0220 = 4,34; Test: 306×0,0220 = 6,74.

**Độ nhạy:** context 8k thay vì 4k làm input generate và ground thành 9k, tăng toàn thang ~55%. Nếu DeepSeek bật thinking, token ra có thể ×3–5 `[U]`, nên phải tắt reasoning khi gọi generator và checker. Nếu chỉ gửi checker các chunk được trích + top-3 (~2k): ground ≈0,0010 (−33%).

## 5. Ngân sách giai đoạn dev (Project 3, không gồm thesis phase)
Giả định: thang chạy trọn 3 lần trên Dev (lần 1 + 2 lần sau khi sửa prompt/pipeline); 100 lần smoke LLM; hồi quy hằng tuần từ tuần 5–10 (6 lần) trên dev-lite 100 câu; RAGAS 3 mốc Dev + 2 mốc Test.
| # | Hạng mục | Niêm yết | Tối ưu | Tính toán |
|---|---|---|---|---|
| A | Bake-off tuần 1–2 (embedding 0,32+0,06; rerank 3 model ×197 câu 0,75; generator 3 model ×50 câu 0,72; checker 2 model ×100 câu 0,36) | 2,2 | 1,8 | off-peak cho DeepSeek |
| B | Retrieval: quét rerank Dev 6 cấu hình (6×197×0,002 = 2,36) + cổng V3 hai lần (2×1,56 = 3,12) | 5,5 | 2,4 | cache rerank: 2 pool khác nhau (0,79) + 1 cổng (1,56) + 0,06 |
| C | Thang Dev ×3 lần | 13,0 | 4,3 | tối ưu: 2,52 + 2×0,88 (lần 2–3 chỉ chạy lại ~35% nhờ cache) |
| D | Smoke LLM 100 lần × 20 câu | 11,7 | 4,0 | niêm yết 100×20×0,00583; tối ưu: 60 lần retrieval-only/cache = 0, 40 lần × 0,093 |
| E1 | Chấm Dev (judge câu dài 30%, SM-1 judge, RAGAS 3 mốc ×197) | 2,0 | 1,0 | batch + Flash-Lite |
| F | Test một lần (thang 11 cấu hình × 306) | 6,7 | 3,9 | off-peak |
| E2 | Chấm Test (judge, SM-1, RAGAS 2 mốc ×306) | 2,0 | 1,0 | |
| W | Hồi quy tuần ×6 (100 câu) | 3,5 | 2,7 | |
| P | Tập paraphrase (~60 câu × 2 lần V5) | 0,7 | 0,3 | |
| R | Retry JSON / nội dung rỗng ≈8% phần LLM | 2,8 | 1,2 | |
| | **Cộng** | **50,1** | **22,6** | |
| | **Dự phòng 25%** | **62,6** | **28,3** | |

So với PRD 20–30 USD: không tối ưu **vượt**; tối ưu **vừa sát trần**. Chưa tính (upside): prompt caching (−0,5…−1), dừng sớm (−1…−2). Đối chứng: nếu RAGAS chạy **mọi** run Dev (33 run × 197 × 0,0026) tốn thêm ≈16,9 USD; PRD chỉ cho RAGAS tại mốc là đúng.

## 6. Kỹ thuật tiết kiệm (ước tính theo mô hình trên)
| Kỹ thuật | Cách làm cụ thể | Tiết kiệm |
|---|---|---|
| **DeepSeek off-peak** | Peak chỉ 7 giờ/ngày thứ 2–6 UTC; xếp mọi chạy hàng loạt vào tối và cuối tuần. Runner cảnh báo nếu giờ UTC rơi vào peak | −50% phần generator (84% giá thang) ≈ **−10,6 USD** |
| **Cache theo stage** `(stage, hash cấu hình *đến stage đó*, hash đầu vào, corpus fingerprint, hash prompt, model)` | Đặt trong pipeline (giữ "một đường"), bảng Supabase `stage_cache`, chỉ bật với `X-Eval-Key`; stage: split, embed câu hỏi, từng nhánh retrieve (top-100 dense, top-100 sparse), rerank, generate, ground. Cần **hash tiền tố theo stage**: `config_hash` toàn cục sẽ vô hiệu cache khi chỉ đổi prompt generate | **≈ −11,7 USD** (mục B, C, D) |
| Dùng lại nháp V5a cho V5b | Cache verdict checker theo (hash nháp, hash tập chunk) | V5b = 0 (nếu không: +0,0015/câu ≈ +0,8) |
| Quét tham số fusion offline | Lưu top-100 từng nhánh, tính lại RRF k / pool / `k1,b` bằng Python | ≈0 USD, nhanh ~100× |
| Phân tầng smoke | 20 câu retrieval-only cho mọi thay đổi; smoke LLM chỉ khi đổi prompt hoặc code sinh/ground | −90% chi phí mỗi vòng lặp so với chạy Dev (20/197) |
| temperature 0 + seed + khóa cache | Chạy lại cùng cấu hình = 0 USD. DeepSeek không đảm bảo tất định tuyệt đối `[U]`, nên coi nháp đã cache là chân lý | tránh chạy lại để đo nhiễu |
| Prompt caching | DeepSeek cache hit 0,006 so miss 0,30 (−98%) cho tiền tố giống nhau; đặt hướng dẫn + few-shot lên đầu prompt, context ở cuối. Chạy lại cùng context: 5000×(0,30−0,006)e-6 = 0,00147/câu. OpenAI nano 0,02 so 0,20, cần tiền tố ≥1024 token | ~−10% thường nhật, −64% khi chạy lại cùng context; **chưa tính** |
| Batch API −50% | Chỉ cho script offline (RAGAS, judge Claim, judge câu dài). **Không** dùng cho grounding của nano vì eval phải qua `/v1/ask` đồng bộ (FR-24) | ≈ −2 USD |
| RAGAS chỉ ở mốc | 3 mốc Dev + 2 mốc Test | tránh +16,9 USD |
| Judge rẻ hơn | Họ thứ 3 = Gemini 2.5 Flash-Lite `[U]`; người vẫn là chuẩn (FR-28), kiểm kappa | ≈ −1 USD |
| Rút gọn input checker | Chỉ gửi chunk được trích + top-3 | ground −33% (≈ −1 USD) |
| Dừng sớm | Dừng nếu 30 câu đầu có tỉ lệ lỗi JSON >10%, hoặc delta ghép cặp so run trước < −10 điểm với CI loại 0 | −1…−2 USD |
| Chọn reranker | Jina 0,0009 vs Cohere 0,002 USD/câu (−55%), nhưng giấy phép NC và chưa có bằng chứng tiếng Việt; chọn theo bake-off, không theo giá | cổng V3: 1,56 → 0,70 |

Tổng: 62,6 → 28,3 USD (≈ −55%). Các dòng riêng cộng ~25 USD; phần còn lại là retry, dự phòng, các khoản nhỏ.

## 7. Nhịp chạy đề xuất
| Tần suất | Chạy gì | Tầng | Chi phí xấp xỉ |
|---|---|---|---|
| **Mỗi thay đổi (PR/commit)** | test đơn vị, `sync_check`, diff OpenAPI, **smoke 20 retrieval-only** + Recall@5 so bản trước | A | ≈0 |
| Mỗi thay đổi prompt/code sinh/ground | **smoke 20 e2e** có cache | smoke | 0,05–0,09 |
| **Hằng đêm** (off-peak) | Dev 197 retrieval-only cấu hình hiện hành (Wilson CI, theo tầng) | A | 0–0,4 (0 nếu pool không đổi) |
| **Hằng tuần** (từ tuần 5) | Hồi quy V5 trên dev-lite 100 câu (đủ 18 unanswerable, version, compare); đo p50/p95 trên Cloud Run; rút mẫu 20–30 Claim cho người chấm | W | ~0,45 |
| **Mỗi mốc Rung** | Dev 197 trọn Rung đó, so ghép cặp với Rung liền trước và B0; RAGAS (mốc) | Dev | 0,5–1,2 mỗi Rung |
| **Tuần 2** | bake-off + ≥150 Claim gắn nhãn cho checker | — | ~2 |
| **Cổng retrieval** (trước khi xây sinh lên một Rung; trước freeze tuần 8) | Danh sách id cố định (~780), chỉ retrieval, V3 một lần | A | 0,23 + 1,56 |
| **Trước tuần 9** | Đóng băng: git tag, hash danh sách, ngưỡng target | — | 0 |
| **Test (một lần)** | Thang 11 cấu hình ×306 + RAGAS 2 mốc + SM-1 + judge | Test | 6,7 → 3,9 (+2,0 → 1,0 chấm) |

Quy tắc: không chỉnh tham số nào dựa trên Test; mọi quét chạy trên Dev; mọi run ghi `cost_usd`, `cache_hit`, `tier`; runner có `--max-usd` (công cụ dev, không phải cost cap sản phẩm nên không trái quyết định của owner).

## 8. Việc cần làm theo thứ tự
1. Sửa `eval_retrieval.py` thành chế độ article-id + breakdown tầng + Wilson (khoảng nửa ngày).
2. Thêm `stop_after`, cache, `timings_ms` đầy đủ vào `contracts.py` và AD-15 (cùng `X-Eval-Key`).
3. Bổ sung gold: `answerability`, `parts[]`, `gold_facts[]`, `gold_exceptions[]` cho ~60 câu tự viết; chốt 20 id smoke, danh sách ~780, chia 25 câu unanswerable mới.
4. `eval/prices.yaml`, `eval/cost_latency.py`, `eval_runs.cost_usd`.
5. Đo thật ở tuần 4 (token/câu, p50/p95 theo stage) rồi cập nhật mục 3–5; mọi giả định token đang là `[U]`.
