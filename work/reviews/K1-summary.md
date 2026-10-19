# K1 - Tách `key_facts` cho câu ALQAC free_text Dân sự - Gia đình

Ngày: 2026-10-19. Phạm vi: `questions/eval_v2/master.json` (không sửa trực tiếp). Đầu ra: `questions/v3_work/final/master_patch_v3d.json`. Nội bộ, không công bố.

## 1. Kết quả

- 215 item mục tiêu: `source` bắt đầu bằng `alqac`, `answer_type = free_text`, domain `dan_su` hoặc `hon_nhan_gia_dinh`.
  - Dev: 69 item; Test: 146 item.
  - Nguồn luật trong `evidence`: BLDS 2015 (`91/2015/QH13`) 209 item; Luật HNGĐ 2014 (`52/2014/QH13`) 6 item.
- 214 item đã có `key_facts` trong patch; 1 item không tách được (`alqac_0541`, Dev) - xem mục 4.
- Phân bố trong patch: 68 item Dev và 146 item Test (Test đủ 146/146).
- Không có item nào trong 215 mục tiêu đã có `key_facts` từ trước, nên không có item nào bị bỏ qua vì lý do này.
- Mỗi item có 3-6 gạch đầu dòng: 132 item 3 bullet, 68 item 4 bullet, 9 item 5 bullet, 5 item 6 bullet. Không có bullet trùng trong cùng một item.
- Mỗi mục trong patch có dạng:
  ```json
  {"<id>": {"set": {"key_facts": ["...", "...", "..."]},
            "reason": "K1: tách key_facts cho chấm SM-12 (nội bộ)", "source": "K1"}}
  ```

## 2. Định nghĩa SM-12 đã dựa vào

- PRD `prd-RAG-2026-10-14/prd.md`, mục SM-12 (dòng 763): "SM-12 Claim recall (completeness): the share of gold-answer facts retained in the displayed answer. It is reported before V5b (on the V5a drafts) and after, so the effect of deletion is visible."
- Addendum §E2 (dòng 275), công thức: "gold `key_facts` covered by displayed Claims / gold `key_facts` of answerable parts, at V5a (drafts) and at V5b | scripted match".
- PRD FR-36 (dòng 551): "the gold answer is verbatim law text, so key facts are split by hand or agent for the whole Dev side and for the Test items used in SM-12, and kept internal (ALQAC is never republished, FR-30). Until then SM-12 and key-fact correctness are reported on self-written items only."
- `questions/README_eval_v2.md` dòng 248 (trạng thái trước patch này): "ALQAC free-text `key_facts` (FR-36) are not split yet; SM-12 can only be reported on self-written items."

## 3. Cách tách

- Đọc câu hỏi, gold answer và `evidence` (file, `law_id`, `article_id`) của từng item.
- Trích điều luật tương ứng từ `data/fulltext_cache/` (heading `Điều <id>.` đến heading kế tiếp, bỏ marker trang), rồi đối chiếu từng bullet với nguyên văn trong kho. Không dùng kiến thức ngoài kho.
- Mỗi bullet là một điểm pháp lý ngắn, giữ cụm từ và con số của luật (thuận lợi cho scripted match: chuẩn hóa NFC, số, thời hạn, thuật ngữ), kèm căn cứ điều/khoản/điểm.
- Không chép hoặc diễn đạt lại câu hỏi ALQAC; không viết câu trả lời hoàn chỉnh.
- Điều chỉ có một câu: tách thành các thành phần của câu hoặc dẫn thêm khoản liên quan đã kiểm chứng trong cùng điều/cùng văn bản, vẫn trong giới hạn 3-6 bullet.
- Nhiều item hỏi biến thể trên cùng một điều: mỗi item có bộ bullet riêng, xoay theo chủ ngữ của câu hỏi (ví dụ Điều 106, 108, 110).

## 4. Item không tách được

- `alqac_0541` (Dev): gold answer "1 năm" mâu thuẫn với Điều 232 khoản 1 BLDS 2015 trong kho (thời hạn là "01 tháng" kể từ ngày thông báo công khai). Không đủ căn cứ để tách `key_facts` đúng, nên không tạo bullet và loại khỏi patch; đã ghi vào `questions/v3_work/final/_k1_skipped.json`. Đề nghị điều phối viên/người chấm xem lại gold của item này trước khi dùng cho SM-12.

## 5. Giả định

- Toàn bộ 215 item ALQAC free_text Dân sự - Gia đình được coi là answerable (master.json không có trường `answerability` cho các item ALQAC, và không có nhãn unanswerable đi kèm).
- README không nêu subset Test cụ thể cho SM-12. Vì Test chạy một lần (FR-29, FR-38) và mẫu số SM-12 là `key_facts` của các phần answerable, K1 tách cho toàn bộ 146 item Test của lát cắt này; điều phối viên có thể lọc subset khi tính SM-12 nếu chốt danh sách khác.
- Gold answer được coi là chuẩn để tách; trường hợp gold lệch luật trong kho thì không tách (mục 4) thay vì suy diễn.
- Bullet giữ sát nguyên văn để scripted match dễ khớp; một số bullet tổng hợp ngắn chỉ khi thông tin suy trực tiếp từ chính các khoản đã trích (không thêm nội dung ngoài luật).
- `key_facts` của Test chỉ dùng để chấm, không dùng để tinh chỉnh prompt/threshold; Dev dùng cho tuning theo FR-38.
- Không sửa `master.json`, `dev`/`test`/`manifest`/PRD; patch do điều phối viên áp.

## 6. File liên quan

- `F:\RAG\work\questions\v3_work\final\master_patch_v3d.json` - patch 214 mục.
- `F:\RAG\work\questions\v3_work\final\_k1_patch_work.json` - bản làm việc 214 mục.
- `F:\RAG\work\questions\v3_work\final\_k1_skipped.json` - item không tách được.
- `F:\RAG\work\questions\v3_work\final\_k1_items.json` - danh sách 215 item mục tiêu.
- `F:\RAG\work\questions\v3_work\final\_k1_batch01.json` ... `_k1_batch21.json` - các batch đã lưu.

## 7. Kiểm tra cuối

- Đối chiếu tập ID: 215 mục tiêu = 214 trong patch + 1 skipped; không thiếu, không thừa, không có ID lạ.
- Mọi mục patch đúng 3 khóa `set`/`reason`/`source`; `source = "K1"`; `key_facts` là list 3-6 chuỗi, không trùng lặp.
- Tất cả bullet đã đối chiếu với văn bản điều luật trong `data/fulltext_cache/`; không có bullet nào viết từ trí nhớ.
