# Reconciliation: forged-idea.md + forge .memlog.md vs PRD + addendum

Scope: gaps, contradictions and weakenings. Changes recorded in the PRD memlog (NotebookLM-style uploads, V4 to thesis, tiered grading, Test Set twice, 50 MB, PDF-only, label wording, Vượng-only human grades, MC/TF Eval Mode, explicit-signal-only versions, same-document cross-refs) are not flagged, except where the PRD/addendum text is inconsistent with them.

## Findings

### 1. SM-2 percentages are stricter than the locked targets (rounding error)
- Input: forged-idea Targets: "Correct refusal >= 16/18 dev and >= 30/35 dev+test". Forge memlog: "(lock) ... >=16/18 dev va >=30/35 dev+test".
- PRD: SM-2 says ">= 89% on Dev, and >= 86% on Dev+Test". Memlog records only "SM-2 as percentages with small-sample note".
- Problem: 16/18 = 88.9% and 30/35 = 85.7%. As written, 89% of 18 needs 17/18 and 86% of 35 needs 31/35. The target silently tightens by one question. The conversion is recorded, the rounding is not.
- Severity: high (pre-registered target changed unintentionally; it will be checked).
- Fix (PRD body, SM-2): write "<= 1 miss in 18, i.e. >= 88.9% (16/18) on Dev; >= 85.7% (30/35) on Dev+Test", or restate as "16/18" and "30/35" with the percentage in brackets.

### 2. FR-4 points to the wrong FR for version selection
- Input: forge Law versions (signal-based use of repealed law).
- PRD: FR-4 says "unless FR-17 selected that Document". FR-17 is Answer Status. Version handling is FR-18 (SM-6 correctly says FR-4 and FR-18). Stale number from before the renumbering.
- Severity: medium (traceability error in a zero-tolerance requirement).
- Fix (PRD body): change "FR-17" to "FR-18" in FR-4. Also check the UJ-1 "Realizes FR-10 through FR-17" line, which omits FR-18.

### 3. Addendum B still names Claude as an eval judge alongside Vượng
- Input: forge Models table "Eval judge | Vượng + Claude"; forge Evaluation "Human calibration: Vượng + Claude grade 50-100".
- PRD: FR-28 and memlog line 44 decide "Only Vượng's grades count as human grades. Claude assists only". Addendum B row still reads "Eval judge | Vượng + Claude, with LLM graders calibrated by human grading". Contradicts the recorded decision.
- Severity: medium.
- Fix (addendum B): "Eval judge: Vượng (sole human grader; Claude may prepare/assist, never counted in agreement); LLM judge from a different family than generator and checker".

### 4. Addendum F lists "token overlap as main free-text metric" as rejected without reconciling the tiered grading
- Input: forge Rejected: "Token overlap as the main free-text metric: unreliable".
- PRD: FR-27 uses token overlap for short free-text answers (memlog: ALQAC answers about 98% verbatim). This is a recorded change, but addendum F repeats the rejection verbatim with no qualifier.
- Severity: low-medium (reader sees a contradiction).
- Fix (addendum F): amend to "Token overlap as the main metric for all free text. Retained only for short, near-verbatim answers (FR-27); long answers use an LLM judge".

### 5. "Corpus is original, unconsolidated text" disclosure is dropped
- Input: forge memlog "(note) Kho là văn bản gốc lúc ban hành, chưa hợp nhất; demo phải nói rõ hệ thống trả lời theo phiên bản trong kho". Related: BLDS 2005 and HNGĐ 2000 are trap documents for measuring wrong-old-law answers.
- PRD: missing. Version Note covers repealed versions only. Nothing tells the user that amendments after issue may not be reflected, and a legal-information product making citizen-facing claims should say so.
- Severity: medium-high (honesty/legal-positioning gap, and it matches the product's core stance).
- Fix (PRD body): add to §7 and to the FR-15 persistent reminder (or a new line in FR-22): the corpus holds the texts as issued, not consolidated. Mention BLDS 2005 and HNGĐ 2000 as version traps in the addendum.

### 6. No replacement slip valve after V4 moved to the thesis
- Input: forge Phase split: "If the schedule slips, push V4 to the thesis phase and never cut V5". Memlog line 54 assumption.
- PRD: §7 says "V4 already sits in the thesis phase. V5 is never cut." The forge contingency rule is therefore used up, and the PRD adds a heavier Project 3 load (full UI, auth, upload, 50 MB path) with no stated next cut order.
- Severity: medium (solo builder, fixed calendar).
- Fix (PRD body §7 or §9): state the next valves in order, for example V2b (already conditional), Basic Mode polish, upload processing path; and what is never cut (V5, SM-1 grading).

### 7. NFR-4 storage maths contradicts the forge stack decision
- Input: forge memlog "(decision) Stack giữ nguyên: Supabase free (halfvec, 1024 chiều, mỗi lúc chỉ giữ một bảng thử nghiệm)"; "3072 dims needs halfvec, risk hitting 500 MB / 500 MB RAM".
- PRD: NFR-4 computes 1536 dimensions at full precision (200-350 MB) and defers to architecture. It omits the halfvec/1024 default, the one-experiment-table-at-a-time rule, and the 500 MB RAM risk for 3072. The addendum names halfvec only in the stack list.
- Severity: medium.
- Fix (PRD NFR-4): state the baseline as halfvec 1024 and recompute (about half the size), and note the 500 MB RAM limit and the one-experiment-table rule. Keep the "upload allowance" open question.

### 8. Unrecorded handling of the 6 scanned PDFs
- Input: forge Data: "6 scanned PDFs are noise documents. Vượng converts them to text PDFs, and only their Article counts are checked." Memlog: "no question points to them".
- PRD: FR-1 and UJ-1 treat them as not indexed, and use Nghị quyết 326/2016 (court fees) as the "relevant but missing" example. The memlog records "6 scanned files not indexed" as a corpus correction, but never records dropping Vượng's conversion plan, or that one of them is now treated as relevant rather than noise.
- Severity: medium-low.
- Fix (PRD FR-1 or Open Questions): say whether the conversion plan is cancelled or only deferred, and that UJ-1's "scanned and not indexed" gap is deliberate (the corpus gap being demonstrated). If the files are later converted, the SM-2 and UJ-1 behaviour changes.

### 9. Post-architecture corpus review and civil_review.xlsx
- Input: forge Data: "civil_review.xlsx pending Vượng's review. The corpus gets one more review after the architecture is locked." Memlog: "(decision) Sau khi chốt kiến trúc sẽ có một lượt review lại bộ tài liệu".
- PRD: SM-2 and Open Question 2 mention the Excel review. The second corpus review after architecture lock is missing; BLDS 2005's 775/777 defect (FR-1) is a symptom of the same data risk.
- Severity: low-medium.
- Fix (PRD §11 or §9.1): add "corpus re-review after architecture lock, before the frozen fingerprint is set (FR-3)".

### 10. Work cadence and polish priority are not carried over
- Input: forge Phase split: "Human grading and report writing are spread across every week". Memlog: "no midterm demo, prioritise polish"; "UX spec at planning stage so the UI weeks only build"; "(lock) UI/UX phải tốt, dễ dùng, đẹp; không làm bản tối giản".
- PRD: §7 gives only the 70/30 split. §5.8 and FR-21 give responsive and Vietnamese text. The "polished, attractive, not minimal" bar has no stated acceptance criterion, and the spread-out grading cadence is absent.
- Severity: low-medium.
- Fix (PRD §5.8 and §7): add the quality bar as a sentence and a UX review criterion, and add "human grading and report writing run weekly, not at the end" to §7. Week-by-week plan stays in epics (Open Question 1).

### 11. Budget and hard spending cap dropped
- Input: forge memlog "(assumption) Budget about 20-30 USD for all of Project 3, with a hard limit on the dashboard"; cost "not a deciding factor" (embedding under 1 USD, rerank under 3 USD/month).
- PRD: NFR-3 mentions free tiers plus pay-per-use APIs, with no budget or cap.
- Severity: low.
- Fix (addendum A or B): add the budget assumption and hard-cap rule; keep NFR-3 as is.

### 12. Vercel Hobby is non-commercial, while the PRD intends real users later
- Input: forge memlog "Vercel Hobby được vì phi thương mại".
- PRD: memlog sets "intent to deploy for real users later" and §8 says "No monetization in v1". NFR-3 and the addendum do not carry the non-commercial caveat. Fine today, but it is a constraint if the deployment grows.
- Severity: low.
- Fix (addendum A): one line: Hobby tier allowed only because the project is non-commercial; revisit before any commercial or public launch.

### 13. Detail loss in the Ablation / retrieval notes (addendum)
- V2b: forge memlog lock says "BM25 tự cài (term-statistics table + SQL function, or Node library); no Elasticsearch, no PGroonga". Addendum C says only "Real BM25, only if keyword leg weak". Add the implementation options. (Low, addendum C.)
- Keyword leg: the memlog says to try `pg_trgm` and `simple` config without unaccent; PRD Q3 covers syllable splitting but not these. (Low, addendum A or Q3.)
- Contextual retrieval risk (LLM writes wrong context, e.g. wrong version or cross-referenced Article; hard to reproduce) is dropped. It matters because the PRD places the technique as a thesis option. (Low, addendum C.)
- Judges for long free-text answers: the memlog requires an LLM judge from a different family than the generator. FR-27 states this only for RAGAS. (Low, FR-27 or addendum B.)
- Confidence-interval rationale (n=18, each question about 5.6 points, 95% CI of 15/18 is 61-94%) is reduced to "one question moves about 5-6 points". The "target cannot be tighter than the grader's own error" principle is dropped. (Low, SM-2 note.)
- "No published false-refusal baseline was found" is not stated; SM-3 gives only the 2:1 principle. (Low, SM-3 context.)

### 14. Report framing and tone: preserved
- "No option is perfect, only one that fits the acceptable level of risk" and "every technique states its tradeoff" appear in Vision and SM-9. "Never invent / better missing than wrong" is carried by FR-10, FR-16 and FR-17. No gap found. The motivation for choosing law (large volume, citizens cannot navigate it, clear Article/Clause structure suits chunking evaluation) is only partly in the Vision; low, optional.

## Verified as preserved (no action)
Three labels and no percentage; per-claim check; ladder V0 to V5; pluggable chunker and overlap-based scoring unit; models, bake-offs and adapters; version-signal rules (except event-date, which is recorded); targets other than SM-2 rounding; test-set and human-calibration rules (as recorded); stateless conversation, last 3 turns; scale practices; thesis items including 1,091-question retrieval and table handling; rejected list; open items (BM25 extension, model quality).
