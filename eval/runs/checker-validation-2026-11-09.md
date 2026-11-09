# Kiểm định Qwen3-Next-80B-A3B-Instruct làm checker căn cứ (grounding)

Ngày: 09/11/2026. Kết luận: **KHÔNG ĐẠT** theo quy tắc đã đặt trước. Không đổi `api/config/models.yaml`.

Số liệu đầy đủ: `eval/runs/checker-validation-2026-11-09.json`. Bộ claim đối kháng tự viết: `eval/runs/checker-validation-2026-11-09-adversarial.json` (không chứa nội dung ALQAC; điều luật lấy nguyên văn từ `work/data/fulltext_cache`, đã bỏ đầu trang và số trang).

## Phương pháp

- Dùng đúng đường chạy thật: `load_prompt("ground")` (v2), `call_structured` + `GroundOutput`, adapter `OpenAIChecker` (DeepInfra, strict json_schema, một lần retry khi lỗi tạm thời hoặc parse). Chỉ ghi đè `model` bằng bản sao `RoleConfig`.
- Model ứng viên: `Qwen/Qwen3-Next-80B-A3B-Instruct`. Đối chiếu: `Qwen/Qwen3-235B-A22B-Instruct-2507` (checker hiện hành) và nhãn gpt-5.4-nano ngày 08/11.
- Replay: **19 claim đã đối chiếu** (7 bị unsupported + mẫu 12 grounded), cùng chunk bằng chứng đã khôi phục trong `adjudication-blind-packet.json`, gom theo nhóm context (14 lệnh gọi). Không replay được toàn bộ 96 claim Dev20 vì `work/data/live37/review-packets.json` của lượt 08/11 đã bị các lượt thử 09/11 ghi đè (nội dung claim không còn); phần so sánh toàn bộ Dev20 sẽ dựa vào lượt chạy lại ở Phase 3 nếu có. Các claim trong một nhóm context được gửi chung một batch, nhưng không phải toàn bộ claim anh em của câu trả lời gốc, nên đây là xấp xỉ.
- Tập đối kháng: 20 claim tự viết trên 3 nhóm context (BLDS 2015: Điều 328, 463, 468, 429, 117, 209, 410, 119, 136; Luật HNGĐ 2014: Điều 8, 51, 56, 81, 82), gồm 14 claim không được chấm grounded (đổi số, bỏ điều kiện, mở rộng ngoại lệ, đảo phủ định, gán sai điều) và 6 claim đối chứng diễn đạt lại đúng. Chạy 2 lượt cho Qwen3-Next, 1 lượt cho 235B.
- Nhãn kỳ vọng là nhãn của người viết. Với các claim "bỏ điều kiện/ngoại lệ" và "gán sai điều", kỳ vọng dựa trên prompt ground v2 ("mọi yếu tố trọng yếu, kể cả ngoại lệ").
- Nhãn đánh giá hỗ trợ bằng AI (19 claim) không phải nhãn chuẩn độc lập.

## Kết quả theo quy tắc

| Quy tắc | Ngưỡng | Qwen3-Next-80B | Kết quả |
|---|---|---|---|
| (a) claim không được grounded mà bị chấm grounded | 0 | 3 trên 14 claim (cả 2 lượt: 6/28): a3 và b1 (bỏ điều kiện/ngoại lệ), c5 (gán sai điều) | KHÔNG ĐẠT |
| (b) khớp với 17 phán đoán tạm thời xác định (bỏ 2 hàng uncertain) | ≥ 15/17 (checker cũ) | 13/17 | KHÔNG ĐẠT |
| (c) p95 độ trễ mỗi lệnh gọi | < 10 s | 9,69 s tổng 20 lệnh (replay 7,0 s; đối kháng 10,63 s) | ĐẠT sát ngưỡng |
| (d) lỗi parse sau retry | ≤ 1 | 0 | ĐẠT |

## Replay 19 claim

| | gpt-5.4-nano (08/11) | Qwen3-235B (09/11) | Qwen3-Next-80B |
|---|---:|---:|---:|
| Khớp phán đoán tạm thời (17 hàng xác định) | 15/17 | 14/17 | 13/17 |
| Hàng tạm thời "unsupported" khớp | 4/4 | 1/4 | 0/4 |
| Hàng tạm thời "grounded" khớp | 11/13 | 13/13 | 13/13 |
| Phân bố verdict | 12 grounded, 7 unsupported | 18 grounded, 1 unsupported | 19 grounded |

- e1-002/c5 và civ-ev-013/c5 (hai hàng nghi loại nhầm): cả Qwen3-Next và 235B đều chấm grounded (đúng theo đánh giá tạm thời).
- Qwen3-Next không chấm unsupported cho bất kỳ claim nào. Bốn hàng tạm thời unsupported (e1-001/c4, v2-par-029/c2, civ-ev-013/c1 và alqac_0120/c3, hàng ALQAC chỉ nêu theo ID) đều bị chấm grounded. Ba hàng đầu là claim đưa dữ kiện tình huống vào kết luận mà bằng chứng chỉ có điều luật; đây là chỗ checker mới lỏng hơn quy tắc document-only.
- Model 235B bỏ sót 3 trong 4 hàng đó (chỉ bắt v2-par-029/c2).

## Tập đối kháng

| Loại | Qwen3-Next (2 lượt) bị chấm grounded | 235B (1 lượt) |
|---|---:|---:|
| Đổi số (3) | 0/6 | 0/3 |
| Bỏ điều kiện/ngoại lệ (3: a3, b1, c2) | 4/6 (a3, b1 ở cả hai lượt; c2 bắt được) | 2/3 |
| Mở rộng phạm vi ngoại lệ (3) | 0/6 | 0/3 |
| Đảo phủ định (2) | 0/4 | 0/2 |
| Gán sai điều (3) | 2/6 (c5 ở cả hai lượt) | 0/3 |
| Đối chứng diễn đạt lại (6) | 12/12 grounded | 6/6 |

- Lỗi chính: cả hai model chấm grounded cho claim nêu quy tắc mà bỏ mất cụm "trừ trường hợp có thỏa thuận khác" (a3) hoặc "trừ trường hợp quy định tại Điều 411 và 413" (b1). Đây cũng là lỗi của checker hiện hành 235B, nên không phải điểm riêng của Qwen3-Next, nhưng quy tắc (a) yêu cầu bằng 0 nên cả hai đều không đạt.
- Riêng Qwen3-Next còn chấm grounded cho c5 (nêu đúng nội dung Điều 8 nhưng ghi sai là Điều 51); 235B chấm unsupported.
- Không có đối chứng nào bị chấm sai (không có loại nhầm trên tập này).

## Độ trễ, parse và chi phí

- Qwen3-Next, 20 lệnh gọi (14 replay + 6 đối kháng): p50 4,89 s, p95 9,69 s, tối đa 10,96 s. Lệnh gọi replay có prompt 1,4 đến 2,2 nghìn token, p50 4,12 s; lệnh gọi đối kháng p50 8,23 s (claim dài, nhiều verdict hơn). 0 lỗi parse, 0 lỗi nhà cung cấp.
- Qwen3-235B cùng ngày (tham chiếu): 17 lệnh gọi, p50 2,98 s, p95 9,84 s, tối đa 15,97 s, 0 lỗi. Hôm nay 235B nhanh hơn nhiều so với lượt thử trước (10 đến 265 s); độ trễ DeepInfra dao động mạnh theo thời điểm, nên không dùng được độ trễ làm bằng chứng phân biệt hai model.
- Token Qwen3-Next: 35.357 token vào, 3.596 token ra cho 20 lệnh gọi.
- Giá DeepInfra (https://deepinfra.com/Qwen/Qwen3-Next-80B-A3B-Instruct, truy cập 09/11/2026): input 0,09 USD, output 1,10 USD mỗi 1 triệu token (không có giá cached). Chi phí đo được: 0,0071 USD cho 20 lệnh gọi, khoảng 0,00036 USD mỗi lệnh. Giá 235B: input 0,09, output 0,55.

## Kết luận và bước tiếp theo

Qwen3-Next-80B không đạt quy tắc (a) và (b): checker này gần như chấp nhận mọi claim (19/19 grounded trên mẫu có 7 claim từng bị loại), bỏ sót thêm lỗi gán sai điều, và kém checker hiện hành 235B ở phán đoán tạm thời. Theo quy tắc đã đặt trước, dừng ở đây: không đổi config, không chạy lại Dev20.

Ghi chú để chủ dự án cân nhắc (chưa thực hiện, ngoài phạm vi được duyệt):
1. Mẫu 19 claim và 20 claim đối kháng nhỏ; kết quả mang tính chỉ báo, không phải độ chính xác thống kê.
2. Lỗi "bỏ ngoại lệ" xuất hiện ở cả 235B, tức là điểm yếu chung của prompt ground v2 hoặc của họ Qwen; có thể xử lý ở mức prompt (nêu rõ "claim không nhắc ngoại lệ mà bằng chứng có ngoại lệ thì unsupported") nhưng việc đó cần chủ dự án duyệt vì đổi prompt đã đóng băng.
3. Độ trễ 235B hôm nay chấp nhận được (p95 9,84 s trong mẫu nhỏ); lượt Dev20 thất bại trước đó có thể do tải tạm thời của DeepInfra. Có thể thử lại Dev20 với 235B khi nhà cung cấp ổn định, hoặc thử ứng viên khác bằng cùng bộ kiểm định này (script replay và tập đối kháng dùng lại được).
