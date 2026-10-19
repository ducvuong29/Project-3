# Spine Pair Review — Vietnamese Legal RAG with Trust Labels

**Reviewer lens:** Rubric walker (BMad UX Reviewer Gate)
**Scope:** `DESIGN.md` + `EXPERIENCE.md` (both `status: draft`), checked against `.memlog.md`, `.working/wireframes-text.md`, and the named sources. `reconcile-mockui.md` used for context only.

## Overall verdict

**fix-then-ready.** Coverage is strong: both user journeys have complete Key Flows, all 33 components have visual and behavioural specs, and state and visual-reference coverage is broader than the rubric requires. Three high-severity issues block `ready`: two explicit memlog `decision` reversals (the admin frozen-eval copy/recall banner and the exception applicability verdict) and a security-boundary contradiction with AD-12 (per-user RLS vs deny-by-default service-role access). The five medium issues are numeric, token and variant inconsistencies that will diverge in implementation if left. None requires structural rework; the fixes are surgical.

## Findings

| ID | Severity | File | Line / section | Problem | Concrete fix |
|---|---|---|---|---|---|
| **H-01** | high | `.memlog.md` vs `EXPERIENCE.md`, `DESIGN.md`, `.working/wireframes-text.md` | memlog:32; EXPERIENCE:38, 236, 275–276, 391; DESIGN:281–284, 312, 473; wireframes:345, 347–351, 382 | The owner explicitly declined to promote the admin frozen-eval copy (“Bộ đánh giá dùng bản đóng băng riêng…”) and the recall/stability banner, keeping only the Journey 2 check badge. Both spines and the wireframes still carry the persistent `search-check-banner` and the copy. `reconcile-mockui.md` recommended promotion, but the later memlog decision reversed it. | Keep the Journey 2 check badge only. Remove `search-check-banner` from the DESIGN YAML (281–284), composition reference (312) and Components table (473); remove EXPERIENCE’s composition reference (38), Component Patterns row (236), state row (275–276) and Flow 2 banner copy (391); remove the E subline (wireframes 345), banner (347–351) and F frozen-eval paraphrase (382). If the banner is wanted, record a new memlog decision first. |
| **H-02** | high | `.memlog.md` vs `DESIGN.md`, `EXPERIENCE.md`, `.working/wireframes-text.md` | memlog:32; DESIGN:458; EXPERIENCE:221; wireframes:150–154 | The owner explicitly declined to promote the exception applicability verdict (“Ngoại lệ cần lưu ý”), while memlog Journey 1 does include the exception block (“✅ kèm Ngoại lệ”). The spines keep the callout but also specify the backend’s applicability verdict; the wireframes show the exact non-promoted example. | Keep the `exception-callout` block (Journey 1 requires it). Remove the applicability-verdict clause from DESIGN:458 and EXPERIENCE:221 and the verdict line from wireframes:154. If the verdict is wanted, record a new memlog decision first. |
| **H-03** | high | `EXPERIENCE.md` vs `ARCHITECTURE-SPINE.md` (and memlog) | EXPERIENCE:29, 310, 403; memlog:26, 28(f); `ARCHITECTURE-SPINE.md`:132 (AD-12) | The spine says conversations are protected by per-user RLS scoped to `auth.uid()` and that a user can read/write only their own rows. AD-12 says the opposite mechanism: RLS has no policy for `anon` or `authenticated`, only the API’s service-role key reads/writes, and it is “not per-user RLS.” Both cannot be implemented; the privacy guarantee depends on which is true. | Align the UX text to AD-12: “conversations and messages are scoped to the signed-in user by the API; Postgres is deny-by-default and only the service-role API reads/writes; no admin chat screen.” Keep the user-visible privacy line. If per-user RLS is the intended design, update AD-12 and the architecture with owner approval, then keep the UX text. Record the resolution in the conflict list. |
| **M-01** | medium | `DESIGN.md`, `EXPERIENCE.md` | DESIGN:404, spacing tokens 120–128; EXPERIENCE:349–350 | The three-column minimum (280 + 560 + 380 + 2×24 = 1268px) does not fit the ≥1200 breakpoint with 24px gutters (1200 − 48 = 1152px). The stated source maximum (280 + 560 + 520 + 48 = 1408px) exceeds `content-max` 1360px; within 1360 the source can only reach 472px, so “≥1440px source grows to 520px” is unreachable. | Choose one arithmetic. Either (a) reduce the Q&A minimum to 512px and move the three-column breakpoint to ≥1268px: 280+512+380+48 = 1220 fits at 1268, and 280+512+520+48 = 1360 fits at ≥1440. Or (b) keep 560px and raise `content-max` to 1408px and the breakpoint to ≥1456px. Update DESIGN:404 and EXPERIENCE:349–350 together. |
| **M-02** | medium | `DESIGN.md` | 32 (YAML) vs 358 (Colors table), 374 (contrast claim) | `subtle-foreground` is `#5B6460` in the machine-readable tokens but `#59625E` in the Colors table and the contrast claim. `#5B6460` on `background` is 5.58:1, not the stated 5.76:1, and falls 0.01 below the spine’s “≥5.59:1” floor; it would become the lowest pair instead of `ok`/`ok-tint`. | Set the YAML token to `#59625E` (the value the table documents and the contrast check verifies), or change the table and the claim to `#5B6460` and accept 5.58:1. The former keeps the stated AA floor; re-run the contrast check after either change. |
| **M-03** | medium | `DESIGN.md`, `EXPERIENCE.md` | DESIGN YAML 260–280; DESIGN table 472; EXPERIENCE:235 | `status-badge` has three different variant sets: the YAML defines known/warn/expired/processing/failed; the DESIGN table describes In force/Not yet/Expired/Processing (no Ready, no Failed); EXPERIENCE adds Ready and Failed. Ready has no visual token; Failed has a token but no visual row. | Define one set and use it in all three places: add `ready` to the YAML and DESIGN table (e.g. `ok-tint`/`ok`, or state the chosen tokens) and add Failed to the DESIGN table (`destructive-tint`/`destructive`). State which variants are used in the effective-status column vs the processing column. Update the reconcile’s D19 vocabulary if needed. |
| **M-04** | medium | `EXPERIENCE.md` | 28, 47, 387; architecture:354 | Line 28 says `editor`/`admin` land on `/admin` and that only `/eval` is named in the architecture spine. The architecture names `/` (chat), `/admin` (documents) and `/eval`. The IA defines E as `/admin/documents`, so `/admin` has no row; Flow 2 lands Minh on E. The post-login route is undefined and the source claim is false. | Make E’s route `/admin` (matching the architecture) or add an explicit `/admin` → `/admin/documents` redirect. Correct line 28 to say the architecture names `/`, `/admin` and `/eval`; the rest are proposed. Keep F at `/eval`. |
| **M-05** | medium | `DESIGN.md` | 389, 446, 452, 455, 458, 464, 465, 471, 472, 475, 495 | Component specs use sizes/weights not in the type ramp: 18/700 mobile brand, 15–16/700 trust label, 14/600 headings, 12/600 table/badge, 16/400 body. `citation-chip` references `{typography.caption}` then overrides it to 600 although the token is 400. `data-freshness-line` allows 11px while the Do/Don’t says never below 12px. | Add the missing ramp entries (`caption-strong` 12/600, `title-xs` 14/600, `title-md` 18/700, `body-md` 16/400) or normalize each component to an existing token; remove the 11px option. Reference tokens in the component rows instead of raw size/weight pairs. |
| **L-01** | low | `EXPERIENCE.md` | 25–26 | The vocabulary paragraph says it maps to the PRD but omits `Trust Summary`, `Question Part`, `Grounded Claim` and `Searchable Documents`; neither spine uses `Trust Summary`, though the PRD glossary and AD-2 name it. The UI’s `trust-label` is the Trust Summary, but the mapping is implicit. | Add a short mapping: Trust Summary → `trust-label`; Question Part → `interpretation-box` items / `parts` events; Grounded Claim → claim rows; Searchable Documents → `corpus-disclosure` items. Keep the UI component names, but name the canonical terms once. |
| **L-02** | low | `EXPERIENCE.md`, `DESIGN.md` | EXPERIENCE:302, 435; no toast row in either component table | Sonner toasts are specified behaviourally (admin/account confirmations only, placement) but have no component row or visual spec in either spine. | Add a `toast` row with surface/border/text tokens and the placement rule, or state in Interaction Primitives that Sonner uses its defaults and no custom visual spec. Cross-link the row from both spines. |
| **L-03** | low | `.working/wireframes-text.md` | whole file; no reference in DESIGN, EXPERIENCE or memlog | The only text-wireframe artifact is unreferenced by either spine (and there is no `wireframes/` directory), so a downstream consumer can miss the region-by-region layout. | Promote it to `wireframes/wireframes-text.md` and link it from both spines’ composition references, or add a line naming `.working/wireframes-text.md` as the text-wireframe source. Do not leave it orphaned. |
| **L-04** | low | `EXPERIENCE.md` | 281 (auth errors), 238 (account-panel) | G6 changes the password, but the locked auth-error list has no wrong-current-password string. An implementer must invent one or reuse the login error. | Decide the G6 flow: if it asks for the current password, add an owner-approved string such as “Mật khẩu hiện tại không đúng” and bind it to that field; if Supabase’s session-only update is used, say so and drop the current-password field. Add the chosen state to the auth-errors row. |
| **L-05** | low | `EXPERIENCE.md` | 261 (“Opening an old conversation”), 260 (History loading/error) | Opening an old conversation has a loading state but no failure state. H has “Không tải được lịch sử. Thử lại.”; C has a source load error; A’s conversation-message load has no equivalent. | Add “Không tải được cuộc trò chuyện. Thử lại.” with a retry that keeps the history rail and the selected item; state whether the last readable conversation stays visible. |
| **L-06** | low | `EXPERIENCE.md` | 47 (F Access), 257 (Permission denied) | F is `admin`-only in the IA, but the permission-denied row’s trigger is “user hits admin” and AD-12 says `editor` and `admin` have the same rights. An `editor` hitting F is not clearly covered. | Decide F’s role. If F stays `admin`-only, extend the permission-denied state to an `editor` hitting F. If editors are allowed (AD-12), change F’s Access to `editor`, `admin`. Record the choice. |

## Section-level verdicts

### 1. Flow coverage — strong

**Passes.** UJ-1 and UJ-2 each have a protagonist, numbered steps, a marked `**Climax:**` and a failure path. UJ-3 has no product surface and is documented as such. Flow 1 covers auth, the waiting steps, grounded and partial answers, the source sheet, history and the refusal case. Flow 2 covers scan rejection, mandatory metadata, the optional “Thay thế cho”, four ingest stages, computed effective status, the search check, test questions and the Version Note. The four owner-promoted mockup details (interpretation strip, provenance line, corpus disclosure, active citation + “NGUỒN ĐANG XEM”) all appear in the flows.

**Fails.** No structural gaps. H-01 and H-02 are content-compliance issues inside otherwise complete flows, not missing flow coverage.

**N/A.** None.

### 2. Token completeness — adequate

**Passes.** All 33 colour tokens are hex; typography objects have family/size/weight/line height; rounded and spacing tokens are well-formed dimensions; every `{path.to.token}` reference resolves (checked with PyYAML 6.0.3). Light-mode-only is consistent; no dark tokens exist. The stated load-bearing pairs check out: foreground/background 15.2:1, primary/white 8.7:1, ok/ok-tint 5.59:1, warn/warn-tint 5.64:1, refuse/refuse-tint 8.63:1.

**Fails.** M-02 (subtle-foreground hex mismatch and 5.58:1 vs the stated floor), M-05 (component type specs bypass the ramp). H-01 also requires removing the `search-check-banner` token.

**N/A.** Dark-mode token pairs (deferred by owner decision).

**Note.** The Colors table does not list ratios for `primary` on `primary-tint` (7.55:1), `destructive` on `destructive-tint` (~5.6:1) or `muted-foreground` on surface/background (7.95/7.27:1). All pass AA; adding them would make the verification self-contained.

### 3. Component coverage — strong

**Passes.** The same 33 component names appear in the DESIGN frontmatter, the DESIGN Components table and the EXPERIENCE Component Patterns table — 33/33, no missing or extra names. Every row has a real visual rule and a real behavioural rule, not a one-word description. The trust-label, answer-status-line, corpus-disclosure, citation-chip, exception-callout and version-note rows carry the locked product language. The promoted details are componentised rather than left as mockup-only ideas.

**Fails.** M-03 (status-badge variant sets diverge), L-02 (toast has behaviour but no row). H-01 recommends removing one component, which would take the count to 32.

**N/A.** None.

### 4. State coverage — strong

**Passes.** The State Patterns table covers cold load (signed-in and guest), empty A/H/E/F, waiting, grounded/partial/refused, analysis error, offline, session expired, permission denied, admin on a narrow viewport, history loading/error/empty, opening an old conversation, source not selected/loading/load error/404/expired, citation-not-found, upload idle/rejected/validation, ingest processing/failed/ready, auth idle/errors/resend, focus, reduced motion and long content. The source load error is present, so C is fully covered. The “never show ❌ on an error” and “no streaming before the check” rules are explicit.

**Fails.** L-04 (G6 wrong-current-password), L-05 (conversation-message load failure), L-06 (F/editor permission ambiguity).

**N/A.** None.

### 5. Visual reference coverage — adequate

**Passes.** All eight `imports/*.html` files are listed and described in both spines; the EXPERIENCE IA table maps each surface to its visual reference; both spines state “spine wins on conflict.” The 390px light-mode mockups and the two-column `Desktop.html` composition are correctly caveated against the memlog’s three-column decision.

**Fails.** L-03: the only text-wireframe artifact, `.working/wireframes-text.md`, is unreferenced; there is no `mockups/` or `wireframes/` directory. All eight imports are linked, so no promoted visual is orphaned.

**N/A.** Reference-product inspiration: neither the sources nor the memlog names a reference product; the imports are owner-created mockups, not inspiration.

**Note.** DESIGN links the imports in one consolidated composition-reference paragraph (312) plus one inline reference at Layout; the per-surface mapping lives in EXPERIENCE’s IA table. This is adequate at the file level; per-component links would be stronger.

### 6. Bloat & overspecification — adequate

**Passes.** DESIGN carries the product’s editorial voice; EXPERIENCE prose is behavioural rather than decorative. The Key Flows are narrative by design. The Open Questions/Assumptions section is long, but each item is decision-relevant and the section is an appendix, not a required default. The component rows are rules, not one-word descriptions.

**Fails.** M-05 (raw/off-ramp type specs where the ramp should be used). H-01 is scope creep rather than bloat: it adds a non-promoted component and its copy.

**N/A.** None.

### 7. Inheritance discipline — needs work

**Passes.** The named sources resolve. The stack restatement matches the architecture (Next.js 16.4.1, Tailwind 4.3.3, FastAPI on Cloud Run, Supabase + Qdrant). The backend-owns-content rule matches AD-2/FR-32. UJ-1’s name is verbatim; UJ-2’s protagonist change to “Anh Minh” is recorded in conflict #12. Component names are identical across the two spines. The PRD’s superseded FR-20 browser history and no-sign-in rule are recorded as conflicts. No broken FR/AD reference was found (FR-6, FR-9, FR-20, FR-22, FR-23a, FR-32, FR-39, AD-2).

**Fails.** H-01 and H-02 (memlog no-promote decisions), H-03 (AD-12 security boundary), M-04 (route claim vs architecture), L-01 (canonical glossary terms).

**N/A.** None.

**Note.** `reconcile-mockui.md` recommended promoting the exception verdict and the admin banner; the later memlog declined them. The spines followed the earlier recommendation, which is the root of H-01 and H-02.

### 8. Shape fit — strong

**Passes.** DESIGN follows the canonical order: Brand & Style → Colors → Typography → Layout & Spacing → Elevation & Depth → Shapes → Components → Do’s and Don’ts. EXPERIENCE contains every required default — Foundation, Information Architecture, Voice and Tone, Component Patterns, State Patterns, Interaction Primitives, Accessibility Floor, Key Flows — plus Responsive & Platform. The invented sections (Trust & Refusal Language, Data Freshness & Version Notes, Privacy & Deletion) earn their place: they carry the product’s core contract, not decorative material.

**Fails.** None.

**N/A.** Inspiration: no reference products appear in the sources or memlog.

## Mechanical notes

- **Frontmatter.** Both spines have complete frontmatter (`name`, `description`, `status: draft`, `created`, `updated`, `sources`); the sources resolve. DESIGN’s YAML tokens parse cleanly; all colour values are hex.
- **Component cross-check.** 33/33 names match across the DESIGN frontmatter, DESIGN table and EXPERIENCE Component Patterns table. No missing or extra names. H-01 recommends removing `search-check-banner`, leaving 32.
- **Contrast.** Computed with WCAG relative luminance: foreground/background 15.23:1; foreground/surface 16.66:1; primary/white 8.66:1; primary/primary-tint 7.55:1; primary/primary-tint-strong 6.91:1; ok/ok-tint 5.59:1; warn/warn-tint 5.64:1; refuse/refuse-tint 8.63:1; muted-foreground/surface 7.95:1; muted-foreground/background 7.27:1. The only failure is the YAML `subtle-foreground` value (5.58:1, M-02). `highlight-rule`/`highlight` is 2.35:1, but the rule is a 3px decorative inset, not text — not a violation.
- **Mermaid.** The EXPERIENCE IA flowchart uses quoted labels, standard edges and a self-loop; no syntax issue found.
- **Routes/FRs/ADs.** The only route/source discrepancy is M-04. The FR and AD references used in EXPERIENCE resolve. The architecture’s route line names `/`, `/admin` (documents) and `/eval`.
- **Journey naming.** UJ-1 is verbatim. Flow 2 uses “Anh Minh” while the PRD UJ-2 says “Vượng”; conflict #12 records the change, so this is not a finding.
- **Effective status.** D’s helper “Ngày cuối cùng văn bản còn hiệu lực” and the computed-status copy match the AGENTS.md `expiry_date` convention; no status is typed by an admin. Pass.
- **Product rules.** The locked refusal sentence is exact. “Chính xác” does not appear. No answer-confidence percentage appears; the only percentages are ingest progress and admin eval metrics. Icon + text is always required. The not-found block is neutral and dashed. No answer text streams before the check. Light mode only; dark mode deferred. Follow-up suggestions (“Có thể bạn muốn hỏi tiếp”) do not appear. All pass.
- **Promoted details.** The four owner-approved details are present and correct: “Hiểu câu hỏi là:”, “Đã tra N điều luật · Đã kiểm tra căn cứ N ý” (with refused variant), “Hệ thống đã tra những văn bản nào?”, and the active citation state + “NGUỒN ĐANG XEM”. Not flagged.
- **Overline case.** The wireframes render “ĐIỀU LUẬT ĐANG ĐƯỢC XEM XÉT” as an overline; EXPERIENCE:226 quotes it in sentence case. This is consistent with the overline style rule (uppercase rendering, sentence-case source label). If it is retained after H-01/H-02, add it to DESIGN’s overline examples for completeness.
- **Raw dimensions.** Several component rows hard-code 44px/52px where `{spacing.touch-target}` and `{spacing.composer-min}` exist. This is a minor token-preference issue, folded into M-05’s “use tokens in component rows” fix rather than a separate finding.
- **`status-badge` key naming.** The YAML key `known` vs the visible “In force” is an internal key name, not a defect by itself; M-03 is about the variant set, not the key spelling.
- **No unbounded scroll.** Legal text scrolls inside the source viewer; answer prose is capped at reading width; tables scroll inside their card. Pass.

## Synthesis inputs

The `validate.md` pipeline should read this file as the rubric-walker reviewer input, merge it with the accessibility reviewer’s file, then fill the validation-report template. The values to carry into the Markdown twin are:

```yaml
project: "Vietnamese Legal RAG with Trust Labels"
design_spine: "F:\\RAG\\_bmad-output\\planning-artifacts\\ux-designs\\ux-RAG-2026-10-19\\DESIGN.md"
experience_spine: "F:\\RAG\\_bmad-output\\planning-artifacts\\ux-designs\\ux-RAG-2026-10-19\\EXPERIENCE.md"
run_timestamp: "2026-10-19T23:18:12+07:00"
reviewer: "rubric-walker"
reviewer_file: "F:\\RAG\\_bmad-output\\planning-artifacts\\ux-designs\\ux-RAG-2026-10-19\\review-rubric.md"
overall_verdict: "fix-then-ready"
spine_status:
  design: "draft"
  experience: "draft"
category_verdicts:
  flow_coverage: "strong"
  token_completeness: "adequate"
  component_coverage: "strong"
  state_coverage: "strong"
  visual_reference_coverage: "adequate"
  bloat_and_overspecification: "adequate"
  inheritance_discipline: "needs-work"
  shape_fit: "strong"
severity_counts:
  high: 3
  medium: 5
  low: 6
  total: 14
findings:
  high: [H-01, H-02, H-03]
  medium: [M-01, M-02, M-03, M-04, M-05]
  low: [L-01, L-02, L-03, L-04, L-05, L-06]
blocking_before_downstream: [H-01, H-02, H-03]
recommended_before_downstream: [M-01, M-02, M-03, M-04, M-05]
supporting_artifacts:
  - ".working/wireframes-text.md"
  - ".memlog.md"
  - "reconcile-mockui.md (context only, not re-reviewed)"
not_reviewed_here:
  - "accessibility lens (separate reviewer)"
```

**Synthesis note:** the three high findings are owner-decision or security-boundary conflicts, not coverage defects. If the owner reverses the memlog on H-01/H-02, record the new decision in `.memlog.md` and re-run the rubric walker; if the owner keeps the current memlog, remove the promoted copy as described. For H-03, the owner must choose per-user RLS or API-scoped service-role access and update the architecture and this spine together.
