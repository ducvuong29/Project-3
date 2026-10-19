# 06. Trạng thái bộ dữ liệu (10/10/2026)

## Kho PDF — `raw/pdfs/`, danh mục `corpus/manifest.csv`
- 45/46 văn bản đã tải (thiếu dist_44-2005-QH11 Luật Du lịch 2005: không có PDF chính thức).
- 2.547 trang. 39 file có lớp chữ, 6 file là bản scan: guid_53-2022, guid_105-2021, guid_75-2022, guid_326-2016, dist_74-2024, dist_28-2026.
- Chỉ mục "Điều → trang" trong `data/article_index/`. Số điều của 12 luật chính khớp với văn bản gốc (BLDS 689, BLLĐ 220, HNGĐ 133, Giáo dục 115, Du lịch 78, Viên chức 62, An ninh mạng 43, Cư trú 38, PCMT 55, Điện ảnh 50).

## Bộ câu hỏi PDF — `questions/pdf_set.json` (0 lỗi schema)
- 1.091 câu: dev 360, test 731.
- 1.064 câu ALQAC (chuyên gia gán nhãn, chỉ dùng 12 luật chính), mọi nhãn đã gắn file + trang.
- 27 câu tự soạn đã gắn trang (bảng, nối tiếp, so sánh, không trả lời được, Đúng/Sai, trắc nghiệm).
- Tạm giữ lại (`questions/on_hold.json`): sup-008, sup-021 (nguồn là bản scan, cần OCR), sup-023 (kho có NĐ 238/2025 về học phí nên có thể trả lời được).
- Đã loại 2 câu ALQAC trùng với bộ Zalo.

## Bộ text — `data/zalo_text/`
- queries.jsonl 3.196 câu; corpus_hard.jsonl 27.232 điều (2.232 có đáp án + 25.000 nhiễu).

## Còn lại
- OCR 6 file scan (hoặc giữ làm ca kiểm thử bản scan).
- Nhờ một người chấm chéo khoảng 30 câu.
