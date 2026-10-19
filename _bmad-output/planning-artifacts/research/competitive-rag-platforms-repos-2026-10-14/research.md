# Competitive + technical recon: RAG / "chat with docs" platforms, repos, VN legal products
Run date: 2026-10-14. Mode: native web research (WebSearch/WebFetch/`gh api`), headless. Type: competitive + technical, explore. Evidence only, no product decisions.
Evidence grades: **[P]** = primary (GitHub API / repo README / vendor page fetched this run); **[S]** = secondary (search-result summary or third-party blog, not verified against vendor docs).
GitHub stats were pulled with `gh api` on 2026-10-14.

## 1. Platform UX: citations, trust, refusal, partial answers

| Platform | Citation pattern | Trust / grounding indicator | Refusal / partial | Grade |
|---|---|---|---|---|
| NotebookLM | Inline numbered [1][2] after claims; click jumps to exact passage in source panel (left panel lists sources, toggleable) | No score; trust is implied by "answers only from your sources" | When sources lack the answer it should say so; reports of "source blindness" and plausible gap-filling after the Feb 2026 base-model change | [S] [1][2][3] |
| Perplexity | Numbered footnotes inline next to each claim -> source cards; domain chips, Links tab, "wrong sources" feedback | No grounding score | n/a | [S] [4] |
| ChatGPT (web/file) | Publisher chips on claims, claim-anchored popover with 1/N paging, Sources sidebar | None | n/a | [S] [4] |
| Lexis+ with Protege (LexisNexis) | Citations backed by Shepard's validity checking | Citation-status signal, not a per-answer score | Stanford study: Lexis+ AI hallucinated >17% of queries despite "hallucination-free" marketing | [S] [5][6] |
| CoCounsel / Westlaw (Thomson Reuters) | KeyCite status flags (red/yellow/blue) on cited authorities; "Unverified" tag on citations that cannot be verified; "citation ledger" traceable in one click | **Per-citation status flag** (good law / questionable / unverified) | Westlaw AI-Assisted Research hallucinated >34% in Stanford study | [S] [7][8][6] |
| Harvey | Not established. Searches returned only feature-comparison blogs, no UI detail | - | - | gap |
| Kotaemon | In-browser PDF viewer with highlights; citations show relevance score | **Warning shown when retrieval returns low-relevance articles** (retrieval-level signal, not generation-level) | No explicit groundedness score documented | [P] [9] |
| RAGFlow | "Grounded citations", quick view of key references, traceable chunks | Marketed as reduced hallucination | - | [P] [10] |
| AnythingLLM | Source citations in chat UI | none documented | query-mode refusal not confirmed in README | [P] [11] |
| Open Notebook | Answers cite sources/notes/insights (NotebookLM-like) | none documented | - | [P] [12] |
| Vectara (product) | - | **Factual Consistency Score 0-1 returned with every Query API call** (HHEM-2.1) | - | [P] [13] |
| Verba | - | - | Project discontinued, repo archived | [P] [14] |
| Open WebUI, Dify, Onyx, Quivr | Not examined in depth | - | - | gap |

### Trust-label placement patterns observed
1. **Inline claim-level marker (NotebookLM, Perplexity, ChatGPT):** numbered chip right after the claim; hover/click opens the passage. The marker is a source pointer, not a trust verdict. Granularity = claim/sentence.
2. **Per-citation status badge (Westlaw/KeyCite flags, "Unverified" tag):** trust attaches to each cited authority as a colored flag next to the citation. Granularity = citation, and it carries a verification result, not just a link.
3. **Per-answer score returned as metadata (Vectara FCS 0-1):** trust is an answer-level number delivered with the response for the developer or UI to render. Granularity = whole answer. (The project's locked "no percentage score" decision departs from this pattern.)
4. **Pre-answer retrieval warning (Kotaemon "low relevant articles" notice):** a banner on the response when retrieval confidence is low, independent of the generated text. Granularity = response; signal source = retrieval.
5. **Static disclaimer / verify-yourself line (AI Luat, luatvn-ai: "may contain errors, cross-check the original"):** same text on every answer; no variable trust signal. Granularity = product-wide.
6. **Citation-as-deep-link-to-original (AI Luat, luatvn-ai):** every citation links to the Article/Clause of the source text, with effective date mentioned in prose.

Not observed in any examined product: a three-level categorical label that names the unsupported parts of a partially answered response. No source found describing a competitor doing "partially grounded, naming unsupported parts" (absence within this search depth; not exhaustive).

## 2. GitHub repos (stars/licence/activity from `gh api`, 2026-10-14)

| Repo | Stars | Licence | Language/stack | Last push | Notes |
|---|---|---|---|---|---|
| langgenius/dify | 158,441 | Modified Apache-2.0 (multi-tenant restriction without written permission) | TypeScript/Python platform | 2026-10-14 | Workflow platform, not a clonable app |
| open-webui/open-webui | 155,626 | Custom "Open WebUI License" (read before reuse) | Python/Svelte | 2026-10-14 | General chat UI |
| supabase/supabase | 111,524 | Apache-2.0 | TS | 2026-10-14 | Platform monorepo |
| infiniflow/ragflow | 92,201 | Apache-2.0 | Go/Python, own deep doc parsing | 2026-10-14 | Heavy multi-service stack |
| Mintplex-Labs/anything-llm | 67,054 | MIT | React/Vite + Node Express; PGVector supported | 2026-10-14 | Multi-user (Docker only) |
| lfnovo/open-notebook | 40,174 | MIT | Next.js/React frontend, Python FastAPI, SurrealDB, LangChain | 2026-10-13 | NotebookLM clone with citations; DB is SurrealDB not Postgres; optional password only |
| The-Vibe-Company/quivr | 39,586 | MIT | Go, API-focused | 2026-10-14 | Now a corpus/API service, not the old Quivr app |
| mckaywrigley/chatbot-ui | 33,336 | MIT | Next.js/TS + Supabase | 2024-08-03 | Stale 2+ years |
| onyx-dot-app/onyx | 32,449 | MIT core + enterprise "ee" dirs under separate licence | Python/Next.js | 2026-10-14 | Enterprise search |
| vercel/ai | 27,309 | Apache-2.0 | TS SDK | 2026-10-14 | `useChat` message parts; `source-url` parts for citations [15] |
| Cinnamon/kotaemon | 25,805 | Apache-2.0 | Python/Gradio | 2026-07-14 | Best citation UX; not TS |
| vercel/chatbot | 20,996 | Apache-2.0 | Next.js/TS, AI SDK, auth | 2026-07-08 | Chat shell with auth/history; no RAG built in |
| langchain-ai/langchainjs | 18,267 | MIT | TS | 2026-10-14 | Library |
| weaviate/Verba | 7,697 | BSD-3 | Python | archived | Discontinued |
| ragapp/ragapp | 4,446 | Apache-2.0 | TS/Python | 2025-01-22 | Stale |
| run-llama/LlamaIndexTS | 3,082 | MIT | TS | 2026-03-11 | **Archived** |
| langchain-ai/langchain-nextjs-template | 2,539 | MIT | Next.js | 2026-10-12 | Active starter with retrieval templates |
| run-llama/create-llama | 1,490 | MIT | Python CLI | 2025-07-16 | Stale |
| supabase-community/chatgpt-your-files | 516 | none declared | Next.js + Supabase pgvector + Edge Functions + RLS + auth | 2026-05-12 | Workshop; no citations, no hybrid; gpt-3.5 era [16] |
| vercel-labs/ai-sdk-preview-rag | 409 | MIT | Next.js + AI SDK + Drizzle + Postgres | 2026-04-19 | **Archived**; tool-call RAG, no citations |
| vercel/ai-sdk-rag-starter | 280 | none declared | Next.js | 2025-07-16 | Stale |

Capability matrix (only where verified in README/docs this run; "?" = not verified):

| Repo | Citations | Hybrid | Streaming | Upload | Auth |
|---|---|---|---|---|---|
| vercel/chatbot | no (not RAG) | no | yes | partial | yes |
| Vercel KB "RAG + citations" guide (pattern, not a repo) | yes ([id] tags + source-url parts) | rerank, not FTS fusion | yes | ingest workflow | ? |
| chatgpt-your-files | no | no | yes | yes | yes (Supabase, RLS) |
| ai-sdk-preview-rag | no | no | yes | no | no |
| open-notebook | yes | "full-text and vector" | ? | yes | password only |
| Kotaemon | yes (PDF highlight, scores) | yes | ? | yes | yes (multi-user) |
| RAGFlow | yes | yes | ? | yes | yes |
| AnythingLLM | yes | ? | ? | yes | yes (Docker) |

### Clone/adapt shortlist (stack-fit = Next.js/TS + Supabase pgvector + Vercel Hobby; score 1-5)

| Repo | Stars | Licence | Fit | What you get | What you'd rip out |
|---|---|---|---|---|---|
| vercel/chatbot | 20,996 | Apache-2.0 | 4 | Next.js/TS chat shell: AI SDK streaming, auth, chat history, message-part rendering; deployable on Vercel; the AI SDK `source-url` part is the slot for citations | Its DB/ORM and storage defaults (swap to Supabase); artifacts feature; no retrieval at all (you build RAG) |
| Vercel KB guide "RAG + citations" + vercel/ai | 27,309 | Apache-2.0 | 4 | `[id]` tag + `source-url` streaming pattern, rerank step, ingest as durable workflow; a documented reference rather than a repo | Neon/Upstash assumed; replace with Supabase |
| supabase-community/chatgpt-your-files | 516 | none declared (treat as unlicensed; study, do not copy verbatim) | 3 | Exact stack alignment: Supabase Auth, RLS, Storage upload, pgvector, SQL RPC retrieval | Edge-function embedding (gte-small), markdown splitter, gpt-3.5 chat, vector-only search |
| langchain-ai/langchain-nextjs-template | 2,539 | MIT | 3 | Active Next.js/TS retrieval template with streaming | LangChain abstractions; weak on citation UX |
| lfnovo/open-notebook | 40,174 | MIT | 2 | Closest product analogue to NotebookLM (notebooks, sources, citations, notes); UI ideas | Python FastAPI backend, SurrealDB, LangChain, podcasts; conflicts with Postgres and "Python only for eval" |
| AnythingLLM | 67,054 | MIT | 2 | Node backend, citations, workspaces, PGVector option | Custom Express+Vite stack, own doc collector; not Next.js |
| mckaywrigley/chatbot-ui | 33,336 | MIT | 2 | Next.js + Supabase chat UI with auth | Stale since 2024-08; pre-modern AI SDK patterns |
| Cinnamon/kotaemon | 25,805 | Apache-2.0 | 1 (code) / 5 (UX reference) | Reference for PDF-highlight citations, relevance score, low-relevance warning | Everything (Python/Gradio); UX study only |
| RAGFlow | 92,201 | Apache-2.0 | 1 | Deep document parsing, traceable chunks | Entire heavyweight stack; beyond Vercel Hobby |

Evidence-only observation: no examined repo implements RRF over pgvector halfvec + FTS or a per-claim grounding label; each candidate supplies a shell (auth, streaming, upload, citation rendering) while retrieval and grounding remain to be built. LlamaIndex TS is archived and create-llama is stale, so neither is a current base.

## 3. Vietnamese legal products and repos

| Name | Type | Facts | Grade |
|---|---|---|---|
| AI Luat / AI phap luat (LuatVietnam) | Commercial; integrated in the National Legal Portal | Launched 2024-05-12 as v1.0; 38 legal fields; daily updates; "Cau tra loi luon co can cu phap ly, lien ket den dieu, khoan cua van ban goc" (answers always carry legal basis linked to Article/Clause of original); in-prose citing e.g. "Dieu 17 Nghi dinh 81/2018/ND-CP" with effective dates; disclaimer that it "may err or be mistaken" | [P] [17][18][19] |
| chatluat.com | Unknown | Fetch failed (HTTP 525); only a search snippet claims clause citations to currently effective documents | [S]/gap [20] |
| thuvienphapluat.vn AI | Commercial | Not verified: searches surfaced the corpus (used by others) but no product page describing AI answer UX | gap |
| helloquocbao/luatvn-ai | Repo, 0 stars, educational-use licence | Python 3.12, SQLite FTS5 + LanceDB, Ollama Qwen3-8B, e5-small + Vietnamese cross-encoder; BM25+vector RRF then rerank; 573,851 docs / 1.86M article passages; streaming with `[1][2]` citations deep-linked to thuvienphapluat; "not legal advice, cross-check"; expired docs deprioritised, not excluded | [P] [21] |
| hienlh/vn-legal-rag | Repo, 1 star, MIT | Description: knowledge-graph legal RAG, "76.3% hit rate" | [P] [22] |
| Others (Banh-Van-Hiep/vietnamese-legal-rag, BPhuc2749/*, Senju14/r2ai-legal-assistant, TanNguyen234/VietLex-Tech-Spec) | 0-2 stars, mostly no licence | Student/competition-grade (hybrid + rerank, FastAPI/Gradio, LangGraph); none a polished reference | [P] [22] |
| Paper: Vietnamese Legal IR in QA (arXiv 2409.13699) | Academic | ~1.3M articles, 2,081 test questions; BM25 + BKAI bi-encoder hybrid beat either alone (Recall@1 0.78 vs 0.65 BM25 / 0.74 dense); article-structured processed data beat raw (0.86 vs 0.80); 0.98 recall with LLM re-rank | [P] [23] |
| Paper: Agentic RAG legal advisory chatbot (SCITEPRESS 2025) | Academic | 54,000 docs, 1,247 queries, 82.3% accuracy | [S] [24] |
| VLSP 2026 DRILL shared task | Benchmark | 3,000+ citizen legal questions over 59,636 documents; retrieve statutory Articles | [S] (search snippet of [23]) |

Not found: any Vietnamese product showing a graded trust label or naming unsupported parts of an answer; examined products rely on Article/Clause links plus a generic disclaimer. Zalo legal QA was not found (gap).

## 4. Grounding / attribution checkers (UX and pattern input)

| Tool | Pattern | Facts | Grade |
|---|---|---|---|
| Vectara HHEM-2.1 | Response-level Factual Consistency Score 0-1 attached to every query | HHEM-2.1-Open on Hugging Face; 4,096-token context; consumer GPU, under 1.5 s on desktop CPU; English, French, German (no Vietnamese stated) | [P] [13] |
| MiniCheck / Bespoke-MiniCheck-7B | Sentence/claim vs grounding document -> binary supported/unsupported | MiniCheck-FT5 (770M) matches GPT-4 accuracy at ~400x lower cost; benchmark LLM-AggreFact; Bespoke-7B about 200 ms on one GPU; Vietnamese/multilingual support not stated | [P] [25][26] |
| RAGAS faithfulness | Decompose answer into claims, verify each against context, report ratio | Not fetched this run; described from prior knowledge, unverified here | unverified |

Takeaway (evidence): established runtime patterns are per-claim binary support and a scalar per answer. None of the sources examined reports Vietnamese validation, so checker accuracy on Vietnamese would have to be measured, not assumed.

## Gaps and caveats
- Harvey UI, and Perplexity/ChatGPT/NotebookLM UX, come from secondary summaries; not checked against vendor docs or screenshots.
- Open WebUI, Dify, Onyx, current Quivr citation behaviour not examined.
- GitHub "NOASSERTION" licences resolved by reading LICENSE heads: vercel/chatbot and vercel/ai are Apache-2.0; Dify is modified Apache-2.0; Open WebUI has a custom licence; Onyx has enterprise-licensed "ee" directories.
- Star counts are point-in-time; open-notebook showed 32.1k in a search snippet vs 40,174 via API (API used).
- Vietnamese-law GitHub repos have negligible adoption; none verified to run.

## Sources
[1] https://freeacademy.ai/es/lessons/notebooklm-grounded-qa-citations
[2] https://www.baytechconsulting.com/blog/google-notebooklm-2025
[3] https://toolnavs.com/article/1917-notebooklm-answer-doesnt-cite-or-doesnt-match-first-check-the-source-scope
[4] https://aiuxplayground.com/teardowns/compare/trust-privacy-settings ; https://llmpulse.ai/blog/how-perplexity-works/
[5] https://www.haqq.ai/blog/lexis-plus-ai-review-vs-westlaw.html
[6] https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries ; https://arxiv.org/pdf/2405.20362
[7] https://www.thomsonreuters.com/en-us/help/drafting-assistant/westcheck/keycite-status-flags.html
[8] https://www.claudeainews.com/news/thomson-reuters-anthropic-claude-cocounsel
[9] https://github.com/Cinnamon/kotaemon
[10] https://github.com/infiniflow/ragflow
[11] https://github.com/Mintplex-Labs/anything-llm
[12] https://github.com/lfnovo/open-notebook
[13] https://www.vectara.com/blog/hhem-2-1-a-better-hallucination-detection-model/
[14] https://github.com/weaviate/Verba
[15] https://vercel.com/kb/guide/building-ai-chat-app-with-rag-and-citations-on-vercel
[16] https://github.com/supabase-community/chatgpt-your-files
[17] https://aiphapluat.luatvietnam.vn/
[18] https://luatvietnam.vn/linh-vuc-khac/so-sanh-cau-tra-loi-cua-chat-gpt-va-ai-luat-883-99328-article.html
[19] https://phapluat.gov.vn/ai-phap-luat/ai-luat-luat-vietnam-vn
[20] https://chatluat.com/
[21] https://github.com/helloquocbao/luatvn-ai
[22] GitHub search `gh search repos "vietnamese legal rag"` (2026-10-14), e.g. https://github.com/hienlh/vn-legal-rag
[23] https://arxiv.org/html/2409.13699v1
[24] https://www.scitepress.org/PublishedPapers/2025/137354
[25] https://arxiv.org/abs/2404.10774
[26] https://docs.bespokelabs.ai/models/bespoke-minicheck
GitHub API data: `gh api repos/<owner>/<repo>` on 2026-10-14 for all repo rows.
