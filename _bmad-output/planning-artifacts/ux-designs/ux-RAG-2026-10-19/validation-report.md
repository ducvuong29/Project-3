# Validation Report — Vietnamese Legal RAG with Trust Labels

- **DESIGN.md:** `F:\RAG\_bmad-output\planning-artifacts\ux-designs\ux-RAG-2026-10-19\DESIGN.md`
- **EXPERIENCE.md:** `F:\RAG\_bmad-output\planning-artifacts\ux-designs\ux-RAG-2026-10-19\EXPERIENCE.md`
- **Run at:** 2026-10-19T23:18:12+07:00

## Overall verdict

**fix-then-ready.** The rubric walker finds coverage strong: both user journeys have complete Key Flows, all 33 components have visual and behavioural specs, and state and visual-reference coverage is broader than the rubric requires. Three high-severity issues block `ready`: two explicit memlog `decision` reversals (the admin frozen-eval copy/recall banner and the exception applicability verdict) and a security-boundary contradiction with AD-12 (per-user RLS vs deny-by-default service-role access). The five medium issues are numeric, token and variant inconsistencies that will diverge in implementation if left.

The accessibility reviewer agrees: the pair is unusually strong on the hard parts (icon+text labels, neutral dashed gap block, error-vs-refusal separation, focus rings, form error semantics, reduced motion). Seven high findings are formal AA failures, all localized contract fixes: control boundaries at 1.58:1, colour-only link identification, no 320px reflow contract, a 3-column breakpoint that cannot fit its own minimums at 1200–1315px, admin locked out at 200% zoom, an unspecified guest-composer control, and a source viewer keyboard users cannot scroll. Combined: **41 findings — 0 critical, 10 high, 20 medium, 11 low.** No structural rework required.

## Category verdicts

- Flow coverage — strong
- Token completeness — adequate
- Component coverage — strong
- State coverage — strong
- Visual reference coverage — adequate
- Bloat & overspecification — adequate
- Inheritance discipline — needs work
- Shape fit — strong

## Findings by severity

### Critical (0)

None.

### High (10)

**H-01** — Admin frozen-eval copy + recall banner not promoted, still present (memlog:32; EXPERIENCE:38,236,275–276,391; DESIGN:281–284,312,473; wireframes:345,347–351,382)
Owner declined to promote the frozen-eval copy ("Bộ đánh giá dùng bản đóng băng riêng…") and the recall/stability banner, keeping only the Journey 2 check badge. Spines and wireframes still carry `search-check-banner` and the copy.
Fix: keep the Journey 2 check badge only; remove `search-check-banner` from DESIGN YAML, composition reference and Components table; remove EXPERIENCE's composition reference, Component Patterns row, state row and Flow 2 banner copy; remove the E subline, banner and F frozen-eval paraphrase from the wireframes.

**H-02** — Exception applicability verdict not promoted, still present (memlog:32; DESIGN:458; EXPERIENCE:221; wireframes:150–154)
Owner declined the applicability verdict ("Ngoại lệ cần lưu ý" verdict like "Hai bé nhà bạn đều trên 36 tháng nên không áp dụng.") but kept the exception block itself (Journey 1 requires it).
Fix: keep `exception-callout`; remove the verdict clause from DESIGN:458 and EXPERIENCE:221 and the verdict line from wireframes:154.

**H-03** — RLS mechanism contradicts AD-12 (EXPERIENCE:29,310,403 vs ARCHITECTURE-SPINE:132 AD-12)
The spine says per-user RLS scoped to `auth.uid()`. AD-12 says RLS denies `anon`/`authenticated` and only the API's service-role key reads/writes. Both cannot be implemented; the privacy guarantee depends on which is true.
Fix: align the UX text to AD-12 (API scopes rows to the signed-in user; Postgres deny-by-default; service-role API only; no admin chat screen). Keep the user-visible privacy line. If per-user RLS is intended instead, update AD-12 with owner approval. **Owner decision required.**

**A11Y-01** — No 320px reflow contract (DESIGN:123,400; EXPERIENCE:347) — WCAG 1.4.10
Only 360px is declared; WCAG 1.4.10 tests at 320 CSS px. Downstream may hard-code a 360px minimum and force horizontal page scroll at high zoom.
Fix: add 320px as a supported width (fluid columns, wrapping header/filter rows, no fixed min widths on citizen surfaces) plus a 320px regression test.

**A11Y-02** — 3-column breakpoint cannot fit its own minimums (DESIGN:404; EXPERIENCE:349) — WCAG 1.4.10
280 + 24 + 560 + 24 + 380 = 1,268px; at the stated ≥1200px breakpoint the layout cannot honour its minimums. Fits only at ≥~1,316px.
Fix: move the 3-column breakpoint to ≥1320px, or keep source as a sheet and history as a drawer until 1320px. Add 1200/1280/1366px no-horizontal-scroll tests.

**A11Y-03** — Admin locked out at 200% zoom (EXPERIENCE:34,258,348; DESIGN:406) — WCAG 1.4.4, 1.4.10
Admin is unavailable below 1024 CSS px; at 200% zoom a 1920px screen becomes 960 CSS px — a low-vision admin loses all admin functionality.
Fix: reflow admin below 1024px (stacked form fields, stacked card representation of the document table) or record a known AA exception. **Owner decision required.**

**A11Y-04** — `border-strong #C9CFCB` at 1.58:1 (DESIGN:356,447,449,468,469; EXPERIENCE:212,231,232) — WCAG 1.4.11
The only boundary for the composer, auth/admin inputs, dropzone and resting filter pills is below 3:1.
Fix: darken `border-strong` to a control-border token ≥3:1 on white and canvas (e.g. `#767F7B`, 4.12:1 / 3.77:1); keep `#C9CFCB` for non-control dividers only.

**A11Y-05** — Links identified by colour alone (DESIGN:340,454; EXPERIENCE:335) — WCAG 1.4.1
Inline links have no persistent underline; primary vs body text is 1.92:1. Citation chips rely on a 1.15:1 fill.
Fix: underline inline text links by default; add a persistent ≥3:1 border or underline to citation chips; descriptive accessible names for generic links.

**A11Y-06** — Guest composer has no committed semantics (EXPERIENCE:88,211; wireframes:51–55) — WCAG 2.1.1, 4.1.2, 3.3.2
"A textarea-looking control" with no element/role specified; may end up a non-focusable div or disabled textarea.
Fix: real `<button type="button">` (or link to login) styled as the composer, accessible name "Đăng nhập để đặt câu hỏi"; keep the send button as a second entry.

**A11Y-07** — Source viewer not keyboard-scrollable (EXPERIENCE:222; DESIGN:459; wireframes:279) — WCAG 2.1.1
The ScrollArea containing the cited article text is not focusable; keyboard users cannot scroll the core evidence.
Fix: `tabindex="0"`, `role="region"`, `aria-label="Nội dung điều luật"`, visible focus ring; same for the desktop right column.

### Medium (20)

**M-01** — 3-column arithmetic (DESIGN:404, tokens 120–128; EXPERIENCE:349–350)
Source maximum (1,408px) exceeds `content-max` 1,360px. See A11Y-02; fix together.

**M-02** — `subtle-foreground` mismatch (DESIGN:32 vs 358,374)
YAML `#5B6460` (5.58:1) vs table `#59625E` (5.76:1); falls 0.01 below the spine's stated ≥5.59 floor.
Fix: set the YAML token to `#59625E`; re-run the contrast check.

**M-03** — `status-badge` three divergent variant sets (DESIGN YAML 260–280, table 472; EXPERIENCE:235)
YAML defines known/warn/expired/processing/failed; table describes In force/Not yet/Expired/Processing; EXPERIENCE adds Ready and Failed.
Fix: one set — add `ready` to YAML and table, add Failed to the table (`destructive-tint`/`destructive`); state which variants apply to the effective-status column vs the processing column.

**M-04** — Post-login route undefined (EXPERIENCE:28,47,387; architecture:354)
Line 28 claims only `/eval` is named in the architecture, but it names `/`, `/admin` and `/eval`; IA gives E the route `/admin/documents`, so `/admin` has no row.
Fix: make E's route `/admin` (matching architecture) or add an explicit redirect; correct line 28.

**M-05** — Off-ramp type specs bypass the ramp (DESIGN:389,446,452,455,458,464,465,471,472,475,495)
Component specs use sizes/weights not in the ramp; `citation-chip` overrides `{typography.caption}`; freshness line allows 11px against the 12px floor.
Fix: add ramp entries (`caption-strong`, `title-xs`, `title-md`, `body-md`) or normalize to existing tokens; remove the 11px option; reference tokens in component rows.

**A11Y-08** — `gap-border #9AA3A0` at 2.43:1 on `#F7F8F6` (DESIGN:363,455) — WCAG 1.4.11
The neutral dashed boundary of the gap block is below 3:1.
Fix: darken `gap-border` to ≥3:1 (e.g. `#7B8581`, 3.57:1), keep the 1.5px dash and neutral hue; note the verified pair next to the red prohibition.

**A11Y-09** — Resting citation chip boundary invisible (DESIGN:454) — WCAG 1.4.11
`primary-tint` on white is 1.15:1, no border, no underline.
Fix: add a 1px ≥3:1 border or underline in the rest state; keep the 1.5px primary selected border.

**A11Y-10** — Clause highlight rule at 2.35–2.59:1 (DESIGN:362,460) — WCAG 1.4.11
Low-vision users may not see which clause is cited.
Fix: darken `highlight-rule` to ≥3:1 against `#FFF4CF` and white (e.g. `#8A6508`, 4.84:1 / 5.32:1).

**A11Y-11** — Filter pills hidden in horizontal scroll at 360px (DESIGN:447; EXPERIENCE:210; wireframes:17,62) — WCAG 1.4.10
"Hình sự" and "Cư trú" sit off-screen with no affordance.
Fix: wrap filters to multiple rows below ~480px, or a visible scroll affordance with touch/keyboard scroll; keep `aria-pressed` and active-chip scroll-into-view.

**A11Y-12** — Touch-target conflicts (DESIGN:410,446,471; EXPERIENCE:234,294,328; wireframes:362) — WCAG 2.5.8, project 44px rule
Trash is 40×40 against the 44×44 rule; account menu unspecified; inline-chip 44px padding overlaps adjacent lines.
Fix: trash 44×44; account menu 44×44; define inline-chip spacing strategy or accept the 24px 2.5.8 minimum with ≥8px spacing, documented.

**A11Y-13** — Filter group has no accessible name (EXPERIENCE:210; wireframes:17) — WCAG 1.3.1, 4.1.2
Five isolated toggle buttons with no group context for screen readers.
Fix: `role="group"` with `aria-label="Lĩnh vực pháp luật"`; optional visible "Lĩnh vực" overline.

**A11Y-14** — Open-focus destinations unspecified (EXPERIENCE:88,211,222,229,331; wireframes:281,421) — WCAG 2.4.3, 3.2.1
Sheets/drawer/help don't say where focus lands; help sheet lacks the dialog contract; post-auth mobile focus opens the keyboard over the prefilled question.
Fix: focus the dialog heading or close button on open; label all dialogs; help sheet gets the same contract; post-auth focus rules per case.

**A11Y-15** — Active conversation not exposed to AT (EXPERIENCE:229; wireframes:79–82,406,433–435) — WCAG 4.1.2, 2.4.3
Active item is colour/rule only; no `aria-current`; no focus/announcement after selection.
Fix: `aria-current="page"`; move focus to the conversation heading after selection and announce the loaded state.

**A11Y-16** — Heading levels and glyph hiding (EXPERIENCE:214–216,222; wireframes:B1/B2,46–50,569–573) — WCAG 1.3.1, 2.4.6, 1.1.1
Trust label not a heading; answer section titles and source title have no heading levels; no H1 in an active conversation; glyphs `aria-hidden` only for answer headers.
Fix: trust label text as `<h2>`/`<h3>` (glyph `aria-hidden="true" focusable="false"`); heading levels for section and source titles; stable H1; apply the glyph rule to legend rows too.

**A11Y-17** — Noisy/ineffective live regions (EXPERIENCE:226,251,330; DESIGN:463) — WCAG 4.1.3
Retrieved chips share the phase live region; answer-ready announcement may not fire because the progress node is replaced.
Fix: only the two phase strings in the live region; chips `aria-live="off"`; one persistent visually hidden polite region outside the replaced block.

**A11Y-18** — Unannounced state changes (EXPERIENCE:255–258,282; wireframes:472,496,583–586) — WCAG 4.1.3, 3.3.1
Session expiry, offline, permission redirect, resend re-enable and loading skeletons are visual-only or silent.
Fix: `role="alert"`/`role="status"` + focus targets; countdown milestones announced; `aria-busy="true"` + hidden "Đang tải…" per skeleton.

**A11Y-19** — Send-button disabled conflict between spines (DESIGN:449 vs EXPERIENCE:212,299; wireframes:120) — WCAG 2.4.3, 4.1.2
DESIGN says never disabled while processing; EXPERIENCE/wireframes disable it. Contradiction blocks implementation.
Fix: one rule — prefer enabled with `aria-disabled="true"` and an announced "Đang xử lý câu trả lời trước", keeping focus in the textarea.

**A11Y-20** — Freshness line at 11–12px (DESIGN:465 vs 394; EXPERIENCE:228)
Violates the spine's own 12px floor for the legally important provenance line.
Fix: 12px caption token minimum everywhere; allow wrapping; never tooltip-only.

**A11Y-21** — Sticky header heavy at 200% text (DESIGN:400,446; EXPERIENCE:209; wireframes:15–16,59–65) — WCAG 2.4.11, 1.4.10
Can grow to 4–5 rows on 360×640; hard-coded `scroll-padding-top` can't match.
Fix: one compact sticky row below ~480px or non-sticky; dynamic `scroll-padding-top` from the measured header; test 360×640 at 200% text.

**A11Y-22** — Expired-link error has no recovery; credential error association (EXPERIENCE:281,334; wireframes:495) — WCAG 3.3.1, 3.3.3, 2.4.4
"Link đã hết hạn, yêu cầu link mới" has no action; "Email hoặc mật khẩu không đúng" is form-level with no association rule.
Fix: "Gửi link mới" button/link to G4; associate the credential error via `aria-describedby` + `role="alert"`, focus the first field.

### Low (11)

**L-01** — Glossary mapping incomplete (EXPERIENCE:25–26)
Trust Summary, Question Part, Grounded Claim, Searchable Documents not mapped to UI components.
Fix: add the four canonical-term mappings.

**L-02** — Toast has behaviour but no component row (EXPERIENCE:302,435)
Fix: add a `toast` row in both spines or state Sonner defaults are used.

**L-03** — Text wireframes unreferenced (`.working/wireframes-text.md`)
Fix: promote to `wireframes/wireframes-text.md` and link from both spines, or name it as the text-wireframe source.

**L-04** — G6 wrong-current-password string missing (EXPERIENCE:281,238)
Fix: owner-approved string (e.g. "Mật khẩu hiện tại không đúng") or Supabase session-only update without the field. **Owner decision required.**

**L-05** — Old-conversation load has no failure state (EXPERIENCE:261 vs 260)
Fix: "Không tải được cuộc trò chuyện. Thử lại." with retry keeping the rail and selected item.

**L-06** — F role ambiguous for editors (EXPERIENCE:47,257; AD-12)
Fix: follow AD-12 (editor and admin same rights) → F access `editor`, `admin`, and extend the permission-denied state; or keep admin-only explicitly.

**A11Y-23** — `subtle-foreground` mismatch (DESIGN:32 vs 358,416) — same as M-02, fix together.

**A11Y-24** — px-only type, no fallback stacks, no browser matrix (DESIGN:41–98,459,467; EXPERIENCE:354,356)
Fix: rem-based tokens or verified 200% text zoom; fallback stacks (system-ui/Roboto; Georgia/serif); Vietnamese subset + preload with `font-display: swap`; min-height for wrapping buttons; minimum Chrome/WebView version + font/JS budget.

**A11Y-25** — Spinner keeps rotating under reduced motion (EXPERIENCE:288; DESIGN:463)
Fix: static processing glyph or text in reduced-motion mode.

**A11Y-26** — Admin table scroll container not focusable (EXPERIENCE:234,289; DESIGN:471)
Fix: `tabindex="0"`, `role="region"`, `aria-label="Bảng văn bản"` with a visible focus ring, or stacked rows at narrow widths.

**A11Y-27** — `aria-pressed` misuse on mobile chips (EXPERIENCE:217; DESIGN:454; wireframes:159)
Fix: `aria-pressed` only on desktop (persistent selection); mobile chips are plain buttons/links with `aria-haspopup="dialog"` and names ending "Mở nguồn".

## Reviewer files

- `review-rubric.md` — rubric walker (14 findings: 3 high, 5 medium, 6 low; verdict fix-then-ready)
- `review-accessibility.md` — ad-hoc accessibility (27 findings: 7 high, 15 medium, 5 low; verdict fix-then-ready)
