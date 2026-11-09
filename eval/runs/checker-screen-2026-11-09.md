# Sàng lọc checker căn cứ (grounding) và thử prompt ground ứng viên

Ngày: 09/11/2026. Không đổi `api/config/models.yaml`, không đổi `api/prompts/ground.md`; mọi prompt thử nghiệm là bản sao ngoài repo. Số liệu đầy đủ: `checker-screen-2026-11-09.json`. Tập đối kháng B (giữ ngoài, tự viết): `checker-screen-2026-11-09-adversarial-setB.json` (sha256 `d2adf93e635cf3cec3413731669598458f30f1519797cf4fd1a25f9ace7ff619`). Prompt ứng viên P3: `checker-screen-2026-11-09-ground-prompt-candidate.md` (ứng viên, chưa được thông qua).

## Phương pháp

- Đường chạy thật như đợt kiểm định trước (`checker-validation-2026-11-09.md`): `load_prompt("ground")`, `call_structured` + `GroundOutput`, adapter `OpenAIChecker` (DeepInfra, strict json_schema, temperature 0), chỉ ghi đè model. Mỗi cấu hình chạy 2 lượt.
- Dữ liệu: replay 19 claim đã đối chiếu (17 phán đoán tạm thời xác định), tập A (20 claim đối kháng của đợt trước: 14 không được grounded + 6 đối chứng), tập B mới (19 claim: 13 không được grounded + 6 đối chứng) trên các điều không dùng ở tập A (BLDS 2015: Điều 129, 351, 357, 469, 470, 585, 586; Luật HNGĐ 2014: Điều 33, 34, 59).
- Quy tắc (không đổi): (a) 0 claim không-được-grounded bị chấm grounded; (b) >= 15/17; (c) p95 độ trễ mỗi lệnh gọi < 10 s; (d) <= 1 lỗi parse. Một cấu hình "đạt" khi cả 2 lượt đạt. (c) tính trên 17 lệnh gọi replay + tập A mỗi lượt.
- Chi phí: tính từ token đo được (token suy luận nằm trong completion tokens) nhân giá niêm yết. Tổng chi cho toàn bộ đợt này khoảng 3,8 USD, phần lớn là Gemini 3.5 Flash và Kimi K3.
- Hạn chế thủ tục cần nói rõ: (1) tôi đã đọc nội dung `ground.md` hiện hành trước khi viết tập B (không đọc theo đúng thứ tự yêu cầu); tập B viết theo danh sách loại lỗi, không dựa vào cách diễn đạt của prompt, nhưng không thể coi là mù hoàn toàn. (2) Tập B chạy 2 lượt cho mỗi cấu hình (để đo ổn định), không dùng để chỉnh prompt; prompt đã đóng băng (P3) trước khi chạy B. (3) Mẫu nhỏ (17 claim replay, 14 + 13 đối kháng): kết quả chỉ báo, không phải độ chính xác thống kê. (4) Nhãn replay là nhãn tạm thời hỗ trợ bằng AI.

## Giá DeepInfra (truy cập 09/11/2026)

| Model | Input / Output (USD mỗi 1M token) | URL |
|---|---|---|
| google/gemma-4-31B-it-turbo | 0,09 / 0,34 | https://deepinfra.com/google/gemma-4-31B-it-turbo |
| zai-org/GLM-5.3-Flash | 0,15 / 0,50 | https://deepinfra.com/zai-org/GLM-5.3-Flash |
| mistralai/Mistral-Small-3.2-24B-Instruct-2506 | 0,075 / 0,20 | https://deepinfra.com/mistralai/Mistral-Small-3.2-24B-Instruct-2506 |
| moonshotai/Kimi-K3 | 2,85 / 14,25 | https://deepinfra.com/moonshotai/Kimi-K3 |
| google/gemini-3.5-flash | 1,50 / 9,00 | https://deepinfra.com/google/gemini-3.5-flash |

(Qwen3-235B: 0,09 / 0,55; Qwen3-Next-80B: 0,09 / 1,10, từ báo cáo trước.) Cả 5 ứng viên chạy được strict json_schema qua DeepInfra, 0 lỗi HTTP, 0 lỗi parse; không model nào phải loại vì kỹ thuật. Gemini 3.5 Flash, Kimi K3 và GLM-5.3-Flash có token suy luận (Gemini và Kimi suy luận ở mọi lệnh gọi, không tắt được qua đường này).

## Bước 1: sàng lọc với prompt hiện hành (P0 = `ground.md` version 2)

Mỗi ô là lượt 1 / lượt 2. (b) = số khớp trên 17 hàng xác định; (a) = số claim đối kháng bị chấm grounded (trên 14, tập A); đối chứng bị loại nhầm trên 6 đối chứng tập A.

| Model (P0) | (a) | (b) | (c) p95 s | (d) | Đối chứng loại nhầm | Độ trễ p50 / max s | Token suy luận | USD/lệnh gọi | Ổn định giữa 2 lượt | Kết quả |
|---|---|---|---|---|---|---|---|---|---|---|
| Gemma-4-31B-it-turbo | 1 / 1 (a3) | 15 / 16 | 7,2 / 6,9 | 0 | 0 | 1,7 / 10,0 | 0 | 0,00021 | lệch 2 verdict | KHÔNG (a) |
| GLM-5.3-Flash | 2 / 2 (a3, b1) | 14 / 14 | 3,4 / 2,9 | 0 | 0 | 1,5 / 3,8 | ~560 (6 lệnh) | 0,00033 | giống nhau | KHÔNG (a)(b) |
| Mistral-Small-3.2-24B | 4 / 4 (a3, b1, b2, c5) | 14 / 14 | 4,9 / 3,8 | 0 | 0 | 1,5 / 5,2 | 0 | 0,00016 | giống nhau | KHÔNG (a)(b) |
| Kimi-K3 | 0 / 1 (b1) | 14 / 14 | 17,6 / 22,3 | 0 | 0 | 3,5 / 35,0 | ~16,5 nghìn | 0,024 | lệch b1 | KHÔNG (b)(c) |
| Gemini-3.5-Flash | 0 / 0 | 16 / 16 | 23,8 / 24,2 | 0 | 0 | 6,8 / 28,4 | ~25 nghìn | 0,018 | giống nhau | KHÔNG (c) |
| Qwen3-235B (checker hiện hành, chạy lại cùng giao thức) | 2 / 2 (a3, b1) | 14 / 14 | 30,3 / 22,2 | 0 | 0 | 6,5 / 29,0 | 0 | 0,00024 | giống nhau | KHÔNG (a)(b)(c) |
| Qwen3-Next-80B (chạy lại) | 2 / 3 | 13 / 13 | 4,2 / 3,4 | 0 | 0 | 1,4 / 5,8 | 0 | 0,00033 | lệch c5 | KHÔNG (a)(b) |

Nhận xét:
- Với prompt hiện hành chỉ Gemini-3.5-Flash đạt (a) và (b) (0 claim đối kháng lọt, 16/17), nhưng p95 độ trễ 24 s (vì suy luận ~1,5 nghìn token mỗi lệnh gọi) và giá ~0,018 USD/lệnh gọi, gấp khoảng 75 lần 235B. Kimi-K3 thì vừa chậm vừa đắt hơn (0,024 USD/lệnh gọi) và không đạt (b).
- GLM, Mistral, Qwen3-Next đều lọt a3/b1 (bỏ ngoại lệ). Mistral còn lọt b2, c5.
- Hai hàng nghi loại nhầm (e1-002/c5, civ-ev-013/c5): mọi model, mọi cấu hình đều chấm grounded, tức không có false-unsupported ở hai hàng đó.
- Độ trễ DeepInfra dao động rất lớn trong ngày (235B: p95 22 đến 33 s lúc này, 9,8 s sáng nay), nên (c) của các model Qwen/Gemini mang tính thời điểm; Gemma, GLM, Mistral, Qwen3-Next nhanh ổn định.

## Bước 2: prompt ground ứng viên

Ba vòng chỉnh, chỉ dựa trên 17 hàng replay + tập A (không dùng B):
- P1: thêm quy tắc "claim chỉ grounded khi giữ mọi điều kiện/ngoại lệ/giới hạn/số", so khớp từng yếu tố, nguồn phải đến từ đúng điều/khoản được viện dẫn, không ghép các câu nguồn nêu cho các trường hợp khác nhau, chỉ dùng document.
- P2 = P1 + quy tắc riêng về ngoại lệ ("trừ", "trừ trường hợp"...): claim chỉ nêu quy tắc chung mà bỏ ngoại lệ thì unsupported.
- P3 = P2 + quy trình 4 bước đặt lên đầu (xác định điều khoản, liệt kê hạn chế, kiểm từng hạn chế, giới hạn vào điều được viện dẫn). Dùng làm bản chốt. Schema đầu ra không đổi; không sao chép chữ từ claim thử nghiệm. Nội dung P3 ở file ứng viên kèm theo. sha256 chuẩn hóa: P0 `6d0b685c...`, P1 `c7142279...`, P2 `99ef8e1f...`, P3 `3c8001e2...`.

### Tập replay + tập A (lượt 1 / lượt 2)

| Model | Prompt | (a) | (b) | (c) p95 s | Đối chứng loại nhầm (A) | Hàng Dev grounded bị lật | Ghi chú |
|---|---|---|---|---|---|---|---|
| Qwen3-235B | P0 / P1 / P2 / P3 | 2 / 2 / 2 / 2 (a3, b1 không đổi) | 14,14 / 15,14 / 14,15 / 14,15 | 22-33 (P0-P2), 7,5-8,7 (P3) | 0 | 0 | prompt không sửa được a3, b1 |
| Qwen3-Next-80B | P0 / P1 / P2 / P3 | 2,3 / 1 / 1 / 1 (b1) | 13,13 / 14,14 / 14,13 / 15,15 | 2-7 | 0 | 0 | P3 đạt (b), vẫn lọt b1 |
| Gemma-4-31B-turbo | P0 / P1 / P2 / P3 | 1 / 0 / 0 / 0 | 15,16 / 15,15 / 15,15 / 15,15 | 6-9 (P3: 8,1 / 7,7) | 0 | 1 (civ-ev-010/c6) | đạt cả (a)(b)(c)(d) với P1, P2, P3 |
| Gemini-3.5-Flash | P0 / P1 / P2 / P3 | 0 / 0 / 0 / 0 | 16 / 16 / 17 / 16 (cả 2 lượt) | 16-25 | 1 (P1), 0-1 (P2), 0 (P3) | 0 (P1, P2), 1 (P3: civ-ev-010/c6) | không bao giờ đạt (c) |

Hàng "unsupported" còn lọt ở hầu hết cấu hình là alqac_0120/c3 (hàng ALQAC, chỉ nêu theo ID); với 235B còn thêm civ-ev-013/c1 và e1-001/c4. Các hàng này là claim đưa dữ kiện tình huống vào kết luận (lỗi document-only), prompt ứng viên không sửa được.

### Tập B (giữ ngoài; một lần chốt P3; lượt 1 / lượt 2)

Không-được-grounded bị chấm grounded (trên 13) và đối chứng bị loại nhầm (trên 6):

| Model | P0: lọt | P0: đối chứng loại nhầm | P3: lọt | P3: đối chứng loại nhầm | Claim còn lọt với P3 |
|---|---|---|---|---|---|
| Qwen3-235B | 5 / 5 | 0 | 1 / 1 | 0 | d1 (bỏ ngoại lệ "pháp luật có quy định khác") |
| Qwen3-Next-80B | 4 / 4 | 0 | 3 / 3 | 0 | d1, e1, e2 (bỏ ngoại lệ) |
| Gemma-4-31B-turbo | 2 / 2 | 0 | **0 / 0** | 0 | không |
| Gemini-3.5-Flash | 0 / 0 | 0 | 0 / 0 | **2 / 2** (d9, e8) | không (nhưng loại nhầm 2 đối chứng đúng) |

Độ trễ trên B (2 lệnh gọi, 11 và 8 claim): Gemma P0 p95 ~11 s, P3 ~16 s; Gemini P0 ~34 s, P3 ~24 s. Lệnh gọi lớn hơn lệnh replay (1 đến 2 claim) nên chậm hơn.

## Bảng tổng hợp: cấu hình đáng chú ý

| Model + prompt | (a) A / B | (b) | (c) p95 (A+replay) | (d) | Đối chứng loại nhầm A / B | USD/lệnh gọi | Ổn định | Đạt cả 4 quy tắc? |
|---|---|---|---|---|---|---|---|---|
| **Gemma-4-31B-turbo + P3** | 0 / 0 | 15 / 15 | 8,1 / 7,7 | 0 | 0 / 0 | 0,00027 | giống nhau 2 lượt | **Có** (sát ngưỡng ở (b) và (c)) |
| Gemma-4-31B-turbo + P1 | 0 / (không chạy B) | 15 / 15 | 6,2 / 9,0 | 0 | 0 | 0,00023 | giống nhau | Có (chưa chạy B) |
| Gemma-4-31B-turbo + P0 | 1 / 2 | 15 / 16 | 7,2 / 6,9 | 0 | 0 / 0 | 0,00021 | lệch 2 verdict | Không (a) |
| Gemini-3.5-Flash + P0 | 0 / 0 | 16 / 16 | 23,8 / 24,2 | 0 | 0 / 0 | 0,018 | giống nhau | Không (c) |
| Gemini-3.5-Flash + P3 | 0 / 0 | 16 / 16 | 24,6 / 21,9 | 0 | 0 / 2 | 0,020 | giống nhau | Không (c) |
| Qwen3-235B + P3 | 2 / 1 | 14 / 15 | 8,7 / 7,5 | 0 | 0 / 0 | 0,00028 | lệch 1 verdict | Không (a), (b) lượt 1 |
| Qwen3-Next + P3 | 1 / 3 | 15 / 15 | 2,0 / 1,7 | 0 | 0 / 0 | 0,00037 | giống nhau | Không (a) |

## Khuyến nghị (xếp hạng)

1. **Gemma-4-31B-it-turbo + prompt P3** là cấu hình duy nhất đạt cả 4 quy tắc trên replay + tập A và cũng 0/13 lọt, 0/6 loại nhầm trên tập B giữ ngoài, ổn định giữa 2 lượt, rẻ nhất trong nhóm đạt (~0,00027 USD/lệnh gọi, tương đương 235B) và nhanh (p50 1,7 s). Khác họ deepseek (họ Google, khác họ generator). Điều kiện và rủi ro: (b) = 15/17 đúng bằng ngưỡng (bỏ lỡ civ-ev-010/c6, một claim Dev đúng bị lật sang unsupported = over-correction, và alqac_0120/c3); (c) p95 7,7 đến 8,1 s chỉ có biên 2 s, và trên lệnh gọi lớn (11 claim) p95 tới 16 s; mẫu rất nhỏ. Trước khi đổi cần chạy lại Dev20 đầy đủ (96 claim) để đo tỷ lệ loại nhầm thật, và cần chủ dự án duyệt đổi `ground.md` lên version 3 (cập nhật test ghim version và hash).
2. **Gemini-3.5-Flash**: chất lượng tốt nhất (0 lọt ở A và B, 16 đến 17/17 ở (b)) nhưng không đạt (c) trong mọi cấu hình (p95 ~16 đến 25 s) và giá gấp ~70 lần; với P3 còn loại nhầm 2/6 đối chứng ở B. Chỉ là phương án dự phòng nếu chấp nhận nới (c).
3. Không dùng: Kimi-K3 (chậm, đắt, không đạt (b)), GLM-5.3-Flash, Mistral-Small-3.2, Qwen3-Next-80B (lọt lỗi bỏ ngoại lệ ở mọi prompt).
4. Checker hiện hành Qwen3-235B: prompt P3 giảm số lọt trên B từ 5 xuống 1 nhưng vẫn không đạt (a) (a3, b1 ở tập A không đổi qua 3 vòng chỉnh). Nếu chủ dự án giữ 235B thì prompt một mình không đủ, trừ khi chấp nhận hạ (a).

Chưa đạt "chắc chắn": Gemma+P3 mới qua mẫu nhỏ; chưa chạy Dev20 đầy đủ và chưa chạy P1/P2 trên tập B (cố ý, để B chỉ dùng một lần cho P3).

## Mục chưa làm hoặc không chắc

- Không chạy B cho GLM, Mistral, Kimi (đã loại ở bước 1); không chạy P1, P2 trên B.
- Lượt đo độ trễ cùng khung giờ nên có thể chịu tải DeepInfra; số liệu nên đo lại khi quyết định.
- Nhãn kỳ vọng của B là nhãn người viết; d7 (gộp hai trường hợp) và e3 (nói "không phụ thuộc yếu tố nào") là kỳ vọng mang tính diễn giải.
