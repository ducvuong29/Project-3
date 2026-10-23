# Deferred Work

- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Sync planning docs to the built-in-email owner decision (epics.md E2 note + Story 1.5 email-assertion lines).
  evidence: Owner decision 2026-10-22 (Supabase built-in email on both projects) diverges from epics.md:404 (Mailtrap/Brevo/Resend) and 1.5's "exactly 1 confirmation email" integration assertion (epics.md:535,563). Editing planning docs requires owner approval; Story 1.5 needs the rework (or a sandbox inbox) decided before it starts.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Settle the Secret Manager topology — the epic AC says "each environment has its own Secret Manager" while runbook §5 uses one GCP project with dev-/prod-prefixed secret names.
  evidence: epics.md:421 vs runbook §5 (single project `rag-project3`, secrets `dev-eval-key` etc.). Decide at GCP provisioning time (demo phase): two GCP projects or prefixed names in one — then align runbook §5 and the spec Decisions.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Reconcile the Qdrant collection-naming grammar — epic AC 1.1 requires a dev__/test__ env prefix for every non-live collection, AD-9's examples (v1__fixed__word) are bare.
  evidence: epics.md:408 vs ARCHITECTURE-SPINE.md AD-9. Pre-existing planning-doc conflict; Epic 2 creates the first experiment collections, so the owner must settle the grammar before Story 2.2a.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
  summary: Clean up sprint-status.yaml format issues (MM-DD-YYYY timestamps vs ISO 8601 convention, absolute machine-specific story_location, truncated story keys).
  evidence: Pre-existing generated file (bmad-sprint-planning output); not caused by this story. Cosmetic; fix when the sprint-status file is next regenerated or edited.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-repository-scaffold-migrations-runner-ci.md`
  summary: Story 1.2 phần B — CI 5 job (unit/contract/data-gates/index-sync/retrieval-gate) + deploy pipeline Cloud Run/Vercel (AC3–AC4 + phần còn lại của AC5, gồm scripts/check_contract.py, scripts/wake_services.py, branch protection trên main).
  evidence: Tách khỏi spec 1.2 vì vượt 1.600 tokens (SCOPE STANDARD) — owner chọn Split A/B 2026-10-22. Owner decisions đã chốt cho phần B: (OQ-1) deploy jobs viết thật đầy đủ, mỗi job check GitHub Secrets trước — thiếu thì in lý do skip và exit 0 (demo phase chỉ thêm secrets); (OQ-2) unit job dùng 2 interpreter — api + eval trên Python 3.12, work/tools/tests trên 3.14, web trên Node. Scheduler first-200 và image-fail test vẫn defer theo runbook §7 (GCP).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-repository-scaffold-migrations-runner-ci.md`
  summary: Part B CI/deploy verification scope — unit job must provision a Postgres service + DATABASE_URL for the migrate.py tests (fail, not skip, when CI is set and DATABASE_URL is missing), add an executing Docker check (image build + label inspect now runs in the unit job via tests/test_docker_image.py; a container /healthz smoke still needs an image run at demo phase), decide web typecheck/lint/engines pins, pin pytest explicitly, and tag images with GIT_COMMIT.
  evidence: Review pass 1 of 1.2A (2026-10-22): migrate.py's only behavioral tests skip without DATABASE_URL (VG-1/BH-20); the Dockerfile is verified structurally only — no daemon in this environment (VG-2); web toolchain/lint belongs to the unit-job design (BH-27/BH-32); root suite currently uses unpinned pytest (BH-26); GIT_COMMIT image label is deploy wiring (BH-13).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-repository-scaffold-migrations-runner-ci.md`
  summary: Decide whether /healthz promotion needs a readiness endpoint checking Supabase/Qdrant connectivity, or stays liveness-only.
  evidence: /healthz is liveness-only by frozen design (ARCH:246; epics:451 gates promotion on its 200). A rollout with dead dependencies could still promote — an owner/planning decision needed before the first demo deploy (BH-11).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-repository-scaffold-migrations-runner-ci.md`
  summary: Write a root README quickstart (api/web/migrate commands and env vars).
  evidence: README.md is still the 11-byte stub; the scaffold adds three runnable surfaces documented only in the story spec (BH-31).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2b-ci-deploy-pipeline.md`
  summary: Re-evaluate GitHub Pro for branch protection (required checks on main) before the demo phase.
  evidence: Owner decision 2026-10-22 (OQ-1): a free private repo blocks branch protection (HTTP 403, verified); enforcement is process-based — PRs into develop, merge only when CI is green. Revisit if hard enforcement matters for demo-phase quality gates.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-design-token-layer-contrast-baseline.md`
  summary: Story 1.4b — UX-DR17 platform constraints: Playwright e2e on next start (zero fonts.googleapis.com/fonts.gstatic.com requests, all requests and @font-face same-origin, no service-worker/manifest, body 15px at 360px), dependency allowlist (no PWA/push/analytics/session-replay/ad pixels), / First Load JS <=170 KB gzipped asserted in the CI unit job, and the browser floor documented in web/README.md as the pinned stack's real floor (Chrome/Edge/WebView 111, Safari 16.4, Firefox 128 — owner decision 2026-10-23).
  evidence: Split from Story 1.4 at planning (owner decision 2026-10-23): the full spec was ~2,700 tokens; 1.4a (tokens, fonts, contrast, token lint) unblocks Story 1.5 on its own, while 1.4b adds Playwright tooling and the budget measurement as an independently shippable gate.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-design-token-layer-contrast-baseline.md`
  summary: Owner sync of DESIGN.md:464 browser floor — replace "minimum Chrome 109 / WebView 109 [ASSUMPTION]" with the pinned stack floor (Chrome/Edge/WebView 111, Safari 16.4, Firefox 128).
  evidence: Tailwind 4.3.3 and Next 16.4.2 both require Chrome 111+/Safari 16.4+ (Tailwind also Firefox 128+); owner chose to document the real floor (2026-10-23); planning docs need owner approval to edit (AGENTS.md policy).

- source_spec: `_bmad-output/implementation-artifacts/spec-1-3-one-data-contract.md`
  summary: Widen the web contract-name ESLint rule before Epic 3 UI work — derive the guarded names from web/lib/api-types.ts (all ~35 schemas, not the AC's five), and cover local aliased exports (`export { X as Part }`), variable/function declarations and .js/.cjs/.mjs files, with an exact allowed-source match.
  evidence: Code review pass 1 of 1.3 (VG-3, BH-10, EC-13, EC-14): `type Verdict = ...` in web/components passes lint today; the config's own header states the single-source rule. No web consumer exists yet, so nothing is violated now.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-5a-auth-data-profiles-role-hook.md`
  summary: Story 1.5b — G1 `/auth/register` and G2 `/auth/verify-email` on Supabase Auth (pinned `@supabase/supabase-js`, shadcn button/input/label/card/alert with token classes, auth-card/form-field/password-field/resend-button, validators + string registry, jsdom + Testing Library tests for every G1/G2 AC incl. known/unknown-email DOM equality and the 60 s resend countdown with 30 s/10 s milestones).
  evidence: Split from Story 1.5 at planning (owner decision 2026-10-23): the full spec was ~3,500 tokens; 1.5a (profiles, trigger, RLS, token hook, integration CI) unblocks 1.6/1.7 on its own. Decisions already settled for 1.5b — wireframe fields incl. "Nhập lại mật khẩu"; the disclaimer "Thông tin pháp luật, không phải tư vấn pháp lý" is plain text, not a checkbox (owner 2026-10-23); email handed to G2 via sessionStorage; countdown starts on G2 arrival; fetch failure → "Không kết nối được. Kiểm tra mạng và thử lại.", any Supabase sign-up API error → generic "Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập.", resend error/429 → "Chưa gửi lại được. Thử lại sau."; `emailRedirectTo = ${origin}/auth/login`; no code branches on `user.identities`. Owner asked to start 1.5b right after 1.5a.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-4b-platform-constraints-gate.md`
  summary: Extend the UX-DR17 e2e beyond `/`'s initial state — request `/manifest.webmanifest` and `/sw.js` expecting 404, and repeat the service-worker/manifest check on every public route once Epic 3 adds them.
  evidence: Review pass 1 of 1.4b (VG-1, EC-4/5): `platform.spec.ts` checks `getRegistrations()` and `<link rel="manifest">` only after `/` loads, so a manifest route without a link tag, or a worker registered on another route or on user action, would pass.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-5b-sign-up-verify-email-screens.md`
  summary: Story 1.6 — clear `sessionStorage` `auth.pendingEmail` (`clearPendingEmail()` in `web/lib/auth/pending-email.ts`) after a successful login and on the confirmation landing, so a stale sign-up address does not linger or reappear on G2.
  evidence: Review pass 1 of 1.5b (BH-5, EC-7): only G2's "Đổi email" clears it today; it otherwise persists for the tab session.
