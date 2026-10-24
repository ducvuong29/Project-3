# Story 2.1b — Chunking Decision Record

Decisions taken while planning the legal-structure chunker (2026-10-24), with the options considered, the reason for each choice, and the sources to re-read. Spec: `../spec-2-1b-legal-structure-chunker.md`.

## Evidence base

**Corpus survey (49 PDFs, product parser `rag.ingest.parse.parse_pdf`, 2026-10-24).** Tokens = whitespace tokens.

| Unit | min | p10 | p50 | p90 | p99 | max |
|---|---|---|---|---|---|---|
| Article (Điều) | 5 | 54 | 147 | 472 | 1,233 | 59,122 |
| Clause (Khoản) | 2 | 17 | 47 | 145 | 371 | 58,619 |

- 4,885 Articles in total (matches the expected count). 51 are > 1,200 tokens and 3,101 (63%) are < 200 tokens.
- Khoản lines match `^\d+\.\s+\S`: 13,509. Điểm lines match `^[a-zđ]\)\s`: 12,309. Clause numbers glued mid-line: ~0. Articles with non-sequential Khoản numbers: 111.
- Part (Phần) headings appear only in BLDS 2005/2015, BLHS 2015 and its VBHN. They are written `Phần thứ nhất` or `PHẦN THỨ NHẤT`, with the title on the next line. In BLHS they repeat after page breaks. `Tiểu mục` appears in BLDS 2015 (23) and Luật Giáo dục 2019 (4).
- In 4 *Bộ luật* the last Article absorbs the signature block, because `RE_END` only knew "Luật này…".
- VBHN files carry 494 footnote-note lines and footnote digits glued to titles and clause starts.

**Sources.**
1. Luật Ban hành văn bản QPPL 2025 (64/2025/QH15), Điều 7. It sets the hierarchy as Phần, chương, mục, tiểu mục, điều, khoản, điểm, and requires Phần through Điều to have titles. <https://hethongphapluat.com/law-no-64-2025-qh15-dated-february-19-2025-on-promulgation-of-legislative-documents/dieu-7>
2. Presentation rules (NĐ 34/2016/NĐ-CP, now NĐ 78/2025/NĐ-CP Phụ lục I):
   - Khoản are written `1.`, Điểm are written `a) b) … đ)`.
   - Phần and Chương use roman numerals in the current format, while older laws write "Phần thứ nhất".
   - <https://luatvietnam.vn/linh-vuc-khac/chi-tiet-ve-bo-cuc-cua-van-ban-phap-luat-883-94999-article.html>
3. Le Ba Hoai et al., "Data Augmentation and Hierarchical Chunking for Deep Retrieval in the Expansive Legal Landscape", VLSP 2025 (FPT).
   - Method: Article → clause/point tree, each chunk carries its root→leaf path, and an oversized leaf is cut into overlapping windows.
   - Result: F2 rose from 0.48 to 0.74. Note this ablation measured augmentation and chunking together.
   - <https://aclanthology.org/2025.vlsp-1.18>
4. "Vietnamese Legal Information Retrieval in Question-Answering System" (arXiv 2409.13699).
   - Method: chunks under 256 tokens, split by clause first with overlap as a fallback, plus article-name metadata.
   - Result: preprocessing and metadata improved metrics.
   - <https://arxiv.org/abs/2409.13699>
5. "Chunking German Legal Code" (arXiv 2605.19806). Structure-aligned units (section/subsection) gave the best recall, fixed windows the worst, and LLM-heavy methods were costlier without winning. <https://arxiv.org/abs/2605.19806>
6. Docling HierarchicalChunker / HybridChunker. Structure-first chunking with a token-limit split and heading "contextualization" (the reference design for the V1b breadcrumb, PRD addendum). <https://docling-project.github.io/docling/>
7. Parent-child ("small-to-big") retrieval: index small units, return the parent. Relevant later to the ask path, which displays a whole Article. <https://developers.llamaindex.ai/python/framework/integrations/retrievers/recursive_retriever_nodes/>

## Decisions

### D1 — Article title stays only as source text (owner: option A)
- **Question:** the story AC says `article_title` must not be in the embedded text, but every Article's text starts with its own heading `Điều 5. Phạm vi điều chỉnh`.
- **Options:**
  - (A) Keep the heading verbatim and never inject the title elsewhere.
  - (B) Strip the title from the embedded text.
- **Chosen: A.** Titles are strong retrieval signal for both BM25 and dense search, and many questions are phrased like titles (sources 4, 6). B would follow the AC literally but likely cost recall. The title is still stored separately in `chunks.article_title` for citations.

### D2 — Breadcrumb = document title > Phần > Chương > Mục > Tiểu mục (owner: option A)
- **Options:**
  - (A) Include the document title.
  - (B) Hierarchy only.
- **Chosen: A.** Across 49 laws, many chapters share names ("Những quy định chung"). The document title disambiguates them for the embedder. This follows Docling's heading path (source 6) and the FPT root→leaf path (source 3).

### D3 — Full hierarchy incl. Tiểu mục; repeated Part headings ignored
- **Why:** the law allows six levels (source 1), and the corpus really uses Phần and Tiểu mục. Without them, the rule "never merge across a structural boundary" would have holes, and Part lines would leak into Article text (2.1a deferral B4-2). A Part heading that repeats after a page break (seen in BLHS) is page furniture, not a new Part.
- **Review pass 1 correction (corpus-verified):** the roman form (Phần I, which the current presentation rules allow) is accepted only when it stands alone on its line. Form and exam annex lines such as Phần I: Kiến thức chung, 60 câu hỏi… (NĐ 115/2020) or Phần II. Tóm tắt… (TT 09/2020) had cut Điều 9 of NĐ 115/2020 short, leaving ~800 tokens in no chunk. No corpus law uses roman Part numbers; all real Parts are Phần thứ ….

### D4 — Tiny-Article merge threshold 50, not 200 (owner)
- **Evidence:** median Article length is 147 tokens, so a threshold of 200 would merge about 63% of Articles. Most chunks would then hold 2–3 Articles, which blurs citations and dilutes embeddings.
- **Chosen:** 50 (≈ p10), so only truly tiny Articles merge (e.g. effect or implementation clauses). It is still a placeholder, tuned in week 3 on the dev split only. This deviates from the epics story note (200) and needs owner approval to update epics.md.

### D5 — Split depth Khoản → Điểm → overlapping windows (owner: option A)
- **Evidence:** 51 Articles are over 1,200 tokens, and some single Khoản run to thousands of tokens. Embedders cap input at 512–8,192 subword tokens and silently truncate the rest.
- **Chosen:** recursive split: Article → Khoản → Điểm → token windows with overlap. No chunk is oversized, and every piece keeps `article_ids=[id]`. This is the hierarchical scheme of source 3 and the Docling HybridChunker (source 6). Clause-first splitting follows source 4.
- **Rejected:** Khoản-only splitting, because oversized Khoản would be truncated and their tails unretrievable.

### D6 — Context for split pieces (owner: option A)
- **Problem:** pieces 2..n of a split Article lose the `Điều 5. Title` line.
- **Chosen:** in `article_bc` only, the breadcrumb of such a piece ends with `> Điều 5. Title`. A Điểm piece also gets the Khoản lead-in sentence. This is the root→leaf path idea (source 3) and the article-name metadata that helped in source 4.
- **Exception:** this is a controlled exception to D1, limited to split pieces in `article_bc`.
- **Effect on ablation:** `article` stays plain, so the V1a vs V1b ablation still isolates the effect of the breadcrumb.

### D7 — Quote-aware, non-sequential clause detection
- **Why:** amendment text inside “…” contains its own `1.`, `a)` and `Điều N.` lines. Splitting there would separate an amendment from its instruction. 111 corpus Articles have restarting or missing Khoản numbers, so detection must not require 1, 2, 3 order. Clause starts glued mid-line are ~0, so line-start detection is reliable.

### D8 — Token unit = whitespace tokens
- **Why:**
  - It is deterministic, so a window's text is the exact source text (`" ".join`).
  - It needs no model, because the embedder is chosen only in Story 3.1.
- **Trade-off:** subword counts run higher, so the thresholds must be re-checked against the embedder's max length after 3.1.

### D9 — 2.1a corpus fixes: RE_END now, VBHN cleaning later (owner: option A)
- **In 2.1b:** `RE_END` learns "Bộ luật này (đã) được Quốc hội…" and "CHỦ TỊCH QUỐC HỘI". The change is small and safe, and it fixes the 4 big codes' last Articles.
- **Deferred to 2.4 (corpus accuracy):**
  - VBHN footnote notes and glued footnote digits, which need careful heuristics.
  - The two absorbed Articles (BLDS 2005 Điều 710, NĐ 63/2011 Điều 6).

### D10 — Preamble, signature and appendices are not chunked
- **Why:** every Chunk must map to at least one `(law_id, article_id)` (epic constraint), and these regions lie outside every Article span.
- **Trade-off:** content found only in appendices is not retrievable for now.
