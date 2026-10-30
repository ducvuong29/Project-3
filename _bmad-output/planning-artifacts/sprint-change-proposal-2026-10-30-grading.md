# Sprint Change Proposal — Grading by an AI judge, calibrated by the author

Date: 2026-10-30 · Requested by: Vượng (owner) · Mode: batch, owner pre-approved · Scope class: **Moderate** (planning-doc replan; Epic 4 and Epic 6 stories not yet started)

## 1. Issue summary

FR-28 required three graders: Vượng, a mandatory second human, and an AI judge, with about 400 Claims graded and a blind human overlap of at least 20% (about 80 Claims) for human–human Cohen's kappa. Grading about 400 Claims by hand with two people is not feasible for one student, and finding a second grader was an open dependency (OQ2, "find in weeks 1–2, confirm by week 5") that the compass called a hard risk with no fallback.

## 2. Decision (owner)

1. **The AI judge grades the whole sample** (about 400 Claims). It comes from a third model family, different from the generator and the Grounding Check; it may be a Claude model if the Grounding Check is not Claude. Model id and rubric hash are logged per verdict.
2. **Vượng grades a blind calibration sample of 50–100 Claims** (target 100, floor 50), a subset of the same seeded sample, without seeing the judge's labels.
3. **Reported agreement:** human–AI percent and Cohen's kappa with n and CI, split into false-pass and false-fail; plus human–Grounding Check agreement.
4. **Removed:** the second human grader, human–human kappa, the 20% overlap, the "resolved labels" file, and OQ2.
5. **Claim rule for SM-1 ≤ 5%:** about 400 AI-graded Claims, a calibration sample of at least 100 Claims, and kappa ≥ 0.6. The 0.6 threshold is an **assumption** (Landis–Koch "substantial") for the owner to confirm. Otherwise SM-1 is reported with its CI and not claimed.
6. **Labelling:** results read "AI-judged, human-calibrated on n Claims" and are never called hand grading.

## 3. Impact

| Artifact | Change |
|---|---|
| `project-compass.md` | Never-violate grading rule, decision row, SM-1 row, statistics row, slip #7, glossary, risks table, helper-person row, weekly cadence line, change log |
| PRD | Glossary, FR-27 (key-fact and citation checks), FR-28 rewritten, §7 slip 7 and weekly line, §9.1 sample line, §9.2, SM-1, §11 thresholds, §12 item 2, §13, change log |
| `addendum.md` | §B graders row, §E2 (SM-1, key facts, grading tool, sample-size rule), §E4 weekly row, change log |
| `ARCHITECTURE-SPINE.md` | `eval/grading/` wiring note, change log (no AD changed) |
| `epics.md` | FR-28 and SM-1 inventory, slip order 7, OQ2, coverage lines, Epic 4 intro, Story 4.5 rewritten, Story 5.4 and 5.8 wording, Epic 6 intro and pre-cut context, Story 6.2 reviewer, Story 6.4 rewritten |
| `sprint-status.yaml` | None: no story added, removed or renamed (Story 4.5 and 6.4 keep their titles; content changed) |
| UX docs, code | None |

## 4. Recommended approach

Direct adjustment of planning documents. Risk: **medium for the thesis claim, low for the schedule**. The schedule risk (finding a second grader) is gone. The new risk is that an AI judge can be wrong in one direction without anyone noticing; the calibration sample and the registered kappa threshold are the control for that. If the judge fails calibration, SM-1 is reported with its CI and not claimed, and the report says so.

## 5. Handoff

Developer agent: Story 4.5 builds `sample.py` (calibration subset), `agreement.py` (human–AI kappa, `judge_calibrated`, `sm1_claimable`) and the judge adapter or recorded skill run; Story 6.4 repeats it on the thesis Test pool. Open item for the owner: confirm the kappa ≥ 0.6 threshold and the judge model selection rule (addendum §B, chosen in the bake-off before the run).

Success criteria: no document requires a second human grader; every document gives the same numbers (about 400 AI-graded Claims; calibration 50–100, claim needs ≥ 100; kappa ≥ 0.6 `[ASSUMPTION]`); `verify_freeze.py` and the root tests are unaffected (no frozen artifact touched).
