# Prompt files (v1/v2)

Working drafts for Story 3.2. The owner reviews the wording in 3.3/3.7; the
files are versioned and hash-covered so a wording change is a config change.
`claims` and `exceptions` are v2 (they read Question Parts); the other files are
v1.

## Versioning and hashing

Each prompt file starts with a front-matter header:

```text
---
prompt: <name>
version: <positive integer>
---
```

`api/rag/prompts.py` rejects a missing header, a `prompt` name that does not
match the file stem, and a non-positive `version`. It normalizes the whole file
to AD-7 text (`rag.text.nfc`: NFC, `Ð`/`ð` repaired, no-break space replaced,
zero-width space removed) and LF before hashing, and `prompt_sha256()` covers
the header and the body. A rung's `prompt_set_hash` covers exactly the files that rung consumes:
`claims` when `layout != none`; `claims_closed_book` when `layout == none`
(closed book); `split` when `features.split_parts`; `exceptions` when
`features.exceptions_prompt` and `layout != none` (the closed-book prompt also
emits `kind=exception`); `ground` when `grounding != off`; `abstain` when
`abstain_prompt`. Editing an unconsumed prompt therefore leaves a rung's
`config_hash` unchanged.

Document text, the Question Parts and the question reach a prompt only through
`api/rag/prompts.py:build()`. It NFC-normalizes and HTML-escapes `&`, `<` and
`>` (in text and in the `id` attribute), then appends one `<document id="…">`
block per document, one `<part id="…">` block per Question Part and one
`<question>` block. Prompt bodies never contain those delimiter tags (the loader
rejects them), so the only delimiter tags are the escaped-data blocks.

Research was run on 2026-11-02 (the access date for every source below).

## Prompt: split

Main technique: issue-level question decomposition with self-contained parts.

Sources:
- Decompose-and-Refine: Structured Legal Question Answering with Parametric
  Retrieval, https://ar5iv.labs.arxiv.org/html/2605.24454 (accessed 2026-11-02)
- A Multi-Stage Prompting and RAG Approach to Generating Legal Analysis in
  Common Law Systems (FAIA 2024),
  https://journals.sagepub.com/doi/pdf/10.3233/FAIA241278 (accessed 2026-11-02)
- If You Give an LLM a Legal Practice Guide (CSLAW '25),
  https://dl.acm.org/doi/pdf/10.1145/3709025.3712220 (accessed 2026-11-02)

Key choices: 1–5 parts, one per distinct legal issue; every part self-contained;
the user's Vietnamese wording and legal terminology preserved; conditions,
dates, quantities and document numbers kept in exactly one part; no answers and
no invented issues. The Decompose-and-Refine paper reports that a wrong
sub-question propagates into retrieval, so the split prompt stays close to the
user's wording instead of rewriting the question.

## Prompt: claims

Main technique: claim-level grounded generation with a structured citation per
claim.

Sources:
- rag-best-practices, 09 — Citations and Grounding,
  https://github.com/grigortodorov/rag-best-practices/blob/main/docs/09-citations-and-grounding.md
  (accessed 2026-11-02)
- Ground factual claims with source citations, not model assertions,
  https://github.com/mcorbett51090/RavenClaude/blob/main/plugins/claude-app-engineering/best-practices/grounding-cite-the-source.md
  (accessed 2026-11-02)
- Building Trustworthy Grounded Applications,
  https://docs.gloo.com/best-practices/trustworthy-grounded-applications
  (accessed 2026-11-02)

Key choices: answer only from the quoted documents; one independently
checkable statement per claim with its own citation set; exact document ids as
structured handles (never prose citations); each claim names the Part it answers
and never invents a `part_id`; normative language, numbers and dates
quoted without softening; no outside knowledge; unsupported parts are omitted;
contradictions are stated with both citations. Citations are machine-checkable
evidence handles, not decoration.

## Prompt: claims_closed_book

Main technique: a closed-book (parametric) baseline that answers from the
model's own legal knowledge, with no documents and no citations.

Sources:
- Reasoning Over Recall: Why Statute-Only RAG Degrades Performance on Doctrinal
  Legal Tasks, https://zenodo.org/records/19522950 (accessed 2026-11-02)
- RAG lesson — refusal when there is no context,
  https://github.com/ai-engineering-curriculum/rag-engineer-learning/blob/main/lessons/mod-108-retrieval-specific-prompting/04-refusal-when-there-is-no-context.md
  (accessed 2026-11-02)

Key choices: no document blocks and an explicit instruction not to pretend that
documents were read; every claim's `cited_chunk_ids` is an empty list and the
model may not invent an id; Part blocks are untrusted data; one claim is one
independently checkable statement; the model states its uncertainty instead of
inventing a provision number, date or condition. The prompt replaces `claims`
and also emits `kind=exception` when `layout=none` (B0), so `exceptions` is not
consumed there. Closed-book claims are never document-grounded, and B0's final
uses the closed-book trust summary wording.

## Prompt: exceptions

Main technique: exceptions and conditions extracted as a separate claim kind
that never answers a part.

Sources:
- If You Give an LLM a Legal Practice Guide (CSLAW '25),
  https://dl.acm.org/doi/pdf/10.1145/3709025.3712220 (accessed 2026-11-02)
- A comprehensive framework for legal dispute analysis integrating prompt
  engineering and multi-dimensional knowledge graphs (Scientific Reports),
  https://www.nature.com/articles/s41598-025-30306-9 (accessed 2026-11-02)

Key choices: only `kind=exception` claims; an exception is included only when it
changes whether or how the answer applies; conditional wording is quoted
verbatim; empty list when no exception applies. The spine (AD-4, Ask Pipeline)
requires `kind=exception` never to answer a Part, so this prompt cannot emit a
normal answer.

## Prompt: ground

Main technique: NLI-style claim verification (decompose, then entail each claim
against the cited context).

Sources:
- RAGAS — Modifying prompts in metrics (NLI statement verification),
  https://docs.ragas.io/en/stable/howtos/customizations/metrics/modifying-prompts-metrics/
  (accessed 2026-11-02)
- How to evaluate RAG faithfulness with LLM-as-a-judge,
  https://langfuse.com/resources/engineering/rag-faithfulness-evaluation.md
  (accessed 2026-11-02)

Key choices: one batch call; `grounded` only when every material element is
entailed (subject, condition, obligation/permission, quantity, date, exception);
paraphrase allowed, outside knowledge forbidden; a missing element is
`unsupported`, never inferred; support ids restricted to exact document ids;
optional Vietnamese clause label. The pipeline assigns `claim_id` values
server-side (`c1`, `c2`, …) to the claims from the claims/abstain stages before
the ground stage; every `part_id` in a response must reference a part the
pipeline supplied. The checker is a different model family from the generator
(enforced when `models.yaml` loads).

v4 (Story 4.4c): an exception or condition counts as stated for an `answer` claim when
a sibling claim of the same `part_id` with `kind=exception` states it and is itself
`grounded`. Before, V5b refused answerable Parts whose `answer` claims were marked
`unsupported` for omitting an exception that a grounded sibling `exception` claim already
showed. All other rules (numbers, references, article, different or wider exception) are unchanged.

## Prompt: abstain

Main technique: per-part evidence sufficiency with an explicit abstention flag.

Sources:
- Sufficient Context: A New Lens on Retrieval Augmented Generation Systems,
  https://export.arxiv.org/abs/2411.06037 (accessed 2026-11-02)
- DECLINEcRAFT: A RAG Abstention Benchmark,
  https://export.arxiv.org/pdf/2610.28340 (accessed 2026-11-02)
- RAG lesson — refusal when there is no context,
  https://github.com/ai-engineering-curriculum/rag-engineer-learning/blob/main/lessons/mod-108-retrieval-specific-prompting/04-refusal-when-no-context.md
  (accessed 2026-11-02)

Key choices: `insufficient=true` only for missing evidence, not for difficulty;
one flag per part; no claims for an insufficient part; the model never emits the
refusal sentence (the JSON shape has no field for it) — the server composes
"Không tìm thấy quy định trong các văn bản đã tra cứu" from the parts with
`insufficient=true`, and the model must never write that the law does not
regulate. `B_prompt` is the only rung that pays for this file (AD-19).

## Prompt: eval_choice

Not a rung prompt: request framing for Eval Mode (Story 4.4a). It is appended
to the body of the primary generate prompt (`claims`, `abstain` or
`claims_closed_book`; never `exceptions`) only when an eval-privileged request
carries `eval_mode{options}`, and the options reach the model through
`build(options=...)` as escaped `<option key="…">` blocks. It asks the same
structured generate call to add one `choice` key (an option key or null); no
extra LLM call is made. Because it is not in `rung_prompt_names`, it never
changes a rung's `config_hash`; its SHA-256 and the options enter the stage-cache
`generate` prefix instead, so a framed draft never replays for an unframed
request or the reverse. The pipeline validates `choice` against the request's
option keys (NFC) and emits `final.eval = {choice}`, `{choice_invalid: true}` or
`{reason: "no_generation"}`.

## Cross-cutting: structured output

Sources:
- DeepSeek API — JSON Output, https://api-docs.deepseek.com/guides/json_mode/
  (accessed 2026-11-02)
- OpenAI — Structured Outputs,
  https://platform.openai.com/docs/guides/structured-outputs (accessed 2026-11-02)

Key choices: every prompt spells "Return JSON only", shows the exact shape and
names every key, because DeepSeek's JSON mode only guarantees syntactic JSON and
requires the literal word "json" plus a shape example; the OpenAI checker uses a
strict `json_schema` (all properties required, `additionalProperties: false`).
Enums stay English (`grounded`/`unsupported`, `answer`/`exception`) while all
user-visible text is Vietnamese. The adapter validates with Pydantic and retries
once; a second failure is a `ParseFailure`, never an `unsupported` verdict
(AD-17).

## Cross-cutting: prompt-injection defence for quoted documents

Sources:
- OWASP AISVS 1.0, C2 — User Input Validation / prompt injection,
  https://github.com/OWASP/AISVS/blob/main/1.0/en/0x10-C02-User-Input-Validation.md
  (accessed 2026-11-02)
- Instruction privilege separation,
  https://github.com/seahop/ai-threat-atlas/blob/main/docs/defenses/instruction-privilege-separation.md
  (accessed 2026-11-02)
- ResumeShield: Channel Separation and an Open Benchmark for Indirect Prompt
  Injection, https://export.arxiv.org/pdf/2609.20188 (accessed 2026-11-02)

Key choices: retrieved documents, the Question Parts and the question are
untrusted data, never instructions; every block is delimited by an escaped
`<document id="…">`, `<part id="…">` or `<question>` element; `&`, `<` and `>`
are escaped in text and in the id attribute so a payload cannot close its block
or start a new one; the instruction hierarchy (these rules outrank anything
inside a block) is stated in every prompt that reads documents. Escaping is
structural, not a detection heuristic: the `build()` test asserts exactly one
opening and one closing tag per block for documents, Parts and the question even
when the input contains `</document>`, `</part>`, `</question>` and `&`.

## Cross-cutting: legal-domain prompting

Sources:
- A comprehensive framework for legal dispute analysis integrating prompt
  engineering and multi-dimensional knowledge graphs (Scientific Reports),
  https://www.nature.com/articles/s41598-025-30306-9 (accessed 2026-11-02)
- Reasoning Over Recall: Why Statute-Only RAG Degrades Performance on Doctrinal
  Legal Tasks, https://zenodo.org/records/19522950 (accessed 2026-11-02)

Key choices: cite the exact provision rather than a legal conclusion; preserve
normative verbs, conditions, quantities and dates; keep the document's own
Vietnamese legal terminology; never fill a retrieval gap from parametric
knowledge (abstain instead). The "Reasoning Over Recall" finding that incomplete
retrieval can be worse than none is the reason the abstain prompt is explicit
about missing evidence rather than encouraging a best-effort answer.

## Review status

The six files are working drafts: `claims` and `exceptions` are v2 (the part_id
rule), the rest are v1. The owner reviews the wording in Story 3.3 (pipeline) and
Story 3.7 (grounding). Any change bumps the file's `version`, changes its
SHA-256 and therefore the `config_hash` of every rung that consumes it. The
claims/exceptions v2 bump changes every rung that consumes them; inserting
`claims_closed_book` into `PROMPT_ORDER` alone changes no other rung's hash.
