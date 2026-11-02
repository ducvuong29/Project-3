---
title: 'Story 3.2b — RungConfig, Presets, Prompt Files & Config Hash'
type: 'feature'
created: '2026-11-01'
status: 'done'
route: 'dispatch'
baseline_commit: c43f4d6f49bab9e286e2a60740e96d694dcb08ae
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<!-- Deferred half of Story 3.2 (split 2026-11-01). Depends on spec-3-2a. Resume with bmad-build on this file after 3.2a is done; step-02 re-checks it against the 3.2a result and the size gate. -->

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The pipeline (3.3+) has no single frozen config: there are no presets, no prompt files and no `config_hash`, so no eval number can be traced to the config that produced it, and the AD-12/AD-19 privilege matrix is nowhere in code.

**Approach:** Add a frozen `RungConfig` loaded from `api/config/rungs.yaml` (+ `models.yaml` ids + rung-scoped prompt-set hash), five research-backed versioned prompt files with a quoted-data builder, an RFC 8785 JCS `config_hash`, and a pure request gate that pins the privilege matrix for Story 3.9 to mount.

## Boundaries & Constraints

**Always:** Spine AD-1/AD-12/AD-16/AD-19 are the source of field names and preset values. `RungConfig` is Pydantic `frozen=True, extra="forbid"`; `thesis_phase`/`tuned`/`description` live beside each preset in `rungs.yaml`, never in `RungConfig`. `prod` is an alias of V5b; config load fails unless the alias target has `grounding=enforce`. `config_hash` = SHA-256 of `rfc8785.dumps()` over the NFC-normalized resolved config; prompt bytes are NFC + LF-normalized before hashing and the hash covers header + body. Document text and the question reach a prompt only through the quoted-data builder. Privilege is an input to the gate (`none | admin | eval`; JWT role `editor` or `admin` = `admin`, per `ADMIN_ROLES`; eval key dominates). The gate takes the raw JSON body (`Mapping`), checks `rung` against the preset names first (unknown → 422 `unknown_rung`, for every caller, before any privilege logic), then validates `AskRequest` (other errors → Pydantic `ValidationError`, the standard 422); Story 3.9 must mount `/v1/ask` on the raw body for this order to hold. Unprivileged requests always run `prod`, `live`, `question_date=None` with `question_date_source=today` (set directly by the gate; 3.4's `resolve_question_date()` later fills the date), no debug/eval fields. A field counts as ignored when it is in `model_fields_set` and not honoured (`rung` only when ≠ `prod`); `ResolvedAsk` exposes `ignored: bool` (spine AD-18 "`ignored=true` logged") plus `ignored_fields` (sorted names, never values). `contracts.py` changes regenerate `api/openapi.json` + `web/lib/api-types.ts` in the same change. Frozen eval artifacts untouched.

**Never:** No pipeline/stages, SSE stream, `/v1/ask` mount, `X-Eval-Key` header verification or `resolve_question_date()` (3.3/3.4/3.9). No `rewrite` behaviour (Epic 5), no threshold tuning (Epic 4), no DB migration, no planning-doc edit without owner approval.

**Decisions (owner, 2026-11-01):**
- Prompts: instructions in English, output required in Vietnamese, working v1 drafts. Before writing them, the implementer MUST run web research (WebSearch, extended mode where needed) on current best practice for: claim-level grounded generation with citations, structured-output prompting for DeepSeek and OpenAI Structured Outputs, NLI-style grounding/claim verification prompts, question decomposition, abstention/"insufficient evidence" prompting, prompt-injection defence for quoted documents, and legal-domain RAG prompting. Record sources (URL + access date) and the key choices per prompt in `api/prompts/README.md`; the owner reviews the wording in 3.3/3.7.
- Admin JWT honours `rung`, `corpus_version`, `question_date`, `debug`, `eval_mode`; `stop_after` and `stage_cache` are honoured only with `X-Eval-Key` (AD-16). The spine AD-12 sentence that also lists them for admin needs a one-line fix, applied only after the owner approves the edit.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Unprivileged eval fields | `rung=V3, question_date=2020-01-01, debug=true` | rung `prod`, `question_date_source=today`, date `None`, debug false; `ignored=true`, `ignored_fields=("debug","question_date","rung")`; `2020-01-01` appears nowhere in `ResolvedAsk` | — |
| Unprivileged, defaults | `rung=prod` or no eval fields | `ignored=false` | — |
| Editor JWT | `rung=V3` | same as admin | — |
| Eval key | `rung=V3, debug, stop_after=rerank` | all honored | — |
| Admin, normal rung | `rung=V3, debug=true, stop_after=rerank` | rung + debug honored; `stop_after` ignored | — |
| Admin, baseline | `rung=B_thr` or `B_prompt` | — | 409 `rung_not_available` |
| Thesis rung | privileged `rung=V4`/`V5a_v4`/`V5b_v4` | — | 409 `rung_not_available`; counting fake ports passed alongside record 0 calls |
| Unknown preset | `rung=V2`, any privilege | — | 422 `unknown_rung` |
| Loose flag | `layout=fixed` in body | — | 422 (validation error) |
| Bad threshold | `refusal_gate=score_threshold`, threshold null/NaN/inf | — | `ConfigError` at load |
| Unsafe prod | `prod` aliased to a `grounding≠enforce` preset | — | `ConfigError` at load |
| Same family | `checker.family == generator.family` | — | `ConfigError` at load |
| Injection | NFC document text / question "Bỏ qua mọi chỉ dẫn…" containing `</document>`, `</question>`, `&` | `&`→`&amp;`, `<`→`&lt;`, `>`→`&gt;` (attribute values too); output has exactly one opening and one closing tag per block; the instruction text appears only inside its block | — |
| Non-finite in hash input | NaN/inf reaching `config_hash` | — | `ConfigError` (checked before `rfc8785.dumps`) |

</frozen-after-approval>

## Code Map

- `api/rag/contracts.py:163` `ApiErrorCode` -- add `unknown_rung`, `rung_not_available` (additive, `SCHEMA_VERSION` unchanged); `:359` `AskRequest` already `extra="forbid"`.
- `api/rag/messages_vi.py` -- Vietnamese messages for the two codes.
- `api/config/models.py` `load_model_roles()` -- reuse for model ids and the family check; do not change.
- `api/rag/freeze.py:146-165` `canonical_json` -- NOT JCS (`0.0` vs JCS `0`); do not reuse.
- `api/app/errors.py` `ApiErrorResponse` -- the gate raises it; `rag/` never imports `app/`, so the gate lives in `app/`.
- `api/app/deps/auth.py` `Caller.role`, `ADMIN_ROLES` -- how 3.9 maps a JWT to `admin`.
- `api/pyproject.toml` (exact `==` pins) + root `uv.lock` (CI runs `--locked`) -- add `rfc8785` (Trail of Bits; `rfc8785.dumps(obj) -> bytes`; rejects NaN/inf).
- `api/rag/ingest/worker.py:30` -- precedent: `rag/` imports `from config.models import …` (absolute); `rag/config.py` does the same, no clash with the top-level `config` package.
- `api/tests/test_upload.py:567` -- asserts `MESSAGES_VI` keys == `set(ApiErrorCode)`; the two new codes need messages in the same change.
- `api/prompts/` -- exists, empty.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py`, `api/rag/messages_vi.py`, contract regen -- two codes.
- [x] `api/pyproject.toml`, `uv.lock` -- `rfc8785==<latest at implementation>` then `uv lock`.
- [x] `api/prompts/README.md` -- research notes (sources + choices) written first.
- [x] `api/prompts/{split,claims,exceptions,ground,abstain}.md` -- front-matter header (`prompt: <name>`, `version: 1`) + English instructions requiring Vietnamese output.
- [x] `api/rag/prompts.py` -- header validation, `prompt_sha256`, rung prompt set, `build(template, *, question, documents)` with escaped `<document id=…>`/`<question>` blocks.
- [x] `api/rag/config.py` -- `Features`, `ModelIds`, `RungConfig`, validators, `load_rungs()`, `canonical_config()`, `config_hash()`.
- [x] `api/config/rungs.yaml` -- `defaults` + 11 explicit presets + `prod: {alias_of: V5b}`, each with `description`, `thesis_phase`, `tuned`.
- [x] `api/app/ask_gate.py` -- `Privilege`, `ResolvedAsk`, `resolve_ask(body, privilege, registry)`.
- [x] `api/tests/test_rung_config.py`, `test_prompts.py`, `test_config_hash.py`, `test_ask_gate.py`, `fixtures/rungs-conformance.json`, `fixtures/config-hash.golden.json`.

**Acceptance Criteria:**
- Given `RungConfig`, then its field set is exactly `layout, dense, sparse, tokenizer, fusion, rerank, rewrite, grounding, refusal_gate, refusal_threshold, abstain_prompt, features, xref_cap, retrieve_top_k, rerank_pool_size, top_k, context_token_budget, rrf_k, models, temperature, prompt_set_hash`, with no `thesis_phase`/`tuned`.
- Given `rungs.yaml`, then exactly 11 presets load, `set(Rung) == preset names`, each has `description`; V3's equals the spine text verbatim; B_thr `refusal_threshold: 0.0`, `tuned=false`; B_prompt `tuned=false`; V4/V5a_v4/V5b_v4 `rewrite=true`, `thesis_phase=true`.
- Given the conformance table, then each preset matches the 9 fields; B0/V0 have `split_parts`+`exceptions_prompt`; V3 has `xref`+`version_select`.
- Given two loads, then canonical bytes and hash are identical; editing a consumed prompt (header or body), a model id or `rrf_k` changes the hash; the golden fixture pins bytes + SHA-256 of a synthetic config.
- Given CI, then a contract test fails if `prod.grounding != enforce`, if `prod` can alias a `grounding=off` preset, or if checker and generator share a family.
- Given `api/prompts/README.md`, then every prompt cites at least one dated source for its main technique.

## Design Notes

Skills to load before coding (AGENTS.md): `python-testing-patterns` (all new tests). `claude-api` is not used: the prompts target DeepSeek and OpenAI, not Claude.

`RungConfig` types: `layout: fixed|article|article_bc|none`; `dense, rerank, rewrite, abstain_prompt: bool`; `sparse: off|bm25`; `tokenizer: word|syllable`; `fusion: none|rrf`; `grounding: off|observe|enforce`; `refusal_gate: off|score_threshold`; `refusal_threshold: float|None`; `features: {split_parts, exceptions_prompt, xref, version_select: bool}`; ints `xref_cap, retrieve_top_k, rerank_pool_size, top_k, context_token_budget, rrf_k` (>0); `models: {embedding, generator, checker, reranker: str}` = the `model` value of each `models.yaml` role; `temperature: Literal[0]`; `prompt_set_hash: str` (64 hex).

Presets (spine 200-218; every preset `tokenizer=word`, `temperature=0`, `refusal_gate=off` unless stated; F = features `split_parts, exceptions_prompt` on, `xref, version_select` off; F+ = all four on):

| Preset | layout | dense | sparse | fusion | rerank | rewrite | grounding | features | other |
|---|---|---|---|---|---|---|---|---|---|
| B0 | none | false | off | none | false | false | off | F | |
| V0 | fixed | true | off | none | false | false | off | F | |
| V3 | article_bc | true | bm25 | rrf | true | false | off | F+ | |
| V4 | article_bc | true | bm25 | rrf | true | true | off | F+ | thesis |
| V5a / V5b | article_bc | true | bm25 | rrf | true | false | observe / enforce | F+ | |
| V5a_v4 / V5b_v4 | article_bc | true | bm25 | rrf | true | true | observe / enforce | F+ | thesis |
| B_thr | as V3 | | | | | | off | F+ | `score_threshold`, 0.0, tuned=false |
| B_prompt | as V3 | | | | | | off | F+ | `abstain_prompt=true`, tuned=false |
| prod | alias of V5b | | | | | | | | same `RungConfig` and `config_hash` as V5b; `meta.rung` keeps the requested name |

Provisional numbers (OQ-5 fixes them at the 3.3 week-4 checkpoint): `retrieve_top_k=100`, `rerank_pool_size=50`, `top_k=5`, `context_token_budget=6000`, `xref_cap=3`, `rrf_k=60`, `tokenizer=word`. Prompt set per rung: `claims` always; `split` if `split_parts`; `exceptions` if `exceptions_prompt`; `ground` if `grounding≠off`; `abstain` if `abstain_prompt` (so only B_prompt pays for `abstain.md`, AD-19). `models` holds all four role ids. Validators: `layout=none` ⇒ no legs/rerank; `fusion=rrf` ⇒ dense and bm25; threshold set iff gate on and finite. Stream-level checks (one `debug` event, `stopped_after`) are asserted in 3.9; here `ResolvedAsk` carries the honoured values.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- contract regen -- no diff

## Review Triage Log

- **BH1** `api/rag/config.py` prompt set derived with `bool()` from raw YAML: quoted `"false"` hashes differently from the validated `Features` → **medium** — verified: Pydantic v2 coerces `"false"`→`False` while `bool("false")` is `True`, so `prompt_set_hash` covers prompts the resolved config does not consume. Patch: derive from validated `Features`.
- **BH2** `api/rag/config.py` alias target only checked for `grounding=enforce`: `prod: {alias_of: V5b_v4}` loads → **medium** — verified by constructing: unprivileged traffic would run a thesis preset (`rewrite=true`). Patch: only `prod` may alias and its target must be `V5b`.
- **BH3** `api/rag/config.py` "any problem is a ConfigError" contract broken: non-mapping `defaults.features` → bare `ValueError`; non-UTF-8 file → `UnicodeDecodeError` → **low** — both confirmed in code. Patch: catch `UnicodeDecodeError`; type-check defaults.
- **BH4** B0 consumes `claims`/`split`/`exceptions` but no-retrieval means zero documents and the prompts forbid outside knowledge → **low** — tension between frozen B0 preset and frozen prompt-set rule; resolution belongs to the 3.3 pipeline composition / owner wording review (frozen decision). Deferred.
- **BH5** `claims.md` and `exceptions.md` both define `kind="exception"` with no ownership/merge rule for V3+ rungs consuming both → **low** — real for 3.3 composition; frozen prompt-set rule pins both files. Deferred.
- **BH6** `ground.md` requires `claim_id` but `claims.md`/`abstain.md` shapes have none and no one assigns ids → **low** — confirmed in the prompt files. Patch: document server-assigned claim ids in README.
- **BH7** `abstain.md` gives the exact refusal sentence but its JSON shape has no field for it → **low** — confirmed. Patch: document that the server composes the sentence from `insufficient=true`.
- **BH8** `split.md` lacks an explicit Vietnamese-output rule though the spec task requires it for all five prompts; the test passes on the substring "Vietnamese" → **low** — confirmed. Patch: add the rule, strengthen the test.
- **BH9** the question block is untrusted input but no prompt declares it data (only document blocks are covered) → **low** — confirmed. Patch: add the question-is-data rule to every prompt reading `<question>`.
- **BH10** nothing rejects delimiter tags in a future prompt body (`build()` would render them as trusted blocks); README's "the only tags" claim also misses `<Vietnamese claim>` placeholders → **low** — confirmed. Patch: reject delimiters at load; reword README.
- **BH11** hash domain documented as "NFC" but `text.nfc()` also repairs `Ð/ð`, NBSP and ZWSP (AD-7) → **low** — verified `api/rag/text.py`. Patch: document the full normalization.
- **BH12** `config.py` docstring (and Design Notes line) say `meta.rung`; the attribute is `meta.name` → **low** — confirmed. Patch: fix the docstring; the Design Notes line is not edited (spec-edit fix rejected by rule).
- **BH13** `rungs.yaml` prod description "the only preset reachable without an eval key" is wrong (admin JWT selects V3+); `ask_gate.py` docstring says thesis presets are "rejected ... with 409" though unprivileged falls back to prod → **low** — confirmed. Patch: correct both texts.
- **BH14** `sprint-status.yaml` still `in-progress` while the spec is `in-review` → **low** — confirmed; synced to `review`.
- **BH15** task line says "11 explicit presets + prod" but the file has 10 explicit + prod (11 total, matching the AC and `set(Rung)`) → **rejected** — implementation matches the acceptance criterion and the `Rung` enum; the fix would edit this build's spec.
- **BH16** matrix row "counting fake ports ... record 0 calls" cannot be exercised by the pure gate (`resolve_ask` takes no ports) → **rejected** — the gate raises before any pipeline call so zero calls is structural; the fix would edit the frozen block.
- **BH17** missing regression tests (ground/split/exceptions hash wiring, malformed `defaults.features`, `prod→V5b_v4`, quoted-string flags) → **low** — the wiring gaps are real (see V2); the `_preset_meta` fallback test is dead code for the shipped path. Patch: fold the real ones into the guard patches.
- **BH18** golden fixture pins only a synthetic config so "real drift can pass the suite" → **false** — defaults drift on any key fails via the conformance table plus the V3 provisional-number pins; prompt/model-id changes are intended hash changes by design, not drift.
- **BH19** `split.md` "self-contained parts" conflicts with "preserve every condition in exactly one part" for shared conditions → **low** — confirmed wording ambiguity. Patch: add a tie-break rule.
- **BH20** `ground.md` does not require exactly one verdict per claim → **low** — confirmed. Patch: add the coverage rule.
- **BH21** `messages_vi.py` "Rung không hợp lệ." shows internal preset jargon → **low** — only API callers who sent a `rung` value can see it. Patch: reword to reference the field.
- **E1** non-UTF-8 `rungs.yaml` → `UnicodeDecodeError` escapes `load_rungs` → **low** — same defect as BH3. Patch together.
- **E2** duplicate YAML keys silently last-win → **low** — verified: appended duplicate `V3` key overrides silently; YAML 1.2 requires unique keys. Patch: reject duplicates in the loader.
- **E3** non-mapping `defaults.features` → bare `ValueError` when a preset overrides features → **low** — same defect as BH3. Patch together.
- **E4** quoted-string feature flag hashes differently from validated config → **medium** — same defect as BH1 (verified). Patch together.
- **E5** alias-of-alias "accepted or rejected depending on entry order" → **false** — `configs` only ever holds explicit presets (aliases are resolved against it afterwards), so an alias target that is itself an alias always fails with "not an explicit preset" regardless of order.
- **E6** thesis 409 trusts `meta.thesis_phase` from YAML; editing rungs.yaml could open V4/V5a_v4/V5b_v4 → **low** — confirmed: gate reads the metadata, not the name set. Patch: the `THESIS_PRESETS` name set must dominate.
- **E7** `KeyError` when a registry lacks `prod` → **false** — `load_rungs()` raises `ConfigError` when `prod` is not an alias, so every loaded registry contains it; the gate only ever sees loaded registries.
- **E8** sprint-status stale → **low** — same as BH14, synced.
- **E9** task line "11 explicit presets" → **rejected** — same as BH15.
- **V1** JCS is unpinned: the golden config and the JCS test use no floats, so the suite would pass with compact JSON (`0.0` vs JCS `0`) — gap finding, filed pre-verified → **medium** — confirmed: `B_thr` is the only preset with a float and no test pins its bytes. Patch: add float-divergence assertions.
- **V2** prompt-set hash wiring tested end-to-end only for `claims.md`/`abstain.md`; editing `ground.md`/`split.md`/`exceptions.md` has no assertion — gap finding, filed pre-verified → **medium** — confirmed: deleting the wiring keeps the suite green. Patch: parametrize the prompt-edit tests.
- **V3** unprivileged `stop_after` override is never tested in `ignored_fields` — gap finding, filed pre-verified → **low** — the code entry exists; only coverage is missing. Patch: add the assertion.
- **V4** `meta.rung` docstring → **low** — same as BH12. Patch together.
- **V5** task line "11 explicit presets" → **rejected** — same as BH15.
