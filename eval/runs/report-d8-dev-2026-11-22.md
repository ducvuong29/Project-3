# D8 pre-registered pairs on Dev (Story 4.4d, 2026-11-22)

Source: `baselines-dev-2026-11-22.json` (`python -m metrics baselines --v6 ... --date 2026-11-22`).
Diff = second − first, paired bootstrap 95% CI per question (10,000 resamples, seed 0); SM-12 cluster bootstrap.
Corpus v1.0, fingerprint `b8254a3c…`; Dev split only; Test untouched.

## Runs

| Arm | Run id | config_hash | cost_usd | Note |
|---|---|---|---|---|
| V6 | `dev-V6-20261121T180004Z-51d8ba9c` | `68922a99…` | 0.000000 | generate cache hits 258/258 (B_prompt drafts) |
| V6_shadow | `dev-V6_shadow-20261121T180906Z-d6184a22` | `c3928d3e…` | 0.070276 | only checker calls (ground hits 0); verdicts in `pipeline_log.shadow_verdicts` |
| B_prompt | `dev-B_prompt-20261119T051108Z-3a3a05c1` | `68922a99…` | — | reused |
| B_thr | `dev-B_thr-20261119T082804Z-712f5136` | — | — | reused |
| V5b (ground v4) | `dev-V5b-20261120T130728Z-53744ef2` | — | — | reused |

Both new runs ran against the local Supabase stack (owner 2026-11-22: cloud egress limit), which holds the same 14 migrations, corpus v1.0 and stage cache; Qdrant and model providers unchanged. 527/527 results, 0 errors each.

V6 headline (Dev): SM-2 0.93 (n=43), SM-C1 0.035 (n=200), SM-11 0.05 (n=200), SM-12 0.309 (n=460).

## Pairs (second − first)

| Pair | SM-2 (n=43) | SM-C1 (n=200) | SM-11 (n=200) | SM-12 (n=160) |
|---|---|---|---|---|
| V6 → B_prompt | 0.0 [0, 0] | 0.0 [0, 0] | 0.0 [0, 0] | 0.0 [0, 0] |
| V6 → B_thr | −0.093 [−0.186, −0.023] | −0.015 [−0.045, +0.015] | −0.005 [−0.040, +0.030] | −0.022 [−0.058, +0.008] |
| V6 → V5b | −0.372 [−0.512, −0.233] | −0.015 [−0.045, +0.015] | −0.025 [−0.060, +0.005] | −0.052 [−0.094, −0.015] |

SM-1 is `not_graded` for every pair until Story 4.5 grades the V6_shadow run.

## Reading

- **V6 ≡ B_prompt by construction** (owner decision Q1): same RungConfig and `config_hash`; citation resolution was already in B_prompt. The row is degenerate (all zeros) and says nothing about either arm.
- **V6 vs B_thr:** B_thr refuses fewer unanswerable items (−9.3 pp). The CI excludes 0, but n=43 unanswerable items is small and the interval is wide, so this does not firmly rank B_prompt/V6 against B_thr. Other metrics: CIs include 0.
- **V6 vs V5b:** V5b refuses 37 pp fewer unanswerable items and has lower SM-12; the Grounding Check on the answer path costs correct refusals (the reason for the 2026-11-21 sprint change).
- **Shadow integrity:** every V6_shadow record equals V6's except `meta`, `request_id` and `final.usage` (527/527, field-by-field). 222 requests logged verdicts (778 claims: 668 grounded, 110 unsupported); 0 checker parse failures.
