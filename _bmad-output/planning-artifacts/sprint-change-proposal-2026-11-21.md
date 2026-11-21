# Sprint Change Proposal — Checker leaves the answer path; production = V3 + abstain prompt (V6)

Date: 2026-11-21 · Requested by: Vượng (owner) · Mode: batch, decisions owner-approved 2026-11-21 · Scope class: **Major** (core differentiator, AD-1/2/4, thesis protocol)

## 1. Issue summary

Story 4.4c measured the Grounding Check on the Dev split (527 items, corpus v1.0, checker prompt v4). Same drafts are used throughout, so the differences isolate the checker.

- **The checker has cost when it removes claims, and no measured benefit.**
  - V5b (enforce) vs V5a (observe): false refusal on answerable items +2.0 pp [+0.5, +4.0] (+7 pp under ground v3).
  - 21% of answerable items lose a claim.
  - The partial-answer rate doubles, 12% → 23%.
  - Correct refusal of unanswerable items does not change (0 pp under both prompts).
  - 15 of the 19 rejected `answer` claims cite the gold Article, so they are probably correct.
- **Refusal quality comes from the prompt, not the checker.**
  - B_prompt refuses 93% of unanswerable items; V5a/V5b refuse 56%.
  - V5b − B_prompt on SM-2: −37 pp [−51, −23].
  - The cost is a false-refusal rate of 3.5% vs 0% for V5a.
- **Not measured yet:** claim correctness (SM-1) and checker-vs-human agreement. These are the only grounds on which a checker could still earn a place.

Evidence:
- `eval/runs/dev-V5a-20261120T122514Z-139ed4d5__dev-V5b-20261120T130728Z-53744ef2.compare.json` (v4 pair)
- `eval/runs/dev-V5a-20261120T115939Z-da90ba5f__dev-V5b-20261119T051244Z-9a993d20.compare.json` (v3 pair)
- `eval/runs/baselines-dev-2026-11-19-ground-v4.json`
- `eval/runs/checker-rejections-2026-11-20.json`
- Story 4.4c spec, Implementation Notes

An independent expert review (persona agent, clean context, 2026-11-21) reached the same reading. It recommended taking the checker out of the answer path until it is shown to agree with human graders.

Owner UX concern: a per-claim ❌/⚠️ badge on a shown answer tells the user "here is an answer, and it is wrong". If the checker may not remove a claim, a visible ❌ is incoherent by design.

## 2. Decisions (owner, 2026-11-21)

1. **D1. The Grounding Check never removes a claim or causes a refusal.**
2. **D2. Production uses B_prompt-style refusal.** The generation prompt says "Không tìm thấy quy định trong các văn bản đã tra cứu" when the documents are not enough.
3. **D3. No per-claim trust badges.** Each claim shows its clickable Citation and nothing else.
4. **D4. The answer-level label is computed from deterministic facts only, never from the checker.**
   - ✅ *Đủ căn cứ*: the model did not abstain, every Question Part has at least one `answer` claim, and every shown Citation resolves to a retrieved Chunk in force at `question_date`.
   - ⚠️ *Một phần*: at least one Question Part has a Gap Statement ("Không tìm thấy quy định trong các văn bản đã tra cứu" for that part).
   - ❌ *Không đủ căn cứ*: the model abstained for every part, or retrieval returned nothing.
   - The UI states what ✅ does not mean: "✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn". Exact wording is for UX.
5. **D5. The displayed Citation is the generator's citation.**
   - It is kept only if it resolves deterministically, i.e. the chunk was retrieved and is in force at `question_date`.
   - A claim with no resolvable Citation is not shown, and its Part falls back to a Gap Statement. FR-14 requires every legal statement to carry a Citation. This is a deterministic rule, not a checker decision.
6. **D6. Checker outage.** Moot: the checker is not on the answer path.
7. **D7. The checker runs offline only.**
   - It is used for evaluation and for monitoring sampled traffic, and never changes a displayed answer.
   - A new `grounding=shadow` mode runs the checker and logs verdicts without changing claims or citations. It is eval-only.
   - An async advisory path may be reconsidered only under the decision rules in §2.9.
8. **D8. Thesis framing.**
   - New production preset **`V6` = V3 + `abstain_prompt` + deterministic citation resolution, `grounding=off`**. `prod` becomes an alias of `V6`.
   - Eval-only variant **`V6_shadow` = V6 + `grounding=shadow`**. It has identical drafts through the stage cache and supplies checker verdicts for the agreement diagnostic.
   - V5a/V5b stay as an **ablation documenting the cost of claim removal**.
   - Pre-registered pairs, Test run once:
     - V6 vs B_prompt: whether citation resolution changes anything.
     - V6 vs B_thr: abstention by prompt vs by retrieval score.
     - V6 vs V5b: cost of dropping.
     - V5b vs V5a: cost of the gate.
     - The ladder pairs V0 → V3 → V6, and each of them vs B0.
   - Checker vs human labels is reported as a diagnostic, not as a system comparison.
   - The pre-change design stays in the record with this date and rationale. The Test split has never been run (FR-29 intact).
9. **Decision rules, fixed before Story 4.5 data is seen:**
   - If the shown-claim error rate (SM-1 on V6) is **< ~5%**, no checker is worth adding, whatever its agreement.
   - If it is **> ~15%** and the checker does not catch those claims, invest in the generator and prompt, not in checking.
   - Reconsider an async advisory checker only if it catches **≥ 60%** of the claims humans mark wrong, **with < 10%** false flags on claims humans mark correct.
   - The AI judge (a Claude Code subagent on a clean context) must reach **kappa ≥ 0.6** against the owner's blind labels. Otherwise the ~400 AI-graded claims are not used.
10. **UI wording (owner, 2026-11-21).** The old strings implied a check that production no longer runs.
    - Step 2 of the progress indicator: "Đang kiểm tra căn cứ" → "Đang soạn câu trả lời".
    - Status line: "Đã kiểm tra căn cứ N ý" → "Dựa trên N điều luật được trích".
    - ✅ supporting sentence: "Mọi ý dưới đây đều có trong điều luật được trích." → "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu."
    - These change in the planning docs now and in code (`web/lib/strings.ts`, `api/rag/messages_vi.py`) in Story 4.4d.

## 3. Impact

| Artifact | Change |
|---|---|
| `project-compass.md` | Rows 16, 18 (pre-registered pairs), 44 (never-cut list: V6 replaces V5 as the headline, V5a/V5b stay as an ablation), 62, 68 (ladder), 74 (four report points B0, V0, V3, V6 + V5 ablation), 92, 125, 132, 151 (SM-12 before/after V5b → V6 vs ablation), 155, 190, 209 (risk row rewritten: the gate already lost on Dev), 225; change-log entry 2026-11-21 |
| PRD `prd.md` | §5.4 FR-14: the Citation comes from the generator, resolved deterministically, no checker replacement. §5.5 description: "A Claim that fails is never shown" → claims are shown with Citations, the Answer Status comes from deterministic facts, and the checker is offline. FR-16 rewritten as "Offline Grounding Check (evaluation and monitoring)": different family, verdicts logged, never alters the answer, outage does not affect answers. FR-17: status rules per D4, single-part rule (no "Claim dropped"), the ✅ scope sentence. FR-38: pre-registered pairs per D8. §1 evidence, UJ-1, ladder table, SM-1 definition (error rate of shown claims on V6), §13 and change log |
| `addendum.md` | §C ladder rows (add V6, V6_shadow; V5a/V5b marked ablation), token/latency budget (no checker call per production answer), §E5 budget (Dev run of V6 ≈ 0 generate cost through the cache, plus one checker pass for V6_shadow), change log |
| `ARCHITECTURE-SPINE.md` | AD-1: `grounding` enum gains `shadow`. Presets 11 → 13 (`V6`, `V6_shadow`); `prod` alias of `V6`, `grounding=off`. AD-2: "A `prod` request never emits a claim whose `verdict != grounded`" and the contract test "`prod` has `grounding != enforce`" replaced by "`prod` has `grounding=off` and `abstain_prompt=true`; claims carry `verdict=unchecked`". AD-4: `grounding=off` is now allowed for `prod`; Citations are built from generator hints after deterministic resolution (retrieved, in force); `grounding_unavailable` cannot occur in `prod`. AD-19: pre-registered pairs. Ask Pipeline table row "V5b = prod" → "V6 = prod". Claim event: "`prod`: grounded only" → "`prod`: `verdict=unchecked`". Change log |
| UX `EXPERIENCE.md` / `DESIGN.md` | No per-claim badge (already none). Trust-label supporting sentence adds the ✅ scope note. Remove any wording that says only checked claims are shown. Error-state list: `grounding_unavailable` no longer reachable in `prod` |
| `epics.md` | Story 3.2 (presets 13, `shadow` value). Stories 3.7/3.8: done, add a note that `prod` moved off V5b on 2026-11-21. Story 3.9 (claim event wording). Story 3.11 (✅ scope note). Story 3.12 (Citation source = generator, resolved). Story 4.2/4.4 (pairs). **Story 4.5 grades the V6_shadow Dev run** (judge = Claude Code subagent, clean context; owner blind-grades 100). Story 4.6 (Test run arms: B0, V0, V3, V6, V5a, V5b, B_thr, B_prompt, V6_shadow). Story 5.1/5.2 (`prod` switch target `V5b_v4` → `V6_v4`; add `V6_v4` preset). Story 6.3/6.5 wording |
| `sprint-status.yaml` | Add `4-4d-v6-preset-abstain-prod-shadow-checker: backlog` before 4-5 |
| AGENTS.md (agent context) | The opening line "only shows grounded claims, with ✅/⚠️/❌ reliability labels" becomes "shows cited claims with an answer-level ✅/⚠️/❌ label; the Grounding Check is offline". Edit via `bmad-project-context` after approval |
| Code | **Not changed here.** New Story 4.4d (below) |
| Frozen eval artifacts | Untouched |

## 4. Recommended approach

**Direct adjustment, plus one new small story.** No rollback: V5a/V5b code stays, because it is the ablation. The pipeline already supports `grounding=off` with `abstain_prompt=true` (B_prompt), so V6 is B_prompt's flags plus the deterministic citation rule and the D4 status rule.

**Story 4.4d — V6 preset, `prod` → V6, shadow checker (est. ~1–1.5 days):**
- Add the `shadow` grounding mode (verdicts logged only).
- Add the presets `V6`, `V6_shadow` and `V6_v4` (thesis phase).
- Drop the config-load rejection of `grounding=off` for `prod`, and point `prod` at `V6`.
- Compose: under `off` and `shadow`, keep generator Citations that resolve; claims carry `verdict=unchecked`.
- Status: per D4.
- Contract tests: AD-2 and the `prod` guard. Regenerate `openapi.json` / `api-types.ts` if the enum changes.
- UI: the ✅ scope note.
- Runs: one Dev run each of V6 and V6_shadow, reusing retrieval and generate through the stage cache. Compare V6 vs B_prompt / B_thr / V5b.

**Then Story 4.5** on the V6_shadow Dev run.

Risk: medium.
- Product risk shifts from the system to the user, who now sees every cited claim. This is mitigated by clickable Citations and the ✅ scope note.
- The thesis headline changes after seeing Dev data. This is acceptable because it is dated, justified, done before Test, and every pair is reported.
- Small samples: n=43 unanswerable items cannot firmly rank B_prompt vs B_thr, and 100 owner-graded claims give about ±6 pp. Report intervals and do not overclaim.

Timeline: +1–1.5 days for 4.4d. Story 4.5 is unchanged in size. The checker's per-answer production cost and latency disappear.

## 5. Handoff

- **Owner:** approve this proposal, then approve each planning-document edit set (compass, PRD + addendum, ARCHITECTURE-SPINE, UX, epics), applied together in one change per AGENTS.md policy.
- **Developer agent:** apply the approved document edits. Add the 4.4d key to `sprint-status.yaml`. Implement Story 4.4d through `bmad-build` (Sonnet subagent), then Story 4.5.

Success criteria:
- No planning document says `prod` = V5b, that failing claims are removed in production, or that `prod` requires `grounding=enforce`.
- All documents list the D8 pairs and state the preset count consistently: 13 in Epics 3–4 (adds `V6`, `V6_shadow`), 14 once the thesis-phase `V6_v4` (Epic 5) is counted.
- The D4 status rules and the D9 decision rules appear in the PRD and the compass.
- Frozen eval artifacts are untouched.
