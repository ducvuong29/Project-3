---
title: 'Story 3.11a: answer card — trust states, claims, gap/exception, status line, footer'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: 'f69e59c42c63eae6bdf2709ee8ac1c84bf7c4358'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After 3.10b a `final` only shows a neutral placeholder (emoji + label + text); claims, gaps, exceptions, counts and the disclaimer are not rendered, so the citizen cannot see which parts of an answer are grounded.

**Approach:** Buffer `parts`/`claim`/`gap` events per turn and, at `final` with a valid label, render `answer-status-line` + `answer-card`: trust-label `<h2>` with "?" help → interpretation (partial) → claims with styled-text chips → exception-callout → gap-block → neutral notes → disclaimer + three FR-15 reminders; refused adds `corpus-disclosure`. First half of Story 3.11 (owner split 2026-11-13); 3.11b owns neutral turns and the failure turn.

**Owner decisions (2026-11-13):** (1) Suggestions render as backend strings verbatim, no UI heading, on partial and refused (backend text already leads with "Nên hỏi:"). (2) `domain_limited` and `pages_unindexed` texts render as neutral caption notes after the gap-block position, before the footer, on every variant — never inside the gap-block. (3) Until 3.11b, `error`, `clarify`, `answer_status=null` (non-Vietnamese) and invalid-label terminals keep the 3.10b `OutcomePlaceholder`. (4) Duplicate identical `claim_dropped` gaps from `compose.py` are rendered as received (no UI dedupe); the backend fix is deferred. (5) Spec-review fixes F1–F14 applied.

## Boundaries & Constraints

**Always:** Every visible string is backend text verbatim or a `web/lib/strings.ts` constant from registry batch 3 (epics.md UX-DR14 row); no Vietnamese literal in `components/citizen/**` or `lib/citizen/**` (copy-lint). Backend text renders only as React text nodes. Variant comes from matching the normalized `trust_summary.label` (NFC, `\s+`→" ", trim) to the three registry labels — never from `answer_status`, never guessed. Counting gaps are `part_not_found` and `claim_dropped`; notes are `domain_limited` and `pages_unindexed`. Counts come only from `final.status_counts`. Claim/gap order is stream order. Focus never moves on terminal; the 3.10b announcer stays the only polite channel. Each card's ids derive from its turn id.

**Never:** No interactive chip, "Mở nguồn", source viewer or article fetch (3.12); no Version Note/`clarify` UI, history or persistence; no failure-turn or retry UI (3.11b); no percentage/confidence; no red/`destructive`/`role="alert"` on refused or gap; no `dangerouslySetInnerHTML`; no API/contract change; no new runtime dependency.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Fully | label "Đủ căn cứ", answer claims | `ok-tint`/`ok` header, `trust_summary.text` under the label; claims with chips; status line "Đã tra {articles_checked} điều luật · Đã kiểm tra căn cứ {claims_checked} ý"; footer "Thông tin pháp luật, không phải tư vấn pháp lý." + 3 reminders | N/A |
| Chip | citation | `<span>` showing `display`; when `display_accessible` present, `display` is `aria-hidden` and `display_accessible` sits in a visually hidden span | N/A |
| Parts | ≥2 distinct `part_id` among answer claims | consecutive runs by `part_id` in an `<ol>`, each run titled `<h3>` = backend part text (no title if the part is unknown) | otherwise plain claim paragraphs, no `<ol>`, no title |
| Exception | ≥1 claim `kind=exception` | one callout, `<h3>` "Ngoại lệ cần lưu ý", warn glyph, no ✅, no dashed border, all exception claims in stream order with chips; footer uses the extended disclaimer | none → callout not in DOM |
| Partial | label "Một phần" | `warn` header; `interpretation-box` "Hiểu câu hỏi là:" + `<ol>` items when `final.interpretation` present (never on other variants); dashed gap-block `<h3>` "Chưa tìm thấy căn cứ" with counting gap texts then suggestions; status line as Fully; no ❌ in card | interpretation absent → box omitted |
| Refused | label "Không đủ căn cứ" | `refuse` header; dashed gap-block without heading: counting gap texts then suggestions; `<details>` collapsed "Hệ thống đã tra những văn bản nào?" listing `documents_searched` (omitted when null/empty); status line "Đã tra {segments_retrieved} đoạn trong {docs_retrieved} văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu" | no red, no alert role |
| Zero retrieval | refused and `segments_retrieved === 0` | status line "Không tìm thấy văn bản nào liên quan trong kho đã tra cứu." | N/A |
| Empty gap-block | no counting gaps and no suggestions | gap-block not rendered | N/A |
| No counts | valid label, `status_counts` null | no status line | N/A |
| Notes | gap `domain_limited`/`pages_unindexed` | caption notes, verbatim, any variant | N/A |
| NBSP label | "Đủ căn cứ " | matches `ok`; announcer uses the registry label | N/A |
| Null status | `answer_status=null` (any label) | 3.10b placeholder | no log |
| Invalid label | non-null status, label not one of three | 3.10b placeholder | `console.error` contract log |
| XSS | backend text `<img src=x onerror=alert(1)>` | literal text, 0 `img` elements | N/A |

</frozen-after-approval>

## Code Map

- `web/lib/citizen/use-ask.ts` -- `AskTurn` union, `handleEvent` (`parts`/`claim`/`gap` ignored today); buffer them in refs reset in `submit`; at `final` emit an `answer` turn or the existing placeholder turns; `announceReady` at `:116` gets the registry label for answer turns. Keep busy/abort/unmount semantics.
- `web/components/citizen/citizen-home.tsx:116-142` -- h1 at `:120` exists once `turns.length>0`; turn map at `:127`. Owns the shared help-dialog state after this story.
- `web/components/citizen/page-header.tsx:27,51,67` -- currently owns `legendOpen` and renders `LegendDialog`; lift to `CitizenHome`, pass an `onHelp(trigger)` prop.
- `web/components/citizen/legend-dialog.tsx` -- becomes the label-help dialog: add the FR-22 sentence under `LegendRows`; `onClose` restores focus to the stored trigger element explicitly (jsdom fallbacks at `:23-34` stay).
- `web/lib/strings.ts:206,221,236` -- reuse `CITIZEN_COMPOSER.disclaimer`, `TRUST_LEGEND.rows[].label`; add `ANSWER_CARD`.
- `web/lib/api-types.ts` -- `AskEventClaim` (`kind`, `part_id`, `citations[].display|display_accessible`), `AskEventGap` (`kind`, `text`), `AskEventParts.parts[].{part_id,text}`, `AskEventFinal` (`answer_status`, `status_counts`, `interpretation{intro,items}`, `documents_searched`, `suggestions`).
- `api/rag/stages/compose.py:91-121` -- gap order per Part, duplicate `claim_dropped` (deferred), `domain_limited` only with counting gaps; `api/rag/status.py:19-21` partial always has a counting gap; `api/rag/pipeline.py:527,565-570` interpretation when parts ≥2, non-Vietnamese = null status + ℹ️ label.
- `web/app/globals.css:18-34` -- `ok|warn|refuse(-tint)`, `gap-border`, `surface-muted`; `web/components/ui/card.tsx`; DESIGN.md:525-536 rows.
- `web/tests/admin/copy-lint.test.ts` (guard); `web/tests/citizen/ask.test.tsx:343-352` asserts the placeholder for a fully `final` — rewrite; `web/e2e/fake-backend.mjs:27,198,266` has a `scenario` switch and sends `status_counts:null` with no `parts`.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts` -- add `ANSWER_CARD`: help aria-label "Nhãn này nghĩa là gì?", "Ngoại lệ cần lưu ý", "Chưa tìm thấy căn cứ", "Hệ thống đã tra những văn bản nào?", status lines `(a, c) => \`Đã tra ${a} điều luật · Đã kiểm tra căn cứ ${c} ý\``, `(n, m) => \`Đã tra ${n} đoạn trong ${m} văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu\``, "Không tìm thấy văn bản nào liên quan trong kho đã tra cứu."; extended disclaimer "Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định."; reminders "Kết quả pháp lý có thể phụ thuộc vào ngoại lệ và các tình tiết chưa được cung cấp, nên với quyết định quan trọng, bạn nên kiểm tra với luật sư hoặc cơ quan có thẩm quyền." / "Kho văn bản lưu văn bản pháp luật nguyên bản, không phải bản hợp nhất, nên các sửa đổi sau có thể chưa được phản ánh." / "Sản phẩm giải thích quy định của pháp luật; sản phẩm không đánh giá hợp đồng hay thỏa thuận của bạn."; `TRUST_LEGEND.meaning` "Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn."
- [x] `web/lib/citizen/answer.ts` -- pure `trustVariant(label)`, `statusLine(counts, variant)`, `groupRuns(claims, parts)`.
- [x] `web/lib/citizen/use-ask.ts` -- buffering and `answer` turn.
- [x] `web/components/citizen/answer-card.tsx`, `trust-label.tsx`, `citation-chip.tsx`, `gap-block.tsx`, `exception-callout.tsx`, `interpretation-box.tsx`, `corpus-disclosure.tsx`, `answer-status-line.tsx` -- DESIGN.md rows.
- [x] `web/components/citizen/legend-dialog.tsx`, `page-header.tsx`, `citizen-home.tsx` -- shared help dialog with trigger focus restore; render `answer` turns.
- [x] `web/tests/citizen/answer.test.ts`, `answer-card.test.tsx`, `ask.test.tsx`, `legend.test.tsx` -- every matrix row; rewrite placeholder assertions for valid finals; one h1 across user and answer turns; glyphs `aria-hidden="true" focusable="false"`; no `%`; legal numbers in backend text kept; dialog close via the `cancel` event restores focus to the opening "?".
- [x] `web/e2e/fake-backend.mjs`, `web/e2e/citizen-ask.spec.ts` -- new scenario with `parts` (2), counts, partial answer with exception, gap and note; 320 px and 1280 px; axe clean; no horizontal scroll; real Esc returns focus to the card "?".

**Acceptance Criteria:**
- Given an answer, when rendered, then it is `<article aria-labelledby>` pointing at its `<h2>` label, children ordered as in Approach, with the status line immediately before the article.
- Given a card "?", when pressed, then the shared dialog opens with focus inside, the three legend rows and the FR-22 sentence, a 44×44 hit area, and closing returns focus to that "?".
- Given a valid `final`, when it arrives, then `document.activeElement` is unchanged and the announcer says "Đã có câu trả lời. Nhãn: {registry label}.".

## Design Notes

- The card renders at `final` because the label arrives last; earlier claims would put body before header.
- Consecutive runs keep stream order; `<ol>` numbers sections without editing backend text.
- JS `\s` covers NBSP, so `normalize("NFC").replace(/\s+/g, " ").trim()` handles the fixture.
- Closed-book (B0) labels have non-null status and no registry match, so they log; B0 is eval-only and never reaches this UI in product.
- Skills: load `frontend-design` before `web/` work; Python/DB/Qdrant/Claude skills do not apply (web-only change).

## Verification

**Commands:**
- `cd web && npx vitest run` -- all pass
- `cd web && npx tsc --noEmit && npx eslint . && node scripts/lint-tokens.mjs` -- clean
- `cd web && npx playwright test e2e/citizen-ask.spec.ts e2e/citizen-home.spec.ts` -- pass
- `python -m pytest -q tests` (repo root) -- pass

## Implementation Notes

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | verification-gap | Per-ask parts/claim/gap buffer reset between asks untested | medium | Pre-verified: no two-ask test streams claim/gap/parts; deleting resets fails nothing | patch |
| 2 | verification-gap | `fully` dropping suggestions untested | low | Pre-verified: every fully render uses `suggestions: []` | patch |
| 3 | blind-hunter, edge-case | TrustLabel glyph chosen by hard-coded `TRUST_LEGEND.rows[index]` | low | Reordering registry rows would show the wrong glyph silently; direct correction (lookup by tone) | patch |
| 4 | blind-hunter, edge-case, verification-gap | legend.test "from an answer card" actually clicks header "?" | low | Test drives `CITIZEN_HEADER.helpLabel`; card "?" restore only covered by e2e | patch |
| 5 | blind-hunter | Unknown gap kinds silently dropped | false | `GapKind` is the closed union part_not_found/claim_dropped/domain_limited/pages_unindexed (api-types.ts:783) | reject |
| 6 | blind-hunter, edge-case | No cross-check label vs `answer_status` | false | Spec Always: variant comes from label, never from answer_status; backend derives label from status (api/rag/status.py) | reject |
| 7 | blind-hunter | Claims rendered regardless of verdict/empty citations | maybe-false | Backend emits only verified claims with citations; would be low if true; fix adds guards | reject |
| 8 | blind-hunter | Focus restore to unmounted trigger / effect re-run on trigger change while open | false | Modal dialog blocks thread interaction while open, so the trigger cannot unmount or change while open | reject |
| 9 | blind-hunter | FR-22 `meaning` sentence explains only "Đủ căn cứ" | false | Sentence text is mandated verbatim by the spec task list | reject |
| 10 | blind-hunter | fake-backend `ask-partial` slices base events by index; `scenario` scope | low | Test-only fixture; `scenario` is module-level (fake-backend.mjs:27); e2e passes | reject |
| 11 | blind-hunter | Duplicated "?" button markup between header and card | low | Two call sites, cosmetic duplication; extraction adds a component | reject |
| 12 | blind-hunter | Identical "?" accessible names across cards; status line outside article | low/false | Name is a registry string; status line before the article is spec-mandated (AC1) | reject |
| 13 | blind-hunter | Vacuous focusable assertion loop | false | Loop is followed by an assertion that a `span[aria-hidden][focusable=false]` exists | reject |
| 14 | blind-hunter | Index-based React keys for static lists | low | Lists are static per turn; no reorder | reject |
| 15 | blind-hunter, edge-case | Buffers not cleared on terminal paths | false | Buffers are only read at `final`, after the `submit` reset; no other reader | reject |
| 16 | edge-case | `fully` with zero answer claims | maybe-false | Backend status assigns fully only with grounded claims; would be low; fix adds branch | reject |
| 17 | edge-case | `fully` with counting gaps shows untitled gap-block | false | status.py: any counting gap makes the status partial | reject |
| 18 | edge-case | `suggestions` null crashes GapBlock | false | `suggestions: string[]` is non-nullable in the contract (api-types.ts:330) | reject |
