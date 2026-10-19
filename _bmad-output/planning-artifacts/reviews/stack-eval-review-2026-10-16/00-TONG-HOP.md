# Tổng hợp review: techstack, eval, bộ câu hỏi, đánh giá đồ án (2026-10-16)

Nguồn chi tiết trong cùng thư mục: `01` techstack vs top repo · `02` eval & chi phí · `03` bộ câu hỏi · `04` đánh giá đồ án & quyết định mở.
Các số liệu chính (rò rỉ dev/test, con số 780, ngân sách PRD) đã được kiểm tra lại trực tiếp trên file.

---

## 1. Kết luận trong 30 giây

| Câu hỏi | Kết luận |
|---|---|
| Techstack có hợp với RAG không? | **Có.** Hybrid (dense + BM25) + RRF + rerank + eval Python giống cách RAGFlow, Onyx, Haystack làm. Không cần đổi. |
| Sao không dùng LangChain? | Các repo lớn (RAGFlow, LightRAG, R2R, AnythingLLM) đều **tự viết luồng chính**, cùng lắm mượn splitter/loader. Với đồ án ablation, tự viết giúp mỗi bậc **minh bạch, tái lập được**. Đây là lý do phương pháp, không phải sở thích. |
| Có stack nào tốt hơn? | Không. LlamaIndex, Haystack, Elasticsearch, Postgres-only đều đã cân nhắc, không hơn. |
| Tài liệu đủ để đo tin cậy / độ chính xác / latency chưa? | **Chưa đủ.** Retrieval đo được ngay. Trust thiếu gold và công cụ chấm. Latency gần như chưa định nghĩa. |
| Bộ câu hỏi đủ chưa? | **Đủ cho retrieval, thiếu cho trust.** Và **dev/test đang bị rò rỉ**, phải chia lại trước khi có bất kỳ con số nào. |
| Chi phí LLM giai đoạn dev | Không tối ưu ≈ 50–63 USD (vượt mức 20–30 USD của PRD). Có tối ưu ≈ **23–28 USD** (vừa). |
| Đồ án tốt nghiệp BK | Ước lượng **B+ đến A** `[U: chưa tìm được khung chấm chính thức của SoICT]`. Mạnh ở phương pháp đánh giá; rủi ro là phạm vi hạ tầng quá rộng cho một người. |

---

## 2. Năm việc phải làm trước khi viết dòng code eval đầu tiên

### ① Chia lại dev/test theo cụm Điều *(bắt buộc, ~1 ngày)*
- **Vấn đề:** `pdf_set.json` chia theo từng câu. **130/630 Điều** xuất hiện ở cả dev lẫn test; tập civil còn lấy chéo câu giữa hai bên; 43 cặp câu gần trùng nằm vắt qua ranh giới.
- **Giải thích:** nếu tinh chỉnh trên dev mà đáp án (Điều luật) cũng nằm trong test, điểm test bị **thổi phồng**: hệ thống "đã gặp" Điều đó lúc tinh chỉnh. Hội đồng hỏi trúng chỗ này thì mọi con số mất giá trị.
- **Làm:** gom câu theo Điều (609 cụm), chia theo cụm, rồi **đóng băng bằng git tag** (đúng FR-29).

### ② Định nghĩa lại các tầng eval *(bắt buộc, ~0,5 ngày)*
- Con số **"~780 câu" không truy được tới file nào**: trong PRD nó chỉ là `[ASSUMPTION]`. Smoke hiện có 50 câu, PRD ghi ~20, và 17 câu smoke đang thuộc test.
- **Khuyến nghị:** gate = **toàn bộ câu phía dev** (chạy bao nhiêu lần cũng được). Test chỉ chạy **1 lần**, kể cả phần retrieval. Smoke ≈ 20–30 câu, lấy **chỉ từ dev**. Viết số thật vào PRD sau khi chia lại.

### ③ Sửa công cụ chấm retrieval *(bắt buộc, ~0,5 ngày)*
- `eval_retrieval.py` đang tính "trúng" khi **trùng file và trùng trang**. Một trang chứa nhiều Điều, nên Recall bị thổi phồng.
- **Làm:** thêm chế độ chấm theo `(law_id, article_id)`, đúng như PRD yêu cầu.

### ④ Điền `manifest.csv` *(bắt buộc, tuần 1)*
- Thiếu cột `domain`, `effective_status`, `expiry_date` cho 47 văn bản. Không có các cột này thì không seed được kho, không lọc được lĩnh vực, không đo được SM-6.

### ⑤ Hỏi giảng viên hướng dẫn *(ngay)*
- Lịch nộp/bảo vệ thật, khung chấm, số trang, có cần người chấm thứ hai không.
- Đồng thời **tìm người chấm thứ hai** (bạn cùng lớp hoặc sinh viên luật): chấm chéo 20% để báo Cohen's kappa. Không có người này thì "chấm mù" chỉ là tự chấm.

---

## 3. Bộ câu hỏi: đủ chỗ nào, thiếu chỗ nào

| Tiêu chí | Cần | Đang có | Trạng thái |
|---|---|---|---|
| Retrieval (Recall@k, MRR) | vài trăm+ | 1.091 câu có nhãn trang | ✅ đủ (sau khi chia lại) |
| Từ chối đúng (SM-2) | ~60 | 39 câu không có căn cứ | ⚠️ mỏng |
| "Trả lời được một phần" + gold theo từng phần (SM-10, SM-11) | ~30 | **0** | ❌ thiếu |
| Bẫy phiên bản (SM-6) | ≥30 | ~15 | ⚠️ mỏng |
| So sánh / ngoại lệ (SM-7) | ~30 | 15, chưa có trường "Điều ngoại lệ" | ⚠️ |
| Diễn đạt lại (paraphrase) | ~60 | **0** | ❌ (chỉ được viết từ câu tự soạn, không từ ALQAC) |
| Phủ kho | 47 văn bản | câu hỏi chỉ chạm 18 văn bản | ⚠️ ghi rõ là giới hạn |

**Giải thích về độ tin cậy thống kê:**
- 60 câu từ chối cho khoảng tin cậy ±10 điểm %, tức "80%" thực ra là 70–90%. Đủ để báo cáo, không đủ để so hai bậc gần nhau.
- 0 lỗi trên 15 câu bẫy phiên bản chỉ chứng minh tỷ lệ lỗi ≤ ~20% (quy tắc 3/N). Cách viết đúng là **"0/N, cận trên ≈ 3/N"**, không viết "SM-6 = 0" như một khẳng định tuyệt đối.
- So sánh các bậc liền kề chỉ tách được ở phần retrieval (nhiều câu). Ở phần trust, kết quả theo từng nhóm chỉ nên trình bày là **mô tả**, không phải kết luận thống kê.

**Thứ tự viết thêm câu** (Claude soạn nháp, bạn duyệt; tổng ~10–12 ngày công, nên rải đều):
1. **30 câu "trả lời được một phần"** có gold theo từng phần. Đây là lõi luận điểm V5.
2. **~40 câu không có căn cứ** (tổng ~75–80).
3. **15–20 câu bẫy phiên bản** (tổng ≥30).
4. 15 câu so sánh/ngoại lệ, thêm trường `exception_article`.
5. Paraphrase: **làm cuối, cắt đầu tiên khi trễ**.

Sửa nhỏ: `sup-020` sai evidence; thêm trường `author`/`created` (FR-30); 23 câu version/bảng chưa ai duyệt.

---

## 4. Đo lường: tin cậy, độ chính xác, latency

| Trục | Đã có | Còn thiếu → cách bổ sung |
|---|---|---|
| **Độ chính xác (retrieval)** | Recall/MRR/nDCG + bootstrap + McNemar trong `eval_retrieval.py` | Chế độ article-id (việc ③) |
| **Độ chính xác (câu trả lời)** | Định nghĩa trong PRD | Gold dạng "ý chính" cho câu ALQAC tự luận; script chấm |
| **Tin cậy (trust)** | Định nghĩa SM-1/2/11/12, kế hoạch chấm tay | Gold "một phần", script tính SM-1/SM-2/SM-C1, công cụ chấm tay xuất kappa. **Muốn khẳng định SM-1 ≤5% cần ~400 Claim được chấm** |
| **Latency** | Chỉ có p50 ≤20 s (giả định) | Log thời gian **từng bước** (tách từ, embed, Qdrant, rerank, thời gian ra token đầu, sinh, kiểm tra căn cứ); báo **p50 và p95**; đo cold start riêng; đặt target sau khi đo ở tuần 4 |

Thêm một điểm kỹ thuật: bước tách câu hỏi thành các phần (`split_parts`) **gọi LLM trước khi retrieval**, nên "chạy retrieval không tốn LLM" chưa đúng hẳn. Cách sửa: cache kết quả tách phần (chạy 1 lần), và thêm tham số eval-only `stop_after=retrieve`.

---

## 5. Chi phí: chạy gì miễn phí, chạy gì tốn tiền

| Loại chạy | Gọi LLM? | Khi nào chạy | Chi phí |
|---|---|---|---|
| Retrieval-only (BM25, dense, hybrid) | Không (embedding câu hỏi cache 1 lần) | **Mỗi lần thay đổi**, mỗi đêm | ~0 |
| + Rerank | API rẻ | Theo mốc / gate | ~1,6 USD cho cả gate (Cohere) |
| Smoke có LLM (~20 câu) | Có | Chỉ khi đổi prompt hoặc code sinh/kiểm tra | ~0,1–0,3 USD/lần |
| Dev đầy đủ cả thang ablation | Có | Theo mốc Rung | ~2,5 USD (đã tối ưu) |
| Test 1 lần | Có | Cuối Project 3 | ~3,9 USD (đã tối ưu) |
| RAGAS | Có | **Chỉ ở mốc** | tránh được ~17 USD |

**Bốn cách tiết kiệm lớn nhất:**
1. **Cache theo từng bước, khóa bằng hash cấu hình** (retrieval, rerank, bản nháp, verdict). Đổi bước sau thì không phải trả lại tiền bước trước. V5b dùng lại nháp và verdict của V5a nên tốn 0 đồng. ≈ −11,7 USD.
2. **Chạy DeepSeek ngoài giờ cao điểm** (rẻ 50%): cao điểm ≈ 08–11 và 13–17 giờ VN, thứ 2–6. Chạy eval buổi tối và cuối tuần. ≈ −10,6 USD. *(Agent đã đối chiếu với trang giá chính thức của DeepSeek; nên kiểm tra lại trước khi chạy lớn.)*
3. **Smoke phân tầng:** retrieval-only cho mọi thay đổi; chỉ gọi LLM khi đổi phần sinh/kiểm tra. Quét tham số fusion offline trên top-100 đã lưu.
4. **Batch API** cho judge/RAGAS (−50%). Grounding check thì không dùng được, vì eval phải đi qua endpoint thật.

Lưu ý: số token mỗi câu (~4k context, ~6 Claim) là **giả định**. Đo thật ở tuần 4. Nếu context lên 8k thì chi phí tăng ~55%.

---

## 6. Các quyết định cần bạn chốt (kèm khuyến nghị)

| # | Quyết định | Khuyến nghị | Lý do | Khi nào |
|---|---|---|---|---|
| D1 | Cách chia dev/test | Chia theo cụm Điều, đóng băng bằng git tag | Chặn rò rỉ, đúng FR-29 | **Ngay** |
| D2 | Gate retrieval | = toàn bộ câu phía dev; test chạy 1 lần | Bỏ con số 780 không có nguồn; không vi phạm FR-29 | **Ngay** |
| D3 | V2a (TF thô) / V2b (BM25 thật) | **Gộp thành 1 bậc V2 = hybrid với BM25 thật**, thêm 1 lần chạy cờ "âm tiết vs underthesea" | Qdrant đã làm BM25 rẻ; bậc TF-IDF không phục vụ luận điểm; bỏ được vector sparse thứ hai; vẫn đo được tác dụng của tách từ | Trước epics |
| D4 | Thêm 2 baseline rẻ cho V5 | "Từ chối theo ngưỡng điểm retrieval" và "prompt bảo nói không biết" | Hội đồng chắc chắn hỏi: *"sao không chỉ cần prompt bảo nó nói không biết?"*. Có số so sánh là trả lời được ngay | Trước epics |
| D5 | Ingest upload của admin | Giữ (phạm vi đã chốt) nhưng **làm bản đơn giản**: xử lý trong một request Cloud Run (timeout tối đa 60 phút), cập nhật trạng thái vào bảng; chỉ chuyển sang Cloud Run Job nếu thực tế cần | Chỉ có 1–2 admin, ít upload; bớt một thành phần hạ tầng | Trước epics |
| D6 | Snapshot Qdrant | **Bỏ.** Chốt kho bằng `corpus_version` trong Supabase + rebuild + fingerprint | Cluster free bị xóa thì snapshot cũng mất; rebuild mới là cơ chế bền | Trước epics |
| D7 | Chốt kho eval (OQ11) | Chốt **trước khi báo số V0** (tuần 3–4): 41 văn bản có lớp text, loại 6 file scan | Số liệu phải gắn với một kho cố định | Tuần 3 |
| D8 | Output có cấu trúc | Validate bằng Pydantic, retry 1 lần, log tỷ lệ lỗi parse riêng | Lỗi parse không được tính nhầm thành "không có căn cứ" | Khi code |
| D9 | Trần chi tiêu dashboard | Không ghi thành yêu cầu; chỉ 1 dòng trong README runbook | Đúng ý bạn hoãn, nhưng vẫn chặn được lỗi lặp vô hạn | Khi deploy |
| D10 | PyMuPDF AGPL | Giữ. Parser đã nằm sau `parse.py`, đổi sang pypdfium2 mất ~1 ngày nếu sau này công bố | Không ảnh hưởng đồ án | Không gấp |
| D11 | Người chấm thứ hai | Tìm từ tuần 1–2, chốt tuần 5 | Kappa là bằng chứng chấm khách quan | Tuần 1–2 |
| D12 | Judge cho bake-off | Chọn từ một họ model thứ ba, viết sẵn quy tắc chọn model trước khi chạy | Tránh tự chấm thiên vị và chọn model theo cảm tính | Tuần 1 |

Việc nhỏ: kiểm tra lại mã arXiv của ViLegalExpert (2609.39189). Agent không xác minh được.

---

## 7. Học được gì từ các repo hàng đầu

1. **Validate + retry output có cấu trúc** (kiểu Instructor), như D8.
2. **Chunker theo "thang regex"** của RAGFlow (`title.go`, `hierarchy.go`): chọn bộ pattern khớp nhiều dòng nhất, gắn breadcrumb Chương › Mục › Điều vào chunk. RAGFlow không có pattern tiếng Việt, nên đây là phần bạn tự viết.
3. **Cổng từ chối ở tầng retrieval** (AnythingLLM `stream.js`): không có chunk đủ điểm thì từ chối luôn, không gọi LLM. Đây chính là baseline D4.
4. **Đưa trọng số fusion vào ablation:** RAGFlow để keyword 0,05 / dense 0,95. Ghi `k` của RRF và trọng số vào `config_hash`.
5. **Giữ "trích dẫn theo cosine" của RAGFlow làm baseline "V5-lite"** để chứng minh kiểm tra theo từng ý thực sự hơn cách đơn giản.

**Điểm có lợi cho luận điểm:** trong các repo đã xem, **không repo nào kiểm tra căn cứ theo từng ý trong luồng chạy thật**. RAGFlow gắn trích dẫn bằng cosine; AnythingLLM chỉ từ chối khi không tìm được gì. Đóng góp V5 của bạn có chỗ đứng rõ ràng.

---

## 8. Đánh giá đồ án

- **Mạnh:** phương pháp đánh giá (thang ablation, mỗi bậc một thay đổi; bootstrap CI; chấm mù; kỷ luật dev/test) **vượt mặt bằng** đồ án thường gặp. Bộ eval công khai là đóng góp có giá trị.
- **Trung bình–khá:** tính mới thuật toán. Kiểm tra từng ý và từ chối đã có trong văn liệu quốc tế; điểm mới là **áp dụng, đo lường có hệ thống trên luật Việt Nam**. Nên trình bày như vậy, đừng nói quá.
- **Rủi ro lớn nhất:**
  1. Hạ tầng (ingest, snapshot, BM25, UI admin) ăn hết thời gian của V5. Agent ước lượng phạm vi gấp 1,5–2 lần sức một người `[U]`. D3, D5, D6 đều nhằm giảm rủi ro này.
  2. Kết quả trust thiếu sức nặng nếu chỉ tự chấm và ít câu. Xem D11 và mục 3.
  3. Demo hỏng vì free tier (Qdrant ngủ sau 1 tuần, cold start). Chạy rebuild và bật `min-instances=1` trước buổi bảo vệ.
- **Chương nên có:** phân tích lỗi (error analysis) với ví dụ cụ thể. Rẻ mà hội đồng thích.
