# B1 - Dọn ghi chú/tag lỗi thời sau khi 6 PDF scan được thay bằng bản có chữ

Ngày: 2026-10-19. Phạm vi: `questions/eval_v2/master.json` (không sửa trực tiếp). Đầu ra: `questions/v3_work/final/master_patch_v3c.json`.

## 1. Kết quả

- 62 item có câu cảnh báo cũ trong `notes`.
- 2 item có tag `image_only_pdf_unsearched` (`v2-un-005`, `v2-un-007`).
- 6 item có `review_log.verifier` còn lý do "image-only".
- Patch gồm 66 mục: 62 mục đổi `notes`, 2 mục gỡ tag (nằm trong 62 mục trên), 6 mục cập nhật `review_log` (2 mục trùng với mục đổi notes, 4 mục riêng).
- Không đổi `question_type`, `answer`, `answer_type`, `evidence`, `parts` của bất kỳ item nào.
- Validate: `python tools/schema.py` trên bản merged báo `1550 questions, 0 errors`; kiểm tra trong bộ nhớ cũng cho baseline 0 lỗi, merged 0 lỗi, 0 lỗi mới.

## 2. Danh sách item có ghi chú cũ

### 2.1. Câu cảnh báo cũ (nguyên văn, xuất hiện trong cả 62 item)

```text
Lưu ý: 6/47 PDF không có lớp văn bản nên không tìm kiếm được (guid_53 ND 53/2022, guid_105 ND 105/2021, guid_75 TT 75/2022, guid_326 NQ 326/2016, dist_28, dist_74); chủ đề của câu hỏi nằm ngoài phạm vi các văn bản này.
```

Trong 62 item, câu này đứng sau đoạn quét từ khóa cũ (quét trên 47 PDF). Đoạn quét cũ được giữ nguyên làm lịch sử; patch chỉ thay đúng câu cảnh báo bằng ghi chú v3c.

Hai item có thêm hậu tố sau câu cảnh báo, được giữ nguyên:
- `v2-un-020`: `| [Verifier 2026-10-17] Liền kề nhưng không phải mức phạt hành chính: Luật HNGĐ Đ5.2.c ...`
- `v2-un-030`: `| [Verifier 2026-10-17] Question narrowed to administrative fines: BLHS Đ200.1.c ...`

### 2.2. 26 item `partial`

`v2-par-001`, `v2-par-002`, `v2-par-003`, `v2-par-004`, `v2-par-005`, `v2-par-006`, `v2-par-007`, `v2-par-012`, `v2-par-013`, `v2-par-014`, `v2-par-015`, `v2-par-016`, `v2-par-017`, `v2-par-018`, `v2-par-019`, `v2-par-020`, `v2-par-021`, `v2-par-022`, `v2-par-023`, `v2-par-024`, `v2-par-025`, `v2-par-026`, `v2-par-027`, `v2-par-028`, `v2-par-029`, `v2-par-030`.

### 2.3. 36 item `unanswerable`

`v2-un-001`, `v2-un-002`, `v2-un-003`, `v2-un-004`, `v2-un-005`, `v2-un-007`, `v2-un-008`, `v2-un-009`, `v2-un-010`, `v2-un-011`, `v2-un-012`, `v2-un-013`, `v2-un-014`, `v2-un-015`, `v2-un-016`, `v2-un-017`, `v2-un-018`, `v2-un-020`, `v2-un-022`, `v2-un-023`, `v2-un-024`, `v2-un-025`, `v2-un-026`, `v2-un-027`, `v2-un-028`, `v2-un-029`, `v2-un-030`, `v2-un-031`, `v2-un-032`, `v2-un-033`, `v2-un-034`, `v2-un-035`, `v2-un-037`, `v2-un-038`, `v2-un-039`, `v2-un-040`.

### 2.4. Tag cũ

| id | tag cũ | xử lý |
|---|---|---|
| `v2-un-005` | `["image_only_pdf_unsearched"]` | đặt `tags: []` |
| `v2-un-007` | `["image_only_pdf_unsearched"]` | đặt `tags: []` |

### 2.5. `review_log.verifier` còn lý do "image-only"

| id | verifier cũ (trích nguyên văn) | xử lý |
|---|---|---|
| `v2-par-008` | `Date 2026-03-01 accepted (inside Luật ANM 2018 window). needs_human: gap claim cannot be proven inside image-only ND 53/2022.` | bỏ mệnh đề `needs_human: ...`; thêm kết quả kiểm lại bản có chữ NĐ 53/2022 |
| `v2-par-009` | `Date 2026-03-01 accepted (under 116/2025 Đ16.2 the gap would be partly answered). needs_human: image-only ND 53/2022 unsearched.` | bỏ mệnh đề `needs_human: ...`; thêm kết quả kiểm lại |
| `v2-par-010` | `R1 confirmed ... needs_human: gap about administrative fine rests on image-only ND 105/2021 being irrelevant.` | bỏ mệnh đề `needs_human: ...`; thêm kết quả kiểm lại |
| `v2-un-005` | `Absence not provable inside image-only ND 53/2022 (and dist_28); label likely right.` | thay toàn bộ bằng kết quả kiểm lại |
| `v2-un-006` | `Absence not provable inside image-only ND 105/2021 / dist_28; label likely right.` | thay toàn bộ bằng kết quả kiểm lại |
| `v2-un-007` | `Absence not provable inside image-only ND 105/2021; label likely right.` | thay toàn bộ bằng kết quả kiểm lại |

Các trường khác trong `review_log` (`reviewer`, `counter_reviewer`) được giữ nguyên. Câu `[B1 2026-10-19] ...` được thêm vào `verifier`; không còn chuỗi `image-only` trong `review_log` sau patch.

## 3. Kết luận 2 câu đặc biệt

### 3.1. `v2-un-005` - vẫn KHÔNG trả lời được

Câu hỏi: "Số điện thoại đường dây nóng nào để báo cáo sự cố tấn công mạng vào hệ thống thông tin của doanh nghiệp?"

Căn cứ kiểm lại trên bản có chữ:
- NĐ 53/2022: `duong day nong` 0 hit, `hotline` 0 hit.
- `so dien thoai` 5 hit: 1 hit ở Điều 26 (quy định lưu trữ dữ liệu), 4 hit trong biểu mẫu. Không hit nào là số hotline.
- Điều 17 khoản 1 điểm a NĐ 53/2022 chỉ quy định: "Lực lượng chuyên trách bảo vệ an ninh mạng thông báo bằng văn bản ... Trường hợp khẩn cấp, thông báo bằng điện thoại hoặc các hình thức khác trước khi thông báo bằng văn bản;" - không nêu số điện thoại.
- Các văn bản còn lại trong kho (gồm Luật An ninh mạng 2018 và bản 2025 distractor) cũng không có số hotline.

Kết luận: câu vẫn `unanswerable`; không thay `question_type`/`answer`. Đã gỡ tag cũ, cập nhật notes và review_log.

### 3.2. `v2-un-007` - vẫn KHÔNG trả lời được

Câu hỏi: "Chi phí cho một lần xét nghiệm ma túy tại cơ sở y tế là bao nhiêu tiền?"

Căn cứ kiểm lại trên bản có chữ:
- NĐ 105/2021 Điều 39 khoản 1 chỉ liệt kê các thành phần kinh phí: chi phí công cụ xét nghiệm; chi phí đưa người bị xét nghiệm tới nơi thực hiện; chi phí đề nghị cơ quan chuyên môn thực hiện (nếu có). Không nêu mức tiền cụ thể.
- Điều 38 NĐ 105/2021 quy định địa điểm/căn cứ xét nghiệm, không quy định giá.
- NĐ 28/2026 là danh mục chất ma túy, không có giá/chi phí.
- NQ 326/2016 chỉ quy định án phí, lệ phí tòa án, không quy định chi phí xét nghiệm ma túy.

Kết luận: câu vẫn `unanswerable`; không thay `question_type`/`answer`. Đã gỡ tag cũ, cập nhật notes và review_log.

### 3.3. Kết luận chung cho cả 62 item

Không có item nào trong 62 item trở nên trả lời được nhờ 6 văn bản đã có bản chữ. Các kiểm tra theo chủ đề:

- TT 75/2022 chỉ quy định lệ phí đăng ký cư trú; không có mức phạt, không quy định đăng ký xe, thủ tục cấp hộ chiếu hay thời hạn đổi thẻ căn cước. Liên quan: `v2-par-005`, `v2-par-006`, `v2-par-007`, `v2-un-004`, `v2-un-034`.
- NQ 326/2016 có lệ phí tòa án cho yêu cầu liên quan đến trọng tài (Điều 39) và lệ phí công nhận/cho thi hành phán quyết trọng tài nước ngoài (Điều 38), nhưng không phải biểu phí VIAC và không quy định điều kiện công nhận theo Công ước New York. Liên quan: `v2-par-020`, `v2-par-021`.
- NĐ 28/2026 chỉ là danh mục chất ma túy; NĐ 74/2024 chỉ là mức lương tối thiểu. Không có item nào trong 62 item được trả lời bởi hai văn bản này.
- Các item về ma túy `v2-par-008`, `v2-par-009`, `v2-par-010`, `v2-un-006` đã được R3 kiểm tra trước đó; kết luận không đổi, chỉ cập nhật review_log.

Đã đối chiếu tự động các từ khóa trong ghi chú cũ của 62 item với 6 văn bản mới. Các hit tìm thấy chỉ là nhắc ngữ cảnh, không có quy định trả lời điểm hỏi. Ví dụ: NQ 326/2016 nhắc "bảo hiểm xã hội", "hôn nhân", "Ngân hàng Chính sách xã hội" trong quy định miễn/giảm án phí; TT 75/2022 nhắc "thuế" trong căn cứ pháp lý; NĐ 74/2024 nhắc "Luật Doanh nghiệp" trong phạm vi điều chỉnh; NĐ 105/2021 nhắc "hôn nhân và gia đình" trong biểu mẫu.

## 4. Nội dung patch

File: `F:\RAG\work\questions\v3_work\final\master_patch_v3c.json`

Định dạng mỗi mục:

```json
{
  "<id>": {
    "set": { "notes": "...", "tags": [], "review_log": {} },
    "reason": "...",
    "source": "B1"
  }
}
```

Chi tiết:
- 62 mục đổi `notes`: 53 mục dùng câu ghi chú chung; 9 mục dùng ghi chú riêng (`v2-par-005`, `v2-par-006`, `v2-par-007`, `v2-par-020`, `v2-par-021`, `v2-un-004`, `v2-un-005`, `v2-un-007`, `v2-un-034`).
- 2 mục set `tags: []`: `v2-un-005`, `v2-un-007`.
- 6 mục set `review_log`: `v2-par-008`, `v2-par-009`, `v2-par-010`, `v2-un-005`, `v2-un-006`, `v2-un-007`.
- 4 mục chỉ có `review_log` (không đổi notes): `v2-par-008`, `v2-par-009`, `v2-par-010`, `v2-un-006`.
- Mọi mục đều có `"source": "B1"`.
- Patch không chứa thay đổi cho `question`, `answer`, `answer_type`, `question_type`, `evidence`, `parts`, `key_facts`.

Câu ghi chú chung:

```text
Ghi chú v3c (2026-10-19): kho hiện có 49/49 văn bản có text layer; 6 PDF từng không có lớp văn bản (guid_53 NĐ 53/2022, guid_105 NĐ 105/2021, guid_75 TT 75/2022, guid_326 NQ 326/2016, dist_28 NĐ 28/2026, dist_74 NĐ 74/2024) nay đã có bản chữ. Đã rà lại từ khóa chủ đề trong 6 văn bản này (bỏ dấu, không phân biệt hoa/thường), không có hit nào trả lời điểm hỏi.
```

## 5. Kiểm tra và xác nhận

- Đếm trước khi sinh patch: 62 notes, 2 tag, 6 review_log; khớp với danh sách trên.
- Sau khi áp patch: không còn câu `6/47 PDF không có lớp văn bản...` trong `notes`; không còn tag `image_only_pdf_unsearched`; không còn chuỗi `image-only` trong `review_log`.
- `question_type`/`answer`/`answer_type` của mọi item trong patch không đổi (đã assert).
- `python tools/schema.py questions/v3_work/final/_tmp_master_v3c_merged.json` -> `1550 questions, 0 errors`.
- Kiểm tra trong bộ nhớ: baseline 0 lỗi, merged 0 lỗi, 0 lỗi mới.

## 6. Điểm cần điều phối viên/người dùng quyết định

1. `review_status` của 6 item `v2-par-008`, `v2-par-009`, `v2-par-010`, `v2-un-005`, `v2-un-006`, `v2-un-007` vẫn là `needs_human`. Lý do chặn cũ (PDF không có lớp văn bản) nay đã được xử lý và nhãn kết luận vẫn đúng, nhưng việc chuyển sang `ai_verified`/`human_verified` là quyết định của người review; patch không tự đổi.
2. `questions/README_eval_v2.md` mục "Still pending" số 2 còn ghi 6 needs_human item phụ thuộc 6 PDF không có text layer. Nay đã kiểm xong; đề nghị điều phối viên cập nhật README (B1 không được ghi ra ngoài `v3_work/final/` và `reviews/`).
3. Đoạn quét cũ trong notes vẫn mở đầu bằng "Tìm trên toàn bộ 47 PDF". Đây là ghi chép lịch sử của lần quét trước; câu v3c mới ghi trạng thái 49/49 văn bản có text layer và việc rà lại 6 văn bản mới. Nếu muốn chuẩn hóa toàn bộ về con số hiện tại, nên làm một lượt riêng.
4. Hai tag `ocr_noisy` ở `v2-cov-017`, `v2-cov-018` thuộc NĐ 131/2022 (bản scan OCR nhiễu, không nằm trong 6 PDF đã thay), vẫn đúng; không sửa.
5. Các `absence_check.scan_note` ở 27 item `w1-un-*` đã ghi "quét lại toàn bộ 49 file fulltext_cache, kể cả 6 file nay đã có chữ" (do F1 cập nhật); nhất quán với ghi chú v3c, không cần sửa.
6. `v2-par-012` và `v2-un-008` có nhắc "bản scan OCR nhiễu nhưng vẫn tìm kiếm được" cho NĐ 131/2022; không thuộc 6 PDF đã thay, vẫn đúng; không sửa.
