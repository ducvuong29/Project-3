# Story 3.7 — Kết quả chạy checker thật

Ngày: 08/11/2026. Commit: ba49e5eb36a9a1f2049a7231bd781a49985b6086.

Chạy trên Dev20 đã được xác minh hash. Không dùng Test, không tinh chỉnh prompt/model và không sửa dữ liệu đóng băng.

## Kết quả vận hành

| Nội dung | Kết quả |
|---|---|
| Smoke checker thật, ví dụ tự viết có nhãn dự kiến | Đúng 3/3 nhánh grounded, contradicted, unsupported |
| Smoke HTTP V5a | Stream final hợp lệ, 2 claim grounded, không degraded |
| Dev20 chạy V3 và V5a | 40/40 HTTP 200 và stream final hợp lệ |
| Lỗi / degraded / parse failure sau hết retry | 0 / 0 / 0 |
| Claim V5a | 96: 89 grounded, 7 unsupported; 0 contradicted, 0 unchecked |
| Claim V3 | 100 unchecked; ground token bằng 0 |
| Citation V5a | 89; đều từ checker và thuộc các ID context đã cấp |
| So sánh draft theo cặp | 8 cặp giống; 12 cặp draft_nondeterminism; 69 claim khớp riêng lẻ |
| Thời gian ground p50 / p95 / lớn nhất | 2,063 / 3,474 / 4,633 giây |
| Tổng thời gian server V3 p50 / p95 | 11,053 / 20,983 giây |
| Tổng thời gian server V5a p50 / p95 | 13,124 / 22,316 giây |
| Dọn tiến trình | Backend tạm đã dừng |

89/96 là phân bố verdict, không phải độ chính xác. Hai lượt generator độc lập có thể sinh draft khác nhau. Số câu có trạng thái fully/partial lần lượt là 17/3 ở V3 và 15/5 ở V5a. Chế độ observe giữ cả claim unsupported; trạng thái fully không đồng nghĩa mọi claim đều grounded.

## Nhận xét về chất lượng

Lượt xem sơ bộ phát hiện các trường hợp có dấu hiệu loại nhầm và một trường hợp verdict thay đổi khi kiểm tra lại. Các lượt kiểm tra lại dùng draft/ID context đã lưu cùng chunk khôi phục từ kho hiện tại; chưa lưu nguyên văn payload lần đầu nên chưa chứng minh tính lặp hoàn toàn trên cùng byte đầu vào.

Bản đối chiếu tiếp theo đã xem đủ 7 claim unsupported và thêm 12 claim grounded. Kết quả, giới hạn và các hàng cần chủ dự án xác nhận nằm trong grounding-adjudication-2026-11-08.md. Đây là đánh giá hỗ trợ bằng AI, chưa phải nhãn chuẩn độc lập.

## Usage và chi phí

- Ground của V5a: 41.295 token đầu vào, 4.849 token đầu ra.
- Ước tính LLM cho 40 lượt theo cặp: 0,063858 USD, gồm checker 0,014320 USD.
- Gồm cả smoke và hai lượt kiểm tra lại: khoảng 0,067037 USD.

Đây là ước tính cận trên theo token đo được, giả định không được giảm giá nhờ cache và bảng prices.yaml trong repo; DeepSeek dùng giá off_peak ngày Chủ nhật. Không phải hóa đơn nhà cung cấp. Chưa gồm embedding, rerank và hạ tầng. SSE không cung cấp dự đoán support ID thô bị loại hoặc số retry thực tế.

## Bằng chứng và phạm vi

Các JSON cùng ngày gồm grounding-live-smoke, grounding-http-smoke, v5a-v3-diff, grounding-live-telemetry, grounding-live-replay và grounding-live-summary. Artifact công bố chỉ chứa ID và số đo; không có credential hoặc nội dung câu hỏi/claim/bằng chứng.

Backend tạm được chạy theo mẫu launcher của 3.6: credential chỉ được tiến trình cục bộ đọc qua parser đã kiểm tra; JWT mới được tạo trong bộ nhớ; backend dùng APP_ENV=prod và Git revision đầy đủ. Các request eval chọn V3/V5a; chưa chạy live V5b/prod. Backend đã dừng khi hoàn tất. Không commit hoặc push.
