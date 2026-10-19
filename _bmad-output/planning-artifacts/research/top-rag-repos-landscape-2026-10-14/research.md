# Top open-source RAG repos landscape (stack-agnostic)
Run date: 2026-10-14. Stars, license, language, last push come from `gh api repos/OWNER/REPO` and `gh api search/repositories?q=topic:{rag,retrieval-augmented-generation,graphrag}&sort=stars` on 2026-10-14 **[P]**. Core-idea and borrow columns come from repo descriptions or READMEs where fetched (PageIndex README, WeKnora description, FastGPT / MinerU / RAG_Techniques LICENSE heads). Everything else is prior knowledge **[M], not re-verified this run**. Evidence only; no stack decision. This complements `../competitive-rag-platforms-repos-2026-10-14/research.md` (UX, VN legal, Next.js shells) and does not repeat it.

"Lang" is GitHub's primary-language tag and can mislead (RAGFlow is largely Python with Go services; AutoRAG is tagged TypeScript but now describes itself as an agent product).

## (a) Ranked landscape (RAG-relevant repos, by stars)

| # | Repo | Stars | License | Lang | Last push | Core idea | What to borrow | Rung / feature |
|---|---|---|---|---|---|---|---|---|
| 1 | langgenius/dify | 158,454 | Modified Apache-2.0 (no multi-tenant SaaS without permission) | TS/Python | 2026-10-14 | Visual LLM workflow + RAG platform | Knowledge-base settings UX for hybrid / rerank [M] | V2/V3 settings UX |
| 2 | open-webui/open-webui | 155,646 | Custom "Open WebUI License" | Python/Svelte | 2026-10-14 | General chat UI with doc RAG | Chat UX only; license restrictive | Notebook UX |
| 3 | langchain-ai/langchain | 147,804 | MIT | Python | 2026-10-14 | Component/agent framework | Patterns only (JS twin langchainjs exists) | V0 plumbing |
| 4 | infiniflow/ragflow | 92,209 | Apache-2.0 | Go/Python | 2026-10-14 | Deep document understanding, template chunking, traceable citations | Template chunking per doc type; chunk visualisation; citation to source chunk [M] | Ingest, V1, citations |
| 5 | opendatalab/MinerU | 81,732 | Apache-2.0 + extra terms (commercial license above size thresholds) **[P]** | Python | 2026-10-14 | PDF/Office to markdown/JSON, strong layout/table/OCR | Scanned and table-heavy PDFs; study output schema | Ingest (scans) |
| 6 | docling-project/docling | 68,870 | MIT | Python | 2026-10-14 | Layout-aware conversion with hierarchical doc model and chunkers | Heading-path chunking = breadcrumb for V1 [M] | Ingest, V1 |
| 7 | Mintplex-Labs/anything-llm | 67,060 | MIT | JavaScript | 2026-10-14 | Workspaces + doc chat, "query mode" | Workspace-as-notebook; answer-only-from-docs mode [M] | Notebook UX, V5 |
| 8 | zylon-ai/private-gpt | 57,575 | Apache-2.0 | Python | 2026-10-14 | Private local RAG API layer | Little; API shape only | V0 |
| 9 | langchain-ai/langgraph | 43,260 | MIT | Python | 2026-10-14 | Stateful agent graphs | Retrieve-grade-rewrite loops (CRAG/Self-RAG style) | V4/V5 |
| 10 | HKUDS/LightRAG | 40,130 | MIT | Python | 2026-10-14 | Graph + vector dual-level retrieval (local/global), incremental insert, web UI | Entity-relation index for cross-Article references; retrieval modes as ablation arms [M] | Optional post-V5 arm; ingest |
| 11 | lfnovo/open-notebook | 40,181 | MIT | TS/Python | 2026-10-13 | NotebookLM clone | Notebook / sources / notes UX, citations | Notebook UX |
| 12 | datalab-to/marker | 40,435 | Apache-2.0 (model weights may have own terms [M]) | Python | 2026-10-02 | Fast PDF to markdown + JSON | Alternative parser, batch step | Ingest |
| 13 | The-Vibe-Company/quivr | 39,585 | MIT | Go | 2026-10-14 | Now a content-stream ingest/search engine | Not a notebook reference any more | none |
| 14 | VectifyAI/PageIndex | 39,121 | MIT | Python | 2026-10-13 | Vectorless: LLM builds a hierarchical tree index and reasons down it; traceable page/section refs **[P]** | Maps onto Chapter/Article hierarchy; extra retrieval arm for V2/V3 comparison | V1, retrieval arm |
| 15 | stanfordnlp/dspy | 38,634 | MIT | Python | 2026-10-14 | Programmatic prompts + optimizers | Optimise rewrite / grounding prompts against eval set | V4, V5 |
| 16 | khoj-ai/khoj | 37,684 | AGPL-3.0 | Python | 2026-08-02 | Personal second-brain search + chat | Low; AGPL blocks copying | Notebook UX |
| 17 | microsoft/graphrag | 36,336 | MIT | Python | 2026-10-12 | LLM entity graph + community summaries for global questions | Global/summary questions; indexing is costly | Optional graph arm |
| 18 | Tencent/WeKnora | 33,945 | MIT except listed third-party parts (NOASSERTION) | Go | 2026-10-14 | Documents to queryable RAG, reasoning agent, auto-maintained wiki **[P]** | Parse-chunk-retrieve flow as reference | Ingest |
| 19 | onyx-dot-app/onyx | 32,454 | MIT core + separate-licence `ee` dirs | Python/Next.js | 2026-10-14 | Enterprise search + chat with connectors | Next.js chat UI with citations; hybrid + rerank [M] | Citations UI, V2/V3 |
| 20 | NirDiamant/RAG_Techniques | 29,866 | **Custom non-commercial license** **[P]** | Jupyter | 2026-10-11 | 30+ technique notebooks (rerank, query transform, HyDE, CRAG, eval) | Reading list; reimplement, do not copy into a product | V2-V5, eval |
| 21 | labring/FastGPT | 29,818 | Apache-2.0 + conditions (no multi-tenant SaaS, keep logo) **[P]** | TypeScript | 2026-10-14 | Knowledge-base QA + visual workflows | Closest TS KB app: dataset ingest, chunking, reference display | Ingest, citations UI |
| 22 | deepset-ai/haystack | 26,739 | Apache-2.0 | Python | 2026-10-14 | Pipeline framework | Hybrid retriever + ranker + answer builder with references | V2/V3 design |
| 23 | Cinnamon/kotaemon | 25,805 | Apache-2.0 | Python/Gradio | 2026-07-14 | Doc chat with PDF-highlight citations | In-PDF highlights, relevance warning | Citations UI |
| 24 | HKUDS/RAG-Anything | 23,552 | MIT | Python | 2026-10-12 | Multimodal (tables, images, equations) RAG on LightRAG | Table/figure handling for annexes | Ingest |
| 25 | 1Panel-dev/MaxKB | 22,972 | GPL-3.0 | Python | 2026-10-14 | Enterprise KB agent platform | Copyleft; ideas only | Ingest |
| 26 | vibrantlabsai/ragas (ex explodinggradients) | 16,023 | Apache-2.0 | Python | 2026-02-24 | RAG eval: faithfulness, context precision/recall | Claim-decomposition faithfulness for V5; push is 8 months old | Eval |
| 27 | Unstructured-IO/unstructured | 15,564 | Apache-2.0 | Python | 2026-10-14 | Partition docs to typed elements | Title-based chunking; heavy deps | Ingest, V1 |
| 28 | netease-youdao/QAnything | 14,200 | AGPL-3.0 | Python | 2026-09-23 | Local KB QA, two-stage retrieve + rerank | Two-stage rerank rationale | V3 |
| 29 | neuml/txtai | 13,018 | Apache-2.0 | Python | 2026-10-13 | Embeddings DB with SQL + sparse/dense hybrid | Lightweight hybrid reference | V2 |
| 30 | SciPhi-AI/R2R | 8,019 | MIT | Python | 2025-11-07 | RAG-as-API, hybrid search, knowledge graph | Postgres/pgvector hybrid design is closest to this stack [M]; no push in 11 months | V2 |
| 31 | weaviate/Verba | 7,697 | BSD-3 | Python | 2026-06-08 | Weaviate RAG UI | Archived | none |
| 32 | HippoRAG (OSU-NLP-Group) | 4,062 | MIT | Python | 2026-10-06 | KG + Personalized PageRank multi-hop retrieval | Multi-hop over cited Articles; research-grade | Optional graph arm |
| 33 | gusye1234/nano-graphrag | 4,000 | MIT | Python | 2026-01-27 | Small, hackable GraphRAG | Readable way to understand GraphRAG | Study |
| 34 | RUC-NLPIR/FlashRAG | 3,593 | MIT | Python | 2026-10-12 | Research toolkit with many RAG algorithms and benchmarks [M] | Config-swappable ablation harness | Eval ladder |
| 35 | Marker-Inc-Korea/AutoRAG | 5,124 | Apache-2.0 | TS tag | 2026-10-13 | Originally: search best RAG pipeline over an eval set; README now agent-oriented | Grid-over-config ablation idea; verify repo state first | Eval |
| 36 | truefoundry/cognita | 4,413 | Apache-2.0 | Python | 2026-03-13 (archived) | Modular RAG app | Archived | none |
| 37 | AkariAsai/self-rag | 2,439 | MIT | Python | 2024-05-25 | Reflection tokens for retrieve / support / useful | Per-segment "supported" critique concept; needs fine-tuned model, stale | V5 concept |
| 38 | HKUDS/MiniRAG | 2,018 | MIT | Python | 2025-10-16 | GraphRAG for small LMs | Small-model setting; low relevance | Study |
| 39 | amazon-science/RAGChecker | 1,128 | Apache-2.0 | Python | 2024-12-13 | Claim-level entailment diagnostics (retriever vs generator errors) | Claim-level metrics for V5; stale | Eval |
| 40 | BUPT-GAMMA/PathRAG | 378 | none declared | Python | 2025-12-17 | Path-pruned graph retrieval | Paper only; unlicensed | Study |

Also seen in topic searches (not ranked above): chatchat-space/Langchain-Chatchat 38,682 (Apache-2.0, Python, last push 2025-11-10); HKUDS/DeepTutor 41,385 (Apache-2.0, learning assistant, unverified); stanford-oval/storm 31,633 (MIT, cited long-form reports, push 2025-09-30); FlowiseAI/Flowise 55,502 (NOASSERTION, TS); pathwaycom/llm-app 58,789; run-llama/llama_index 52,495 (MIT, Python, 2026-10-14; hierarchical / auto-merging retriever and citation query engine [M]; LlamaIndex TS is archived per earlier recon); neo4j-labs/llm-graph-builder 5,281. Agent-memory projects (mem0 67,174; cognee 32,274; graphiti 31,741) and viral non-RAG repos (graphify, claude-mem, awesome-llm-apps) were excluded.

## (b) Clone-and-adapt candidates (10 weeks, solo)
Nothing here ships V0-V5 plus per-claim grounding with Vietnamese-law chunking. Clone value is a shell or a parser. The ladder and the eval are the thesis and must be written regardless.

1. **Docling (MIT) / Marker (Apache-2.0) / MinerU (extra terms) as a Python ingest step.** Most realistic clones: run as a batch step to produce markdown/JSON with headings and tables, then split by Article in your own code. Tradeoffs: a second runtime (the existing Python eval side could host it), CPU/GPU weight, and Vietnamese OCR quality is untested (see gaps). Docling's hierarchy maps to the V1 breadcrumb; MinerU is reportedly strongest on scans [M].
2. **PageIndex (MIT, small library).** Tree index fits statute structure and gives a ready-made non-vector comparison arm. Tradeoffs: LLM cost and latency per query, Python, not hybrid FTS+RRF; use as an extra arm, not the base.
3. **FastGPT (TypeScript).** The only large non-Python KB app, with ingest, chunking and reference display. Tradeoffs: Mongo + PG + queues, big monorepo, Chinese-first code, license forbids multi-tenant SaaS and logo removal (fine for a thesis demo), no grounding check. Read, do not fork.

Not recommended to fork: open-notebook (right product shape, MIT, but Python/FastAPI + SurrealDB means replacing the data layer, which is most of the app; borrow UX only); Onyx (enterprise-scale services, `ee` license split); LightRAG / GraphRAG / RAGFlow / R2R / kotaemon (Python/Go with their own storage; adopting them means a second runtime and a storage migration off Supabase).

Stack mismatch summary: the high-star engines are Python/Go with their own stores. Their ideas port to Postgres (FTS + RRF in SQL, heading-path column, tree index as a table), so value is as algorithm and UX reference, not as a code base.

## (c) Technique-borrow map
| Rung | Study these |
|---|---|
| V0 fixed chunks + vector | LlamaIndex / LangChain splitters, txtai (baseline) |
| V1 per-Article + breadcrumb | Docling hierarchical chunker, RAGFlow template chunking, Unstructured chunk_by_title, LlamaIndex hierarchical / auto-merging, PageIndex tree, RAG_Techniques contextual chunk headers |
| V2 hybrid FTS+RRF | R2R, Haystack hybrid retriever, txtai, Onyx; VN paper in prior recon supports hybrid |
| V3 rerank | QAnything two-stage, Haystack rankers, RAG_Techniques reranking, Dify / Onyx settings |
| V4 query rewrite | RAG_Techniques query transforms / HyDE, LangGraph rewrite node, DSPy prompt optimisation, FlashRAG pipelines |
| V5 grounding + refusal | Self-RAG (support critique), CRAG (grade then act; RAG_Techniques / LangGraph), RAGChecker and Ragas claim decomposition, AnythingLLM query mode; MiniCheck / HHEM from prior recon |
| Upload / ingest | Docling, MinerU, Marker, Unstructured, RAG-Anything (tables) |
| Citations UI | Kotaemon, Onyx, open-notebook, STORM format, RAGFlow chunk trace |
| Notebook UX | open-notebook, AnythingLLM workspaces, DeepTutor |
| Eval / ablation harness | FlashRAG (config-swappable), AutoRAG (grid), ragas, RAGChecker |
| Optional graph arm after V5 | LightRAG (best simplicity), nano-graphrag (readable), GraphRAG, HippoRAG |

## (d) Gaps
- No engine source code was opened. Borrow notes for RAGFlow, Dify, Onyx, R2R, AnythingLLM, FlashRAG, Docling chunker, Unstructured, LightRAG and LlamaIndex are [M]; verify before the PRD cites them as fact.
- No benchmark of Docling / MinerU / Marker on Vietnamese scanned legal PDFs was found; diacritic OCR quality is untested. A small bake-off is needed.
- No evidence that any of these handles legal Article hierarchy natively, and GraphRAG-family value for statute cross-references on Vietnamese law is unproven.
- Star counts are point-in-time. Topic search surfaces non-RAG viral repos, excluded.
- Licenses needing a read before reuse: Dify, FastGPT, MinerU, Onyx `ee`, Open WebUI; RAG_Techniques is non-commercial; copyleft: MaxKB (GPL-3), QAnything and Khoj (AGPL-3); PathRAG declares none.
- Not examined beyond metadata: Langchain-Chatchat, Flowise, DeepTutor, current Quivr behavior.

## Sources
GitHub API, 2026-10-14: `gh api repos/<owner>/<repo>` for every row; topic searches for `rag`, `retrieval-augmented-generation`, `graphrag`. Repo URLs follow https://github.com/<owner>/<repo>; fetched READMEs / LICENSE heads: https://github.com/VectifyAI/PageIndex , https://github.com/labring/FastGPT , https://github.com/Tencent/WeKnora , https://github.com/NirDiamant/RAG_Techniques , https://github.com/opendatalab/MinerU .
