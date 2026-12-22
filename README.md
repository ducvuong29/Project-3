# Project-3: RAG hỏi đáp pháp luật tiếng Việt có nhãn tin cậy

Vietnamese legal RAG with reliability labels (HUST thesis, Project 3). Mỗi câu trả lời hiển thị các ý kèm Citation bấm được tới điều luật, nói rõ phần thiếu (Gap Statement), từ chối khi kho không đủ căn cứ, và có nhãn tin cậy cấp câu trả lời ✅ / ⚠️ / ❌ tính từ các dữ kiện tất định.

- **Production preset: `V6`** = V3 (hybrid search + RRF + rerank) + prompt từ chối + giải Citation tất định.
- **Grounding Check chỉ chạy ngoại tuyến** (đánh giá và giám sát mẫu), không nằm trên đường trả lời (đổi 2026-11-21).
- Đây là bản mẫu mã nguồn mở có đo lường, kèm bộ đánh giá công khai; app cho người dân là **bản demo**. Thông tin pháp luật, **không phải tư vấn pháp lý**.

## Kiến trúc

| Lớp | Công nghệ | Thư mục |
|---|---|---|
| UI | Next.js (light mode), Supabase Auth | `web/` |
| RAG logic | FastAPI (Python 3.12, `uv` workspace) | `api/` |
| Nguồn dữ liệu chuẩn | Supabase (Postgres, Auth, Storage, RLS) | `api/db/migrations/`, `supabase/` |
| Chỉ mục tìm kiếm | Qdrant | `api/adapters/search_index/` |
| Embedding + rerank / sinh câu trả lời | DeepInfra / DeepSeek | `api/config/models.yaml` |

Pipeline nằm ở `api/rag/` (`pipeline.py`, `stages/`: rerank, gate, compose, ground), endpoint chính là `POST /v1/ask`.

## Chạy demo cục bộ

Khởi động API (http://127.0.0.1:8000) và web UI (http://localhost:3000) bằng một lệnh:

```bash
bash scripts/dev.sh                                          # Git Bash / Linux / macOS
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1     # PowerShell
```

Launcher nạp `.env` ở gốc repo, ép `APP_ENV=prod` (chỉ prod được đọc collection `live__`) và dừng cả hai server khi Ctrl+C. API tự nó không đọc `.env`, nên test và Cloud Run không bị ảnh hưởng.

Cần có:

- `.env` (mẫu: `.env.example`) với `SUPABASE_URL`, `DATABASE_URL`, `QDRANT_URL`, `QDRANT_API_KEY`, `DEEPINFRA_API_KEY` (embedding + rerank), `DEEPSEEK_API_KEY` (sinh câu trả lời).
- `web/.env.local` trỏ cùng project Supabase (xem `web/README.md`).
- Đã chạy `npm ci` trong `web/`.

`/healthz` không kiểm tra key model: hãy hỏi thử một câu để xác nhận toàn bộ pipeline.

## Kiểm thử

```bash
# API + eval (từ gốc repo)
uv run --locked --project api pytest -q api/tests eval/tests

# Guard về layout, script, workflow (từ gốc repo)
python -m pytest -q tests

# Web
cd web && npm test -- --run
cd web && npm run build && npx playwright install chromium && npm run e2e
```

CI (`.github/workflows/ci.yml`) có các job `unit`, `contract`, `data-gates`, `index-sync`, `retrieval-gate`, `integration` (migrate dev và chạy `api/integration_tests/`), cùng hai job deploy `deploy-api` / `deploy-web` chỉ chạy trên `main` khi có secret.

## Crawler (hàng đợi duyệt văn bản)

`scripts/crawl.py` quét phapluat.gov.vn (sitemap) và đưa văn bản trung ương mới vào hàng đợi `crawl_candidates` để admin duyệt. Cần `DATABASE_URL`; khi không `--dry-run` cần thêm `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (`STORAGE_BUCKET` mặc định `rag-corpus-store`). In một dòng JSON tóm tắt; exit 0 = ok, 2 = đầu vào/môi trường sai, 4 = DB/Storage không khả dụng, 5 = đã tải trang nhưng tất cả đều lỗi hoặc mọi shard sitemap đều lỗi (cổng không đọc được).

```bash
uv run --locked --project api python scripts/crawl.py --dry-run
uv run --locked --project api python scripts/crawl.py [--max-new N] [--max-fetch N] [--lookback-days N] [--recheck N] [--ids ID ...]
```

Workflow `.github/workflows/crawl.yml` chạy hằng đêm (`0 19 * * *` UTC = 02:00 giờ Việt Nam) và qua `workflow_dispatch`, dùng secret `DEV_DATABASE_URL`, `SUPABASE_DEV_URL`, `SUPABASE_DEV_SERVICE_ROLE_KEY` (thiếu secret thì job fail, không skip).

**Giới hạn IP:** phapluat.gov.vn trả HTTP 403 cho mọi request từ runner GitHub-hosted (IP datacenter/nước ngoài), nên crawl chỉ chạy được từ máy có IP Việt Nam; khi bị chặn crawler thoát với exit 5. Vì vậy cron hằng đêm **bị bỏ qua** cho đến khi đặt biến repo `CRAWL_RUNNER`; `workflow_dispatch` vẫn luôn chạy. Hai cách chạy hằng đêm được hỗ trợ:

1. Runner tự host trên máy ở Việt Nam: GitHub → Settings → Actions → Runners → New self-hosted runner (làm theo hướng dẫn), rồi đặt biến repo `CRAWL_RUNNER=self-hosted` (Settings → Secrets and variables → Actions → Variables).
2. Windows Task Scheduler chạy `scripts/crawl_local.sh` (nạp file env ở gốc repo, kết nối thẳng project cloud) mỗi ngày:

```bat
schtasks /Create /TN "RAG crawl" /SC DAILY /ST 02:00 /TR "\"C:\Program Files\Git\bin\bash.exe\" -lc 'cd /f/RAG && bash scripts/crawl_local.sh'"
```

Chạy tay từ máy Việt Nam: `bash scripts/crawl_local.sh --max-new 20` (PowerShell: `scripts/crawl_local.ps1`). Chạy tay qua workflow:

```bash
gh workflow run crawl.yml -f max_new=10
gh workflow run crawl.yml -f ids="123 456"
```

Ingest worker cục bộ: `scripts/dev.sh` (và `dev.ps1`) khởi động thêm `scripts/ingest_loop.py` (~30 s một lần, mỗi job chạy `rag.ingest.worker` một lần); các adapter được dựng bởi entrypoint `app.ingest_deps` (cùng biến môi trường với API). Thiếu biến thì vòng lặp thoát và script in `dev: ingest worker loop failed to start (missing variable?)`, API và web vẫn chạy. Worker Cloud Run dùng cùng entrypoint `app.ingest_deps`.

## Đánh giá (eval)

- Bộ câu hỏi đóng băng: `work/questions/eval_v2/` (hash trong `FREEZE.sha256`); số liệu cuối: `work/questions/README_eval_v2.md`. **Không sửa** file đã đóng băng, hãy sinh lại bằng `work/scripts/eval_v2/` rồi đóng băng lại.
- Runner gọi `POST /v1/ask`, không gọi trực tiếp pipeline: `eval/` (xem `eval/README.md`). Eval chạy trên Supabase local (`bash scripts/local_eval.sh <cmd>`), không dùng project cloud.
- Quy tắc: tinh chỉnh chỉ trên Dev split; Test split chạy đúng một lần cho mỗi thí nghiệm xác nhận.
- Báo cáo nằm ở `reports/` và `eval/runs/`.
- Công cụ kho dữ liệu: `work/tools/` (README trong thư mục). Kiểm tra nhanh từ `work/`:

```bash
set PYTHONUTF8=1                                   # Windows
python -m pytest -q tools/tests
python scripts/eval_v2/verify_freeze.py            # cổng đóng băng
python scripts/eval_v2/verify_split.py             # rò rỉ dev/test (exit 1 nếu có)
```

Không công bố lại câu ALQAC (kể cả diễn đạt lại); chỉ công bố câu tự soạn, script và ID mapping.

## Cấu trúc thư mục

| Đường dẫn | Nội dung |
|---|---|
| `api/` | FastAPI: routes, RAG pipeline, adapters, migrations, prompts, test |
| `web/` | Next.js UI (đăng nhập, hỏi đáp, lịch sử hội thoại, trang admin) |
| `eval/` | Runner 4 tier, metrics, chấm điểm, bản ghi các lần chạy |
| `scripts/` | Migrate, seed/rebuild index, check contract, launcher demo |
| `corpus/` | Manifest và cache của kho 49 văn bản |
| `work/` | Công cụ kho dữ liệu, bộ câu hỏi, báo cáo nghiên cứu |
| `supabase/` | Cấu hình stack Supabase local |
| `_bmad-output/` | Tài liệu kế hoạch: `planning-artifacts/project-compass.md` (nguồn quyết định duy nhất), PRD + addendum, kiến trúc (AD), epics; `implementation-artifacts/sprint-status.yaml` |

## Tình trạng

Epic 1 và 2 đã xong; Epic 3 (giao diện người dân) và Epic 4 (đánh giá, gồm lần chạy Test xác nhận trên kho v1.0) đang ở bước review; Epic 5 và 6 còn backlog. Phạm vi sản phẩm đã đóng băng từ 2026-10-16. Chi tiết: `_bmad-output/implementation-artifacts/sprint-status.yaml`.

## Quy ước chính

- Tình trạng hiệu lực tính từ `effective_date` / `expiry_date` / `replaced_by` tại `question_date`, không đọc cột `role`.
- Không bao giờ viết "luật không quy định"; câu từ chối là "Không tìm thấy quy định trong các văn bản đã tra cứu".
- Không commit secret; `.env*` đã gitignore. Nhánh `develop` nhận commit trực tiếp; `main` chỉ nhận merge từ `develop` khi CI xanh.
- Hướng dẫn dành cho agent/AI: xem `AGENTS.md`.
