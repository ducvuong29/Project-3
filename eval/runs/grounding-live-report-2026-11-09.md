# Story 3.7 — Chạy lại Dev20 V3/V5a với checker Gemma (2026-11-09)

Ngày: 09/11/2026. Commit của lượt chạy: e31d34c65a5b5c93c8056c99770688f59d2f20b9. Checker: `google/gemma-4-31B-it-turbo` (DeepInfra, family google) với ground prompt version 3 (P3). Quyết định chủ dự án 2026-11-09; bằng chứng chọn model nằm ở `eval/runs/checker-screen-2026-11-09.md`.

Bằng chứng ngày 2026-11-08 (gpt-5.4-nano, ground prompt v2) **đã bị thay thế** bởi lượt chạy này nhưng được giữ nguyên để đối chiếu, không xóa.

## Kết luận

**Cổng chưa đạt, và nguyên nhân không nằm ở checker.** Lượt chạy chỉ hoàn tất 33/40 request hợp lệ. Từ request 34 trở đi, DeepInfra trả lỗi 402 ("need positive balance") ở bước embedding, nên 7 request (cả V3 lẫn V5a) kết thúc bằng lỗi `internal` trước khi truy xuất. Tài khoản DeepInfra cần nạp tiền rồi chạy lại phần còn thiếu. Tôi không sửa timeout, không đổi model.

| Điều kiện cổng | Kết quả |
|---|---|
| 40/40 stream hợp lệ | **Không đạt**: 33/40 kết thúc `final`; 7 lỗi `internal` do 402 ở embedding (request 34-40) |
| 0 `grounding_unavailable` | Đạt trên phần đã chạy: 17 lượt gọi checker, 0 lỗi HTTP, 0 lỗi parse. Chưa kiểm chứng trên 4 cặp còn thiếu |
| p95 checker < 10 s trên prompt thật | Đạt: p95 8,12 s, max 9,13 s (16 lượt gọi live) |

Trạng thái story 3-7 giữ nguyên ở **review**. Chỉ 16/20 cặp V3/V5a hoàn chỉnh; 4 cặp thiếu là civ-ev-013 (V3 hoàn tất nhưng degraded, V5a lỗi), e1-003, civ-conv02#3 và w1-un-os-06. File `grounding-live-telemetry-2026-11-09.json` có `complete: true` chỉ nghĩa là runner đã duyệt hết danh sách, không nghĩa là 40/40 hợp lệ.

## Kết quả

- 56 claim của V5a (16 request): 53 grounded, 3 unsupported, 0 contradicted. Không có lỗi parse, không có `grounding_unavailable`.
- `answer_status` V5a: 14 fully, 2 partial; V3 trên 16 cặp tương ứng cũng 14 fully, 2 partial.
- Đối chiếu V5a với V3 (artifact `v5a-v3-diff-2026-11-09.json`): 6 cặp matched, 10 cặp draft_nondeterminism (hai lượt sinh độc lập cho draft khác nhau, như quyết định 2A), 4 cặp request_failure.
- Smoke tổng hợp (3 claim kiểm soát): đúng cả ba nhãn (grounded, contradicted, unsupported), 4,14 s. Smoke HTTP: stream hợp lệ.

## Độ chính xác (đánh giá tạm thời, hỗ trợ bằng AI)

Chưa có nhãn chuẩn mới. Mọi phân loại dưới đây do AI đối chiếu với nguyên văn bằng chứng trong prompt gửi checker; chưa phải nhãn độc lập của người duyệt, và không dùng để tính accuracy/precision/recall. Gemma chỉ cho 3 claim unsupported nên mẫu rất nhỏ.

| Claim | Gemma | Đánh giá tạm thời | Ghi chú |
|---|---|---|---|
| civ-cmp-009/c2 | unsupported | Chưa chốt | Câu đầu khoản 5 Điều 630 nguyên văn, bỏ câu sau về thời hạn 05 ngày công chứng. Phù hợp quy tắc chặt; cùng câu hỏi mở với lượt 2026-11-08. Claim c6 ghép đủ hai câu được grounded |
| civ-cmp-009/c3 | unsupported | Có dấu hiệu bị loại nhầm | Câu sau khoản 5 Điều 630 nguyên văn, có nhắc "di chúc miệng" ngay trong câu; độ tin cậy vừa |
| civ-cmp-009/c5 | unsupported | Phù hợp bằng chứng | Claim thêm "chỉ ... mới", mạnh hơn khoản 1 Điều 629 ("thì có thể lập di chúc miệng") |

Tổng: 1 phù hợp, 1 có dấu hiệu bị loại nhầm, 1 chưa chốt.

Mẫu 12 claim grounded, xếp hạng theo sha256 của `<id câu>/<claim_id>`, lấy 6 answer và 6 exception đầu: 12/12 phù hợp, 0 claim bỏ sót điều kiện hay ngoại lệ (11 nội dung riêng biệt vì v2-par-028/c5 và c6 trùng nhau). Danh sách nằm trong `grounding-live-summary-2026-11-09.json`.

Các hàng đã gắn cờ ở lượt 2026-11-08:

- civ-ev-010/c6 (rủi ro đã biết của Gemma): lần này được grounded, không bị đảo thành unsupported. Chỉ một mẫu, chưa chứng minh rủi ro đã hết.
- e1-001, e1-002, v2-par-029, alqac_0120: có mặt nhưng draft mới có claim khác, nên không so được từng claim; tất cả claim của các câu này đều grounded (e1-001/c4 lần này trích Điều 297 khoản 2; e1-002/c5 không được sinh ra).
- civ-ev-013 (c1, c5), w1-un-os-06: không đo được vì lỗi 402.

Giới hạn: draft thay đổi giữa hai lượt sinh nên số claim và nội dung không tương đương lượt trước; 4/20 câu chưa có V5a; không có claim bị contradicted trong mẫu tự nhiên.

## Độ trễ

Độ trễ từng lượt gọi checker đo bằng wrapper trong tiến trình backend (HTTP tới DeepInfra, không gồm xử lý pipeline). 16 lượt gọi live, thêm 1 lượt của smoke HTTP.

| Chỉ số | Giá trị |
|---|---|
| p50 / p95 / max (16 lượt live) | 4,21 s / 8,12 s / 9,13 s |
| gồm cả smoke (17 lượt) | 4,13 s / 8,05 s / 9,13 s |

Theo số claim mỗi lượt gọi (số lượt, median, max):

| Claim/lượt | Số lượt | Median | Max |
|---:|---:|---:|---:|
| 2 | 5 | 2,95 s | 3,85 s |
| 3 | 6 | 4,00 s | 4,75 s |
| 4 | 3 | 4,40 s | 4,83 s |
| 6 | 2 | 7,77 s | 7,78 s |
| 8 | 1 | 9,13 s | 9,13 s |

Độ trễ tăng gần tuyến tính theo số claim (đầu ra dài hơn). Không có lượt nào có 11 claim nên chưa gặp lại mức 16 s từng thấy trong lượt sàng lọc; với call 8 claim đã gần 9 s, nên nếu có câu 10-11 claim thì p95 < 10 s có thể bị vượt.

End-to-end (ms, từ `timings_ms.total`):

| Rung | n | p50 | p95 |
|---|---:|---:|---:|
| V3 (mọi request hoàn tất) | 17 | 24.163 | 34.932 |
| V3 (16 cặp tương ứng) | 16 | 24.061 | 35.052 |
| V5a | 16 | 29.925 | 40.958 |

Chênh V5a - V3 theo p50 là khoảng 5,8 s, khớp với giai đoạn ground (p50 4,2 s, p95 8,1 s) cộng dao động. Con số tuyệt đối **không so sánh được** với 2026-11-08 (V3 p50 11,1 s, V5a 13,6 s): ở lượt này embedding có median 12,6 s (V3) so với 0,95 s hôm trước, và rerank median 5,3 s so với 3,2 s. Đây là trễ của dịch vụ DeepInfra lúc chạy, xuất hiện cả ở V3 vốn không gọi checker, và lượt chạy rơi vào cửa sổ giờ cao điểm của DeepSeek (khởi động khoảng 06:30 UTC thứ Hai). Ngay trước khi lỗi 402 xuất hiện, trễ embedding cũng đã tăng bất thường.

### Chi phí mỗi request V5a

- Checker Gemma: khoảng 0,000303 USD (39.299 token vào, 3.878 token ra trên 16 request; giá 0,09/0,34 USD mỗi 1M trong `eval/prices.yaml`).
- Split + generate (DeepSeek, chưa tính cache): khoảng 0,0022 USD theo giá cao điểm hoặc 0,0011 USD theo giá ngoài cao điểm.
- Embedding và rerank chưa được đo trong `usage.tokens`.

## So sánh với checker cũ (gpt-5.4-nano, 2026-11-08)

| Chỉ số | gpt-5.4-nano, ground v2 (2026-11-08) | Gemma, ground v3 (2026-11-09) |
|---|---|---|
| Request hợp lệ | 40/40 | 33/40 (7 lỗi 402 ở embedding, ngoài checker) |
| Claim V5a | 96 (20 request) | 56 (16 request) |
| Phân bố verdict | 89 grounded / 7 unsupported / 0 contradicted (92,7% / 7,3%) | 53 grounded / 3 unsupported / 0 contradicted (94,6% / 5,4%) |
| Unsupported đánh giá nhầm (AI, tạm thời) | 2 trên 7, 1 chưa chốt | 1 trên 3, 1 chưa chốt |
| Mẫu 12 grounded | 11 phù hợp, 1 chưa chốt | 12 phù hợp |
| Checker p50 / p95 / max | 2,06 / 3,47 / 4,63 s (`ground_ms`) | 4,21 / 8,12 / 9,13 s |
| Checker/request | khoảng 0,00072 USD | khoảng 0,00030 USD |
| V5a end-to-end p50 / p95 | 13,6 / 22,3 s | 29,9 / 41,0 s (bị embedding chậm chi phối, xem trên) |

Nhận xét: phân bố verdict gần nhau nhưng hai lượt có draft khác nhau và mẫu của Gemma nhỏ hơn, nên không rút ra được kết luận về độ chính xác. Gemma rẻ hơn khoảng 2,4 lần cho mỗi request nhưng chậm hơn khoảng 2 lần so với nano ở bước ground; vẫn nằm dưới ngưỡng 10 s với call tối đa 8 claim.

## Việc còn lại

1. Nạp tiền tài khoản DeepInfra (embedding, reranker và checker đều dùng).
2. Chạy lại phần thiếu (4 cặp: civ-ev-013, e1-003, civ-conv02#3, w1-un-os-06) hoặc toàn bộ Dev20 để có 40/40, rồi mới xét đóng 3.7. Runner hiện ghi vào các đường dẫn có hậu tố ngày và từ chối ghi đè, nên lượt chạy lại cần tên file mới.
3. Chủ dự án quyết định có chấp nhận cổng với 16/20 cặp hay không. Tôi không tự hạ cổng.

## Cách thực hiện và giới hạn

- Bằng chứng riêng (prompt gửi checker, phản hồi thô, packet duyệt, mốc thời gian) nằm trong `work/data/live37/*-2026-11-09-gemma.*`, bị gitignore, không đưa vào commit vì chứa văn bản câu hỏi ALQAC. Báo cáo này chỉ có ID và số liệu tổng hợp; không có nội dung ALQAC.
- Độ trễ từng lượt gọi lấy từ wrapper bao quanh adapter checker, ghép với request theo mốc thời gian (các request chạy tuần tự).
- Lượt chạy không sửa timeout, prompt hay model; ngoài ra `eval/tools/prices.py` được cập nhật để tính chi phí checker theo giá Gemma thay vì Qwen3-235B.
- `eval/tests/test_prices.py::test_no_price_literals_outside_price_file` đang đỏ từ trước lượt này vì `eval/runs/checker-validation-2026-11-09.json` chứa ký tự "$"; chưa sửa vì không thuộc phạm vi.

## Quyết định đóng story (chủ dự án, 2026-11-09)

- Story 3.7 được đóng (`done`). Bốn tiêu chí nghiệm thu trong spec 3.7 đều là kiểm thử offline; các bộ test chạy theo lệnh CI đều đạt trên commit đóng story: api 1741 passed / 383 skipped, eval 262 passed, root 127 passed, work/tools 180 passed. Spec ghi rõ lượt diff Dev20 chạy thật là bằng chứng do chủ dự án chạy sau, không phải điều kiện nghiệm thu.
- 33/40 request đã chạy với checker Gemma được giữ làm bằng chứng; không chạy lại toàn bộ Dev20. Sau khi nạp tiền DeepInfra, chỉ chạy bổ sung 4 cặp còn thiếu (civ-ev-013, e1-003, civ-conv02#3, w1-un-os-06) vào file có tên mới. Mục "Việc còn lại" ở trên được thay bằng quyết định này.
- Lỗi `test_no_price_literals_outside_price_file` nêu ở trên đã được sửa ở commit c168a08.
