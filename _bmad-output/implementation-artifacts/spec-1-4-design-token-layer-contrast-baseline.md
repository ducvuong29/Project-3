---
title: 'Design Token Layer & Contrast Baseline (1.4a)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 2630e228c7c1593fae3b646b76dcf94145509f80
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/DESIGN.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `web/app/globals.css` is one `@import "tailwindcss";` line: no brand tokens, fonts or contrast gate, so Story 1.5's auth-card and every later screen would invent visual values and could silently break the DESIGN.md accessibility baseline (epics:479–517, UX-DR1/2).

**Approach:** Initialise shadcn/ui, port DESIGN.md's front matter into `globals.css` (literal `--cc-*` values, Tailwind v4 `@theme inline` keys, shadcn variable mapping), load both fonts with `next/font/google` (build-time download, served same-origin), and gate it in the `unit` CI job with token, contrast, font-cmap and token-lint checks.

## Decisions

- **Split (owner 2026-10-23)** — this spec is 1.4a. UX-DR17 platform constraints (Playwright network/360px e2e, dependency allowlist, `/` ≤170 KB First Load JS, browser-floor docs with the stack's real floor) are 1.4b in deferred-work; 1.4b keeps "Slip: never cut".
- **Isolation (owner 2026-10-23)** — worktree `F:\RAG-1-4`, branch `story/1-4` from `develop`; Story 1.3 runs in parallel in `F:\RAG` and owns ESLint. Merge after 1.3 lands: rebase, regenerate `package-lock.json` with `npm install`.
- **Fonts (owner 2026-10-23)** — `next/font/google`: Google's pre-subset woff2 files (latin + vietnamese unicode-range subsets) are fetched at build and self-hosted under `/_next/static/media`, so no browser request reaches Google. This is the named artifact + toolchain (no local subsetting). Runtime `<link>`/`@import` to Google stays forbidden. A build-time fetch failure fails `Web build` (accepted flake risk; no build retry).
- **Libraries (proposed)** — only shadcn's standard set, exact pins: `class-variance-authority` 0.7.1, `clsx` 2.1.1, `tailwind-merge` 3.7.0, `lucide-react` 1.61.0, `tw-animate-css` 1.4.0. `radix-ui`, `sonner`, form libs arrive with the stories that use them.

## Boundaries & Constraints

**Always:**
- Every DESIGN.md front-matter key under `colors:` (24), `typography:` (15), `spacing:` (unit, 1–16, 13 layout keys incl. `source-panel-min` 380 and `source-panel-max` 520 as two keys) and `rounded:` (8) exists 1:1 with its value in px: literals as `--cc-color-*`, `--cc-space-*`, `--cc-radius-*`, exposed as `--color-*`, `--spacing-*`, `--radius-*` (+ `--container-content`/`--container-reading`) in `@theme inline`. Reference shape: `.working/react-code/design-tokens.css`. Plus DESIGN.md §Elevation's `scrim` `rgba(20, 24, 22, 0.45)` and `overlay-shadow` as tokens.
- `@theme` resets the default palette (`--color-*: initial`) and re-adds `--color-transparent` and `--color-current`. The 13 Be Vietnam Pro levels are `--text-<key>` with `--line-height`/`--font-weight`/`--letter-spacing` sub-keys (display −0.01em, overline +0.04em). `legal-title`/`legal-body` are `@utility` classes that also set `font-family: var(--font-law)`. All sizes are fixed px (no `vw`/`clamp`). `body` uses `--text-body`, `--font-sans`, background and foreground.
- The shadcn mapping follows Design Notes. Light only: no `.dark`, `prefers-color-scheme` or dark tokens.
- Contrast test parses the real `globals.css` and computes WCAG relative luminance. Each of the 26 DESIGN.md pairs must equal its documented ratio at 2 dp (all verified 2026-10-23). `divider`/`border` must be < 3:1 (decorative).
- Fonts: Be Vietnam Pro 400/600/700 and Noto Serif 400/600, `subsets: ["latin", "vietnamese"]`, `display: "swap"`, `preload: true`, `variable: "--font-be-vietnam-pro"` / `"--font-noto-serif"` feeding `--font-sans`/`--font-law`. Variable classes go on `<body>` (layout guard matches `<html lang="vi">` literally).
- `npm run lint:tokens` is a standalone Node script, no ESLint. It scans `web/{app,components,lib}/**/*.{ts,tsx,css}` and fails on:
  - hex, `rgb(a)`, `hsl(a)` or `oklch` literals outside `app/globals.css`, including Tailwind arbitrary color values (`bg-[#…]`, `text-[rgb(…)]`);
  - any `var(--x)` not defined in `globals.css` (`:root` or `@theme`), not a `variable` string parsed from `app/layout.tsx`, and not `--tw-*`.
- New CI work is new steps inside the existing `unit` job; job ids are pinned by `tests/test_ci_workflow.py`. Network installs use the existing retry wrapper, and npm deps are exact-pinned (fix any `^` that `shadcn init` writes).

**Never:**
- Color literals or default-palette classes in components.
- Google Fonts at runtime.
- A blanket 4.5/3 floor.
- ESLint files or deps (owned by 1.3).
- Playwright, budget or allowlist (1.4b).
- Editing DESIGN.md or planning docs.
- Changing the `<html lang="vi">` tag.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Token drift | A value in `globals.css` edited | Token/contrast test fails naming key or pair, expected vs actual | Blocks merge |
| Missing mapping | A shadcn var removed | Mapping test fails naming it | Blocks merge |
| Literal in source | `bg-[#fff]` or `style={{color:"#000"}}` | `lint:tokens` exit 1 with file:line | Blocks merge |
| Undefined token | `var(--colour-ok)` | `lint:tokens` exit 1 naming it | Blocks merge |
| Glyph loss | A family's built woff2 union lacks `ạ`/`Đ` | `check_fonts.py` fails naming codepoint + family | Blocks merge |
| Google URL in build | Built CSS `@font-face src` or `index.html` references `fonts.googleapis.com`/`fonts.gstatic.com` | `check_fonts.py` fails naming file + URL | Blocks merge |

</frozen-after-approval>

## Code Map

- `web/app/globals.css` -- rewrite: `@import "tailwindcss";` first, then `tw-animate-css`.
- `web/app/layout.tsx` -- fonts; variable classes on `<body>`; keep `<html lang="vi">` (`tests/test_repo_layout.py:257-263`).
- `web/app/page.tsx` -- replace `text-gray-600`, `text-3xl`, `text-base` and `max-w-2xl` with token classes; `tests/page.test.tsx` expects `>${APP_NAME}</h1>`.
- `web/package.json` -- add the `lint:tokens` script and deps. In `tests/test_repo_layout.py`, `WEB_PINS` (120-128) and the required files (80-94) are append-only, because 1.3 edits the same lists.
- `.github/workflows/ci.yml:61-81` -- unit job Node steps; `uv` and Python 3.12 are already set up in that job. `tests/test_ci_workflow.py` limits retry to install steps; the unit timeout stays 30.
- Build output: `next/font/google` writes hashed woff2 files to `.next/static/media/`, CSS to `.next/static/**/*.css`, and the prerendered `/` to `.next/server/app/index.html`.

## Tasks & Acceptance

**Execution:**
- [x] `web/components.json`, `web/lib/utils.ts`, `web/package.json` -- run `npx shadcn@4.21.5 init` (new-york, CSS variables) first; re-pin its deps exactly; its `globals.css` output is replaced by the next task -- shadcn base
- [x] `web/app/globals.css` -- all tokens, `@theme inline`, shadcn mapping, 13 `--text-*` + 2 legal `@utility`, base body -- token layer
- [x] `web/app/layout.tsx`, `web/app/page.tsx` -- fonts wired; token classes only -- fonts
- [x] `web/scripts/lint-tokens.mjs` + `lint:tokens` script -- scanner per Boundaries -- lint
- [x] `web/scripts/check_fonts.py` -- after build:
  - Group `.next/static/media/*.woff2` by name-table family (nameID 16, else 1).
  - Assert each family's union cmap covers đ/Đ, ă/Ă, â/Â, ê/Ê, ô/Ô, ơ/Ơ, ư/Ư, U+1EA0–1EF9 and U+0300/0301/0303/0309/0323.
  - Assert every built CSS `@font-face src` is a relative `/_next/static/media/` URL.
  - Assert built CSS and `.next/server/app/index.html` contain no Google font host.
  - Print one OK line per family.
  - Purpose: font gate.
- [x] `web/tests/tokens.test.ts`, `web/tests/contrast.test.ts`, `web/tests/lint-tokens.test.ts` -- cover:
  - every key and value, including both source-panel keys by name;
  - each shadcn var, the 15 levels incl. family, and the floors;
  - no `.dark`/`prefers-color-scheme`;
  - the 26 pairs;
  - a lint fixture per matrix row.
- [x] `.github/workflows/ci.yml` -- `Web token lint` before `Web build`. After `Web build`, `Font check` from the repo root: `uv run --python 3.12 --with fonttools==4.63.0 --with brotli==1.2.1 python web/scripts/check_fonts.py` -- required CI
- [x] `tests/test_ci_workflow.py`, `tests/test_repo_layout.py` -- assert both new steps exist and their order relative to `Web build`; add the new paths/pins -- guards

**Acceptance Criteria:**
- Given shadcn init and `globals.css`, when `npm test -- --run` runs, then `components.json` exists, and every DESIGN.md color/spacing/radius key (incl. `surface`, `surface-muted`, `source-panel-min`, `source-panel-max`) and every listed shadcn var resolves to its documented value.
- Given the type scale, when the token test runs, then all 15 levels match DESIGN.md family/size/line-height/weight/letter-spacing, body ≥ 15px and caption ≥ 12px with no viewport-relative sizes.
- Given the token layer, when the contrast test runs, then all 26 pairs equal their documented ratios at 2 dp and `divider`/`border` stay < 3:1.
- Given `npm run build`, when `check_fonts.py` runs, then both families cover the Vietnamese codepoints, and every `@font-face src` is same-origin with `font-display: swap`.
- Given a source with a color literal or undefined `var(--…)`, when `npm run lint:tokens` runs, then it exits 1 naming file:line; the clean tree exits 0.
- Given a push/PR, when `unit` runs, then the lint, the vitest suites and the font check run, and any failure fails the job.

## Implementation Notes

- 2026-10-23, implementation (sonnet subagent, worktree `F:\RAG-1-4`): `globals.css` token layer (24 colors + scrim/overlay-shadow, 13 `--text-*` + `legal-title`/`legal-body` `@utility`, spacing/layout, radii, shadcn mapping, palette reset keeping transparent/current, base body); `components.json` + `lib/utils.ts`; five exact-pinned deps; `next/font/google` in `layout.tsx` (variables on `<body>`); token classes in `page.tsx`; `scripts/lint-tokens.mjs`; `scripts/check_fonts.py`; vitest `tokens`/`contrast`/`lint-tokens` + `tests/helpers/css.ts`; CI `Web token lint` (before build) + `Font check` (after build); guard updates.
- Deviations: shadcn 4.21.5 `init` no longer offers `new-york` and pulled `radix-ui`/`shadcn`/`button.tsx` — removed; `components.json` written with `"style": "new-york"` and `lib/utils.ts` by hand. CI font step uses `uv run --locked` (existing every-uv-run-is-locked guard). Turbopack emits `../media/*.woff2` (relative to `/_next/static/chunks/`) — accepted as same-origin alongside `/_next/static/media/`; `local()`-only fallback faces skipped for the swap check. Legal utilities use `@apply font-law` (the next/font variables live on `<body>`, so a `:root`-level `var(--font-law)` would not resolve them). Be Vietnam Pro 600 reports nameID-1 family "Be Vietnam Pro SemiBold" (no nameID 16), so it is checked as its own group — three OK lines, coverage still per file group.
- Orchestrator additions (matrix audit): `check_fonts.py` functions take a `next_dir` (default `.next`); new `tests/test_check_fonts.py` builds synthetic fonts with fontTools FontBuilder and covers clean pass, missing `ạ`/`Đ`, Google host in CSS (both hosts), Google `<link>` in `index.html`, missing swap, missing build; root CI pytest step gains `--with fonttools==4.63.0` (guard assertion updated); `tests/test_check_fonts.py` registered in the layout guard.
- Verification (local, 2026-10-23): `lint:tokens` OK; vitest 142 passed (5 files); typecheck clean; `next build` OK; `check_fonts.py` exit 0 (3 OK lines, 109 codepoints each); built `index.html` preloads same-origin woff2 with `font-display:swap` in CSS; root suite 52 passed + 1 skipped (docker, no daemon).
- 2026-10-23, review pass 1 patches (implementer re-engaged): check_fonts base-family normalisation + REQUIRED_WEIGHTS (static usWeightClass, variable `wght` axis), fullmatch woff2 media URL, all `server/app/**/*.html` scanned; lint-tokens `hooks` dir, `.m?js/.jsx`, wider case-insensitive color functions, `--radix-*` allowed, comment-stripped definitions; new `web/tests/layout.test.ts` (font options + `<body>` variable classes); contrast white-on-destructive ≥4.5 (26-pair table unchanged); `tests/test_check_fonts.py` weight/variable/traversal/nested-html cases; layout guard lists `layout.test.ts`. Re-verification: lint:tokens OK; vitest 156 passed (6 files); typecheck clean; build OK; check_fonts exit 0 (2 OK lines); root 59 passed + 1 skipped (docker).
- Root suite command needs fontTools: `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` (matches CI).
- Risks: build-time Google fetch with no retry (accepted); `/` preloads 8+ font files (latin+vietnamese x weights) — weigh against the 1.4b budget; `package-lock.json` must be regenerated after 1.3 merges.

## Spec Change Log

## Review Triage Log

Spec review (pre-approval, 2026-10-23, sonnet): 15 findings. All were accepted and fixed in this draft:
- spacing/radius coverage;
- `--color-*` reset re-adds transparent/current, plus a scrim token;
- font check narrowed to CSS `src` + HTML;
- build-fetch flake accepted;
- family grouping by name table;
- exact CI step;
- legal `@utility`;
- `--destructive-foreground` mapped to the `primary-foreground` value;
- re-pinning after init;
- six G/W/T ACs;
- lint glob and resolution;
- light-only test;
- body-class placement;
- page.tsx classes.

#15 (preload weight cost) was deferred to the 1.4b budget.

Pass 1 (2026-10-23) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG); reviewers ran on sonnet per owner instruction:

- VG-1 font weights / `<body>` wiring unverified — medium (pre-verified gap) → patch (check_fonts asserts per-family weights incl. variable `wght` axis; vitest asserts layout.tsx font options + body classes).
- BH-2 / EC-10 dropped weight passes; SemiBold treated as own family — medium — verified: real build has `Be Vietnam Pro SemiBold` nameID 1 and Noto Serif as one variable font; removing a weight keeps "Be Vietnam Pro" present → grouped with VG-1, patch.
- BH-4a / EC-13 `../media/` prefix accepts traversal/non-woff2 — low — verified (startswith only) → patch (fullmatch woff2 media URL).
- BH-5 / EC-12 only `index.html` scanned — low — verified: `_not-found.html` and future prerendered routes unscanned → patch (all `server/app/**/*.html`).
- EC-1 lint skips shadcn `@/hooks` alias dir — low — verified (`components.json` aliases hooks) → patch.
- BH-6a / EC-5 lint misses color-mix/lab/lch/hwb/color()/uppercase RGB — low — verified → patch (regex, case-insensitive).
- BH-6b lint skips .js/.jsx/.mjs — low — verified → patch.
- EC-6 `var(--radix-*)` flagged as undefined — low — verified: first shadcn/Radix component (Story 1.5) would fail lint → patch (allow `--radix-`).
- BH-7 / EC-7 comment-only definitions count as defined — low — verified (regex over raw text) → patch (strip comments).
- EC-14 / BH-9c white on `destructive` (mapped `--destructive-foreground`) ungated — medium — verified: new pairing introduced by this story, DESIGN.md requires checking new pairings → patch (separate ≥4.5 assertion; 26-pair table unchanged).
- BH-1 brotli/real woff2 decode not in pytest — low — real woff2 decoding runs in the CI `Font check` step on the actual build → reject.
- BH-3 union cmap vs per-file unicode-range — maybe-false low — would need per-face unicode-range parsing; union matches the AC ("font covers codepoints") → reject.
- BH-4b data:/protocol-relative URLs / `}` in url / swap in comment — low — fullmatch patch rejects data:/`//` forms; Next never emits commented faces → reject remainder.
- EC-11 uppercase `URL(` / data URI with `;` — low — Next emits lowercase `url(`; unlikely → reject.
- BH-6c default-palette classes not flagged — low — reset makes them emit no CSS; visible immediately in dev → reject (fix adds class-name parsing).
- BH-6d / EC-4 hex regex false positives on `#bad`-style anchors — low — unlikely in practice, fix needs context parsing → reject.
- EC-2 zero files scanned prints OK — low — only with a wrong `--root`; CI uses the default → reject.
- EC-3 `--root` without value → TypeError — low — developer-only, loud failure → reject.
- BH-7b `var(--font-sans)` passes lint but may be undefined at runtime under `@theme inline` — maybe-false low — would need a built-CSS check of emitted vars → reject.
- EC-8 `--color-white/black` removed breaks shadcn `bg-black/50` — low — by design: DESIGN.md `scrim` token exists (`bg-scrim`); components adapted when added → reject.
- EC-9 weight 500 / italic not loaded — false — DESIGN.md uses only 400/600/700 (UI) and 400/600 (law), no italic.
- BH-8 / EC-16 / EC-17 css helper fragility (nested braces, missing block, trailing semicolon) — low — loud test failure, globals.css is controlled → reject.
- EC-15 / BH-9b luminance NaN on 3-digit hex — low — tokens test pins 6-digit values → reject.
- BH-9a contrast ratios hard-coded, not parsed from DESIGN.md — low — matches the frozen AC (assert documented ratios) → reject.
- BH-10a components.json schema validity / future `shadcn add` rewrites — maybe-false low — `shadcn add` overwriting globals.css would fail the token tests loudly → reject.
- BH-10b / EC-claim `../media/` vs frozen `/_next/static/media/` — false — Turbopack's `../media/` resolves under `/_next/static/media/` (same-origin); documented deviation.
- BH-10c spacing-count wording — false — 11 scale + 13 layout keys as specified.
- BH-11a `p-7`/`p-9` use Tailwind's 4px multiplier — false — the multiplier is 0.25rem = 4px, i.e. still the 4px unit.
- BH-11b `min-h-screen` uses vh — low — pre-existing class in page.tsx → reject.
- BH-11c legal utilities not exercised in a built page — low — built CSS verified to emit `var(--font-noto-serif)` (implementation notes) → reject.
- BH-11d body has no explicit letter-spacing 0 — false — DESIGN.md defines none.
- BH-12a / EC-claim Font check `uv run --with` not retried — low — same pattern as the existing `--with pytest/pymupdf` steps; the retry rule targets `npm ci`/`uv sync` install steps → reject.
- BH-12b `--locked` + `--with` validity in CI — false — `--locked` validates the root lock; `--with` deps are ephemeral (verified locally).
- BH-12c build-time Google fetch flake — low — accepted owner decision (Decisions/Fonts) → reject.
- BH-12d 1.4b not in sprint-status — low — tracked in deferred-work; story key 1-4 stays open until 1.4b → reject.
- BH-12e page.test.tsx not updated — false — it asserts heading text only.
- EC-18 / EC-claim pytest without fonttools fails collection; spec Verification command omits it — low — CI step carries `--with fonttools==4.63.0`; fix is a spec edit → reject (correct command recorded in Implementation Notes).
- EC-claim legal utilities use `@apply font-law` not literal `font-family: var(--font-law)` — low — documented deviation, built CSS correct → reject.
- EC-claim sans levels' family not asserted per level — false — Tailwind `--text-*` keys cannot carry family; sans family comes from body `font-sans`, asserted.

## Design Notes

shadcn mapping:

| shadcn var | Maps to |
|---|---|
| `--background` | background |
| `--foreground` | foreground |
| `--card`, `--popover` | surface (their `-foreground` = foreground) |
| `--primary`, `--primary-foreground` | primary, primary-foreground |
| `--secondary`, `--muted` | surface-muted (`--secondary-foreground` = foreground) |
| `--muted-foreground` | muted-foreground |
| `--accent` | primary-tint (fg primary) |
| `--border` | border |
| `--input` | border-strong (control-outline rule) |
| `--ring` | primary |
| `--destructive` | destructive |
| `--destructive-foreground` | `var(--cc-color-primary-foreground)` (white text on the solid confirm button) |
| `--radius` | 10px (shadcn's `calc(var(--radius)…)` base) |

The explicit `--radius-xs…full` keys in `@theme` win over shadcn's derived sm/md/lg/xl.

## Verification

**Commands:**
- `cd web && npm run lint:tokens && npm test -- --run && npm run typecheck && npm run build` -- expected: all green
- `uv run --python 3.12 --with fonttools==4.63.0 --with brotli==1.2.1 python web/scripts/check_fonts.py` (repo root, after build) -- expected: one OK line per family, exit 0
- `uv run --with pytest==9.1.1 python -m pytest -q tests` (repo root) -- expected: all green
