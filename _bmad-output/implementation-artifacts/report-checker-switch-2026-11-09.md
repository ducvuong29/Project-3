# Báo cáo: đổi checker sang Qwen3-235B (2026-11-09)

## Đã làm và đã kiểm chứng
- Checker: `gpt-5.4-nano` (OpenAI) -> `Qwen/Qwen3-235B-A22B-Instruct-2507` (DeepInfra, họ `qwen`, khác họ DeepSeek). Quyết định của owner 2026-11-09.
- Adapter: `connect_deepinfra` trong `api/adapters/llm/openai_checker.py`, đăng ký trong `registry.py`.
- `models.yaml`: cả 4 role dùng `selection_id` `model-selection-2026-11-09`. Bản ghi: `eval/model-selection-2026-11-09.json`, `eval/runs/model-selection-2026-11-09.{json,md}`.
- Giá: `eval/prices.yaml` thêm Qwen3-235B; `eval/tools/prices.py` tính chi phí ground theo model mới.
- Test: `api/tests` + `eval/tests` 2003 passed / 383 skipped; `tests/` 126 passed; `export_openapi.py --check` OK.
- Smoke live DeepInfra (owner chạy): 1 passed, structured output parse đúng.
- Story 3.8: các task, review và test đã xong; `sprint-status.yaml` 3-8 chuyển `done`.

## Chưa làm, cần owner
1. **Chạy lại Dev20 V5a với checker mới** (story 3.7 vẫn `review`). Bằng chứng live cũ (89/96 grounded, 7 unsupported) do gpt-5.4-nano tạo ra, nên không còn khớp với cấu hình hiện tại. Cần `EVAL_JWT`, `EVAL_KEY`, key DeepSeek/DeepInfra/Supabase/Qdrant và backend `APP_ENV=prod`; runbook ở `eval/README.md` yêu cầu owner duyệt trước các lần chạy tốn tiền. Chi phí ước tính dưới $0,02, không dùng Test split. Bước tiếp: `eval/tools/diff_v5a_v3.py` rồi so verdict với `eval/runs/grounding-live-*-2026-11-08.json`, rồi đặt 3.7 `done`.
2. `.env.example` còn dòng `OPENAI_API_KEY` cho seed embedding (embedding đã dùng DeepInfra). Chưa sửa vì ngoài phạm vi.
3. `epic-3-context.md` còn sửa dở từ trước, chưa commit (doc planning cần owner duyệt).
