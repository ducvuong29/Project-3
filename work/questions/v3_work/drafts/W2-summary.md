# W2 summary (Dân sự - Hôn nhân gia đình: partial và exception)

Ngày: 2026-10-18. Mọi item có `question_date = 2025-06-01`, `source = self_written`, `author = claude-draft`, `review_status = pending`. Không có trường `split` (chưa chia).

## Đầu ra
- `W2_partial.json`: 28 câu (`w2-par-001` đến `w2-par-028`), subtype `answerable_plus_gap`, mỗi câu 2-4 part (>= 1 answerable, 1 gap).
- `W2_exception.json`: 25 câu (`w2-exc-001` đến `w2-exc-025`), có `exception_article`.
- Cả hai file qua `tools/schema.py --no-split`: 0 lỗi. Mọi `quote` được kiểm bằng script: xuất hiện nguyên văn (chỉ khác khoảng trắng) trong `fulltext_cache` và nằm trong khoảng trang của Điều theo `article_index`.
- Với part gap: `absence_check` (từ khóa, số hit từng file, kết luận) ghi trong `notes` vì schema không có trường riêng. Tìm trên toàn bộ 49 file fulltext, bỏ dấu, khớp theo ranh giới từ.

## Phân bố
- Partial theo chủ đề: hủy kết hôn trái pháp luật, mang thai hộ, xác định cha cho người đã chết, cấp dưỡng (anh chị em, ông bà), nợ chung/riêng vợ chồng, hòa giải ly hôn, nợ của người chết và thứ tự thanh toán, quản lý di sản, thay thế di chúc, vay trả trước hạn, thuê nhà, tặng cho có điều kiện, thế chấp, phạt vi phạm, nguồn nguy hiểm cao độ, giảm bồi thường, chiếm hữu ngay tình, giám hộ, hạn chế năng lực hành vi, quyền hình ảnh, chuyển đổi giới tính, con nuôi (2), hộ tịch (khai tử, đổi tên, nhận cha mẹ con), tài sản chung khi một bên chết.
- Exception: 10 câu HNGĐ 2014 (Điều 24, 26, 31, 36, 44, 56, 61, 62, 64, 76, 87), 11 câu BLDS 2015 (Điều 73, 125, 132, 155, 613, 621, 646, 650, 654, 655, 661), 1 câu Luật Nuôi con nuôi (Điều 14), 2 câu Luật Hộ tịch (Điều 6/9/18, Điều 11). Subtype `exception_same_article` khi quy tắc chung và ngoại lệ cùng Điều, `exception_other_article` khi khác Điều.

## Điểm chưa chắc chắn (cần reviewer)
1. **Án phí (w2-par-001, w2-par-028)**: Nghị quyết 326/2016 có trong kho nhưng PDF là bản scan, fulltext gần như trống, nên không trích được mức án phí và phần này được gán `answerable=false`. Nếu coi NQ 326 là nguồn hợp lệ thì hai part gap này không còn là "ngoài kho". Có thể thay bằng gap khác hoặc OCR trước.
2. **Văn bản "dist_"**: Luật Nuôi con nuôi 52/2010 và Luật Hộ tịch 60/2014 nằm ở nhóm `dist_` trong kho. Tôi coi cả hai còn hiệu lực tại 2025-06-01 (không kiểm tra lại nguồn chính thống). Reviewer cần xác nhận, đặc biệt các câu nêu thẩm quyền "UBND cấp xã/huyện" (w2-exc-024, w2-exc-025, w2-par-019, 023-027).
3. **w2-exc-005 (Điều 35 khoản 2 và Điều 36)**: Điều 36 không giới hạn loại giao dịch nên đáp án dùng ngôn ngữ "không đương nhiên vượt quyền" (confidence: medium).
4. **w2-exc-006 / 007 / 008** cùng dùng Điều 59 làm quy tắc chung (khác ngoại lệ 62, 64, 61). **w2-exc-017** dùng Điều 621; gần civ-cmp-011 nhưng khác khoản và tình huống. **w2-par-001** dùng Điều 12 như civ-cmp-005 nhưng hỏi quyền yêu cầu hủy (Điều 10). Nhiều Điều cũng nằm trong ALQAC hoặc civ-conv* (651, 585, 590, 56...) nhưng tình huống khác, không chép câu ALQAC.
5. **w2-par-019** có 4 part (3 answerable, 1 gap) vượt mức 2-3 ý; có thể bỏ p3.
6. Phần "Gap" dựa trên kiểm tra từ khóa; 6 file không có lớp văn bản (guid_53, guid_105, guid_75, guid_326, dist_28, dist_74) không tìm được. Gap về văn bản ngoài kho (Luật Đất đai, Luật Thuế, Luật Công chứng, BLTTDS, luật về trợ giúp xã hội, bảo hiểm) được chọn vì các luật đó không có trong kho.
7. Tìm "câu hỏi thật" trên mạng chỉ làm nhẹ (2 truy vấn thuvienphapluat); `inspiration_url` là trang hỏi đáp cùng chủ đề, không chép văn bản.

## File phụ (ngoài thư mục drafts)
Script sinh dữ liệu nằm ở thư mục scratchpad `.../scratchpad/w2/` (lib.py, common.py, exc1.py, exc2.py, par1.py, par2.py, par3.py); chạy lại `par3.py` và `exc2.py` sẽ sinh lại hai file JSON.
