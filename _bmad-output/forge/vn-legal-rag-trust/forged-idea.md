# Forged idea: Vietnamese legal RAG with trust labels

**Status:** HARDENED, 2026-10-14. Solo developer. Project 3 (IT3943) covers 10 weeks and about 70% of the work. The graduation thesis follows in 5–6 weeks and covers the remaining 30%.

**Sources:**
- Research: `planning-artifacts/research/technical-model-selection-…-2026-10-13`, `academic-lit-rag-trust-benchmarks-2026-10-14`.
- Data: `work/questions/civil/`.

## Core claim
A Vietnamese legal Q&A RAG system (Civil and Family law) that answers every part of a question honestly, with citations. A part that has a legal basis is answered and cited. A part without a basis is stated as not found in the corpus and is never invented. Each answer carries a trust label. An ablation ladder shows how much each technique improves the system, and every technique records its tradeoff.

## Locked decisions
- **Trust labels (runtime):** 3 levels: *Fully grounded* / *Partially grounded* (names the unsupported parts) / *Refused*. No percentage score.
  - The labels come from a per-claim grounding check.
  - *Partially grounded* is evaluated only indirectly, by accuracy per label bucket.
- **Ablation ladder:** each rung changes one factor, with fixed model, prompt and temperature 0. Every run logs its config, commit and results.

  | Rung | Change |
  |---|---|
  | V0 | Fixed-size chunks, vector search only |
  | V1a | Chunk per Article |
  | V1b | Add a hierarchy breadcrumb to each chunk |
  | V2a | Hybrid search with Postgres FTS (`simple` config, `ts_rank_cd`), fused with RRF |
  | V2b | Real BM25, only if the keyword leg is weak |
  | V3 | Rerank API |
  | V4 | Query rewrite, including follow-up questions |
  | V5 | Per-claim grounding check, labels, refusal |

- **Chunking:** a pluggable strategy.
  - Legal-structure chunker: Part/Chapter/Section/Article/Clause. A long Article is split by Clause, and tiny Clauses are merged.
  - Generic fallback: recursive by heading, then paragraph, with overlap.
  - Everything downstream of chunking is domain-agnostic.
  - Retrieval is scored at (law_id, article_id). A chunk counts as a hit if it overlaps the gold Article, so the metric is independent of how chunks are cut.
- **Anthropic-style contextual retrieval:** only if the error analysis after V3 shows chunks missing context. It may then be applied only to cross-referencing chunks.
- **Law versions:** current law is the default.
  - Repealed law is used only on a signal: a year, an old law's name, or an event dated before the new law took effect.
  - A version note and a follow-up suggestion are shown.
  - A clarifying question is asked only when the two versions differ and the time signal is ambiguous.
  - Effective-status metadata enforces 0 repealed-law citations.
- **Models:** each provider sits behind an adapter.

  | Role | Model |
  |---|---|
  | Generator and query rewriter | `deepseek-flash`, with batch eval run off-peak |
  | Runtime grounding checker | `gpt-5.4-nano`, with Structured Outputs, from a different family than the generator |
  | Embedding | API bake-off: Qwen3-Embedding-8B and BGE-M3, with OpenAI 3-large as the reference. Dimensions 1024 vs 3072 (halfvec) are tested as a factor |
  | Rerank | API bake-off: hosted bge-reranker-v2-m3 vs Voyage rerank-2.5, with RRF-only as the baseline |
  | Eval judge | Vượng + Claude |

- **Evaluation:**

  | What | How |
  |---|---|
  | Retrieval | Recall@k and MRR by script |
  | True/false and multiple-choice | Exact match on a structured short-answer field |
  | Refusal and labels | By script |
  | Free-text answers (64% of dev) | LLM compares the answer with the gold answer; token overlap is kept as a secondary metric only |
  | RAGAS faithfulness | Only at milestones, using a model different from the grounding checker |
  | Human calibration | Vượng + Claude grade 50–100 answers to calibrate all automatic graders |

  The test set is run only once or twice, at the end.
- **Targets:** pre-registered on dev, revisable once after V0 with the reason recorded.

  | Metric | Target | Published reference |
  |---|---|---|
  | Hallucination per response | ≤ 5% | Commercial legal tools 17–33%; best research systems under 10% |
  | Correct refusal | ≥ 16/18 dev and ≥ 30/35 dev+test | RGB best 45% |
  | False refusal | ≤ 10% | Principle: errors cost asymmetrically, about 2:1 |
  | Citation precision | ≥ 90% | ALCE about 82% |
  | Recall@5 per Article | ≥ 0.80 and above V0 | VLSP best about 0.74–0.77 on a corpus about 1,000× larger |
  | Repealed-law citations | 0 | — |
  | Answer accuracy | Reported only | — |

- **Stack:** Next.js (with polished, easy-to-use, attractive UI/UX), Supabase cloud free tier during development too, Vercel Hobby, and Node/TS. Python is used only for evaluation.
- **Scale practices:**
  - One Postgres store.
  - HNSW index on halfvec.
  - A generated tsvector column with a GIN index.
  - RRF inside a single SQL function.
  - Indexed metadata columns (law, article, effective status).
  - Idempotent ingest keyed by content hash.
  - A stateless API with streaming.
  - Experiment tables are dropped after measurement because of the 500 MB limit.
  - The project is woken up before demos (it auto-pauses after 7 days).
- **Conversation:** stateless server. The client sends the last 3 turns, the rewriter produces a standalone question, and Supabase stores history for the UI only. There is no long-term memory or summarization.
- **Phase split:**
  - **Project 3 (10 weeks):**
    - Week 1: ingest and review the Excel file.
    - Week 2: evaluation harness, V0, embedding bake-off.
    - Week 3: V1–V2.
    - Week 4: V3 and error analysis.
    - Week 5: generation.
    - Week 6: V5.
    - Week 7: V4.
    - Weeks 8–9: UI.
    - Week 10: full dev run and report.
    - Human grading and report writing are spread across every week.
    - If the schedule slips, push V4 to the thesis phase and never cut V5.
  - **Thesis phase:**
    - Table handling: vision LLM at ingest. Project 3 measures only the baseline on probe_table.
    - Harden follow-up conversation.
    - Extend human grading to 100+ answers.
    - Run the locked test set.
    - Run retrieval over all 1,091 questions.
    - Optional experiments: contextual retrieval (b), Vietnamese_Reranker on the local GPU (offline only), and a generality check on 2–3 non-legal documents. GraphRAG or agentic RAG only if time remains.
- **Data:** the 6 scanned PDFs are noise documents. Vượng converts them to text PDFs, and only their Article counts are checked. civil_review.xlsx is pending Vượng's review. The corpus gets one more review after the architecture is locked.
- **Report stance:** no option is perfect, only one that fits the acceptable level of risk. Every technique states its tradeoff.

## Rejected
- **Percentage confidence score:** it needs calibration, so it is overengineering.
- **Asking back by default on law versions:** it fails the version gold answers, which expect current law, and adds friction. Showing both versions confuses users.
- **Self-hosted rerank in the live system:** it saves no money and adds infrastructure plus a Python runtime.
- **Running Supabase locally in Docker:** it uses too much RAM.
- **Elasticsearch:** it has no lasting free tier and adds a second store to keep in sync.
- **PGroonga:** its score is TF only, not BM25.
- **Token overlap as the main free-text metric:** it is unreliable for Vietnamese paraphrases.
- **LLM reranker:** seconds of latency, unproven on small models and Vietnamese.

## Open
- Supabase hosts no verified real BM25 extension. `pg_textsearch` is BM25 for PG 17/18 on Tiger Cloud, and it is unconfirmed on Supabase. Check with `select * from pg_available_extensions`.
- Per-model Vietnamese quality scores were not found, so the bake-offs decide.
- No published false-refusal baseline was found.
