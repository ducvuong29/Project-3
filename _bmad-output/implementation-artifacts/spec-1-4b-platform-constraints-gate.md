---
title: 'Platform Constraints Gate (1.4b)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 89326c4de02821e45be801f640a82ae76eddda11
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** UX-DR17's platform constraints are not checked anywhere yet: Google Fonts requests at runtime, a service worker or manifest, analytics or PWA dependencies, and the 360 px body floor. A regression in any of them would ship silently.

**Approach:** Add a Playwright e2e suite that runs against `next start` and a dependency allowlist test. Wire both into the required CI `unit` job, and record the browser floor in `web/README.md`.

## Decisions

- **Browser floor (owner 2026-10-23):** the pinned stack's real floor is Chrome/Edge/WebView 111, Safari 16.4 and Firefox 128 (from Tailwind 4.3.3 and Next 16.4.2).
- **No JS budget (owner 2026-10-23):** the `/` first-load JS budget is dropped. Measured on 2026-10-23, the near-empty `/` already loads 174,300 B gzip (170.2 KiB), almost all of it React 19.3 + Next 16.4, so the gate would only measure the framework. The UI is small, and the dependency allowlist guards against heavy client deps. Next.js stays (owner 2026-10-23). Planning sync: remove the budget from epics.md:345 (UX-DR17 coverage line), :511 (1.4 AC clause) and :3745 (Epic 3 AC), and from EXPERIENCE.md:367.

## Boundaries & Constraints

**Always:**
- Pin `@playwright/test` exactly at 1.64.1. Run Chromium only. The e2e suite runs on `next start` of the production build, never `next dev`.
- The e2e suite asserts:
  - (a) zero requests to `fonts.googleapis.com` or `fonts.gstatic.com`;
  - (b) every request is same-origin;
  - (c) every loaded `FontFace` / `@font-face` source is same-origin;
  - (d) `navigator.serviceWorker.getRegistrations()` returns none, and there is no `<link rel="manifest">`;
  - (e) at viewport 360×800, the computed `body` font-size is `15px`.
- Dependency allowlist: `web/package.json` `dependencies` must equal an explicit list in the test. Separately, a denylist regex over `dependencies` and `devDependencies` rejects PWA, push, analytics, session-replay and ad packages (`next-pwa`, `workbox`, `@vercel/analytics`, `posthog`, `@sentry/replay`, `hotjar`, `gtag`, `mixpanel`, `segment`, `firebase/messaging`, `onesignal`).
- The CI Playwright browser install sits inside the existing one-retry install pattern (`tests/test_ci_workflow.py:209-228`).

**Never:** webkit/firefox runs; screenshot/visual tests; new runtime deps; changes to the token layer or fonts (1.4a); edits to DESIGN.md:464 (separate owner sync in deferred-work).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| Clean build | current `/` | e2e green, allowlist green | — |
| Google font request | page fetches `fonts.gstatic.com` | e2e fails naming the URL | — |
| New dependency | unlisted package in `dependencies` | allowlist test fails naming it | — |
| Denied package | e.g. `@vercel/analytics` in devDeps | denylist test fails | — |

</frozen-after-approval>

## Code Map

- `web/e2e/` -- empty (`.gitkeep`). Add `web/playwright.config.ts` (testDir `e2e`, `webServer: npm run start`, port 3000, `reuseExistingServer: !CI`). Vitest's `include` (`tests/**`) does not pick up `e2e/`.
- `web/app/layout.tsx` -- `next/font/google` self-hosts at build time (1.4a). The runtime must not hit Google; `web/scripts/check_fonts.py` already checks built CSS/HTML statically, and e2e adds the runtime proof.
- `.github/workflows/ci.yml:61-91` -- `unit` job Node steps: npm ci (retry), typecheck, token lint, lint, build, Font check, Web tests. Add after `Web tests`: the Playwright install (retry wrapper), then `Web e2e` (`npm run e2e`).
- `tests/test_ci_workflow.py:209-228` -- `NETWORK_TOKENS`/retry guard; add `playwright install` as a network token. `tests/test_repo_layout.py` -- required-file list and `WEB_PINS` (append-only).
- `.gitignore` -- add `web/test-results/` and `web/playwright-report/`.

## Tasks & Acceptance

**Execution:**
- [x] `web/package.json` -- devDep `@playwright/test` `1.64.1`; script `e2e: playwright test` -- deps
- [x] `web/playwright.config.ts`, `web/e2e/platform.spec.ts` -- the asserts (a)–(e) from Boundaries; collect requests with `page.on('request')` across load and `networkidle` -- runtime constraints
- [x] `web/tests/deps.test.ts` -- allowlist equality + denylist -- dependency policy
- [x] `.github/workflows/ci.yml` -- the two steps per Code Map -- required CI
- [x] `tests/test_ci_workflow.py`, `tests/test_repo_layout.py`, `.gitignore` -- order guard (`Web e2e` after `Web build`), retry token, new paths and pins -- guards
- [x] `epics.md`, `EXPERIENCE.md` -- remove the JS budget at the four lines in Decisions (owner-approved sync) -- doc sync
- [x] `web/README.md` -- browser floor and how to run e2e locally -- docs

**Acceptance Criteria:**
- Given a push/PR, when `unit` runs, then the allowlist and e2e checks run, and any failure fails the job.
- Given the clean tree, when `npm run build && npm run e2e` runs locally, then both pass.

## Verification

**Commands:**
- `cd web && npm run build && npx playwright install chromium && npm run e2e` -- expected: pass
- `cd web && npm test -- --run && npm run typecheck && npm run lint && npm run lint:tokens` -- expected: pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: pass
