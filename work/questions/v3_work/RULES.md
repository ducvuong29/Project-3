# Quy tắc chung cho mọi agent (v3, 2026-10-18)

Dự án: RAG pháp luật Việt Nam (đồ án tốt nghiệp HUST). Bộ câu hỏi đánh giá sắp **đóng băng**. Mọi thông tin bạn ghi ra phải đã được kiểm chứng; không chắc thì ghi `confidence: low` và lý do, không được đoán.

## Mốc thời gian (đã chốt)
- **Mốc chung của bộ đánh giá: `question_date = 2025-06-01`.** Câu thường đều mang ngày này.
- Ngày khác chỉ dùng khi đáp án phụ thuộc vào ngày (bẫy phiên bản), hoặc khi văn bản gold chỉ có hiệu lực ngoài mốc. Luôn ghi lý do vào `date_rationale`.
- Hiệu lực của văn bản tại ngày D: `effective_date <= D` và (`expiry_date` trống hoặc `expiry_date >= D`). `expiry_date` = ngày cuối cùng còn hiệu lực.

## Nguồn
- Ưu tiên nguồn chính thống: vbpl.vn, congbao.chinhphu.vn, chinhphu.vn / datafiles.chinhphu.vn, quochoi.vn, thư viện văn bản của các bộ.
- thuvienphapluat.vn, luatvietnam.vn, báo pháp luật chỉ là nguồn phụ. Một sự kiện chỉ có nguồn phụ thì ghi `source_kind: unofficial`.
- Mỗi sự kiện về ngày hiệu lực / sửa đổi / thay thế: ghi URL và câu trích nguyên văn ("Luật này có hiệu lực thi hành từ ngày ...", "... hết hiệu lực kể từ ngày ...").
- Nội dung Điều luật: **luôn đối chiếu với text trong kho**. Text kho ở `F:\RAG\work\data\fulltext_cache\<file>.txt`, mục lục Điều ở `F:\RAG\work\data\article_index\<file>.json`, PDF ở `F:\RAG\work\raw\pdfs\`. Không lấy nội dung Điều từ trí nhớ.

## Câu hỏi
- **Tuyệt đối không chép lại hay diễn đạt lại câu hỏi ALQAC** (các item có `source` bắt đầu bằng `alqac`). Được đọc để học độ khó và văn phong, nhưng không được tạo câu gần giống.
- Không bao giờ viết "luật không quy định". Câu từ chối dùng: "Không tìm thấy quy định trong các văn bản đã tra cứu".
- Không được dễ. Câu hỏi phải giống người dùng thật: có tình huống, có chi tiết gây nhiễu, cần ghép điều kiện, mốc thời gian, con số, ngoại lệ. Học từ cách người dân hỏi trên các mục hỏi đáp pháp luật (thuvienphapluat hỏi đáp, luatvietnam, báo Pháp luật, cổng hỏi đáp của toà án / Bộ Tư pháp). Chỉ lấy ý tưởng tình huống, không chép văn bản của họ.
- Định dạng item: theo `F:\RAG\work\tools\schema.py` và các ví dụ trong `F:\RAG\work\questions\eval_v2\master.json` (cùng `question_type` / `subtype`). Bắt buộc có `evidence` gồm (`file`, `law_id`, `article_id`, `clause` nếu có, `start_page`, `end_page`, `quote`), trong đó `quote` phải **xuất hiện nguyên văn** trong fulltext cache (có thể khác khoảng trắng). Ngoài ra có `key_facts`, `question_date`, `date_rationale`, `source: "self_written"`, `author: "claude-draft"`, `created: "2026-10-18"`, `review_status: "pending"`.
- Trước khi nộp, kiểm tra trùng: không trùng hay gần trùng (về tình huống và Điều gold) với item đã có trong `master.json`.

## Làm việc
- **Lưu dần từng phần** sau mỗi 5–10 item. Phiên có thể bị ngắt do giới hạn lượt dùng; file đã lưu phải dùng được ngay.
- Chỉ ghi vào thư mục được giao trong `F:\RAG\work\questions\v3_work\`. **Không sửa** `master.json`, `dev.json`, `test.json`, `manifest.csv` hay tài liệu PRD/architecture.
- Console Windows: chạy Python với `PYTHONIOENCODING=utf-8`.
- Kết thúc bằng một file `*-summary.md` ngắn: đã làm gì, số lượng, các điểm chưa chắc chắn.
