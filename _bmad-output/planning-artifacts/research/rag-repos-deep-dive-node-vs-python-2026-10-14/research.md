# RAG repos source-level deep dive and Node/TS vs Python decision
Run date: 2026-10-14. Supports the PRD for the Vietnamese legal RAG (see `_bmad-output/forge/vn-legal-rag-trust/forged-idea.md`). Complements `../top-rag-repos-landscape-2026-10-14/research.md`, whose [M] notes are verified or corrected below.

**Method.** Shallow clones (HEAD on 2026-10-13/14) of the five repos were read in `scratchpad/repos/`. Paths below are relative to each repo root. Registry facts come from the npm and PyPI JSON APIs. Vercel, Hugging Face, Render, Cloud Run, Modal, Mistral and LlamaIndex facts come from the docs pages named in "Sources". Tags: **[V]** verified in source or docs this run, **[E]** my estimate or inference, **[U]** not verified.

---
## 0. Corrections to the landscape file (read first)
1. **RAGFlow no longer has Python as its main path.** `AGENTS.md` says the backend is Go (`cmd/ragflow_server.go`) with a "Go-only target"; the Python dirs `rag/`, `deepdoc/`, `api/` are "legacy pending deletion" and absent from HEAD. The landscape's "Go/Python" tag is right, but any tutorial that cites `rag/app/laws.py` or `rag/nlp/search.py` describes code that has been deleted. Ported Go files still cite the Python paths in comments.
2. **RAGFlow's "laws" template is a regex ladder, and it contains no Vietnamese patterns.** Chinese 编/章/节/条 plus English PART/Chapter/Section only. A grep for "Điều" and "Chương" across all Go files returned nothing. [V]
3. **RAGFlow's citations are not LLM-generated per sentence by default.** The post-hoc path embeds each answer sentence and attaches the nearest chunks by cosine. An LLM citation prompt exists as an alternative. [V]
4. **AnythingLLM "query mode" is not a grounding check.** It refuses only when retrieval returns zero context. [V]
5. **Hugging Face Docker Spaces are no longer free to create.** Docs: "Gradio and Docker Spaces run on compute and require a paid plan to create" (only Static Spaces are free; free accounts get 2 ZeroGPU Gradio Spaces). Third-party posts still say free CPU Basic (2 vCPU/16 GB) works. This removes the most obvious free Python host. [V]
6. **Vercel Hobby max duration is now 300 s** (default and maximum, Fluid compute). The old 10/60 s figures are out of date. [V]

---
## 1. infiniflow/ragflow (Apache-2.0)
**Stack [V].**
- Go backend (`go.mod`, `cmd/ragflow_server.go`, `internal/`), React/TS/Vite frontend (`web/`).
- Services: MySQL/PostgreSQL, Kvrocks, NATS JetStream, MinIO, ClickHouse, and Elasticsearch/Infinity/OpenSearch (`AGENTS.md`; `internal/engine/{elasticsearch,infinity,oceanbase,serenedb,vastbase}`). Only the engine abstraction is Postgres-shaped (`vastbase`, `serenedb`).
- DeepDoc is ported to Go with ONNX models: `internal/deepdoc/native/{dla.go,tsr.go,det.go,ocr_rec.go,session_pool.go}`, `github.com/infiniflow/onnxruntime_go` in `go.mod`. Layout analysis (DLA), table structure recognition (TSR), and text detect and recognise (OCR).
- Tokenizer is a C++ binding (`internal/binding/cpp/`). The Python-to-Go port is mid-migration, so the repo is unstable to depend on.

**Key techniques.**
- **"laws" is a TitleChunker with a hierarchy mode over a regex ladder.**
  - `internal/ingestion/pipeline/template/ingestion_pipeline_laws.json`: chain File → Parser → TitleChunker (`hierarchy: 2`, `include_heading_content: false`, `levels: [[markdown #..####], [第..编/章/节/条/(一)], [第N章/节, 1., 1.1, 1.1.1], ...English PART/Chapter/Section]`) → Tokenizer (`search_method: [embedding, full_text]`) → optional Extractor.
  - Level detection: `internal/ingestion/component/chunker/title.go` (`resolveTitleLevels`, `bulletPatterns`, `bulletsCategory`). It picks the pattern group that matches the most lines. The fallback chain is PDF outline → regex group → layout-label heading.
  - Tree build: `internal/ingestion/component/chunker/hierarchy.go` (`buildTree`, `getPaths`). Each chunk is the root-to-leaf path of titles plus the body, i.e. a breadcrumb baked into the chunk text.
- **Hybrid retrieval = text leg + dense leg fused by weighted sum, not RRF.**
  - `internal/engine/elasticsearch/chunk.go` (~L1195-1240): `FusionExpr{Method:"weighted_sum", weights:"0.05,0.95"}` (`internal/engine/types/types.go:166`), default vector weight 0.5 if absent.
  - The `vector_similarity_weight` default is 0.3 in the CLI and `dao/skill_search_config.go:138`. [V]
  - **Net: it is mostly vector-weighted.** The keyword leg is a minor tie-breaker.
- **Post-retrieval re-score blends token similarity and rerank/vector similarity.**
  - `internal/service/nlp/reranker.go`: `sim = tkWeight*tsim + vtWeight*modelSim` (L196). Rerank is optional. Without a rerank model it uses `RerankStandard` (token overlap + cosine; keyword extraction via `QueryBuilder.Question`).
  - A code comment notes that raw rerank logits can be negative, so scores are normalised (`NormalizeRerankScores`) before blending.
- **Citations: embedding-based sentence attribution.**
  - `internal/service/citation.go` `InsertCitations`: split the answer into sentences (drop < 5 chars), embed them, cosine against chunk vectors, threshold descent 0.63 → 0.3 (×0.8 per round), pick chunks with sim > max×0.99, up to 4 per sentence, insert `[ID:n]`.
  - LLM alternative: `internal/rag/prompts/citation_prompt.md` (cite each element individually, max 4 per sentence, `[ID:i]`) and `internal/agentic_rag/citations.go` (`ResolveCitations`, registry of publishable evidence).
- **Parser menu.** Template list in `internal/ingestion/pipeline/builtin_registry.go`: general, qa, manual, table, paper, book, laws, presentation, picture, one, audio, email. Chunk-level visual provenance via positions (`positions_slice.go`).
- **Optional LLM enrichment at ingest.** An Extractor produces keywords, questions, tags, summary and metadata per chunk (same JSON).

**Borrow, mapped to rungs.**
- **V1a/V1b:** the level-regex ladder is the proven recipe. Write the Vietnamese ladder (`^Phần thứ`, `^Chương [IVXLC]+`, `^Mục \d+`, `^Điều \d+\.`, `^\d+\.` clause, `^[a-zđ]\)` point) in about 30 lines of TS. The behaviours worth copying are "choose the pattern group with the most hits" and "a heading that follows another heading of a lower level starts a new branch" (`getPaths`).
- **V2:** evidence that production systems weight the dense leg heavily (0.95) and use lexical as a minor signal. This supports using RRF with a modest FTS weight, and ablating FTS weight as a factor.
- **V3:** the blend of rerank score and token overlap, with score normalisation, is a cheap fusion option in the rerank bake-off.
- **V5 / inline citations:** the cheap baseline is the embedding-similarity citation insertion. It makes a good "V5-lite" baseline to compare against the per-claim LLM grounding check (cheap, no extra LLM call, but it only says which chunk is most similar, not whether the claim is entailed).
- Portability: **easy** for the ladder, the weighted fusion and `InsertCitations` (all pure logic). **Not portable**: DeepDoc ONNX layout/OCR (needs an ONNX runtime; Go-native in RAGFlow). Do not adopt the engine.

---
## 2. HKUDS/LightRAG (MIT)
**Stack [V].**
- Python >= 3.10 (`pyproject.toml`): core deps are light (`networkx`, `nano-vectordb`, `tiktoken`, `pydantic`, `json_repair`, `pandas`). Optional extras for API, storage and LLM bindings.
- Storage via `lightrag/kg/`: `postgres_impl.py` (PGKVStorage, PGVectorStorage with `hnsw_halfvec_cosine`, PGDocStatusStorage, PGGraphStorage over Apache AGE / Cypher), plus neo4j, mongo, redis, milvus, qdrant, faiss, memgraph, opensearch. Default is file-based JSON/nano-vectordb/networkx.
- LLM bindings (`lightrag/llm/`): openai, anthropic, gemini, bedrock, ollama, azure, voyageai, jina, hf, and others. Rerank in `lightrag/rerank.py`.
- Parsers (`lightrag/parser/`): native markdown/docx plus **external Docling and MinerU via HTTP client** (`parser/external/docling/client.py` talks to Docling Serve v1 `/v1/convert/file/async`). So LightRAG itself delegates PDF parsing to a service. A React web UI is in `lightrag_webui/`.

**Key techniques.**
- **Entity/relation extraction per chunk** with a tuple-delimited or JSON output: `lightrag/prompt.py` `entity_extraction_system_prompt` (L56), `entity_extraction_json_system_prompt` (L175). Called from `lightrag/operate.py::extract_entities` (L3942). `DEFAULT_MAX_GLEANING = 1` (`constants.py:17`), so up to 2 LLM calls per chunk. Binary relations only, with keyword summaries. Merge phase (`DEFAULT_FORCE_LLM_SUMMARY_ON_MERGE = 8`) adds more summarisation calls.
- **Query modes** (`lightrag/base.py:93`): `local` (entities), `global` (relations), `hybrid` (both), `naive` (vector chunks only), `mix` (KG + vector, the default), `bypass`. Implemented in `operate.py` `kg_query` (L4693), `_perform_kg_search` (L5280), `_get_node_data` (L6200), `_get_edge_data` (L6529), `naive_query` (L6827). Keyword extraction (`PROMPTS["keywords_extraction"]`) yields high/low-level keywords that route to global/local.
- **Heading-aware context.** The extraction prompt has a "Section Context" block, and the answer prompt takes `content_headings` (heading path) per chunk (`prompt.py` ~L455). Paragraph-semantic chunker `lightrag/chunker/paragraph_semantic.py` (heading/table-aware; default chunk size 2000 for the P strategy, 1200 for others, `env.example` L810-843).
- **Citations are coarse.** The answer prompt tracks `reference_id` per document-level reference list (`prompt.py` L350, L404). It is not per-sentence and has no verification.
- **Cost control knobs:** `chunk_token_size`, `entity_extract_max_gleaning`, `DEFAULT_MAX_EXTRACT_INPUT_TOKENS=20480`, `DEFAULT_MAX_ASYNC=4`, extraction cache kept across query-cache clears.

**Cost per document [E, from defaults].** Per chunk of about 1,200 tokens, one extraction call (input about prompt 1.5-2k + chunk, output about 0.5-1.5k) plus one gleaning call that re-sends the history, plus merge summaries. Rule of thumb: **2-3x the corpus tokens in LLM input and 0.5-1x in output.** README says the extractor should be a cheap non-thinking model ("DeepSeek-V4-lite or Kimi", `README.md` L272) and notes timeouts on reference-heavy docs. Not measured here, so check on a 50-Article sample before committing.

**Borrow.**
- **Optional arm after V5 (thesis phase):** a "legal cross-reference graph" is a better fit for Articles that refer to each other ("theo quy định tại Điều 117") than free-form entity extraction. A deterministic regex pass that records `(Article → refers_to → Article)` edges gets most of the benefit with zero LLM cost. Expand retrieval by following 1 hop (a table `article_refs(src,dst)`). [E] This is the main LightRAG idea worth keeping.
- Retrieval modes as ablation arms: `naive` ≈ V2, `mix` = a post-V5 arm.
- Postgres storage is already `halfvec` + HNSW + AGE, so it proves the all-Postgres design is viable. AGE is not on Supabase [U].
- Portability: pattern (cross-ref edges): **easy**. LLM entity extraction: **moderate** (prompt + JSON Structured Outputs in TS, about 200 lines, but dedupe/merge/summaries are the hard parts). Adopting LightRAG itself: **needs Python** and its own storage layer; it would run beside, not inside, Supabase.

---
## 3. docling-project/docling (MIT)
**Stack [V].**
- Python >= 3.10 (`pyproject.toml`); `docling-core` (separate package, v2.101 on PyPI) holds the document model and chunkers. `docling/chunking/__init__.py` just re-exports `HierarchicalChunker` and `HybridChunker` from `docling_core.transforms.chunker`.
- Packages: `docling`, `docling-slim` (extras: `format-pdf`, `models-local`, `feat-ocr-rapidocr`, `feat-chunking`, ...), `docling-client`. Models: layout, table structure, reading order, code/formula, picture classifier, VLM pipelines (`docling/models/stages/*`, `docling/models/inference_engines/{object_detection,vlm,...}`).
- PDF backends: docling-parse, pypdfium2. Office, HTML, MD, LaTeX, email, epub.
- OCR engines (`docling/models/stages/ocr/`): RapidOCR, EasyOCR, tesserocr/tesseract CLI, ocrmac, Nemotron OCR, KServe v2. torch is pulled in by the `models-local` stack; onnxruntime is an alternative (`models-onnxruntime`).

**Key techniques.**
- **`HierarchicalChunker`** emits one chunk per document item (paragraph, list, table) with `DocMeta.headings` = the heading path (`docling_core/transforms/chunker/doc_chunk.py`, field `headings`). `chunker.contextualize(chunk)` prepends the headings to the text. This is the breadcrumb for V1b. [V: grep of the file in docling-core]
- **`HybridChunker`** = hierarchical split → token-aware split of oversize chunks (`_split_by_doc_items`) → `merge_peers` merging undersized chunks with identical metadata, with a pluggable tokenizer (default HF tokenizer; `max_tokens` from the embedding model). `always_emit_headings` option. Tables are serialised as triplets "row, col = value" (`TripletTableSerializer` in `hierarchical_chunker.py`). [V]
- **`HeadingHierarchyModel`** (`docling/models/stages/heading_hierarchy/heading_hierarchy_model.py`): the layout model labels headings without a level, so Docling infers levels from, in order, PDF bookmarks, **legal/outline numbering** ("PART I -> 1. -> 1.1 -> (a) -> (i)"), then font style. Directly relevant to statutes: it will not know "Điều"/"Chương" as numbering unless extended [U: not tested]. A custom Vietnamese ladder after Docling is still needed.
- **OCR language handling** (`docs/concepts/OCR.md`, `docling/datamodel/pipeline_options.py` `OcrOptions.lang`): native engine codes or BCP-47 behind `iso:`. Tesseract accepts any installed traineddata name (so `vie` is possible); RapidOCR maps to PP-OCR script recognisers including `latin` (`rapid_ocr_model.py` L64-80). EasyOCR supports many languages by code. **Vietnamese quality is not documented and not benchmarked anywhere I found.** [U]
- **Throughput.** Official GPU doc (`docs/usage/gpu.md` L198-199) lists "Standard - Inline (no OCR)" at 3.1 pages/s on the table's first column; CPU-only figures of 1.5 and 1.2 pages/s. The "with OCR" CPU column reads 1.6 and 1.1 pages/s for the GPU rows (the table is partly "tba"). Hardware varies by column, so treat as order-of-magnitude: **about 1 page/s CPU, a few pages/s GPU.** [V as reported, hardware detail not checked]
- **Weight.** Full install needs torch (`pyproject.toml` L235-236) and downloads layout and table models on first use (roughly 500 MB per a third-party tutorial [U]). `docling-slim` plus onnxruntime is the lighter path. `docling-serve` exists as the HTTP service (LightRAG's client targets it).

**Borrow.**
- **Ingest-time converter for text-poor or irregular PDFs (6 scanned PDFs, tables).** Output `DoclingDocument` JSON → map `headings` to the breadcrumb → run your own Điều chunker on the markdown if the heading levels are wrong.
- `merge_peers` and token-aware split are the generic fallback chunker, which the "pluggable strategy" decision wants. In TS, a 60-line equivalent is enough.
- Portability: the *chunker idea* is **easy** in TS. The *parser itself* **needs Python** (torch or onnxruntime plus models) or a service.

---
## 4. VectifyAI/PageIndex (MIT)
**Stack [V].**
- Python; `requirements.txt`: `litellm`, `openai`, `openai-agents`, `mcp`, `PyPDF2`, `pypdfium2`, optional `pymupdf`, `pyyaml`, `sortedcontainers`, `Pillow`.
- Modules: `pageindex/page_index_classic.py` (1,331 lines, PDF tree builder), `page_index_md.py` (markdown tree builder), `client.py` (2,730 lines), `agent_tools.py`, `local_store.py` (file storage), `cloud_api.py`. No vector DB. The tree is JSON on disk.
- Version history: a "Flash" fast indexer is now the local default (README updates); the classic builder is the LLM-heavy path described below.

**Key techniques.**
- **Tree build (classic).** `process_no_toc` / `process_toc_with_page_numbers` / `process_toc_no_page_numbers` (L677-780): detect a TOC (`find_toc_pages`, `toc_detector_single_page`), transform it to JSON (`toc_transformer`), map titles to physical pages (`toc_index_extractor`), **verify** (`verify_toc`, `check_title_appearance`), **fix** (`fix_incorrect_toc_with_retries`, max 3), and recurse into large nodes (`process_large_node_recursively`). Each step is an LLM call. If there is no TOC, the LLM generates the structure from chunks of up to 20k tokens (`generate_toc_init/continue`, `page_list_to_group_text`).
- **Markdown tree is deterministic, no LLM needed.** `page_index_md.py::md_to_tree`: `extract_nodes_from_markdown` (heading levels `#`), `update_node_list_with_text_token_count`, `tree_thinning_for_index` (merge tiny nodes), `build_tree_from_nodes`, optional LLM node summaries. **This is the path to reuse: an already-structured legal text is a markdown tree.**
- **Retrieval is agentic, not a single call.** The chat LLM gets tools (`agent_tools.py`; `client.get_document_structure`, `client.get_page_content`) and reads the tree, then opens pages, repeating until satisfied. The retrieved nodes are traceable (page/section).
- **Cost and latency (author-reported, README):** indexing about **$0.001/page** with `gpt-5.6-luna` (1,000 pages ≈ a bit over $1), 13 s to 4.5 min for 9-1,098 pages. Query cost depends on the chat model and reasoning effort ("an order of magnitude a step", README chart). The benchmark is 62 questions over 34 PDFs. There is no per-query latency number in the README [U]. Agentic retrieval means several sequential LLM turns, so **expect many seconds per query** [E].
- **Single-document scope.** A tree per document; multi-document routing is a separate "File System" product layer (README, not in OSS code I read).

**Borrow.**
- The statute is already a tree. Build `law_tree(node_id, parent_id, level, title, path, text, article_id)` as a table (a plain adjacency list). A **"tree-navigation" arm** can then be tried: give the LLM the table of contents of the Civil Code (about 689 titles; fits in context) and let it pick Articles, then fetch them. This is cheap to implement in TS (one structured-output call returning `article_ids`, **not** the full agentic loop) and gives a non-vector comparison arm, "V2-tree". [E]
- Mark the full agentic loop as thesis-phase optional because of latency, and cost per query that rises with the model.
- Portability: the markdown tree-thinning logic is **easy**. The classic PDF TOC pipeline is **moderate** (LLM prompts are portable; PDF page text extraction is the only runtime dependency). OSS agent loop: **needs Python** unless re-implemented (small).

---
## 5. Mintplex-Labs/anything-llm (MIT)
**Stack [V].** A Node/Express app, three packages: `server/` (Express, Prisma on SQLite by default; `server/prisma`), `collector/` (document processing service), `frontend/` (Vite/React). No Python anywhere in `collector/` or `server/`.

**Document collector (`collector/`).**
- `package.json` deps: `pdf-parse` (bundled pdf.js 1.10.100, loaded in `processSingleFile/convert/asPDF/PDFLoader/index.js` L86), `tesseract.js` ^6, `mammoth`, `officeparser`, `node-xlsx`, `epub2`, `mbox-parser`, `html-to-text`, `puppeteer`, `sharp`, `@xenova/transformers` (Whisper), `langchain` 0.1.36 + `@langchain/community`.
- PDF flow `asPDF/index.js`: `PDFLoader` text extract → **if zero text, OCR fallback** with `OCRLoader`. `OCRLoader/index.js` uses `tesseract.js` `createWorker(langs, OEM.LSTM_ONLY)`, **`vie` is a valid code** (`validLangs.js:150`), language packs cached in `STORAGE_DIR/models/tesseract`. The OCR renders PDF pages with pdf.js + `sharp` (L284 shows packed 1-bit gray unpacking).
- **Calls out to non-Node tools:** only `ffmpeg` (audio, `utils/WhisperProviders/ffmpeg`) and ripgrep (`server/utils/files/index.js` L3, L550). **No Python.** [V]

**Chunking and vector DBs.**
- `server/utils/TextSplitter/index.js`: wraps LangChain `RecursiveCharacterTextSplitter` with defaults `chunkSize=1000`, `chunkOverlap=20` and an optional `chunkHeader` / `chunkPrefix` prepended to every chunk (a header-per-chunk mechanism, L126-170). No heading-aware chunking.
- `server/utils/vectorDbProviders/{lance,pgvector,chroma,pinecone,qdrant,milvus,weaviate,astra,zilliz,chromacloud}`. The pgvector adapter creates `embedding vector(N)`, `metadata JSONB`, a namespace column, **no tsvector/FTS, no hybrid**; `similarityThreshold = 0.25`, `topN = 4` (`pgvector/index.js` L62, L385-401).
- Rerank only exists for LanceDB: `lance/index.js::rerankedSimilarityResponse` with `NativeEmbeddingReranker` (`EmbeddingRerankers/native/index.js`, `mxbai-rerank-xsmall-v1`, English-oriented; comment says 18 docs = 6 s on CPU). Native embedder default is `Xenova/all-MiniLM-L6-v2` (English) running in-process via `@xenova/transformers`. So **a cross-encoder runs in Node today, but with an English model.**

**Citations and query mode.**
- Sources are the retrieved chunks returned alongside the answer (`server/utils/chats/stream.js` L146-240): `sources[]` is shown under the response. There is **no per-sentence inline citation** and no check that the answer used the sources.
- `chatMode === "query" && contextTexts.length === 0` → return `workspace.queryRefusalResponse` ("There is no relevant information in this workspace to answer your query.") without calling the LLM (`stream.js` L246-262; same guard repeated in `apiChatHandler.js`). It refuses when *nothing was retrieved above the 0.25 similarity floor*. It does not refuse on weak or partial evidence, and does not drop unsupported claims. [V]
- Comment at L232-239 is useful design thinking: citations show only the *current* search sources even though context backfills history, to avoid "LLM citing document that has no answer".

**Borrow.**
- **Workspace = notebook** shape: per-workspace `topN`, `similarityThreshold`, `queryRefusalResponse`, chat modes `chat|query`. Maps onto the product's notebook model and the *Refused* label.
- A **retrieval-level refusal gate** (similarity floor / empty context → refuse without an LLM call) is a cheap V5 pre-filter that saves tokens. It should sit in front of, not replace, the per-claim check. Calibrate the floor on the dev refusal set. [E]
- Collector design: a separate service process with a "hotdir" and a per-file-type converter module. `tesseract.js` with `vie` is an existing, working Node OCR path.
- Portability: **easy** (it is already Node). It shows the ceiling of an all-JS parse path: pdf.js text, tesseract.js OCR fallback, mammoth for DOCX. No layout analysis, no table reconstruction.

---
## 6. Repo comparison

| Repo | Language / store | Best idea for this product | Portability to TS + Postgres |
|---|---|---|---|
| RAGFlow | Go + ONNX, ES/Infinity | Regex-ladder "laws" chunker, weighted fusion, embedding-based citation insertion | Easy (logic), not the DeepDoc models |
| LightRAG | Python, many stores incl. PG+AGE | Cross-Article reference expansion; retrieval modes as arms | Pattern easy, extraction moderate, framework needs Python |
| Docling | Python, torch/ONNX | Heading-path chunk metadata; `merge_peers`; numbering-based heading levels | Chunker easy; parser needs Python or a service |
| PageIndex | Python, no vector DB | Statute-as-tree with TOC-in-context selection arm | Easy for md-tree; agent loop small to rewrite |
| AnythingLLM | Node, many vector DBs | Workspace shape, query-mode refusal gate, tesseract.js `vie` OCR | Already Node |

---
## 7. Node/TS vs Python for this RAG system

### 7.1 Evidence by area

**Document parsing / OCR.**
- **JS options and what they give.** `unpdf` 1.8.1 (released 2026-08-13, zero deps, ~2 MB unpacked; a serverless-friendly pdf.js build), `pdfjs-dist` 6.4.299 (released 2026-10-03, ~35 MB), `mammoth` 1.13.0 (DOCX to HTML/text), `tesseract.js` 7.0.0 (WASM Tesseract; `vie` traineddata exists in AnythingLLM's lang list). [V npm registry]
- **What the JS path lacks:** layout analysis, reading order for multi-column pages, table structure, formula handling. AnythingLLM's collector shows the practical ceiling: text-layer extraction with OCR as a blanket fallback only when the page text is empty (`asPDF/index.js`).
- **Python options:** Docling 2.139 (MIT, released 2026-10-14), Marker 2.0.0 (Apache-2.0), MinerU 4.0.12 (custom "MinerU Open Source License", Python <3.15) [V PyPI]. All three are Python-only and heavyweight (torch or ONNX).
- **Hosted parse APIs are language-neutral and avoid hosting a model.**
  - Mistral OCR: $4 per 1,000 pages ($5 with annotations) [V docs.mistral.ai]. Vietnamese support not stated on the page [U].
  - LlamaParse: Free plan 10,000 credits/month; 1,000 credits = $1.25; cost-effective mode "as low as 1 credit" per page, agentic higher [V llamaindex.ai/pricing].
  - A vision LLM (the forged idea already plans this for tables) reading page images is also an API call from TS.
  - Unverified: Vietnamese-diacritic accuracy of every option. **A 20-page bake-off on the 6 scanned PDFs is required** whichever is chosen; nobody has published one.
- **Important scope point.** The corpus is mostly *text* PDFs/DOCX of statutes; the scanned PDFs are described as "noise" in the forged idea, and the user converts them manually. So the corpus does not need OCR for the thesis eval. The *product* (NotebookLM-like upload) does need a graceful path for arbitrary uploads.
- Verdict: **Python wins on parse quality; hosted API or vision LLM closes most of the gap from TS.** Score Python +2, TS-with-API 0.

**Vietnamese text processing.**
- Python: `underthesea` 9.5.0 (Apache-2.0, released 2026-05-17, active) has `word_tokenize`; `pyvi` 0.1.1 (MIT, last release 2021-06-30, stale) [V PyPI]. VnCoreNLP is Java [M].
- JS: `vntk` 1.4.4 last published **2020-04-24**, depends on native `crfsuite`/`fasttext` bindings (5 MB); `dongdu` 0.9.4 last published **2016-10-09**, node-gyp native [V npm]. Both are effectively abandoned; native add-ons will not build in Vercel's serverless runtime reliably [E]. **No maintained pure-JS Vietnamese word segmenter found.** [U beyond the two]
- **Impact on Postgres FTS.**
  - The `simple` config lowercases and splits on non-word characters, so it tokenises Vietnamese **by syllable**: "thừa kế" becomes `thừa`, `kế`. A lexical leg then matches any document containing both syllables anywhere, with `ts_rank_cd` cover density partly rewarding proximity. [V by Postgres design; I could not run a Postgres instance here since the Docker daemon was down, so the exact tsvector output is untested]
  - For multi-syllable legal terms ("thừa kế", "di chúc", "hợp đồng"), syllable matching produces false positives (hợp, đồng, "con" ...). It is the weak point of the V2a keyword leg.
  - **Three mitigations that need no Python:** (a) query with `phraseto_tsquery('simple', q)` or a `<->` chain for quoted/multi-syllable terms, so adjacency is enforced with no segmentation; (b) index bigrams: generate adjacent syllable pairs at ingest into an extra `tsvector` (`'thừa_kế'` as one lexeme built via `array_to_tsvector`), which avoids the parser splitting on underscore; (c) a small max-matching segmenter in TS with a legal-term dictionary (a few hundred terms extracted from the corpus). [E for all three]
  - Python `underthesea.word_tokenize` is the "proper" fix; it would run once at ingest and once per query, so the query side needs a service. A pure ingest-time segmenter plus query-time phrase matching avoids that.
  - **The dense leg is unaffected** by segmentation (API embedding models like BGE-M3 and Qwen3-Embedding use their own tokenizers). So segmentation only matters for the keyword leg, and V2a vs V2b (real BM25) is already an ablation point. Add one more ablation: syllable vs bigram tsvector.
  - Diacritics: keep accents in the primary index; an `unaccent` fallback column is optional, since accent-stripping merges distinct words ("vợ" / "vờ" / "vỡ").
- Verdict: Python +1 (segmenter quality), but the mitigation is cheap. The Postgres leg is language-neutral.

**Embedding / rerank / LLM via API.**
- Language-neutral. All providers expose HTTP APIs with TS SDKs; Vercel AI SDK `ai` 7.0.140 and `@ai-sdk/openai` 4.0.93 are current (published 2026-10-13/14) [V npm]. Vercel's own RAG guide uses AI Gateway rerank (Cohere) and `[id]` citation tags in TS (`vercel.com/kb/guide/building-ai-chat-app-with-rag-and-citations-on-vercel`). Rerank models without a TS SDK (hosted bge-reranker-v2-m3, Voyage rerank-2.5) are plain REST calls. Score tie 0.

**Retrieval in Postgres.**
- Language-neutral: SQL functions run inside Postgres. HNSW over `halfvec`, `to_tsvector`, GIN, and RRF in one SQL function are the same from any client. LightRAG's `postgres_impl.py` (`hnsw_halfvec_cosine`) and AnythingLLM's `pgvector/index.js` both confirm the pattern. Supabase's extension list page does not enumerate extensions [U]; BM25 extension (`pg_textsearch`) is announced for Tiger Cloud PG17/18 and unconfirmed on Supabase (`select * from pg_available_extensions` is still the test). Tie 0.

**Local models: transformers.js / ONNX vs sentence-transformers.**
- `@huggingface/transformers` 4.3.1 (published 2026-10-06) depends on `onnxruntime-node` and `onnxruntime-web` [V npm]; AnythingLLM runs `Xenova/all-MiniLM-L6-v2` embeddings and an `mxbai-rerank-xsmall-v1` cross-encoder in Node today [V]. The transformers.js docs page I fetched lists feature-extraction but not a rerank task [U].
- `onnxruntime-node` 1.30.0 reports ~301 MB unpacked across all platforms [V npm; the linux-x64 share is smaller, not measured], so it is borderline against Vercel's 250 MB uncompressed function limit unless trimmed (`outputFileTracingExcludes`) or using the beta "Large functions" (up to 5 GB) [V].
- The forged idea already says API-only for live use and local models only offline (Vietnamese_Reranker on local GPU). For *offline experiments*, sentence-transformers 6.1.0 (Python) is the native home and has the most models. Python +2 for offline work, 0 for the live system.

**Eval tooling.**
- Python: `ragas` 0.4.3 (released **2026-01-13**, 9 months old), `deepeval` 4.2.8 (released 2026-10-02, active) [V PyPI].
- JS: `promptfoo` 0.124.1 (active), `autoevals` 0.4.0 (Braintrust), `langfuse` 3.39.2, `@mastra/evals` 1.10.7, `evalite` 0.19.0 (last published 2025-11) [V npm]; `deepeval-ts` 1.0.0 exists but I did not inspect it [U]. No JS port of RAGAS found.
- The forged idea already places eval in Python and keeps the app in TS. Because the ablation needs custom scripts (Recall@k per (law_id, article_id), refusal and label scripts, claim-level judge), most is hand-written either way. Python +1.

**Research code availability.**
- Nearly all the repos above (LightRAG, Docling, PageIndex, ragas, FlashRAG, HippoRAG...) are Python-first. The only JS-native reference here is AnythingLLM (and FastGPT, per the landscape file). Reading Python is easy; porting small pieces is typically 50-300 lines. Python +1 for "run the original", 0 for "borrow an idea".

**Streaming UI and deploy on Vercel (verified from current docs).**
- Hobby: max duration **300 s** default and maximum with Fluid compute; Pro 800 s (1,800 s extended, beta). Memory 2 GB / 1 vCPU on Hobby. Uncompressed bundle 250 MB (Python 500 MB); "Large functions" beta up to 5 GB on Node/Bun/Python (requires Fluid + Active CPU, eligible by default for new projects; whether Hobby is excluded is not stated on the page [U]). Request/response body limit **4.5 MB**. Hobby usage: 4 CPU-hours active CPU, 360 GB-hours memory, 1,000,000 invocations/month. **Hobby is non-commercial/personal use only.** Active CPU excludes I/O wait, which suits LLM-call-heavy RAG. [V: vercel.com/docs/functions/limitations, /configuring-functions/duration, /plans/hobby]
- Streaming answers: a Next.js route handler streaming SSE is fully supported and bounded by the 300 s duration. A grounding check done after generation means the stream must either hold the final label until the end or run the check on sentence boundaries; both fit well within 300 s.
- **The 4.5 MB body limit is the first hard constraint for uploads**: direct upload of a PDF to a Vercel function fails above 4.5 MB. Use Supabase Storage signed upload URLs (browser to storage), then trigger ingest by reference.
- Python functions on Vercel exist (500 MB limit) but a torch-based Docling would not fit; docling-slim with ONNX may [U]. Do not plan around it.
- Next.js + TS: first-class. A Python backend on Vercel splits the codebase; a separate Python host brings CORS, auth and two deploys. TS +2.

**Long-running ingest on serverless.**
- Ingest of a 700-Article law is I/O-bound (embedding API batches) and fits well within 300 s if chunked into batches; a 200-page scanned PDF through an OCR API may not.
- Vercel Workflows: durable steps, retries, "no duration ceiling", Hobby includes 50,000 workflow events/month and 1 GB data written [V]. Whether Workflows is generally available for Hobby without gating is stated only by that included usage row [U on any beta caveat].
- Alternatives that need no new vendor: a `documents.status` state machine in Supabase (`queued → parsing → chunking → embedding → ready`) with a client-driven or cron-driven "process next batch" route; Supabase `pgmq`/`pg_cron` availability is unverified [U]. Idempotent ingest keyed by content hash (already in the forged idea) is what makes retries safe.
- Python worker alternative: a long-running process (Cloud Run, Render, a home PC) has no per-invocation limit.
- Tie, slight TS edge (Workflows is TS-native and first-party).

**Type-safe structured outputs (zod vs pydantic).**
- Both are first-class: zod 4.6.7 (published 2026-10-12) with AI SDK `generateObject`/OpenAI Structured Outputs on the TS side, pydantic on the Python side. The grounding checker's schema (claims[], supported, evidence_ids) is identical in either. Tie.

**Hiring / learning value.**
- Subjective [E]. Python RAG/eval is the common requirement in ML roles; TS full-stack with LLM APIs is common in product roles. Showing both (TS app + Python eval) is the strongest portfolio story, and it is already the plan. Slight Python edge for ML roles, slight TS edge for product roles.

### 7.2 Scorecard (−2 strongly favors TS, 0 neutral, +2 strongly favors Python; for THIS project: solo, 10 weeks, free tiers, Vercel + Supabase)

| Area | Score | One-line reason |
|---|---|---|
| Doc parsing / OCR (quality) | +2 | Docling/MinerU/Marker have layout and tables; JS has text-layer + tesseract only |
| Doc parsing (reachable via API from TS) | 0 | Mistral OCR $4/1k pages, LlamaParse 10k free credits/mo, or a vision LLM |
| Vietnamese word segmentation | +1 | `underthesea` active; JS `vntk` (2020) / `dongdu` (2016) abandoned; but cheap mitigations exist |
| Embed / rerank / LLM via API | 0 | HTTP; AI SDK covers it |
| Retrieval in Postgres | 0 | SQL is the engine |
| Local models | +1 offline / 0 live | sentence-transformers for experiments; `onnxruntime-node` size is a Vercel risk |
| Eval tooling | +1 | ragas/deepeval Python; JS has promptfoo/autoevals but no RAGAS |
| Research code reuse | +1 | Most reference implementations are Python |
| Streaming UI + Vercel deploy | −2 | Native Next.js; Python adds a second deploy and CORS |
| Long-running ingest | −1 to 0 | Workflows are TS-first; a Python host has no per-call limit |
| Structured outputs | 0 | zod ≈ pydantic |
| Hiring/learning | 0 | Depends on target role |
| **Net** | **about 0** | **The app is better in TS; the offline tooling is better in Python. Hybrid is the natural cut.** |

---
## 8. Architecture options

### Option A. All-TS app with a hosted parse API (recommended starting point)
- **Shape.** Next.js on Vercel Hobby; Supabase for storage, Postgres, auth. Ingest route fetches the upload from Supabase Storage (browser uploads directly, avoiding the 4.5 MB body limit). Text PDFs: `unpdf`. DOCX: `mammoth`. Scans/tables: Mistral OCR or LlamaParse or a vision LLM. Vietnamese Điều ladder (ported from RAGFlow's pattern) in TS. Embedding, rerank, grounding via API. A Python eval harness in `eval/` outside the app (already planned).
- **Free-tier fit.** Vercel Hobby (300 s, non-commercial); Supabase free; LlamaParse 10k credits/month; pay-per-page OCR is cents.
- **Tradeoffs.** One language, one deploy, best demo experience, fits the 10-week schedule. Weak layout analysis, so accuracy on complex tables depends on the hosted API; a vendor dependency per upload; privacy concern when sending uploads to a third party (state this in the report). Vietnamese OCR accuracy unmeasured.
- **Schedule risk.** Low. Weeks 8-9 are UI as planned.

### Option B. TS app plus a Python ingest worker (Docling or Marker) invoked asynchronously
- **Shape.** Same as A, but uploads of "hard" files (scans, tables) enqueue a job (row in `ingest_jobs`); a Python worker polls Supabase (no inbound HTTP needed), runs Docling, writes markdown/JSON back; the TS pipeline then chunks and embeds. `underthesea` can live in the worker for the bigram/segmented tsvector.
- **Where to host free.**
  - **Your own PC** (has a GPU per the forged idea): worker runs while you develop and demo. Zero cost, but not always on. Fine for a thesis demo with prepared documents. [E]
  - **Cloud Run**: free tier 2M requests, 180k vCPU-s, 360k GiB-s per month; up to 8 GiB memory and 1 h request timeout per instance [V]. Container with docling-slim + onnxruntime is plausible; image size and cold start unmeasured [U]. Requires a billing account.
  - **Modal**: Starter $30/month free credits, per-second CPU/GPU, scales to zero [V]. Good for batch.
  - **Render free**: spins down after 15 min idle, 750 instance-hours/month, no persistent disk [V]; RAM on the free tier is not on the page I fetched [U] and a torch Docling would not fit in 512 MB if that figure (a third-party claim) is right.
  - **Hugging Face Spaces**: no longer a free option for Docker/Gradio [V]. (Static is free but useless here.)
- **Tradeoffs.** Best parse quality and the best story for the Docling heading-path claim; two codebases, a job queue, polling latency, and a new failure mode ("the worker is off"). Real risk of eating 1-2 weeks of the 10. Docling's Vietnamese OCR is untested.
- **Schedule risk.** Medium. Do it in the thesis phase, after V5, **not** before.

### Option C. All-Python backend (FastAPI) plus Next.js frontend
- **Shape.** Next.js (Vercel) is only the UI and talks to a FastAPI service for ingest, retrieval, generation, streaming. One language for all the ML-ish pieces (`underthesea`, Docling, ragas, sentence-transformers).
- **Free host.** Same list as B; a streaming API on Render free sleeps after 15 min idle (about 1 min restart) [V], which hurts demos. Cloud Run's scale-to-zero cold start has the same problem. A single always-on host needs a paid tier [E].
- **Tradeoffs.** Best fit for eval tooling and research code; worst for the stated priorities "polished UI/UX", "Vercel Hobby", "Node/TS". Doubles auth, CORS, types (hand-synced or OpenAPI-generated), and deploy surfaces. Gives up Vercel's native streaming and Workflows.
- **Schedule risk.** Highest for a solo 10-week plan.

### Recommendation
**Option A for Project 3, with Option B as a gated thesis-phase experiment** (justify with the 6-PDF OCR/tables bake-off). The decision rule: stay on A unless the bake-off shows hosted-API parse loses more than a threshold on the probe_table set. Keep Python only for eval, which already matches `forged-idea.md` ("Python is used only for evaluation").

---
## 9. Concrete items to add to the PRD backlog (each maps to a rung)
1. **V1a/V1b.** Vietnamese hierarchy regex ladder with "choose the pattern group with most hits" (RAGFlow `title.go`), plus `breadcrumb` column (Docling `contextualize`). Long Điều split by Khoản; tiny Khoản merged (Docling `merge_peers`).
2. **V2a.** RRF as specified; add an ablation arm for FTS weight (RAGFlow 0.05/0.95 shows that lexical is often down-weighted) and an arm for "syllable tsvector vs bigram tsvector + `phraseto_tsquery`".
3. **V3.** Rerank bake-off includes a "rerank score + token-overlap blend" arm (RAGFlow `reranker.go`).
4. **V5.** Three-layer refusal: (i) retrieval floor gate before the LLM (AnythingLLM `stream.js`), (ii) per-claim grounding check, (iii) embedding-similarity citation insertion (RAGFlow `citation.go`) as a cheap baseline vs the LLM grounding check.
5. **Optional arms.** Regex cross-reference edges table plus one-hop expansion (LightRAG idea without LLM extraction). Statute-tree TOC selection arm (PageIndex idea, single structured call).
6. **Upload path.** Browser direct-to-Supabase-Storage upload (Vercel 4.5 MB body limit); `documents.status` state machine; idempotent by content hash.

## 10. Not verified / open
- Docling, RapidOCR, EasyOCR, Mistral OCR, LlamaParse Vietnamese accuracy (no published benchmark found).
- Exact tsvector output of Postgres `simple` for underscore-joined or diacritic tokens (Docker daemon unavailable here; run a 5-line SQL test).
- Whether Supabase offers `pg_textsearch`, `pgmq`, `pg_cron` on the free tier (Supabase extensions page does not list them).
- Whether Vercel "Large functions" and Workflows are open to Hobby without gating; whether `onnxruntime-node`'s linux-x64 build fits in 250 MB.
- LightRAG real cost on a Vietnamese statute sample (estimate only); PageIndex per-query latency.
- Docling throughput hardware conditions in `docs/usage/gpu.md`; docling-slim + ONNX container size.
- RAGFlow's Python-era hybrid defaults were not re-read; Go values were used.
- `deepeval-ts`, `transformers.js` rerank support not inspected.
- Render free-tier RAM (not on the fetched page).

## Sources
Repo files (shallow clones, 2026-10-13/14): `infiniflow/ragflow` (`AGENTS.md`; `internal/ingestion/pipeline/template/ingestion_pipeline_laws.json`; `internal/ingestion/component/chunker/{title.go,hierarchy.go}`; `internal/engine/elasticsearch/chunk.go`; `internal/engine/types/types.go`; `internal/service/nlp/reranker.go`; `internal/service/citation.go`; `internal/rag/prompts/citation_prompt.md`; `internal/deepdoc/native/`), `HKUDS/LightRAG` (`lightrag/{base.py,constants.py,prompt.py,operate.py}`, `lightrag/kg/postgres_impl.py`, `lightrag/parser/external/docling/client.py`, `env.example`, `README.md`), `docling-project/docling` (`pyproject.toml`, `docling/models/stages/{heading_hierarchy,ocr}/`, `docs/concepts/OCR.md`, `docs/usage/gpu.md`) and `docling-project/docling-core` via `gh api` (`docling_core/transforms/chunker/{hierarchical_chunker.py,hybrid_chunker.py,doc_chunk.py}`), `VectifyAI/PageIndex` (`pageindex/{page_index_classic.py,page_index_md.py,agent_tools.py,client.py}`, `README.md`, `requirements.txt`), `Mintplex-Labs/anything-llm` (`collector/package.json`, `collector/processSingleFile/convert/asPDF/`, `collector/utils/OCRLoader/`, `server/utils/{TextSplitter,chats/stream.js,vectorDbProviders/pgvector,vectorDbProviders/lance,EmbeddingRerankers}`).
Registries (2026-10-14): https://registry.npmjs.org/ (vntk, dongdu, unpdf, pdfjs-dist, mammoth, tesseract.js, @huggingface/transformers, onnxruntime-node, ai, @ai-sdk/openai, zod, promptfoo, autoevals, langfuse, evalite, @mastra/evals, deepeval-ts) and https://pypi.org/pypi/ (underthesea, pyvi, docling, docling-core, ragas, deepeval, marker-pdf, mineru, sentence-transformers).
Docs: https://vercel.com/docs/functions/limitations ; https://vercel.com/docs/functions/configuring-functions/duration ; https://vercel.com/docs/plans/hobby ; https://vercel.com/docs/workflows ; https://vercel.com/kb/guide/building-ai-chat-app-with-rag-and-citations-on-vercel ; https://huggingface.co/docs/hub/spaces-overview ; https://render.com/docs/free ; https://cloud.google.com/run/pricing ; https://modal.com/pricing ; https://docs.mistral.ai/models/mistral-ocr-latest ; https://www.llamaindex.ai/pricing ; https://huggingface.co/docs/transformers.js/index ; https://supabase.com/docs/guides/database/extensions ; https://www.tigerdata.com/docs/learn/search/using-pg-textsearch .
