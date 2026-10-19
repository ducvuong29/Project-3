# Review 01: Stack hiện tại so với các repo RAG hàng đầu (2026-10-16)

Phạm vi: đối chiếu stack đã khóa (Next.js/Vercel UI; FastAPI/Cloud Run tự viết toàn bộ RAG, không LangChain/LlamaIndex; PyMuPDF; underthesea; API embedding/rerank/generator/checker khác họ; Supabase; Qdrant Cloud free dense + sparse BM25 idf + RRF; eval Python + RAGAS) với các repo top.
Nhãn: [V] đã kiểm chứng (đọc source ở research 2026-10-14 hoặc tài liệu web hôm nay); [S] nguồn thứ cấp (blog, tổng hợp); [M] kiến thức nền chưa kiểm lại; [U] chưa xác minh.
Không lặp lại: bảng stars/license, UX trích dẫn, source-level RAGFlow/LightRAG/Docling/PageIndex/AnythingLLM (xem 3 file research 2026-10-14). File này bổ sung cột stack và trả lời 4 câu hỏi.

## 0. Verdict

| Câu hỏi | Verdict |
|---|---|
| (a) Có nên dùng LangChain/LlamaIndex? | Không làm xương sống. Chỉ mượn từng mảnh nhỏ (§3). Tự viết là đúng cho luận văn có đóng góp là grounding + ablation. |
| (b) Stack có phù hợp RAG? | Có. Gần mặt bằng của các repo nghiêm túc (orchestration tự viết, hybrid hai chân, rerank, eval Python). Rủi ro nằm ở vận hành, không ở lựa chọn kỹ thuật. |
| (c) Bài học | 9 mục ở §5; quan trọng nhất: ladder regex Điều/Khoản (RAGFlow), validate+retry output checker (Instructor-style), cổng từ chối ở retrieval (AnythingLLM), hybrid server-side (Qdrant prefetch). |
| (d) Stack thay thế tốt hơn? | Không có. Chỉ thêm Instructor-style validation; Postgres FTS giữ làm đối chứng, không thay Qdrant. |

## 1. Bảng stack của các repo top

Cột: điều phối / vector DB / keyword / parser / eval.

| Repo | Orchestration | Vector DB | Keyword | Parser | Eval | Ghi chú |
|---|---|---|---|---|---|---|
| RAGFlow | Tự viết; backend đang chuyển sang Go [V deep-dive] | Elasticsearch / Infinity / OpenSearch [V]; Infinity được khuyến nghị [S: zilliz FAQ] | BM25 trong cùng engine; fusion weighted-sum 0.05/0.95 [V] | DeepDoc tự viết (ONNX layout/TSR/OCR) [V] | Không thấy bộ eval chính thức [U] | Không dùng LangChain trong đường chính [V]. |
| Dify | Workflow engine tự viết [M] | Weaviate mặc định, 30+ lựa chọn qua `VECTOR_STORE` [S: weaviate.io/blog/dify-and-weaviate] | Tùy store [M] | Extractor riêng, ETL tùy chọn [M] | Log/annotation, không ablation [M] | Nền tảng, không phải thư viện để lấy code. |
| Onyx | Tự viết [M] | Vespa [S: pyshine; cần kiểm tra lại, xem §7] | Vespa BM25 + vector, hợp nhất RRF [S] | Parser nội bộ / Unstructured [M] | Script nội bộ [U] | Mô hình "một chỉ mục, hai chân, RRF" giống thiết kế của ta. |
| LightRAG | Tự viết (`operate.py`) [V] | nano-vectordb mặc định; PG halfvec/AGE, Qdrant, Neo4j, Milvus... [V] | Không (graph + vector) [V] | Ủy quyền Docling/MinerU qua HTTP [V] | Eval trong paper bằng LLM-judge [M] | Phụ thuộc nhẹ (networkx, pydantic) [V]. |
| kotaemon | Thư viện pipeline nội bộ; LlamaIndex/LangChain ở lớp store/loader [M/S] | Chroma, LanceDB... [M] | Hybrid full-text + vector [V competitive] | Loader PDF, OCR tùy chọn [M] | Không [U] | Giá trị là UX trích dẫn. |
| R2R | Tự viết (FastAPI, RAG-as-API) [M] | Postgres + pgvector [M] | Postgres FTS + RRF [M] | Unstructured / tùy chọn [M] | Cookbook tích hợp RAGAS [S: r2r-docs] | Push cuối 2025-11 [V landscape]. |
| Verba | Tự viết, đã archive [V] | Weaviate [M] | Weaviate hybrid [M] | Chunker nội bộ [M] | Không [M] | Dừng phát triển. |
| AnythingLLM | Tự viết (Node); LangChain chỉ cho `RecursiveCharacterTextSplitter` và loader [V] | LanceDB mặc định, pgvector, Qdrant... [V] | Không (adapter pgvector không có FTS) [V] | `pdf-parse` + tesseract.js (có `vie`) [V] | Không [U] | LangChain chỉ như hộp công cụ nhỏ. |
| FlashRAG | Tự viết, module hóa: Judger/Retriever/Reranker/Refiner/Generator; pipeline Sequential/Branching/Conditional/Loop [V: arXiv 2405.13576] | Faiss [M] | Sparse retriever tích hợp [V] | Corpus tiền xử lý, không phải parser [M] | 38 dataset + metrics chuẩn [V] | Bài báo tự định vị là toolkit nghiên cứu, khác LangChain. |
| open-notebook | LangChain + LangGraph [V deep-dive] | SurrealDB [V] | Full-text + vector [V] | Nhiều loader [M] | Không [U] | Trích dẫn tốt nhưng gắn framework. |
| Haystack | Chính là framework: component có kiểu + Pipeline dạng đồ thị [V: docs] | Nhiều adapter (Qdrant, pgvector, ES) [M] | BM25 retriever + join RRF [M] | Converters (PyPDF, Unstructured, Docling) [M] | `RagasEvaluator` và các evaluator tích hợp [V: haystack.deepset.ai/docs/ragasevaluator] | Ít "magic" hơn LangChain [S]. |
| Repo luật VN | LangGraph/LangChain hoặc FastAPI thuần [S: viblo, document-qa-rag] | Milvus, Qdrant, LanceDB, SQLite FTS5 [V luatvn-ai; S] | rank_bm25 + pyvi, RRF [S] | PyMuPDF/pdfplumber [M] | Hầu như không có eval nghiêm túc [V: vn-legal-rag chỉ "76.3% hit rate"] | Quy mô sinh viên. Bằng chứng mạnh duy nhất là arXiv 2409.13699: hybrid BM25 + dense thắng từng thành phần [V]. |

Quan sát có bằng chứng:
1. Các repo lớn đều tự viết lớp điều phối; LangChain, nếu có, nằm ở rìa (splitter, loader). Khớp quyết định của project. [V: RAGFlow, LightRAG, AnythingLLM; M/S: còn lại]
2. Hybrid = hai chân dense + lexical, hợp nhất bằng RRF hoặc weighted-sum, rerank là bước riêng; chân lexical do chính search engine cung cấp. Qdrant sparse + idf thuộc cùng họ.
3. Không repo nào trong bảng có eval kiểu ablation ladder trong chính repo (FlashRAG gần nhất về tinh thần). Đây là chỗ khác biệt của đề tài.
4. Không repo nào có kiểm tra grounding theo từng claim trong đường production: RAGFlow gắn citation bằng cosine, AnythingLLM chỉ từ chối khi retrieval rỗng [V deep-dive]. Củng cố tính mới của V5.

## 2. Tại sao nhiều dự án tránh LangChain (câu a, phần 1)

Nguồn [S, blog có quan điểm]: https://octomind.dev/blog/why-we-no-longer-use-langchain-for-building-our-ai-agents ; https://tianpan.co/blog/2026/04/19/orchestration-framework-trap-langchain-production ; https://www.roborhythms.com/langchain-losing-developers-2026/ ; https://enterprisedna.co/resources/blog/practitioner-langchain-2026

| Lý do | Chi tiết | Áp dụng cho project? |
|---|---|---|
| Abstraction che luồng điều khiển | Prototype tối ưu tốc độ dựng, production cần debug được và dự đoán được; lớp che giấu độ phức tạp lúc dựng cũng che lúc debug [S: tianpan] | Rất liên quan: cần tái lập từng Rung và truy vết từng prompt; `RungConfig` frozen + `pipeline_log` không tương thích với chain ẩn |
| Khó kiểm soát prompt/payload | Khó thấy prompt cuối, retry, token budget | Liên quan: ablation cần prompt-set hash (AD-1) |
| API bất ổn | Đổi liên tục 2023-2025; bản 1.0 (2025-10) cam kết không breaking change tới 2.0 [S: docs.langchain.com/oss/python/release-policy] | Đã giảm. Nhưng 1.0 hướng agent (`create_agent`, middleware, LangGraph), lệch với pipeline tuyến tính của ta |
| Overhead cộng dồn | Lớp bọc làm tăng overhead [S] | Nhỏ so với độ trễ API LLM; không phải lý do chính |
| Động cơ thương mại | Cảm nhận framework là phễu sang LangSmith [S] | Chỉ là ý kiến, bỏ qua |
| Phần khó của RAG nằm ngoài framework | Chunking pháp lý, chấm điểm, grounding, ablation | Rất liên quan: toàn bộ đóng góp nằm ở phần framework không giúp |

Phản biện công bằng:
- Nhiều lời chê nhắm vào 0.x (2023-2024) và agent phức tạp; 1.0 đã sửa một phần. [S]
- Với RAG tuyến tính đơn giản, LangChain/LlamaIndex vẫn dựng demo rất nhanh. Lý do tránh của ta mang tính phương pháp luận (tái lập, kiểm soát, ablation), không phải "LangChain tồi".
- Nhiều repo lớn vẫn có LangChain ở rìa (AnythingLLM, open-notebook) [V]; "tránh" nghĩa là không làm xương sống.

## 3. Mảnh đáng mượn (câu a, phần 2)

| Mảnh | Công cụ | Giúp ở đâu | Chi phí/rủi ro | Khuyến nghị |
|---|---|---|---|---|
| Validate + retry output có cấu trúc (claims[], verdict, evidence_ids) | Instructor (patch client, Pydantic, retry kèm lỗi, 15+ provider) [S: jacar.es, respan]; Pydantic AI là framework agent đầy đủ, thừa | Checker V5, rewriter V4; khớp AD-3 | Nhỏ | **Nên dùng**, hoặc structured output native + `model_validate` + 1 retry (~20 dòng). Giá trị: lỗi parse không bị tính nhầm là "ungrounded". Ghi tỉ lệ retry vào `pipeline_log` |
| Loader/parser | LlamaIndex readers, Unstructured, LlamaParse | Upload tài liệu lạ (scan, bảng) | Thêm vendor, dữ liệu rời máy | Chỉ khi bake-off 6 PDF scan/bảng cho thấy PyMuPDF thua; Docling/MinerU batch offline hợp hơn |
| Splitter phân cấp | LlamaIndex `HierarchicalNodeParser`/`AutoMergingRetriever`; Docling HierarchicalChunker | Ý tưởng breadcrumb + gộp con vào cha | Mô hình node lệch cấu trúc Điều/Khoản [M] | Chỉ lấy ý tưởng (đã có trong V1b `article_bc`), không import |
| Eval | RAGAS (đã chọn); Haystack `RagasEvaluator` chỉ là wrapper; DeepEval (active theo deep-dive [V]) | Faithfulness, context precision/recall độc lập pipeline | RAGAS push cuối 2026-02 [V landscape]; judge tiếng Việt chưa hiệu chuẩn | Giữ RAGAS làm đối chứng; Recall@k theo (law_id, article_id) và metric claim-level bằng script riêng. Không cần Haystack |
| Tối ưu prompt | DSPy | Tối ưu prompt rewrite/checker theo metric | Trộn biến ablation, cần tập nhãn đủ lớn, thêm phụ thuộc | Chỉ làm thí nghiệm phụ giai đoạn thesis, một Rung riêng có ghi chú. Không đưa vào ladder chính [M] |
| Đồ thị trạng thái | LangGraph | Vòng CRAG | Trạng thái ẩn, ladder của ta tuyến tính | Không; vòng lặp V4 viết bằng `for` |
| Trace | Langfuse / LangSmith / Logfire | Xem prompt, token, latency | Thêm dịch vụ | Tùy chọn nếu `pipeline_log` không đủ |
| Hybrid mặc định | LangChain `EnsembleRetriever` | Nhanh | Che tham số RRF `k` (thuộc `config_hash`) | Không; dùng Qdrant Query API prefetch + RRF phía server [V: qdrant.tech/documentation/search-tuning/hybrid-search] |

Kết luận: lợi ích thật nhưng nhỏ. Đáng làm: Instructor-style validation. Tham chiếu thiết kế (không import): LlamaIndex, Docling. Thí nghiệm phụ tùy chọn: DSPy. Không mảnh nào đáng đổi lấy kiểm soát toàn phần của ladder.

## 4. Đánh giá stack hiện tại (câu b)

| Thành phần | Đối chiếu repo top | Đánh giá | Rủi ro / chú ý |
|---|---|---|---|
| FastAPI tự viết | RAGFlow/LightRAG/R2R/Dify đều tự viết | Phù hợp | `pipeline.py` + `RungConfig` cùng tinh thần FlashRAG (cấu hình điều khiển, tái lập) |
| Qdrant dense + sparse (BM25, idf) + RRF | Onyx/Vespa, RAGFlow/ES-Infinity cùng mô hình | Phù hợp; khớp kết quả hybrid thắng đơn lẻ (arXiv 2409.13699 [V]) | `modifier: idf` bắt buộc cho BM25 đúng [V: Qdrant docs]; BM25 phía client (FastEmbed) cần tokenizer tiếng Việt đúng (đã có `tokenizer=word\|syllable`). Giới hạn/suspend của free tier [U] |
| Supabase = nguồn sự thật | R2R/LightRAG chứng minh Postgres đủ tốt | Phù hợp, nhưng embeddings nằm ở Qdrant nên có hai nơi dễ lệch | Content hash, `corpus_version`; job ingest là người ghi duy nhất (đã có trong spine) |
| PyMuPDF | AnythingLLM `pdf-parse`; repo luật dùng PyMuPDF/pdfplumber | Đủ cho PDF có text | Không có layout/bảng: cần bake-off |
| underthesea | Repo luật VN dùng pyvi/underthesea [S] | Phù hợp, active (9.5.0 [V deep-dive]) | Chỉ ảnh hưởng chân sparse |
| Reranker API | RAGFlow, Onyx, QAnything đều rerank 2 giai đoạn | Phù hợp | Chất lượng tiếng Việt cần bake-off; `Vietnamese_Reranker` local cho offline [V: HF card] |
| Checker khác họ | Không repo nào làm trong production | Điểm mạnh, đóng góp | Đo độ chính xác checker trên tiếng Việt (MiniCheck/HHEM chưa xác nhận tiếng Việt [V competitive]) |
| Eval Python + RAGAS | FlashRAG/Haystack/R2R xoay quanh RAGAS và dataset chuẩn | Phù hợp | RAGAS không thay metric claim-level |
| Cloud Run + Vercel | Hầu hết repo tự host Docker | Phù hợp cho demo | Cold start + SSE: cân nhắc `min-instances=1`; request timeout tối đa 60 phút [V deep-dive] |

Điểm yếu thật (không phải LangChain):
1. Hai kho dữ liệu (Supabase + Qdrant): bề mặt lỗi đồng bộ.
2. 4-5 API ngoài làm kết quả ablation trôi theo phiên bản model: cố định model id, temperature 0, `config_hash` (đã có AD-1).
3. Sparse tiếng Việt (từ ghép) chưa kiểm chứng: đã có ablation `tokenizer`.

## 5. Bài học cụ thể (câu c)

| # | Repo / file | Bài học | Áp dụng | Mức |
|---|---|---|---|---|
| 1 | RAGFlow `internal/ingestion/component/chunker/title.go` (`resolveTitleLevels`), `hierarchy.go` (`getPaths`), `template/ingestion_pipeline_laws.json` | Thang regex cấp bậc, chọn nhóm pattern khớp nhiều dòng nhất; chunk = đường dẫn tiêu đề + thân (breadcrumb) | V1a/V1b: ladder `Phần thứ / Chương / Mục / Điều / khoản / điểm` (RAGFlow chưa có pattern tiếng Việt) | V |
| 2 | RAGFlow `internal/engine/elasticsearch/chunk.go` (weighted_sum 0.05/0.95) | Chân lexical thường bị giảm trọng số | V2: đưa RRF `k` và trọng số chân vào `config_hash`; ablation V2a/V2b/V3 | V |
| 3 | RAGFlow `internal/service/citation.go` (`InsertCitations`) | Gắn trích dẫn bằng cosine câu-chunk: rẻ nhưng không biết "có được suy ra không" | Baseline "V5-lite" cạnh checker theo claim để làm rõ đóng góp | V |
| 4 | AnythingLLM `server/utils/chats/stream.js` (query mode) | Cổng từ chối ở retrieval (rỗng/dưới ngưỡng), không gọi LLM | Tiền lọc rẻ trước V5; hiệu chuẩn ngưỡng trên tập refusal dev | V |
| 5 | FlashRAG (arXiv 2405.13576; pipelines Sequential/Conditional/Loop; Judger) | Cấu hình điều khiển pipeline, module hóa Judger/Retriever/Reranker/Refiner/Generator | Củng cố AD-1 (Rung = preset); coi ngưỡng retrieval là "judger" có log riêng | V (bài báo) |
| 6 | LightRAG `lightrag/base.py` (QueryParam modes), `prompt.py` (heading path vào prompt) | Chế độ truy vấn là tham số; truyền heading path vào prompt | Giữ cờ `xref` bằng regex Điều→Điều thay vì trích xuất LLM | V |
| 7 | Qdrant docs hybrid search (named vectors, prefetch, RRF, sparse `modifier: idf`) | Hybrid server-side một lệnh Query API | V2/V3: dùng `query_points` + `prefetch`, không tự gộp | V |
| 8 | Haystack `RagasEvaluator`, R2R RAGAS cookbook | Eval tách rời pipeline | Đã khớp: `eval/` gọi `/v1/ask` | V/S |
| 9 | Instructor (jxnl/instructor) | Validate + retry với phản hồi lỗi Pydantic | Checker/rewriter, xem §3 | S |

## 6. Stack thay thế (câu d)

| Phương án | Mô tả | Hợp kế hoạch? | Verdict |
|---|---|---|---|
| A. Hiện tại | FastAPI tự viết + Qdrant + Supabase | Cao | **Giữ** |
| B. A + Instructor-style validation | Chỉ cho checker/rewriter | Cao, chi phí thấp | **Nên thêm** |
| C. LlamaIndex làm lớp điều phối | Node/Retriever/QueryEngine | Thấp: trộn biến, lệch cấu trúc luật | Không |
| D. Haystack Pipeline | Component có kiểu, có RagasEvaluator | Trung bình: sạch hơn LangChain nhưng là lớp thứ hai bên cạnh `RungConfig` | Không cần; chỉ xem lại nếu muốn một Rung baseline "framework" [U: không có trong PRD] |
| E. Postgres-only (pgvector halfvec + FTS + RRF SQL) | Bỏ Qdrant | Bớt một dịch vụ; FTS `simple` tách theo âm tiết, không có BM25 thật (deep-dive §7) | Giữ làm đối chứng nhỏ (ablation sparse engine), không làm đường chính |
| F. Elasticsearch/OpenSearch hybrid | Kiểu RAGFlow/Onyx | Mạnh nhưng nặng, không có gói free tin cậy | Không |
| G. Docling/MinerU ingest service | Parser layout/bảng | Có điều kiện sau bake-off | Không mặc định |

Không phương án nào làm tăng đóng góp của luận văn hơn việc giữ ladder + per-claim grounding + eval.

## 7. Chưa kiểm chứng / rủi ro

- [U] Onyx hiện còn dùng Vespa hay đã đổi; nguồn là bài tổng hợp (pyshine). Đọc `deployment/` và `backend/onyx/document_index/` trước khi trích trong luận văn.
- [U] Dify mặc định Weaviate: lấy từ blog Weaviate/bên thứ ba; đối chiếu `.env.example`.
- [U] Chi tiết nội bộ Kotaemo, R2R, Haystack là kiến thức nền, chưa đọc source lần này.
- [U] Qdrant Cloud free: dung lượng, chính sách suspend/xóa cluster không hoạt động.
- [U] Độ chính xác tiếng Việt của mọi checker/reranker/embedding API: phải đo.
- [S] Các bài phê bình LangChain là blog quan điểm; trong luận văn nên dựa vào FlashRAG và log ablation của chính bạn thay vì trích blog.
- Không chạy code repo nào lần này; nhận định về source đến từ research 2026-10-14.

## Nguồn

- https://octomind.dev/blog/why-we-no-longer-use-langchain-for-building-our-ai-agents
- https://tianpan.co/blog/2026/04/19/orchestration-framework-trap-langchain-production
- https://www.roborhythms.com/langchain-losing-developers-2026/
- https://enterprisedna.co/resources/blog/practitioner-langchain-2026
- https://www.langchain.com/blog/langchain-langgraph-1dot0 ; https://docs.langchain.com/oss/python/release-policy
- https://arxiv.org/html/2405.13576v2 ; https://github.com/ruc-nlpir/flashrag
- https://qdrant.tech/documentation/search-tuning/hybrid-search/ ; https://qdrant.tech/course/beginners/module-3/hybrid-search-in-qdrant/
- https://pyshine.com/Onyx-Open-Source-AI-Platform/ ; https://zilliz.com/ai-faq/which-vector-stores-work-with-ragflow ; https://weaviate.io/blog/dify-and-weaviate
- https://haystack.deepset.ai/docs/ragasevaluator ; https://r2r-docs.sciphi.ai/cookbooks/other/evals ; https://docs.ragas.io/en/stable/howtos/integrations/haystack/
- https://jacar.es/en/instructor-structured-outputs/ ; https://www.respan.ai/market-map/compare/instructor-vs-pydantic-ai ; https://www.respan.ai/market-map/compare/dspy-vs-instructor
- https://arxiv.org/html/2409.13699v1 ; https://huggingface.co/AITeamVN/Vietnamese_Reranker ; https://github.com/Melios22/document-qa-rag
- Nội bộ: 3 file research 2026-10-14 trong `_bmad-output/planning-artifacts/research/`; `architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md` (AD-1..AD-3).
