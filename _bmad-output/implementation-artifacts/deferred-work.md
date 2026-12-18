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
- source_spec: `_bmad-output/implementation-artifacts/spec-1-6a-login-session-lossless-return.md`
  summary: Story 1.6b — G4 `/auth/forgot-password` (always "Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu.", `resetPasswordForEmail` with `redirectTo` `/auth/confirm`) and G5 `/auth/reset-password` (one new-password field, ≥ 8, `updateUser` → `signOut` → G3 "Đã đặt mật khẩu mới. Đăng nhập để tiếp tục."), the `recovery` branch of `/auth/confirm`, and the reset-expired alert "Link đã hết hạn, yêu cầu link mới" + "Gửi link mới" → G4 on G3 (`?error=reset_link`) and on G5 without a session; the owner edits the Reset password template to `{{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=recovery`.
  evidence: Split from story 1.6 at planning (owner, 2026-10-23): the full spec was ~4,000 tokens against the 1,600 scope standard; 1.6a keeps session, G3, landing, draft, the admin placeholder and sign-out. Carried-over draft decisions: G5 has no confirmation field (epics), G4 shows the success status for every non-network outcome, its network error is "Chưa gửi được link. Thử lại.".
- source_spec: `_bmad-output/implementation-artifacts/spec-1-6a-login-session-lossless-return.md`
  summary: Add an automated browser-cookie → `proxy.ts` / `/admin` round-trip test (sign in against a stubbed Supabase auth endpoint, then load `/admin` and `/`) so a misconfigured `createBrowserClient` cannot ship with green CI.
  evidence: Review pass 1 of 1.6a (VG-1): every unit test mocks `@/lib/supabase/client` or `@supabase/ssr`; the cookie session written by the browser and read by the proxy is verified only by the README manual checks.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-6a-login-session-lossless-return.md`
  summary: Owner decision — map 5xx / unknown `signInWithPassword` errors on G3 to the network alert instead of "Email hoặc mật khẩu không đúng" (currently only retryable errors and 429 do).
  evidence: Review pass 1 of 1.6a (BH-2, EC-4): the frozen Decision sends every other error to the credentials alert, so a server outage tells a user with correct credentials that they are wrong; not email-dependent, so anti-enumeration is unaffected.
- source_spec: none
  summary: Story 1.7b — database and web isolation half of 1.7: token-hook fail-closed (an error inside `custom_access_token_hook` yields `user_role='user'` plus a log line; needs a forward migration `0004+`) with the negative test that no client path can set editor/admin, executable per-table RLS matrix over `pg_tables`/`pg_policies` on dev (RLS on every table, deny-by-default, no select-own on `profiles`, no anon/authenticated policy outside conversations/messages), two-JWT A/B test, self-escalation test (no INSERT/UPDATE of `profiles.role`, re-decoded JWT still `user`), signup-trigger regression, and the service-role isolation check (scan the web build output and decode every `NEXT_PUBLIC_*`, source grep secondary, no `SUPABASE_SERVICE_ROLE_KEY` import under `web/`), all wired into CI `integration`/unit fail-not-skip.
  evidence: Split from Story 1.7 at planning (owner decision 2026-10-23): three independently shippable parts would exceed the 1,600-token scope standard; 1.7a (API guards, caller matrix, fixtures, role refresh) ships first and its seeded A/B/editor/admin fixtures are reused by 1.7b. Story key `1-7` stays open until 1.7b ships.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Harden the article-heading continuation heuristic (_is_continuation rejects legit headings after a numbering gap when the previous line ends in lowercase/comma)
  evidence: Frozen work/ heuristic promoted for parity; changing it breaks index parity with the eval corpus artifacts. Revisit with corpus accuracy work in Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Guard remove_headers_footers against deleting repeated body lines in the edge zone of short (2-page) documents
  evidence: Frozen work/ behavior (edge=2, min_ratio=0.5); a 2-page doc with a repeated body line in the first/last two lines loses it. Parity-bound; revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Broaden article-heading regexes to accept uppercase letter suffixes (Điều 15A)
  evidence: Frozen work/ regex `\d+[a-zđ]?` produces no candidate for "Điều 15A."; changing it diverges from indexes built by work/ tools. Revisit with Story 2.4 corpus accuracy.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Strip BOM (U+FEFF) and soft hyphen (U+00AD) in the canonical nfc()
  evidence: Common PDF-extraction artifacts not handled by the frozen work/ textutil.nfc; changing normalization diverges from frozen corpus artifacts. Owner decision needed for a follow-up.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Make promoted check_folder resilient to one unreadable/encrypted PDF so diagnostics reports survive
  evidence: Pre-existing frozen work/ behavior; check_folder aborts and loses reports for remaining PDFs. Parity-bound diagnostics, not the ingest gate.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Refine bare-page-number removal so edge-zone content lines (e.g. split-heading numbers) are not dropped
  evidence: Frozen work/ remove_headers_footers drops any RE_PAGE_NUMBER-shaped edge line; a bare number that continues a split "Điều" heading at a page edge would be lost. Parity-bound; revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Exempt structural headings (Chương/Mục/Điều) from remove_headers_footers so a real heading repeated as a running header is not deleted
  evidence: Reproduced: a 4-page doc with the real "Chương I" heading on page 1 and the same text as a running header on later pages loses the heading everywhere; frozen work/ heuristic, parity-bound. Revisit with Story 2.4 corpus accuracy.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Extend RE_END to standalone signature titles (CHỦ TỊCH QUỐC HỘI, KT. BỘ TRƯỞNG, TM. ...) without a promulgation sentence
  evidence: Reproduced: without the "Luật này ... Quốc hội" sentence, "CHỦ TỊCH QUỐC HỘI" enters Article.text; frozen work/ RE_END, parity-bound. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Record Section (and Part) structure on ArticleIndex/Article for the Story 2.1b chunker instead of re-scanning the line stream
  evidence: RE_SECTION candidates truncate spans but no sections collection exists and "Phần" is undetected; epic requires Part/Chapter/Section/Article/Clause chunking. Handoff note for 2.1b planning.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Track single-quote and angle quote marks (‘ ’ ‹ ›) in quoted-amendment detection
  evidence: OPEN_QUOTES/CLOSE_QUOTES only cover “”«»; frozen work/ behavior, parity-bound. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Make the header-repeat ratio count only non-blank pages so blank pages do not dilute it
  evidence: remove_headers_footers divides by len(pages) including blank pages; docs with many blanks keep their repeated headers in Article.text. Frozen work/ behavior, parity-bound. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Extend norm_article_id to clause-plus-point and reversed forms, and align heading-detection grammar with ArticleIndex.get() so diacritic-free "Dieu 5" lookups resolve
  evidence: norm_article_id("Điều 5 khoản 2 điểm a") == "5 khoản 2 điểm a" and get("Dieu 5") is None for an index whose id is "5"; beyond the story AC and frozen work/ parity. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Reject structural-heading and page-number lines in _title_from_next so a bare "Điều 6" or "12" is never borrowed as an article title
  evidence: index_lines([["Điều 5", "Điều 6", ...]]) gives article 5 the title "Điều 6"; frozen work/ behavior, parity-bound. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Extend tests/test_repo_layout.py with the new product modules (api/rag/text.py, api/rag/ingest/{article_index,parse,check_pdf}.py) and the pymupdf/underthesea lockfile pins
  evidence: The layout guard still passes if any 2.1a module is deleted; the frozen spec Never clause forbids touching root tests/ in this story, so it needs an owner-approved follow-up.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Normalize _shape() so gazette headers with page numbers on alternating edges reach the repeat threshold (1,607/4,885 articles in 41/49 corpus PDFs carry CÔNG BÁO/Số)
  evidence: Corpus-verified in review pass 4: BLDS 2015 (172 pp) edge shapes split 78/78 (0.453 < 0.5); frozen work/ heuristic, parity-bound. Revisit with Story 2.4 corpus accuracy.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Treat "Phần thứ" headings as span boundaries so Part headings do not leak into Article.text (15 corpus articles affected)
  evidence: Corpus-verified in review pass 4 (BLHS VBHN, BLDS 2015, BLHS 2015); frozen work/ behavior, parity-bound; related to the Section/Part metadata handoff for 2.1b. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Add corpus-shaped synthetic fixtures (gazette header with page numbers, Phần heading, Bộ luật promulgation, VBHN verification block, unaccented Noi nhan, glued footnote digits) once the corresponding heuristics land in Story 2.4
  evidence: Review pass 4: current fixtures pass while the corpus forms fail in 41/49 (headers), 15 articles (Phần) and 9/49 (signature) PDFs; fixtures for deferred heuristics would fail until 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1a-text-utilities-article-index-text-layer-gate.md`
  summary: Match PDFs case-insensitively in check_folder so uppercase .PDF files are not silently omitted on POSIX
  evidence: Frozen work/ check_pdf globs "*.pdf" case-sensitively; diagnostics-only, parity-bound. Revisit with Story 2.4.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1b-legal-structure-chunker.md`
  summary: VBHN footnote notes (494 lines) and footnote digits glued to titles/clause starts, plus the two absorbed Articles (BLDS 2005 Điều 710, NĐ 63/2011 Điều 6), need cleaning heuristics.
  evidence: Owner decision D9 (2026-10-24); corpus survey in story-2-1b/decision-record.md. Revisit with Story 2.4 corpus accuracy.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1b-legal-structure-chunker.md`
  summary: Verify `article_title` is not injected into any Qdrant payload (it lives only in `chunks.article_title`; the heading stays verbatim in the text).
  evidence: Owner decision D1 (2026-10-24). Check in the Story 2.2a payload builder.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-1b-legal-structure-chunker.md`
  summary: Budget the article_bc embedded input (breadcrumb + Khoản lead-in + body) against the chosen embedder's max input length; the 2.1b cap applies to body text only, in whitespace tokens.
  evidence: Review pass 1 B18/E5 (verified): a long lead-in or deep breadcrumb can push embedded_text past a 512-subword model limit. Settle once Story 3.1 picks the embedder.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2a-searchindex-port-qdrant-adapter-schema-embedder-foundation.md`
  summary: Epic 3 `build_filter(ctx)` must treat a null `expiry_date` as open-ended (`IsNull OR range`) when applying the date window; the payload always carries `expiry_date` as `null` or an ISO date.
  evidence: Story 2.2a payload design (all seven keys always present, `expiry_date` may be `null`); a plain range condition would silently drop documents with no expiry.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2a-searchindex-port-qdrant-adapter-schema-embedder-foundation.md`
  summary: Story 2.9a must reuse `rag.ports.parse_collection_name`'s version regex (`VERSION_RE`) for frozen version names instead of defining its own.
  evidence: Owner naming decision 2026-10-24 (collection names are `{version}__{layout}__{tokenizer}`; frozen-version names must also be valid collection versions and never contain `__`).
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2b-sync-check-rebuild.md`
  summary: Story 2.6a must store uploaded PDFs at `documents/{doc_id}.pdf` in the `STORAGE_BUCKET` (default `rag-corpus-store`); the Storage orphan purge only recognises that key grammar. Epics 2.6a pins no key: owner to amend the epics.
  evidence: Story 2.2b purge_storage_orphans deletes only `documents/{doc_id}.pdf` objects older than 24 h whose doc_id has no `documents` row; any other key is reported and never deleted.
  resolved: 2026-10-27 — story 2.6a spec pins `documents/{doc_id}.pdf`; epics 2.6a amended to name the key (owner-approved).
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2b-sync-check-rebuild.md`
  summary: Stories 2.3a/2.4 must write the `corpus_versions` row (k1, b, avgdl > 0) for a version/layout/tokenizer before indexing it; `rebuild_index` never writes it.
  evidence: rebuild exits 2 with `corpus_version_missing` (no row while chunks exist) or `avgdl_not_computed` (avgdl 0 while some dl > 0); BM25 weights cannot be recomputed without them.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2b-sync-check-rebuild.md`
  summary: Story 2.9b must widen the `index_sync.ALLOWED_VERSIONS` allow-list (dev/test/live) to frozen versions behind the fingerprint check, and add exit 5 `fingerprint_mismatch` to both CLIs.
  evidence: Story 2.2b exits 2 `frozen_version_unsupported` for any other version; `EXIT_FINGERPRINT_MISMATCH = 5` is reserved in rag/index_sync.py.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2b-sync-check-rebuild.md`
  summary: The dev integration check (`test_index_sync_dev.py`) rebuilds `test__article_bc__word` from the whole dev `chunks` table and `seed` overwrites the dev `test` corpus_versions avgdl; once Story 2.4 seeds the corpus into dev, scope the check to fixture docs or give it an isolated version.
  evidence: `chunks` carry no version column, so `rebuild --version test` indexes every ready/tombstoned dev chunk; `index_fixture.seed` upserts `corpus_versions(test, *, word)` with fixture-only avgdl and `purge` never restores it.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2b-sync-check-rebuild.md`
  summary: Story 2.3a must commit a chunk's `chunks` row before upserting its Qdrant point, otherwise `sync_check --purge-orphans --doc-id <processing doc>` can delete live staging points as orphans (unverified until 2.3a exists).
  evidence: `purge_orphan_points` in doc_id mode deletes every scanned point of that doc whose chunk_id has no `chunks` row; settle by checking 2.3a's write order or adding a processing-doc test there.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-2b-sync-check-rebuild.md`
  summary: Verify `SupabaseObjectStore.list/remove` against a live Supabase Storage bucket (folder entries `id: None`, `created_at` format, offset paging, per-object remove results) before the first real `--purge-orphans` run.
  evidence: Only a hand-written stub covers the storage3 response shape; no integration test uploads and purges a throwaway object (unverified, medium if wrong: a silent no-op or a crash on the destructive path).
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-3a-ingest-worker-stages.md`
  summary: Run the deployed-job smoke for the Cloud Run Job `ingest` — insert a queued row and `gcloud run jobs execute ingest` against the real deployed image — once Story 3.1 lands the real embedder.
  evidence: Story 2.3a smoke AC requires the deployed job to run all stages including embed; only FakeEmbedder exists until 3.1, so the CI smoke runs the entrypoint locally and the demo-phase deployed smoke is deferred (owner decision 2026-10-25, option A).
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-3a-ingest-worker-stages.md`
  summary: Sync the planning docs with the owner-approved smoke renegotiation — epics.md 2.3a AC "Cloud Run Job ingest đã deploy image thật" still carries the deployed-image smoke, which now runs at demo phase after Story 3.1 (owner decision 2026-10-25, option A).
  evidence: The decision is recorded in spec 2.3a's frozen block and deferred-work.md, but AGENTS.md requires compass/PRD/ADs/epics to be updated together when a decision changes; editing planning docs is an owner action.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-3a-ingest-worker-stages.md`
  summary: Decide retention for terminal `ingest_jobs` rows (`done`/`failed`) — no epic story owns a purge, and the table accumulates forever.
  evidence: Review pass 1 finding BH-6: the story adds the table with no retention path; a purge (like the pipeline_log policy in the spine) needs an owner decision or an epic-level story.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-3a-ingest-worker-stages.md`
  summary: Assign `scripts/run_pending_ingest.py` (named in the spine repository layout, L414) to a story — no epic story creates it.
  evidence: Review pass 1 finding BH-12: the spine lists the script but the epics never assign it; without it, an infra-failed job row is only retried when the next upload happens to invoke the job.
  resolved: 2026-10-27 — assigned to story 2.6a (spec 2.6a creates the script and pins its drain-then-exit-0 behavior).
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-3a-ingest-worker-stages.md`
  summary: Add `api/db/migrations/0005_corpus_schema.sql` to `tests/test_repo_layout.py` REQUIRED_FILES — the corpus-schema migration itself is unguarded (0001–0004 and 0006 are pinned, 0005 is not).
  evidence: Review pass 1 finding BH-20: pre-existing hole from 2.2a; the layout guard passes even if 0005 is deleted.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-3a-ingest-worker-stages.md`
  summary: Reconsider the deploy step ordering — the ingest job deploys AFTER traffic promotion, so a broken job definition is discovered only after prod has switched.
  evidence: Review pass 2 finding BH2-18: the `migrations < build < smoke < promote < ingest` order is pinned by the pre-existing Story 1.2 workflow guard; moving the job deploy before promotion is a deploy-design decision beyond story 2.3a.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-3b-ingest-verify-ready-replacement-cleanup.md`
  summary: Owner-side planning-doc sync — epics.md Story 2.3b AC still pins "tổng expected 4.885 Article" while the frozen spec (owner decision 2026-10-26) pins 4,887 (BLDS 2005 expected 777/actual 775).
  evidence: The spec's Design Notes and Review Triage Log (pass-1 OQ1, pass-2 BH2-15) record the amendment; AGENTS.md policy makes planning-doc edits owner-only, and the workflow defers them to the owner.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-4-seed-the-49-document-corpus.md`
  summary: Owner-side planning-doc sync — record the Story 2.4 decisions (temporary OpenAI embedder pin, new `domains` table, `scripts/seed_corpus.py`, promoted `corpus/manifest.csv`) in `project-compass.md` and the AGENTS.md "Where things are" pointers.
  evidence: Review pass-1 finding BH-21: the embedder decision (openai/text-embedding-3-large/1024, "dùng tạm" until the week-2 bake-off) and the new artifact locations are recorded only in the spec; AGENTS.md policy makes planning/agent-context edits owner-only.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-4-seed-the-49-document-corpus.md`
  summary: Owner-side data review — manifest provenance notes for `guid_259-2026-ND-CP` (Công báo site root as source_url) and `guid_283-2026-ND-CP` (Quảng Nam portal folder) are not reproducible sources, and the `dist_100-2015-QH13` note describes an empty effective window that the row itself does not carry.
  evidence: Review pass-1 finding BH-23: the manifest is frozen owner data (never edited without approval); the seed ingests whatever the promoted copy holds, so raising the notes is the owner's call.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-5-effective-status-from-dates.md`
  summary: Owner-side planning-doc sync — update AD-18's canonical signature wording: the spine pins `effective_status_at(doc, d)` (ARCHITECTURE-SPINE.md:163) while the built module takes explicit `(effective_date, expiry_date, d)` dates.
  evidence: Review pass-1 finding BH-1, verified against spine line 163 vs `api/rag/effective.py:32`; the approved spec's Design Notes pin the dates signature, so only the AD text is stale; AGENTS.md makes planning-doc edits owner-only.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-5-effective-status-from-dates.md`
  summary: Owner-side planning-doc sync for the api-scoped single-implementation decision — epic Story 2.5 still requires the guard over "toàn bộ codebase" (epics.md:1237-1239), AD-16 and AD-18's Scoring bullet say `verify_dates.py` calls `effective_status_at` of AD-18 (ARCHITECTURE-SPINE.md:152,168), and the spec's frozen Never "duplicate the computation in another `api/` module" should be narrowed to status classification because AD-18's Filter rule and Story 3.4's ACs (spine:165, epics.md:2295,2301-2303) require `build_filter` to encode the same date window, with the already-specified 12-date agreement test as the control. The spec's frozen Intent sentence (line 16) also names only `verify_dates.py` while `manifest.status_on()` remains a tooling computation used by `work/scripts/eval_v2/`.
  evidence: Review pass-2 findings BH2-2/BH2-3, verified: the owner decision 2026-10-27 scoped the guard to `api/` product code and exempted `work/tools/` tooling (the spec's Boundaries bullet), but the epic and AD texts were not updated; AGENTS.md requires planning docs to change together and makes those edits owner-only.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6a-documents-admin-api-upload-path.md`
  summary: Update story-1-1/runbook.md §5's demo-phase secret list with `prod-supabase-access-token` (referenced by the deploy-api `--set-secrets` since 2.6a) and note the api-runner secretAccessor grants now applied by the deploy workflow.
  evidence: 2.6a review pass 1 BH-2 (verified): no workflow step or runbook section creates the Secret Manager secret; prod secrets follow the out-of-band provisioning pattern, but the runbook list is now stale.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6a-documents-admin-api-upload-path.md`
  summary: Declare the documents admin routes' error responses (401/403/409 with the `existing` payload, 507) and the `ApiError` component in the OpenAPI contract so the generated `api-types.ts` types the errors Story 2.7's admin UI handles.
  evidence: 2.6a review pass 1 BH-8 (verified): the three paths document only 200/202/422 + HTTPValidationError; the 2.6a ACs required only the request/response models and regen, so the error surface belongs to the consuming story.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6a-documents-admin-api-upload-path.md`
  summary: Verify the Supabase Management API usage endpoint (`GET /v1/projects/{ref}/usage`, `storageSize` shape) against the real dev project before the demo-phase 507 test — the adapter's tolerant parser and fail-open design mean a shape change silently disables the storage_full gate.
  evidence: 2.6a review pass 1 BH-12 (verified): only hand-written fake payloads cover the parser; fail-open is the spec's Design Note, so live-shape verification is the missing check.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6a-documents-admin-api-upload-path.md`
  summary: Give `upload_urls` a retention path — purge consumed/expired rows (e.g., in `sync_check --purge-orphans` or a periodic job), since the table grows with every issued upload URL and nothing sweeps it.
  evidence: 2.6a review pass 1 BH-14 (verified): no retention story owns the table; the rate-limit AC was removed by owner decision 2026-10-27, so growth is bounded only by admin activity.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6b-documents-admin-api-list-detail-jobs-domains-delete.md`
  summary: Extend the `upload_urls` retention sweep to the DELETE path — deleting a Document leaves its consumed `upload_urls` row (PK `doc_id`, no FK) behind, so the table grows from both uploads and deletes until a sweep exists.
  evidence: 2.6b review pass 1 BH-1 (verified): `documents_admin._delete_rows` deletes only the five pinned tables; the 2.6a retention deferral above already owns the sweep, so this is the same gap with one more source.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6b-documents-admin-api-list-detail-jobs-domains-delete.md`
  summary: Add `QDRANT_URL`/`QDRANT_API_KEY` (and the `prod-qdrant-api-key` secret access) to the ingest Cloud Run job deploy when Story 3.1 lands `_default_deps` — the deployed worker currently refuses to start for lack of an Embedder adapter, so that job's env list has never been exercised.
  evidence: 2.6b review pass 1 BH-10b (verified): `ci.yml`'s "Deploy ingest job" sets only APP_ENV/DATABASE_URL/SUPABASE_URL/STORAGE_BUCKET, while `worker._default_deps` (`api/rag/ingest/worker.py:483-493`) raises until Story 3.1; no module under `api/rag/ingest/` reads QDRANT yet.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-6b-documents-admin-api-list-detail-jobs-domains-delete.md`
  summary: Restore the pinned decisions dropped by the Story 2.6b rewrite of `epic-2-context.md` (e.g. "live uploads continue" during freeze, `vocab` ids append-only, payload carries "no text or status", the 30 s heartbeat / 5 min lease, the admin UI's "no horizontal page scroll" rule).
  evidence: 2.6b review pass 1 BH-15 (verified by diffing the old and new context text): the rewrite compresses these rules away, and future stories (2.9a/b) read this file as their context; AGENTS.md makes agent-context edits owner-only, so the fix is the owner's.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-8-documents-table-e-ingest-status-delete.md`
  summary: Decide the recovery path for a Document stuck in `status='processing'` after ingest cleanup fails — the table disables its delete forever while the API would accept the DELETE (409 only guards queued/running jobs), with no failed-state surface on E.
  evidence: 2.8 review BH-19 (verified): failure cleanup deletes the documents row best-effort (`api/rag/ingest/stages.py:1298-1346`), so the wedge appears only when that DB delete fails; `deleteBlockedReason` (`web/lib/admin/documents.ts`) then pins the row undeletable in the UI. Options for the owner: follow the job-busy state instead of raw `status`, or add a recovery affordance on E.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-8-documents-table-e-ingest-status-delete.md`
  summary: Update the planning UX artifacts so screen E's search-check badge copy no longer shows the superseded recall format ("Kiểm tra tìm kiếm: Recall 0,82 → 0,81 ✓ ổn định") — Story 2.8 ships the approved `{hits}/{total} đạt ✓ ổn định` form instead.
  evidence: 2.8 review BH-18 (verified): `wireframes-text.md` screen E, `EXPERIENCE.md` and `DESIGN.md` document-table rows still carry the recall example; AGENTS.md makes planning-doc edits owner-only, so the fix is the owner's.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-2-9b-corpus-version-freeze-snapshot-restore-tombstones.md`
  summary: Confirm the Qdrant snapshot download needs no redirect handling — `httpx.get` defaults to `follow_redirects=False`, so any 3xx from `/collections/{c}/snapshots/{n}` surfaces as `SearchIndexUnavailable` (exit 4) and the custom `api-key` header can never cross to another origin; only a deployment proxy deliberately redirecting that endpoint would need revisit.
  evidence: 2.9b implementation review G17 (rows 4/27/37, low): verified against httpx 0.28.1 that `follow_redirects` defaults to False and `QdrantIndex.download_snapshot` passes no redirect option; the original note's premise (httpx forwards the header across origins) holds only when redirects are explicitly enabled.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-2a-rung-enum-seed-layouts-cleanup.md`
  summary: Story 3.2b — frozen `RungConfig`, 11 presets in `rungs.yaml`, five research-backed versioned prompt files, RFC 8785 JCS `config_hash` and the request privilege gate; draft with owner decisions saved at `spec-3-2b-rungconfig-presets-prompts-config-hash.md`.
  evidence: Story 3.2 spec was ~3,000 tokens; owner chose to split on 2026-11-01, doing the enum/seed-layout cleanup (3.2a) first as the epic's "first thing".
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-2a-rung-enum-seed-layouts-cleanup.md`
  summary: The 3.2b entry above calls the story a "draft" while `spec-3-2b-rungconfig-presets-prompts-config-hash.md` frontmatter says `status: 'ready-for-dev'` with actionable tasks — align the wording when 3.2b is resumed.
  evidence: 3.2a review BH-16 (carried, loop 2): deferred-work.md's split note says "draft with owner decisions saved", which reads as an unapproved draft; the spec itself is ready-for-dev and its step-02 will re-check it against the 3.2a result.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-2b-rungconfig-presets-prompts-config-hash.md`
  summary: Resolve the B0 prompt-set tension — B0 consumes `claims`/`split`/`exceptions` but retrieves zero documents, and every prompt forbids outside knowledge, so B0 has no prompt path that can answer; decide the no-document composition (or a B0 prompt variant) as part of the Story 3.3 pipeline and the owner's 3.3/3.7 wording review.
  evidence: 3.2b review BH4 (verified): B0's preset (frozen: F features, no legs) plus the frozen "claims always" prompt-set rule leave the no-retrieval baseline with document-requiring prompts; the frozen block forbids pipeline work in this story, so resolution is 3.3's.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-2b-rungconfig-presets-prompts-config-hash.md`
  summary: Define ownership of `kind="exception"` claims for rungs that consume both `claims.md` and `exceptions.md` (V3+), plus how the pipeline composes the two outputs (dedup/merge or separate calls), in Story 3.3.
  evidence: 3.2b review BH5 (verified): both prompt files emit `kind="exception"` with no documented owner or merge rule; the frozen prompt-set rule pins both files for V3+, and pipeline composition is explicitly out of this story's scope.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3a-v0-b0-pipeline-core.md`
  summary: Story 3.3b — eval-only SSE transport for the 3.3a pipeline: signed-in route (anonymous 401, `prod` rejected until 3.9), `X-Eval-Key` verification against the existing `EVAL_KEY` secret (constant-time), B0 reachable only with the key, unprivileged eval fields ignored via `resolve_ask`, SSE `data:` serialization with `type`/`schema_version`/`request_id`/monotonic `seq`, route inventory update, and `api/tests/test_stream_contract.py` (owned by 3.3; 3.9 extends it).
  evidence: Story 3.3 spec was ~4,000 tokens; owner chose a three-way split on 2026-11-02 (3.3a pipeline core, 3.3b route, 3.3c checkpoint).
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3a-v0-b0-pipeline-core.md`
  summary: Story 3.3c — article-mode scorer wiring (`eval/tools/eval_retrieval.py` over route debug chunks, distinct gold Articles, page mode labelled "diagnostic"), `fixed` collection built with `scripts/rebuild_index.py --layout fixed` before the gate and dropped after, Dev-527 V0 retrieval gate with `stop_after=retrieve` and 0 LLM calls, `eval/fixtures/dev20.json` end-to-end run, week-4 report ("no SM-4 gate at week 4"), and the 100-request latency run. Owner decisions 2026-11-02: (1) the no-diacritics section uses a derived slice `eval/fixtures/dev_nodiacritics.json` = deterministic diacritic-stripped copies of the self-written (non-ALQAC) Dev items with their original gold, frozen files untouched; (2) the 100-request latency run targets a local backend against dev Supabase/Qdrant, not the deployed prod service — the artifact must state this deviation from the AC/AD-17 "deployed service" wording, and the planning docs need an owner-approved note.
  evidence: Same three-way split of Story 3.3 (2026-11-02); the checkpoint depends on 3.3a + 3.3b and has external side effects (collection build/drop, paid model calls) that the owner runs.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3a-v0-b0-pipeline-core.md`
  summary: Owner-approved planning edit — Story 3.3 epic ACs (epics.md ~2089/2093) say `meta.split_fallback=true`; the carrier is the `parts` event (`split_fallback`) plus `PipelineResult`, because `meta` precedes the split stage.
  evidence: 3.3a spec review finding 6; owner decision 2026-11-02 (carrier on `parts`). AGENTS.md makes planning-doc edits owner-only.
- source_spec: none
  summary: Story 3.7 — fix the live checker smoke `api/tests/test_live_smoke.py::test_openai_checker_live_structured_output_parses` (OpenAI `gpt-5.4-nano`), which fails locally with a real key; root cause not investigated.
  evidence: Local full api suite on 2026-11-02 (after commit 221b5df): fails with and without that change; skipped in CI (no OpenAI key). V0/3.3c do not use the checker; owner deferred it to 3.7.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3c-article-scorer-week-4-checkpoint.md`
  summary: Owner-approved AC wording edit — the Story 3.3 epic AC for the Dev-527 gate assumes zero LLM calls, but 3.3c option (c) keeps V0's split call on every item; reword the AC so 0-LLM retrieval-only runs arrive with Story 4.3's stage cache.
  evidence: 3.3c spec decisions (owner, 2026-11-02), "Zero-LLM gate: option (c)". AGENTS.md makes planning-doc edits owner-only.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3c-article-scorer-week-4-checkpoint.md`
  summary: Clarify "(not dev20)" in the latency fixture selection — `latency100.json`'s rule says "first 100 (not the dev20 slice)" yet its ids start with dev20's 20, so the rule text contradicts its own data.
  evidence: 3.3c review finding BH-5 (maybe-false, medium unverified): if the owner meant a disjoint slice, latency should select 100 ids excluding dev20's; settle by asking the owner what "(not dev20)" means, then fix the slice + rule text + fixture or the wording.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3c-article-scorer-week-4-checkpoint.md`
  summary: Owner task — after Story 3.5 Phase B, run `drop_collection.py --version live --layout fixed --tokenizer word` (pause 3), then re-run `report --date 2026-11-03 --build-exit 0 --drop-exit <code>`.
  evidence: Latency (30), gate provenance re-run and the pre-drop report finished 2026-11-03/04 (all four JSON artifacts + `week4-report-2026-11-03.md` in `eval/runs/`; see the 3.3c spec "Runbook completion"). The drop waits because the 3.5 spec (decision 2026-11-03) re-runs V0 on `live__fixed__word` in Phase B.
- source_spec: `F:/RAG/_bmad-output/implementation-artifacts/spec-3-3c-article-scorer-week-4-checkpoint.md`
  summary: Runbook gaps — no checked-in step to re-mint `EVAL_JWT` (password grant with `SUPABASE_DEV_ANON_KEY`, which holds the single cloud project's anon key); `JINA_API_KEY` is absent (owner key; V0 does not need it, rerank does from 3.6).
  evidence: Observed while running the week-4 runbook 2026-11-03/04; the mint script lived only in the session scratchpad. The `.env` `DEEPSEEK_API_KEY =` stray space was fixed locally 2026-11-04.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-4-layout-selection-question-date-window-domain-filter.md`
  summary: Existing dev527 V0 run records unknown source revision and must not be used as reproducible confirmatory evidence without a provenance-valid rerun.
  evidence: Three-layer Story 3.4 review observed git_commit=unknown in the pre-existing eval/runs/dev527-v0-2026-11-03.json committed before this build; preserve the historical run and settle provenance by rerunning with a canonical Git revision.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-v3-rerank-degraded-mode-refusal-gate-status-compute.md`
  summary: Reject resumed hybrid-gate runs when the Dev source path or canonical Git blob hash changes.
  evidence: The pre-existing run_gate resume checks only backend/rung provenance, then replaces source with the current Dev hash. Changed question text with unchanged IDs can therefore mix measurements from different sources. Validate source before making resumed calls and add a no-call/no-write regression.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-v3-rerank-degraded-mode-refusal-gate-status-compute.md`
  summary: End-to-end answer latency is too slow for a chat product. Diagnose the generation stage first, then optimize. Week-4 V0 (`eval/runs/week4-latency-2026-11-03.json`, 30 requests) measured total p50 67 s and p95 188 s. Generate alone was p50 62.7 s and p95 178.8 s, with TTFT p50 20.8 s and p95 96 s. Split p95 was 14.7 s.
  evidence: `deepseek-flash` is currently served by DeepSeek-V4.1-Flash-1017 (DeepSeek pricing page, read 2026-11-06). The adapter sends no `thinking` parameter. Dev runs average only ~1,000 tokens/item, so ~60 s per generation is abnormal. Candidate causes:
    - hidden reasoning tokens;
    - provider queueing or peak-hour throttling;
    - long outputs.
    Proposed order:
    1. Measure first. When Story 3.9 creates `pipeline_log`, also record generate TTFT, tokens/s, output tokens and reasoning tokens. Compare peak against off-peak hours.
    2. Then, by expected impact:
       - disable thinking if it is on;
       - stream claims as each one passes the check (AD-4 change; needs owner approval);
       - re-run the generator bake-off with faster candidates (new selection record);
       - skip split for single-part questions;
       - parallel per-Part generation and `max_tokens`.
    Planning-doc and model changes are owner-only (AGENTS.md).

- source_spec: `_bmad-output/implementation-artifacts/spec-embedding-bakeoff-bge-qwen.md`
  summary: Add boundary tests for `embed_bakeoff.decide` at exactly +0.02 delta and -0.02 reference gap.
  evidence: Review finding 7; current tests use deltas far from the edge, so a `>=`/`>` slip would pass.
- source_spec: `_bmad-output/implementation-artifacts/spec-embedding-bakeoff-bge-qwen.md`
  summary: Stop `api/adapters/embed/openai.py` `_error_message` from forwarding provider error bodies into `EmbedderUnavailable` (keep status only, or redact).
  evidence: On 2026-11-08 an OpenAI 401 body echoed a masked key fragment into session output via this path; pre-existing production code.
- source_spec: `_bmad-output/implementation-artifacts/spec-embedding-bakeoff-bge-qwen.md`
  summary: Check the bake-off BM25 leg against production retrieval (hybrid trails dense on R@5 for both arms).
  evidence: Unverified (medium if real). Settle by comparing `sparse_query` + BM25 top-100 for ~10 Dev questions against the live Qdrant sparse leg; the decision is unaffected because dense-only R@50 also selects BGE.
- source_spec: `_bmad-output/implementation-artifacts/spec-embedding-switch-qwen3-8b.md`
  summary: Wire per-key model secrets (incl. `DEEPINFRA_API_KEY`) into the Cloud Run api deploy and re-embed + rebuild the deployed prod store before any deploy of the Qwen pin.
  evidence: `ci.yml:451` mounts one combined `MODEL_API_KEYS` secret that no code reads; prod still holds 3-large vectors while `models.yaml` now pins Qwen3-8B.
- source_spec: `_bmad-output/implementation-artifacts/spec-embedding-switch-qwen3-8b.md`
  summary: Find why `test__article_bc__word` held 6 stale points (5182 before, 5176 after `--recreate`).
  evidence: Unverified (medium if a sync/tombstone bug). Settle by diffing the old point ids against live `chunks` for the test version.
- source_spec: `_bmad-output/implementation-artifacts/spec-embedding-switch-qwen3-8b.md`
  summary: Record the embedding model in the frozen corpus-version fingerprint.
  evidence: `api/rag/freeze.py:247-256` hashes content, metadata and chunking only, so a frozen version does not show which embedding built its vectors.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-9a-ask-endpoint-product-path-contract-eval-switches.md`
  summary: Story 3.9b — `pipeline_log` (migration `0010_pipeline_log.sql`, one row per ask written before the terminal event, the epic column list without `question_date_ignored`, plus `ignored_fields`, `support_out_of_context`, `dropped_exceptions`, `gate_outcome`, `cited_effective_status`, generate TTFT/reasoning tokens), `AskRequest.conversation_id` (absent → server-generated) with 409 `conversation_busy` ("Đang xử lý câu trả lời trước") via a session advisory lock on the ask connection, `error_code=client_disconnected` rows, and log-write failure → `error{internal, retryable:true}` with no `final`.
  evidence: Split at the 3.9 spec token gate (owner 2026-11-09; full spec ~4.5k tokens). Planned design: the route buffers events from the first `claim`/`gap`/`debug`/terminal event, writes the row from `PipelineResult`, then flushes, so a failed write never sends an `error` after a claim; an advisory lock (not in-process) because Cloud Run may run several instances.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-9a-ask-endpoint-product-path-contract-eval-switches.md`
  summary: `B_thr` + `stop_after=context` + gate refusal emits `final{answer_status:"refused", stopped_after:"rerank"}`, which `validate_stream` rejects (`contracts.py:670-674`), so the eval client fails the run as an invalid stream.
  evidence: Verified at `pipeline.py:946-950`: the gate-refusal finish carries `answer_status` while `ask.stop_after` is still set. Pre-existing (the removed echo produced the same invalid pairing); B_thr gate tuning is Epic 4. Suggested fix: emit `stopped_after` only on stop-path finishes (where `answer_status` is null).
- source_spec: `_bmad-output/implementation-artifacts/spec-3-9a-ask-endpoint-product-path-contract-eval-switches.md`
  summary: `meta.corpus_as_of` has two precisions — midnight-ICT date for `live` (`rag/domains.py:40` returns a date) vs the exact `built_at` for named versions.
  evidence: The live path is pre-existing 3.3b behavior the spec's Code Map endorses ("live keeps `rag/domains.py:40`"); the displayed data date is identical either way. Aligning the live path to the full timestamp would change pre-existing behavior, so it is deferred rather than patched.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-9a-ask-endpoint-product-path-contract-eval-switches.md`
  summary: The Epic 4 eval harness must convert frozen question history `{question, answer}` (work/tools/schema.py) to the API's `{role, content}` Turn shape before replaying.
  evidence: Verified `work/tools/schema.py` stores history as `{"question", "answer"}`; the API contract now requires `{role: user|assistant, content}`. The mapping (question → `role=user`) is trivial but currently undocumented anywhere the harness author would look.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-9b-pipeline-log-conversation-busy-disconnect-terminals.md`
  summary: Define a retention/purge mechanism for `pipeline_log`, which stores the raw question, full `parts`/`claims`/`retrieval` JSONB and `user_id` with no cleanup.
  evidence: Review BH-11/BH2-15; the spine's policy is purge after the thesis defense and on request (`ARCHITECTURE-SPINE.md:393`), with anonymization in Story 3.13, and the mechanism is project/ops-level (already deferred for `ingest_jobs` and `upload_urls`).
- source_spec: `_bmad-output/implementation-artifacts/spec-3-10a-citizen-shell-guest-home-header-domain-filter.md`
  summary: Story 3.10b — signed-in ask flow: `web/lib/sse.ts` (parse/validate `AskEvent`), submit with Ctrl/Cmd+Enter (IME-safe), user bubble, two-phase step progress with retrieved chips, hidden answer/failure announcer, busy `aria-disabled` state, network-error draft keep, session-expired redirect with draft + domain, domain applied to the next question only; flips `ASK_ENABLED`.
  evidence: Owner split Story 3.10 on 2026-11-10 (≈45 ACs, full spec ≈3000 tokens); 3.10a ships the shell and composer input with send gated off.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-10a-citizen-shell-guest-home-header-domain-filter.md`
  summary: Update the planning `epics.md` AskRequest text from "1–4000 ký tự" to the shipped 1–2000 limit (owner approval required).
  evidence: Story 3.10a (owner decision 2026-11-10) changed `MAX_QUESTION_CHARS` to 2000 and bumped the contract to v4; `epics.md:2773` still says 1–4000, and AGENTS.md forbids editing planning docs without the owner's approval.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-10b-signed-in-ask-flow-sse-step-progress.md`
  summary: Add a client-side stall/timeout path (or a cancel control) for an ask stream that opens and then stops sending.
  evidence: Review BH-3, unverified (medium if real). Settle by pointing the client at a server that accepts `/v1/ask`, sends headers, then never writes or closes: if `reader.read()` stays pending indefinitely the busy state never ends. The product API always terminates streams (generation/check timeouts emit an error terminal), so reproduction needs a stalling middlebox.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-10b-signed-in-ask-flow-sse-step-progress.md`
  summary: Decide provenance for the untracked `eval/runs/bm25-validate-2026-11-09.json` — commit it with its run command/corpus version or discard it.
  evidence: Review BH-23; the file predates this story's baseline and is field-identical to the 2026-11-04 run except `date`, so as an untracked artifact it adds no evidence.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-11a-answer-card-trust-states-gap-exception.md`
  summary: Story 3.11b — neutral turns: plain non-Vietnamese text turn (`final` with `answer_status=null` + `message_vi`), invalid/missing trust label → failure turn with contract-error log, and the inline failure turn (`role="alert"`, heading "Chưa trả lời được, thử lại", "Thử lại" retry in the same slot without a second user bubble, cause lines for `grounding_unavailable`/`generation_failed`/`corpus_mismatch`, none for `internal`/`layout_unavailable`, never ❌); removes `OutcomePlaceholder`.
  evidence: Owner split Story 3.11 on 2026-11-13 (full spec ≈3500 tokens); 3.11a ships the answer card and keeps the 3.10b placeholder for error, non-Vietnamese and invalid-label terminals.
- source_spec: `_bmad-output/implementation-artifacts/spec-3-11a-answer-card-trust-states-gap-exception.md`
  summary: Dedupe `dropped_parts` in `api/rag/stages/compose.py` so a Part with several dropped claims emits one `claim_dropped` gap, not one identical gap per dropped claim.
  evidence: Spec review F3 (2026-11-13): `compose.py:91-92` appends the part id per dropped claim and `:100-101` emits a gap per entry; owner chose to render as received in 3.11a and fix the backend later.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-12a-article-route-signed-pdf-clause-span.md`
  summary: Story 3.12b — web citation chips as controls plus source viewer (≥1280 source column, 1024–1279 overlay, <1024 bottom sheet), clause highlight, PDF 403 refetch, deleted/loading/error states, stale-request abort.
  evidence: Owner split Story 3.12 on 2026-11-13 into 3.12a (backend article route + contract) and 3.12b (web), following the 3.10/3.11 pattern; 3.12b consumes the 3.12a contract.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-12b-citation-chips-source-viewer.md`
  summary: At >=1280px the sticky source aside (`sticky top-0 h-svh`) sits below the non-sticky page header, so at page top its bottom (PDF action) is header-height below the fold until the page scrolls.
  evidence: Review R20 (3.12b); `web/components/citizen/source-column.tsx` uses `h-svh` while `page-header.tsx` is not sticky; a header-height token or `calc(100svh - header)` is needed — fold into 3.14 responsive pass.

- source_spec: none
  summary: Story 3.13b — web G6 account panel (email read-only, change-password form, sign out, history privacy line, delete-conversation / delete-all-history confirm dialogs (account deletion cut by owner 2026-11-13), avatar enable) consuming the 3.13a conversation and account APIs.
  evidence: Split from story 3.13 at bmad-build step 1 (owner choice 2026-11-13); 3.13a ships the backend persistence/RLS/deletion APIs first because the UI depends on them.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-13a-conversations-persistence-rls-deletion-api.md`
  summary: History deletion anonymizes only `pipeline_log.question`/`user_id`; `parts` (sub-questions derived from the user's question), `claims` and `gaps` keep conversation-derived text — owner to decide whether anonymization should also null those columns.
  evidence: Review R6 (3.13a); `0010_pipeline_log.sql` stores `parts/claims/gaps` jsonb; the frozen intent and epics AC define anonymization as question/user_id null with request_id kept, so widening it needs an owner decision (Epic 4 reads these columns).

- source_spec: none
  summary: Story 3.14b — browser runtime pass on citizen surfaces: Playwright viewport matrix 320/360/768/1024/1280/1366/1440 (no horizontal scroll, 320 wrap, 1024–1279 overlay, ≥1280 columns 280/512/380–520 with 720 reading cap, sheet ≤90vh), axe WCAG 2.2 AA 0 critical/serious, landmark/heading semantics, tab order and shortcuts (Ctrl/Cmd+Enter, ToggleGroup arrows, PageUp/PageDown, Esc, mobile back closes overlay first), focus ring/return, `aria-disabled` while busy, live regions (two phase strings in `role="status"`, polite answer announcement, `role="alert"` failures, `aria-busy` skeleton, no token announcement/focus steal), touch targets ≥44 (chips 24 + 8px spacing), underlined links/chip border, reduced motion, no Sonner on answer/trust states, shell before data; plus fixes found (incl. the 3.12b R20 sticky source column fold).
  evidence: Split from story 3.14 at bmad-build step 1 (owner choice 2026-11-13); 3.14a ships the static CI guards (copy-lint, state matrix, component inventory, NFR-2 timing keys) first.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-14b-browser-responsive-keyboard-a11y-checks.md`
  summary: Check `citizen-a11y.spec.ts` status-phase assertions for flakiness with `--repeat-each`.
  evidence: Maybe-false review finding; assertions depend on fake-backend streaming timing.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-14b-browser-responsive-keyboard-a11y-checks.md`
  summary: Verify focus-ring contrast (WCAG 2.4.13) on primary and tint backgrounds and in forced-colors mode.
  evidence: Maybe-false review finding; ring is the primary colour and nothing measures its contrast against adjacent colours.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-eval-runner-four-tiers-run-records-freeze-gate.md`
  summary: Add retry/backoff for transient 429/5xx and a resume path (skip stored question_ids) to the eval runner before the confirmatory Test run (Story 4.6).
  evidence: `eval/runner/client.py` turns any non-200 into RunAborted and every run gets a fresh run_id, so one transient failure at item ~900 of the once-only Test tier forces a re-run.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-eval-runner-four-tiers-run-records-freeze-gate.md`
  summary: Enforce Test "exactly once" per corpus version in the runner (refuse when a completed tier='test' run exists; define the policy for failed runs) as part of Story 4.6.
  evidence: `eval/runner/gate.py` and `runner.py` check only the freeze tag and manifest; nothing queries eval_runs for a prior Test run, so FR-29 relies on operator discipline.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2a-scripted-metrics-paired-comparisons.md`
  summary: Story 4.2b — graded metrics and evidence report: read the Story 4.5 grade file (SM-1 with `claimed` = ≈400 AI-graded Claims AND ≥100 calibration AND kappa ≥ 0.6 AND Wilson upper bound ≤ 5% — owner decision 2026-11-16; key-fact script/judge disagreements resolved by the human and counted in `human_resolved`; SM-10 split/attribution on the ≈50-answer sample), fill SM-1 in the V5b-vs-B_thr/B_prompt comparison, RAGAS guard only (0 calls without `--milestone`, refuse the checker model, report `ragas: moved_to_thesis_phase` — owner decision 2026-11-16), B1 descriptive case-study section (20–30 items, screenshots, date; no paired row), and the Markdown evidence report.
  evidence: Split from story 4.2 at bmad-build step 2 (owner choice 2026-11-16); these parts need the Story 4.5 grade files, so 4.2b runs after 4.5 and before 4.6.
  resolved: 2026-11-17 — implemented in story 4.2b (`spec-4-2b-graded-metrics-evidence-report.md`).

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2a-scripted-metrics-paired-comparisons.md`
  summary: Emit dense-only and sparse-only retrieval lists (stages `dense`, `sparse`) in the debug event so per-leg Recall@5/MRR can be reported; do it in Story 4.3 together with the per-leg top-100 stage-cache payload.
  evidence: RRF fusion runs inside Qdrant (`api/rag/pipeline.py:841`), so no per-leg list exists today; owner chose on 2026-11-16 to defer the legs to 4.3; until then 4.2a reports `stage_missing` for them.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2a-scripted-metrics-paired-comparisons.md`
  summary: Story 4.2b — part-level SM-11 on partial gold items (answerable gold parts receiving `part_not_found`), using the SM-10 gold-part to system-Part mapping; also correct the epic-4 context line "AI judge wins script disagreements" to FR-27 (human decides).
  evidence: Spec review 2026-11-16: gaps carry only system `part_id` (`api/rag/stages/compose.py:99-103`), so mapping gold parts needs SM-10, which is in 4.2b; 4.2a computes SM-11 at item level only.
  resolved: 2026-11-17 — implemented in story 4.2b (`spec-4-2b-graded-metrics-evidence-report.md`).

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2a-scripted-metrics-paired-comparisons.md`
  summary: Pre-register one primary (confirmatory) metric per comparison pair and state the multiplicity policy (e.g. Holm within a pair family) before the Test run; today `compare.json` carries raw p-values for every metric and pair.
  evidence: Code review 2026-11-17 (finding 7): 9 pairs × up to 16 metric rows each, only `descriptive` separates primary from exploratory; owner decision needed in planning docs before Story 4.6.
- source_spec: `_bmad-output/implementation-artifacts/spec-4-2a-scripted-metrics-paired-comparisons.md`
  summary: Check whether the spec-pinned key-fact number regex mis-scores thousand-separated amounts (`10.000` vs `10000`, `1.000.000 đồng`) and, if so, renegotiate the normalization rule.
  evidence: Unverified (finding 8): settle by scanning dev/test `key_facts` for `\d{1,3}(\.\d{3})+` and comparing with how V5b Claims render the same amounts on a Dev run.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2b-graded-metrics-evidence-report.md`
  summary: Add `run_id` to the Story 4.5 `key.csv` format so SM-1 can tell apart graded Claims of two runs with the same rung and tier (claim ids are per record, not global).
  evidence: Review 2026-11-17 finding 13 (unverified scope, medium): 4.2b filters grades by `(question_id, claim_id)` present in the run, which separates tiers but not re-runs of one rung on one tier.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2b-graded-metrics-evidence-report.md`
  summary: Check whether the SM-10 overlap coefficient (|G∩S| / min(|G|,|S|), threshold 0.3) over-matches short system Parts, and retune the measure or threshold if so.
  evidence: Review 2026-11-17 finding 14 (maybe-false, would be medium): settle by human-checking `lists.sm10_alignment` on a real Dev run with V5b.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2b-graded-metrics-evidence-report.md`
  summary: Owner planning sync for the PRD key-fact rule: change the epics Story 4.2 AC (`epics.md:3936`, "human decides / human_resolved") to "AI judge decides, human value shown alongside", and add the `keyfacts/<grader_id>.csv` output to the Story 4.5 judge scope.
  evidence: Owner decision 2026-11-17 (4.2b Q2 = A, follows `prd.md:465`, `addendum.md:280`); planning docs may only be edited with owner approval (AGENTS.md).

- source_spec: none
  summary: Story 4.4b — refusal baselines B_thr/B_prompt: Dev-only `tune_refusal_threshold.py` (refusal F1 over max-over-Parts top rerank score, lower threshold on ties, `test_items_forbidden`), committed hash-covered threshold in preset B_thr (`tuned=true`), finished B_prompt prompt file, Dev run and `eval/runs/baselines-dev-<date>.json` (SM-1, SM-2, SM-C1, SM-11, SM-12 paired bootstrap vs V5b; `cheap_refusal_baselines: not_run` when cut by slip #8).
  evidence: Split from story 4.4 on 2026-11-18 (owner choice); independently shippable from Eval Mode (4.4a), slip #8 vs never-cut, and the combined spec exceeded the scope budget.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4a-eval-mode-final-eval-choice.md`
  summary: Owner planning sync for Eval Mode scope: replace "248 ALQAC true/false and multiple-choice items" (`prd.md:451`, epics L73 and Story 4.4 AC) with the frozen eval_v2 counts in the LLM plan (54 Dev / 116 Test), and record the `EvalMode.options: list[{key,text}]` shape.
  evidence: Owner decision 2026-11-18 (4.4a D1 = A, D2 = A); eval_v2 has 163 Dev + 347 Test ALQAC TF/MC items, none of the subsets is 248; planning docs may only be edited with owner approval (AGENTS.md).

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4a-eval-mode-final-eval-choice.md`
  summary: Owner planning sync: drop the retired `eval_mode_unavailable` from the AD error list (`ARCHITECTURE-SPINE.md:269`) now that Eval Mode is live (story 4.4a).
  evidence: Story 4.4a removed the error code from `ApiErrorCode`; planning docs may only be edited with owner approval (AGENTS.md).

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4b-refusal-baselines-b-thr-b-prompt.md`
  summary: Story 4.4b real Dev runs (V3 rerank sweep -> tune -> commit B_thr threshold + golden; V5b/B_thr/B_prompt Dev LLM runs; baselines report) plus eval-runner JWT auto-refresh so multi-hour runs survive Supabase token expiry.
  evidence: 2026-11-19 run blocked: no credentials in the agent shell (env guard), no eval-account login to mint/refresh a JWT, runner uses one `EVAL_JWT` per run (`eval/runner/runner.py:152`).

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4b-refusal-baselines-b-thr-b-prompt.md`
  summary: `scripts/restore_corpus.py` restores `{name}__{layout}__{tokenizer}` collections without the `fingerprint` collection metadata, so every `/v1/ask` on a restored frozen version answers 409 `corpus_mismatch` (`api/app/deps/ask.py` `_verify_fingerprint`).
  evidence: 2026-11-19: after `freeze_corpus.py v1.0` + `restore_corpus.py v1.0`, both `v1.0__*` collections had `metadata=None` while `live__*` carried the fingerprint; the Dev sweep failed on the first item with 409. Worked around by writing the `corpus_versions.fingerprint` into each restored collection's metadata via Qdrant `update_collection`. Fix: restore should set the metadata after the snapshot upload (and a test should assert it).
- source_spec: `_bmad-output/implementation-artifacts/spec-4-4b-refusal-baselines-b-thr-b-prompt.md`
  summary: Migrations 0010-0013 (pipeline_log, conversations/messages, eval_runs/results, stage_cache) were applied to the cloud Supabase DB from `develop` on 2026-11-19 (owner instruction), ahead of the deployed `main` code.
  evidence: The eval runner needs those tables; the schema ledger had 0001-0009 only. Additive tables, so the deployed API is unaffected; the next main deploy's migrate step will be a no-op for them.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4c-checker-sibling-exceptions.md`
  summary: Under ground v4, unanswerable Dev item civ-un-003 is answered `fully` by a claim marked grounded that says the documents do not regulate the matter (V5b v3 refused it).
  evidence: maybe-false, medium if true. The V5b v3 vs v4 run records show the change. Settle whether v4 wording or checker variance causes it by re-running ground v3 and v4 on the item several times.
- source_spec: `_bmad-output/implementation-artifacts/spec-4-4c-checker-sibling-exceptions.md`
  summary: In enforce mode, a grounded sibling exception claim without an in-window citation is dropped by compose while the answer claim it covers (ground v4 sibling rule) is still shown without its exception.
  evidence: maybe-false, medium if true. Not seen in the 22 answer flips of the 4.4c Dev runs. Settle by scanning V5b runs for answer claims grounded only via a sibling that compose dropped.
- source_spec: `_bmad-output/implementation-artifacts/spec-4-4c-checker-sibling-exceptions.md`
  summary: Ground v4 lets an answer claim rely on a sibling exception's verdict produced in the same checker call, with no instruction to judge exception claims first.
  evidence: maybe-false, medium if true. Settle by checking V5a v4 records for answer claims judged grounded via a sibling that the same call marked unsupported.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4d-v6-preset-abstain-prod-shadow-checker.md`
  summary: Make Supabase `chunks.dense` and Qdrant dense vectors byte-identical (owner wants them identical in every case); today Supabase stores halfvec(1024) and Qdrant Cosine re-normalizes on insert.
  evidence: 2026-11-22 read-only check over all 5 collections: only ~2.6% exact; normalized(Supabase) vs Qdrant max |diff| 7.45e-8, min cosine 0.99999988, so ranking is unaffected. A fix (store normalized float32, or compare after normalization in sync_check) changes the schema or rebuilds frozen v1.0 collections and the stage cache, so it needs an owner decision.
- source_spec: `_bmad-output/implementation-artifacts/spec-4-4d-v6-preset-abstain-prod-shadow-checker.md`
  summary: V6_shadow verdicts for Story 4.5 exist only in the local Supabase stack's `pipeline_log.shadow_verdicts`; exported to `eval/runs/dev-V6_shadow-20261121T180906Z-d6184a22.shadow-verdicts.json` (527 rows, 222 with verdicts); Story 4.5 should read that file or confirm the export is complete before resetting the local stack.
  evidence: run `dev-V6_shadow-20261121T180906Z-d6184a22` was made against the local stack (cloud egress limit); 222 rows carry verdicts.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-6a-test-gate-resume-run-plan.md`
  summary: Story 4.6b — Test report and the confirmatory run: `export_shadow_verdicts.py`, `sample.py --sample-id`, metrics `test-report` (`eval/runs/test-<date>/report.md` + `metrics.json`; Civil-Family SM-2 stratum of 24 + leakage; provenance incl. `freeze_tag`; labels `corpus v1`/`project3-confirmatory` + corpus v2 note; estimate §E5 F+BL vs actual cost), then the single Test run executed by the agent only after an owner checkpoint. Owner decisions 2026-11-24: (1b) agent runs Test only after reporting the 4.6a Dev rehearsal and receiving an explicit "chạy Test", with the owner having created `freeze-test-<date>`; (2a) one primary metric per D8 pair + Holm over the pair family, rest exploratory, agent proposes the table, owner approves and syncs compass/PRD/addendum/ADs before the run; (4a) AI judge `claude-opus-5-5`, same rubric hash, grades a 400-Claim sample of Test V6 displayed Claims, reusing the Dev calibration kappa.
  evidence: Split from Story 4.6 at bmad-build step 2 (owner choice 2026-11-24, spec ~2,400 tokens); depends on 4.6a gate/resume/run-test.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-6b-test-report-confirmatory-run.md`
  summary: Add a DB-backed test (CI `integration` job) for `PgStore.shadow_verdicts` (LEFT JOIN, `COLLATE "C"` order, NULL for a missing `pipeline_log` row).
  evidence: Code review 4.6b VG: only a fake store exercises the export; the 2026-11-21 byte check was a manual run on the local stack.

- source_spec: none
  summary: Story 4.7b — optional read-only `/eval` admin dashboard F (UX-DR18): 5 columns, empty/loading/error states, stacked cards <1024px, GET-only route inventory, server-side read under RLS, sidebar item "Kiểm tra tự động" only when shipped.
  evidence: Split from Story 4.7 on 2026-12-09 (owner choice); independently shippable from 4.7a demo readiness, and optional per UX-DR18 (never blocks Epic 4). Capacity ACs of 4.7 were already delivered by Story 2.10. Owner 2026-12-17: not planned for Project 3 (won't do unless reopened).
