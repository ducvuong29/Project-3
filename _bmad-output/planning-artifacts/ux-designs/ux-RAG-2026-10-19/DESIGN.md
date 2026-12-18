---
name: Vietnamese Legal RAG with Trust Labels
description: Calm, evidence-first visual system for a Vietnamese legal Q&A product. Brand-layer delta over shadcn/ui; light mode only for Project 3.
status: final
created: 2026-10-19
updated: 2026-10-20
sources:
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/prd.md
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md
  - _bmad-output/forge/vn-legal-rag-trust/forged-idea.md
  - _bmad-output/planning-artifacts/project-compass.md
  - _bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/.memlog.md
colors:
  # Brand palette — fixed by memlog 2026-10-19. Light mode only.
  background: '#F4F5F2'
  foreground: '#1B1F1D'
  primary: '#1F4E79'
  primary-foreground: '#FFFFFF'
  ok: '#1E6B50'
  ok-tint: '#E7F2EC'
  warn: '#8A5300'
  warn-tint: '#FBF1DC'
  refuse: '#3D424A'
  refuse-tint: '#ECEDEF'
  # Supporting structural tones — derived from the mockups, never new brand hues.
  surface: '#FFFFFF'
  surface-muted: '#F7F8F6'
  border: '#E2E5E1'
  # Control-border token — ≥3:1 on white and on the canvas. Use for every control outline.
  border-strong: '#767F7B'
  # Non-control separators only. Never a control outline.
  divider: '#C9CFCB'
  muted-foreground: '#4A534F'
  subtle-foreground: '#59625E'
  primary-tint: '#EAF0F6'
  primary-tint-strong: '#DCE7F2'
  highlight: '#FFF4CF'
  highlight-rule: '#8A6508'
  gap-border: '#7B8581'
  # Operational error only — never used for trust labels or the not-found block.
  destructive: '#B3261E'
  destructive-tint: '#FCEBEA'
typography:
  hero:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 48px
    fontWeight: '600'
    lineHeight: '1.1'
    letterSpacing: '-0.02em'
  hero-sm:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 30px
    fontWeight: '600'
    lineHeight: '1.2'
    letterSpacing: '-0.01em'
  display:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 24px
    fontWeight: '600'
    lineHeight: '1.35'
    letterSpacing: '-0.01em'
  title-lg:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 19px
    fontWeight: '600'
    lineHeight: '1.4'
  title-md:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 18px
    fontWeight: '600'
    lineHeight: '1.4'
  title:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 17px
    fontWeight: '600'
    lineHeight: '1.4'
  title-sm:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 16px
    fontWeight: '600'
    lineHeight: '1.45'
  title-xs:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 14px
    fontWeight: '600'
    lineHeight: '1.45'
  body-md:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.6'
  body:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.6'
  body-sm:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.55'
  label:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 14px
    fontWeight: '600'
    lineHeight: '1.45'
  caption:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 12px
    fontWeight: '400'
    lineHeight: '1.5'
  caption-strong:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 12px
    fontWeight: '600'
    lineHeight: '1.5'
  overline:
    fontFamily: 'Be Vietnam Pro, system-ui, Roboto, sans-serif'
    fontSize: 12px
    fontWeight: '600'
    lineHeight: '1.4'
    letterSpacing: '0.04em'
  legal-title:
    fontFamily: 'Noto Serif, Georgia, serif'
    fontSize: 16px
    fontWeight: '600'
    lineHeight: '1.5'
  legal-body:
    fontFamily: 'Noto Serif, Georgia, serif'
    fontSize: 15px
    fontWeight: '400'
    lineHeight: '1.75'
rounded:
  xs: 4px
  sm: 8px
  md: 10px
  lg: 12px
  xl: 14px
  '2xl': 16px
  sheet: 20px
  full: 9999px
spacing:
  unit: 4px
  '1': 4px
  '2': 8px
  '3': 12px
  '4': 16px
  '5': 20px
  '6': 24px
  '8': 32px
  '10': 40px
  '12': 48px
  '16': 64px
  gutter-mobile: 16px
  gutter-tablet: 20px
  gutter-desktop: 24px
  # 320px is the reflow floor (WCAG 1.4.10); 360px remains the design target.
  min-viewport: 320px
  design-target: 360px
  content-max: 1360px
  reading-max: 720px
  history-rail: 280px
  qa-min: 512px
  source-panel-min: 380px
  source-panel-max: 520px
  touch-target: 44px
  composer-min: 52px
components:
  page-header:
    background: '{colors.surface}'
    foreground: '{colors.foreground}'
    border-bottom: '1px solid {colors.border}'
    padding: '{spacing.4} {spacing.5}'
  domain-filter:
    background: '{colors.surface}'
    foreground: '{colors.foreground}'
    border: '1px solid {colors.border-strong}'
    radius: '{rounded.full}'
    min-height: 36px
    active:
      background: '{colors.primary}'
      foreground: '{colors.primary-foreground}'
      border: '1px solid {colors.primary}'
  sample-question-button:
    background: '{colors.surface}'
    foreground: '{colors.foreground}'
    border: '1px solid {colors.border-strong}'
    radius: '{rounded.lg}'
    min-height: 48px
  question-composer:
    background: '{colors.surface}'
    border: '1px solid {colors.border-strong}'
    radius: '{rounded.xl}'
    min-height: 52px
  user-bubble:
    background: '{colors.primary}'
    foreground: '{colors.primary-foreground}'
    radius: '{rounded.2xl} {rounded.2xl} {rounded.xs} {rounded.2xl}'
    padding: '{spacing.3} {spacing.4}'
  answer-card:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.2xl}'
  trust-label:
    known:
      background: '{colors.ok-tint}'
      foreground: '{colors.ok}'
    partial:
      background: '{colors.warn-tint}'
      foreground: '{colors.warn}'
    refused:
      background: '{colors.refuse-tint}'
      foreground: '{colors.refuse}'
  trust-legend:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.lg}'
  citation-chip:
    background: '{colors.primary-tint}'
    foreground: '{colors.primary}'
    border: '1px solid {colors.border-strong}'
    radius: '{rounded.sm}'
    min-height: 28px
    active:
      background: '{colors.primary-tint-strong}'
      foreground: '{colors.primary}'
      border: '1.5px solid {colors.primary}'
  gap-block:
    background: '{colors.surface-muted}'
    foreground: '{colors.foreground}'
    border: '1.5px dashed {colors.gap-border}'
    radius: '{rounded.lg}'
  corpus-disclosure:
    background: '{colors.surface}'
    foreground: '{colors.muted-foreground}'
    border-top: '1px solid {colors.border}'
    radius: '{rounded.md}'
  suggestion-list:
    background: '{colors.surface-muted}'
    foreground: '{colors.foreground}'
    radius: '{rounded.lg}'
  exception-callout:
    background: '{colors.warn-tint}'
    foreground: '{colors.warn}'
    radius: '{rounded.lg}'
  source-viewer:
    background: '{colors.surface}'
    foreground: '{colors.foreground}'
    border: '1px solid {colors.border}'
    radius: '{rounded.2xl}'
  clause-highlight:
    background: '{colors.highlight}'
    border-left: '3px solid {colors.highlight-rule}'
    radius: '{rounded.md}'
  answer-status-line:
    foreground: '{colors.muted-foreground}'
  interpretation-box:
    background: '{colors.surface-muted}'
    foreground: '{colors.muted-foreground}'
    radius: '{rounded.md}'
  step-progress:
    foreground: '{colors.muted-foreground}'
    background: '{colors.surface}'
    radius: '{rounded.lg}'
  version-note:
    background: '{colors.warn-tint}'
    foreground: '{colors.warn}'
    border-left: '3px solid {colors.warn}'
    radius: '{rounded.lg}'
  data-freshness-line:
    foreground: '{colors.muted-foreground}'
  history-rail:
    background: '{colors.surface}'
    border-right: '1px solid {colors.border}'
    width: '{spacing.history-rail}'
  auth-card:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.2xl}'
    padding: '{spacing.6}'
  form-field:
    background: '{colors.surface}'
    border: '1px solid {colors.border-strong}'
    radius: '{rounded.md}'
    min-height: 44px
  admin-dropzone:
    background: '{colors.surface}'
    border: '2px dashed {colors.border-strong}'
    radius: '{rounded.2xl}'
  ingest-progress:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.lg}'
  document-table:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.2xl}'
  status-badge:
    # One variant set. Effective-status column: known / expired / not-yet.
    # Processing column: processing / ready / failed.
    known:
      background: '{colors.ok-tint}'
      foreground: '{colors.ok}'
      radius: '{rounded.full}'
    expired:
      background: '{colors.refuse-tint}'
      foreground: '{colors.refuse}'
      radius: '{rounded.full}'
    not-yet:
      background: '{colors.surface-muted}'
      foreground: '{colors.muted-foreground}'
      radius: '{rounded.full}'
    processing:
      background: '{colors.surface-muted}'
      foreground: '{colors.muted-foreground}'
      radius: '{rounded.full}'
    ready:
      background: '{colors.ok-tint}'
      foreground: '{colors.ok}'
      radius: '{rounded.full}'
    failed:
      background: '{colors.destructive-tint}'
      foreground: '{colors.destructive}'
      radius: '{rounded.full}'
  eval-table:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.2xl}'
  account-panel:
    background: '{colors.surface}'
    border: '1px solid {colors.border}'
    radius: '{rounded.2xl}'
  confirm-dialog:
    background: '{colors.surface}'
    foreground: '{colors.foreground}'
    radius: '{rounded.2xl}'
  empty-state:
    foreground: '{colors.muted-foreground}'
    background: '{colors.surface}'
    border: '1px dashed {colors.divider}'
    radius: '{rounded.lg}'
  error-alert:
    background: '{colors.destructive-tint}'
    foreground: '{colors.destructive}'
    radius: '{rounded.lg}'
---

# Căn Cứ — Design Spine

Visual reference only. Product scope, requirements and architecture are inherited from the `sources` above; this file records the brand-layer delta over shadcn/ui. All unlisted tokens inherit from shadcn defaults. When the two spines disagree, the visual layer follows DESIGN.md and the behavioral layer follows EXPERIENCE.md; each document wins in its own domain.

Composition references: `imports/Main.html` (logged-out home and trust legend), `imports/AnswerFull.html` (✅ answer card), `imports/AnswerPartial.html` (⚠️ answer card with gap block), `imports/AnswerRefused.html` (❌ answer card), `imports/SourceSheet.html` (mobile source sheet), `imports/Desktop.html` (answer + source composition), `imports/AdminUpload.html` (upload form), `imports/AdminDocs.html` (document table with per-row search-check badge). Text wireframes: `wireframes/wireframes-text.md` (region-by-region layout; the spines win on conflict). Key-screen mocks (built from this spine, 390px + 1280px): `mockups/mock-ask.html` (surface A, empty + waiting), `mockups/mock-answer-full.html` (✅ + Version Note), `mockups/mock-answer-partial.html` (⚠️), `mockups/mock-answer-refused.html` (❌). React reference: `.working/react-code/` (`README.md`, `AnswerCard.tsx`, `AskScreen.tsx`, `design-tokens.css`). The owner-created imports are 390px light-mode references; desktop compositions derive from the tokens below.

## Brand and Style

The product is a calm legal reference you can check, not a chatbot that sounds confident. The visual system should feel like a well-printed legal handbook: a quiet paper canvas, one navy ink for interaction, and semantic trust colors that appear only where a label or a gap is being explained. Nothing celebrates, scores, streaks or gamifies. The interface never performs certainty on the user's behalf.

The surface brand in the mockups is **Căn Cứ**, with the tagline **"Hỏi luật, biết rõ phần nào có căn cứ"**. Căn Cứ is the confirmed surface name (owner decision 2026-10-19); the project/artifact name remains "Vietnamese Legal RAG with Trust Labels". Brand voice is owned by EXPERIENCE.md; this spine owns the visual expression of that voice.

Three rules shape every screen:

- **Paper, not dashboard.** The canvas is `{colors.background}`; content sits on white bordered surfaces. No dark chrome, no gradients, no glassmorphism.
- **Navy is the only interactive ink.** `{colors.primary}` marks actions, links, selected filters and the user's own question. It is not used for decoration.
- **Trust colors are semantic and scarce.** They appear only where a trust state is being explained; the canonical token and component list lives in Colors. They never color ordinary buttons, navigation, or page sections.

Light mode only for Project 3. The memlog principle that mentions dark mode is superseded by the later palette decision: dark mode is deferred until after Project 3, and no dark token set ships now.

The three trust glyphs — circle-check, half-filled circle, circle-slash — are semantic icons, always paired with the Vietnamese label. They are not decorative emoji, and no other emoji appears in the product UI.

**Iconography.** Icons are inline SVG, 1.8–2.2px stroke with round caps and joins, in Lucide-compatible shapes; no icon font. The brand mark is a scales-of-justice glyph in `{colors.primary}`. Icon-only controls always carry an `aria-label`.

## Colors

The brand palette is fixed. Supporting tones are structural; they do not introduce new brand hues.

| Token | Value | Role | Load-bearing pair |
|---|---|---|---|
| `colors.background` | `#F4F5F2` | Page canvas | with `foreground` |
| `colors.foreground` | `#1B1F1D` | Primary text | with `background` |
| `colors.primary` | `#1F4E79` | Actions, links, selection, user bubble | `primary-foreground` on it |
| `colors.primary-foreground` | `#FFFFFF` | Text/icons on primary | — |
| `colors.ok` | `#1E6B50` | ✅ label text, in-force badge | on `ok-tint` |
| `colors.ok-tint` | `#E7F2EC` | ✅ label surface, in-force badge surface | — |
| `colors.warn` | `#8A5300` | ⚠️ label text, exception text | on `warn-tint` |
| `colors.warn-tint` | `#FBF1DC` | ⚠️ label surface, exception callout | — |
| `colors.refuse` | `#3D424A` | ❌ label text, expired badge text | on `refuse-tint` |
| `colors.refuse-tint` | `#ECEDEF` | ❌ label surface, expired badge surface | — |

Supporting tones:

| Token | Value | Use |
|---|---|---|
| `colors.surface` | `#FFFFFF` | Cards, headers, source viewer, sheets |
| `colors.surface-muted` | `#F7F8F6` | Gap-block and interpretation-box fill |
| `colors.border` | `#E2E5E1` | Card borders and low-emphasis separators; never a control outline |
| `colors.border-strong` | `#767F7B` | Control outlines: composer, inputs, outlined buttons, dropzone, resting filter pill |
| `colors.divider` | `#C9CFCB` | Non-control separators only; never a control outline |
| `colors.muted-foreground` | `#4A534F` | Metadata, helper text, status lines |
| `colors.subtle-foreground` | `#59625E` | Taglines and low-emphasis captions |
| `colors.primary-tint` | `#EAF0F6` | Citation chip rest state |
| `colors.primary-tint-strong` | `#DCE7F2` | Citation chip selected state |
| `colors.highlight` | `#FFF4CF` | Cited clause wash in the source viewer |
| `colors.highlight-rule` | `#8A6508` | 3px inset rule on the cited clause |
| `colors.gap-border` | `#7B8581` | 1.5px dashed border on gap blocks |
| `colors.destructive` | `#B3261E` | Admin/upload/form errors only |
| `colors.destructive-tint` | `#FCEBEA` | Error alert surface only |

Usage rules:

- **Trust colors are reserved.** ✅/⚠️/❌ surfaces and text appear only in `trust-label`, `status-badge`, `exception-callout` and `gap-block` (including the gap-block heading, which uses `refuse`). A red-looking color never appears on a trust label; `destructive` is for operational form errors (for example a rejected scan), never for "not found".
- **The gap block is neutral.** `surface-muted` fill, `gap-border` `#7B8581` dashed 1.5px, `foreground` text. Never red, never `destructive`, never a warning triangle.
- **Control outlines are never decorative.** Every control boundary uses `border-strong`; `border` and `divider` never outline an input, composer, dropzone or filter pill.
- **Exception is not a second warning label.** The "Ngoại lệ cần lưu ý" block uses `warn-tint` because it qualifies an otherwise ✅ answer; it is visually quieter than the label header and never repeats the label glyph.
- **No color-only meaning.** Every state also carries an icon, a text label, or both.
- **No confidence color scale.** There is no green-to-red gradient, gauge, meter or percentage anywhere. The three labels are discrete.
- **Contrast floor.** Text pairs are AA-verified at ≥4.5:1; non-text boundaries are ≥3:1. The Accessibility tokens table below is the regression baseline; new pairings must be checked before use.

**Accessibility tokens.** Verified with WCAG relative luminance. Keep every pair at or above its floor when supporting tones change.

| Role | Pair | Ratio | Floor |
|---|---|---|---|
| Control outline | `border-strong` `#767F7B` on `surface` | 4.12:1 | 3:1 non-text |
| Control outline | `border-strong` `#767F7B` on `surface-muted` | 3.87:1 | 3:1 non-text |
| Control outline | `border-strong` `#767F7B` on `background` | 3.77:1 | 3:1 non-text |
| Gap boundary | `gap-border` `#7B8581` on `surface` | 3.81:1 | 3:1 non-text |
| Gap boundary | `gap-border` `#7B8581` on `surface-muted` | 3.57:1 | 3:1 non-text |
| Cited-clause rule | `highlight-rule` `#8A6508` on `surface` | 5.32:1 | 3:1 non-text |
| Cited-clause rule | `highlight-rule` `#8A6508` on `highlight` | 4.84:1 | 3:1 non-text |
| Body text | `foreground` on `background` | 15.23:1 | 4.5:1 |
| Body text | `foreground` on `surface` | 16.66:1 | 4.5:1 |
| Primary action | `primary-foreground` on `primary` | 8.66:1 | 4.5:1 |
| Primary text | `primary` on `surface` | 8.66:1 | 4.5:1 |
| Primary on tint | `primary` on `primary-tint` | 7.55:1 | 4.5:1 |
| Selected chip | `primary` on `primary-tint-strong` | 6.91:1 | 4.5:1 |
| ✅ label | `ok` on `ok-tint` | 5.59:1 (lowest text pair in the system) | 4.5:1 |
| ⚠️ label | `warn` on `warn-tint` | 5.64:1 | 4.5:1 |
| ❌ label | `refuse` on `refuse-tint` | 8.63:1 | 4.5:1 |
| Metadata | `muted-foreground` on `surface` | 7.95:1 | 4.5:1 |
| Metadata | `muted-foreground` on `background` | 7.27:1 | 4.5:1 |
| Metadata | `muted-foreground` on `surface-muted` | 7.46:1 | 4.5:1 |
| Caption | `subtle-foreground` on `surface` | 6.30:1 | 4.5:1 |
| Caption | `subtle-foreground` on `background` | 5.76:1 | 4.5:1 |
| Caption | `subtle-foreground` on `surface-muted` | 5.91:1 | 4.5:1 |
| Gap boundary | `gap-border` `#7B8581` on `background` | 3.48:1 | 3:1 non-text |
| Error text | `destructive` on `destructive-tint` | 5.67:1 | 4.5:1 |
| Separator, non-control | `divider` `#C9CFCB` on `surface` | 1.58:1 | Decorative only |
| Border, non-control | `border` `#E2E5E1` on `surface` | 1.27:1 | Decorative only |

`divider` and `border` are intentionally below 3:1: they are never control boundaries.

## Typography

Two families, two jobs. **Be Vietnam Pro** is the product's speaking voice and supports Vietnamese diacritics at every weight used. **Noto Serif** is the law's voice: verbatim article text only, never UI chrome, never a paraphrase.

| Token | Family | Size / line | Weight | Use |
|---|---|---|---|---|
| `typography.hero` / `typography.hero-sm` | Be Vietnam Pro | 48 / 1.1 and 30 / 1.2 | 600 | Empty-conversation question "Bạn muốn tra cứu điều gì?" (30px, 48px from 640px); the only sizes above the UI scale |
| `typography.display` | Be Vietnam Pro | 24 / 1.35 | 600 | Auth page titles, account/admin page titles |
| `typography.title-lg` | Be Vietnam Pro | 19 / 1.4 | 600 | Desktop brand, major section titles |
| `typography.title-md` | Be Vietnam Pro | 18 / 1.4 | 600 | Mobile brand |
| `typography.title` | Be Vietnam Pro | 17 / 1.4 | 600 | Answer/source titles, modal titles |
| `typography.title-sm` | Be Vietnam Pro | 16 / 1.45 | 600 | Card headers, admin table section headers; trust-label on compact headers |
| `typography.title-xs` | Be Vietnam Pro | 14 / 1.45 | 600 | Answer section titles, gap-block heading, exception heading, version-note title |
| `typography.body-md` | Be Vietnam Pro | 16 / 1.6 | 400 | Account-panel body |
| `typography.body` | Be Vietnam Pro | 16 / 1.6 | 400 | Answer body, form values, questions |
| `typography.body-sm` | Be Vietnam Pro | 14 / 1.55 | 400 | Supporting paragraphs, gap-block body |
| `typography.label` | Be Vietnam Pro | 14 / 1.45 | 600 | Buttons, form labels, chips, nav |
| `typography.caption` | Be Vietnam Pro | 12 / 1.5 | 400 | Data-freshness line, disclaimers, metadata |
| `typography.caption-strong` | Be Vietnam Pro | 12 / 1.5 | 600 | Table headers, status badges, citation chips |
| `typography.overline` | Be Vietnam Pro | 12 / 1.4 | 600, 0.04em | "NGUỒN ĐANG XEM", "CÂU HỎI THƯỜNG GẶP", "Lĩnh vực", "ĐIỀU LUẬT ĐANG ĐƯỢC XEM XÉT" |
| `typography.legal-title` | Noto Serif | 16 / 1.5 | 600 | Article heading inside the source viewer |
| `typography.legal-body` | Noto Serif | 15 / 1.75 | 400 | Verbatim article and clause text |

Rules: body copy never drops below 16px on mobile; captions, table headers, and badges never below 12px. Do not truncate legal text; let the source viewer scroll. Answer prose is capped at `{spacing.reading-max}` (~70 characters per line). Use sentence case for all UI text; `overline` is the only uppercase style. Never set law text in Be Vietnam Pro or UI text in Noto Serif. Numerals in answers use Vietnamese formatting (`1.000.000 đồng`, `01/10/2026`).

Font stacks: `"Be Vietnam Pro", system-ui, Roboto, sans-serif` for UI and `"Noto Serif", Georgia, serif` for law. Both families are self-hosted, subset to the Vietnamese glyph range, and preloaded with `font-display: swap`. Buttons use `min-height`, never a fixed `height`, so long Vietnamese labels wrap at 200% text without clipping. Browser floor: last two major versions of Chrome, Firefox, Safari and Edge plus Android WebView; minimum Chrome 109 / WebView 109 `[ASSUMPTION]`.

Inline text links are underlined by default in `{colors.primary}`; the underline may be removed on hover only when another non-color cue remains. Citation chips carry a persistent 1px `{colors.border-strong}` border and are never identified by fill alone.

## Layout and Spacing

Spacing is a 4px scale. The rhythm is generous at the page edge and tight inside evidence blocks.

**Mobile (320–767px; 360px design target).** Single column. 320px is the reflow floor: no horizontal page scroll, the top-bar row wraps, the domain filter is a horizontally scrolling chip row above the composer input (never a page-level scroll), and no citizen surface has a fixed min-width. Top-bar padding `{spacing.2} {spacing.4}`, main padding `{spacing.5} {spacing.4}` (16px gutters may reduce to 12px at 320px), 14–16px between conversation turns. The composer is pinned to the bottom with 16px side padding and safe-area inset: domain-filter row, input, then the single disclaimer line at `{typography.caption}` (the data notice joins it only on an empty conversation). The history rail becomes a left drawer opened by the ☰ button. The source viewer becomes a bottom sheet up to `90dvh` tall with safe-area padding, radius `{rounded.sheet} {rounded.sheet} 0 0`; it has no decorative drag handle (Esc, the scrim and the 44px close control are the dismissals). The top bar is not sticky. `--header-h` is a CSS custom property set from the measured top-bar height (never a hard-coded value); the sticky source column stops that far above the viewport bottom.

**Tablet (768–1023px).** Single reading column capped at `{spacing.reading-max}`, centered; source viewer remains a bottom sheet; history remains a drawer.

**Two columns (1024–1279px).** Signed in: the history rail is a full-viewport-height column on the left edge, `{spacing.history-rail}` wide, with the brand and tagline at its top, "Cuộc trò chuyện mới", the list and the privacy line at its foot; it is sticky and flush (surface background, 1px right border, no radius, not a card). To its right: a slim top bar (data date, "?", avatar) over the Q&A column, flexible with a `{spacing.qa-min}` minimum. Guests have no rail. The source is not a persistent column: it opens as an overlay panel using the same sheet contract as mobile (focus-trapped, Esc/scrim/close, focus returns to the chip).

**Desktop (≥1280px).** The rail stays at the left edge; to its right the content is capped at `{spacing.content-max}` and holds up to two columns: Q&A flexible with a `{spacing.qa-min}` minimum | source `{spacing.source-panel-min}`–`{spacing.source-panel-max}`. Column gap `{spacing.6}`. Column arithmetic: 280 (rail) + 512 + 24 + 380 + 2×24 (gutters) = 1244px, which fits the 1280px viewport. The source panel grows toward its 520px maximum as the viewport widens (full at ≥1384px). The source column is on demand (owner 2026-12-02): before a citation is opened the layout is rail | Q&A (reading width capped at `{spacing.reading-max}` and centered in the column); opening a citation adds the source column, closing it removes the column and gives the width back. The source column does not push the answer column below `{spacing.qa-min}`. This is the memlog three-column decision; `imports/Desktop.html` shows the Q&A + source pair only and is used as composition reference, not as the desktop column count.

**Admin (designed for desktop; reflows below 1024px).** Fixed 240px sidebar + content max 1200px on wide screens. Below 1024px the sidebar collapses, the upload form stacks single-column, and the document and eval tables become stacked cards in definition-list form. Admin is designed for desktop but stays usable below 1024px via reflow; there is no "unavailable" notice.

**Auth (all widths).** Centered card, max 420px, 24px page margin; card padding `{spacing.6}`; 16px between fields; 24px above the primary action.

**Touch and focus.** Every interactive element has a minimum 44×44px hit area, even when its visual chip is 28–36px (pad the hit area, not the visible chip). Icon visual size may stay 20px inside a 44px target. Inline citation chips are the documented exception: they meet the WCAG 2.2 2.5.8 24×24px minimum with ≥8px spacing where a 44px hit area would overlap adjacent prose lines. Focus ring: 2px `{colors.primary}` with 2px offset on light surfaces; never remove it without an equivalent visible replacement.

## Elevation and Depth

Depth is carried by borders, not shadows. The page reads as sheets of paper on a desk.

- **Level 0 — canvas:** `{colors.background}`, no border.
- **Level 1 — card/panel:** `{colors.surface}`, 1px `{colors.border}`, radius `{rounded.2xl}`; no shadow.
- **Level 2 — overlay:** bottom sheet, dialog, drawer. `{colors.surface}` with a soft upward shadow `0 -8px 32px rgba(20, 24, 22, 0.16)`; overlay scrim `rgba(20, 24, 22, 0.45)`.
- **Inline emphasis:** the selected citation uses a 1.5px `{colors.primary}` border and `{colors.primary-tint-strong}` fill; the cited clause uses `{colors.highlight}` with a 3px inset rule. Neither adds a shadow.

No neumorphism, no glass, no elevation on trust headers, no hover lift on cards. Hover states change border/background tone only. Pressed states may darken the primary fill by one step; they never scale.

## Shapes

Soft-rectangular, consistent, never pill-shaped at card level.

| Token | Value | Applied to |
|---|---|---|
| `rounded.xs` | 4px | User-bubble tail corner |
| `rounded.sm` | 8px | Citation chips |
| `rounded.md` | 10px | Clause highlight, small metadata blocks |
| `rounded.lg` | 12px | Sample-question buttons, gap blocks, alerts, legend |
| `rounded.xl` | 14px | Composer, form inputs on mobile |
| `rounded.2xl` | 16px | Cards, answer cards, source viewer, dialog |
| `rounded.sheet` | 20px | Top corners of the mobile bottom sheet |
| `rounded.full` | 9999px | Domain filters, status badges, circular icon buttons |

The user bubble is asymmetric: `{rounded.2xl} {rounded.2xl} {rounded.xs} {rounded.2xl}`, with the tail at the bottom-right. Cards are never fully rounded. The admin dropzone uses `{rounded.2xl}` with a 2px dashed border; the gap block uses `{rounded.lg}` with a 1.5px dashed border. Do not mix dashed borders into ordinary cards.

## Components

Every component below has a behavioral counterpart in EXPERIENCE.md's Component Patterns table. Visual specs are deltas over shadcn/ui defaults. Toasts use Sonner defaults and have no custom visual component; their behavior is specified in EXPERIENCE.md's Interaction Primitives.

| Component | Base | Visual spec | Notes |
|---|---|---|---|
| **page-header** | custom header | A slim bar: `{colors.surface}`, 1px bottom border `{colors.border}`, `{spacing.2}` vertical padding (`{spacing.3}` from 768px); data-freshness line; 44×44 "?" help button and 44×44 account-menu button. Brand at `{typography.title}` with the tagline in `{typography.caption}` `{colors.subtle-foreground}` appear in the bar for guests and below 1024px, and at the top of the history rail otherwise. Inside a conversation the bar's left side holds its title instead (the page `<h1>`, `{typography.label}`, one line with an ellipsis, `title` attribute, visible focus ring; below 1024px it replaces the brand text); the empty conversation shows nothing there and keeps its hero heading in the content. | Contains ☰ below 1024px (history), the account menu, and for guests a 44px **"Đăng nhập"** text link to G3. Not sticky; `--header-h` is measured (see §Layout and Spacing). |
| **domain-filter** | `ToggleGroup` single | Pill chips, `{rounded.full}`, min-height `{spacing.touch-target}`, 14px horizontal padding, `{typography.label}`; resting white with 1px `border-strong`; active `primary` fill with white text and `aria-pressed="true"`. Below 768px the chips sit in a single horizontally scrolling row (the group scrolls, never the page; a clipped last chip signals scrollability; focusing a chip scrolls it into view). Sits directly above the composer input as one compact row (the filter scopes the next question). The "Lĩnh vực" caption precedes the chips from 768px and is visually hidden below. | Never color-code domains. One active at a time; "Tất cả" is default. The group is `role="group"` with `aria-label="Lĩnh vực pháp luật"`. |
| **sample-question-button** | `Button` outline | Full width, left-aligned, min-height `{spacing.12}`, `{rounded.lg}`, white, 1px `{colors.border-strong}`, `{typography.body}`. | Text wraps; no truncation. |
| **question-composer** | `Textarea` + `Button` | Textarea min-height `{spacing.composer-min}`, `{rounded.xl}`, `{colors.surface}`, 1px `border-strong`, placeholder in `{colors.subtle-foreground}`; send button 52×52 min, `{rounded.xl}`, primary fill, arrow icon, `aria-label="Gửi câu hỏi"`; mobile 48×48 min. | Domain-filter row above the textarea; one disclaimer line in `{typography.caption}` below (the data notice joins it only on an empty conversation; the field label and the keyboard hint are visually hidden). Behavioral rules, including the guest-composer variant and the in-flight send state, live in EXPERIENCE.md's Component Patterns and Interaction Primitives. |
| **user-bubble** | custom | `{colors.primary}` fill, white text, `{typography.body}`, max-width 85% mobile / 70% desktop, asymmetric radius. | Right-aligned. Long questions wrap; no truncation in the conversation. |
| **answer-card** | `Card` | `{colors.surface}`, 1px `{colors.border}`, `{rounded.2xl}`, overflow hidden. Header band is the trust label; body padding 16–20px; disclaimer footer `{typography.caption}` in `{colors.muted-foreground}` separated by a 1px rule. | One card per answer. The card is an `<article>` labeled by its trust header. The card, not the page, owns the trust label. |
| **trust-label** | custom card header | Full-width tinted band with a 1px bottom border in the same color family; 22–24px semantic glyph (`aria-hidden="true" focusable="false"`); label at `{typography.title}` desktop / `{typography.title-sm}` compact; supporting sentence at `{typography.body-sm}`; optional "?" help button with a 44×44 hit area (32–36px visual), rendered as a text button "Nhãn này nghĩa là gì?" when width allows. Known: `ok-tint`/`ok`. Partial: `warn-tint`/`warn`. Refused: `refuse-tint`/`refuse`. | Exactly three variants. Icon + text always together. The label text is supplied by the backend and never re-worded by the UI. Heading semantics are specified in EXPERIENCE.md. |
| **trust-legend** | `Card` | White card, 1px border, `{rounded.lg}`, 14px padding; three rows, 18px glyphs (`aria-hidden="true" focusable="false"`), label `{typography.label}` + em dash + explanation `{typography.body-sm}`. | Appears on the logged-out home and in the one-tap label help. Same glyphs as the answer headers. The help sheet is a full dialog (see EXPERIENCE). |
| **citation-chip** | `Button`/`Link` | Inline-flex, 28px min height, 8px radius, `primary-tint` fill, primary text, `{typography.caption-strong}`, 8px horizontal padding, no underline, persistent 1px `border-strong` in the rest state. Selected: `primary-tint-strong`, 1.5px primary border, a check icon and weight 600 (the 700 in the mockups is outside the 400–600 weight rule). | Chip is an inline element inside answer prose; it wraps as a unit. Selection and dialog behavior, including `aria-pressed` and `aria-haspopup`, are specified in EXPERIENCE.md. |
| **gap-block** | `Alert` neutral | `surface-muted`, 1.5px dashed `gap-border`, `{rounded.lg}`, 14–16px padding; search-minus 18px icon; heading `{typography.title-xs}` in `refuse`; body `{typography.body-sm}`; "Nên hỏi:" in 600. | Used inside a ⚠️ card and as the body of a ❌ card. Never red, never solid border. |
| **corpus-disclosure** | native `<details>` | Top rule 1px `{colors.border}`; summary `{typography.label}` in `muted-foreground` with chevron, 32px visual / 44px hit; list `{typography.body-sm}`, 18px indent. No card fill. | Used only inside a ❌ card for "Hệ thống đã tra những văn bản nào?". Collapsed by default. |
| **suggestion-list** | custom | `surface-muted` block, "Bạn nên hỏi" at `{typography.label}`, destination rows with 16px icons. | Shown where the answer cannot fully help (gap block / ❌). Destinations are static text, not buttons, because they are not product actions. No follow-up question suggestions (owner decision 2026-10-19). |
| **exception-callout** | `Alert` | `warn-tint`, `{rounded.lg}`, 14–16px padding, no dashed border; warning glyph (`aria-hidden="true" focusable="false"`) in `warn`; heading "Ngoại lệ cần lưu ý" at `{typography.title-xs}`; body and citation chip on white. | Qualifies a ✅ answer. Never repeats the ✅ label. |
| **source-viewer** | `Sheet` (mobile) / `Card` + `ScrollArea` (desktop) | White surface, 1px border; header 16–20px with overline "NGUỒN ĐANG XEM" on desktop, title `{typography.title}`, metadata `{typography.caption}` in `muted-foreground`, in-force/expired badge; legal body `{typography.legal-body}` in Noto Serif; footer button "Mở PDF gốc tại trang của điều này" min-height `{spacing.12}`, outlined, `{rounded.lg}`. Mobile sheet radius `{rounded.sheet}` top, max height `90dvh` with safe-area padding, no decorative drag handle (the header close control is the only dismissal affordance besides Esc and the scrim), scrim. | Contains `clause-highlight`. Close button 44×44. Desktop right column / mobile modal behavior, including the focusable scroll-region contract, is specified in EXPERIENCE.md. |
| **clause-highlight** | custom | `highlight` background, `{rounded.md}`, 10–12px padding, 3px inset `highlight-rule` rule on the left, text remains `{colors.foreground}` and Noto Serif. | Exactly one clause highlighted per source view. The screen-reader lead-in is specified in EXPERIENCE.md. |
| **answer-status-line** | custom | Inline row, `{typography.caption}` in `muted-foreground`, 14px check icon, "Đã tra N điều luật · Dựa trên N điều luật được trích". | Sits between the question and the card. Never includes a confidence value. |
| **interpretation-box** | custom | `surface-muted`, `{rounded.md}`, 10–12px padding, `{typography.caption}` in `muted-foreground`; bold lead "Hiểu câu hỏi là:" followed by the backend's numbered interpretation. | Shown above a partial answer body when the backend supplies an interpretation. Static text, not an editable field. |
| **step-progress** | custom / `Progress` | Two visible steps: "Đang tra cứu" → "Đang soạn câu trả lời"; active step primary with 16px spinner (a static processing glyph or text under reduced motion), completed step `ok` check, pending step `muted-foreground`; retrieved-article chips appear below as they arrive, in `primary-tint`, with `aria-live="off"`. | No streaming answer text. The skeleton is a neutral shimmer block (static under reduced motion), not a fake answer. The live region carries only the two phase strings; one persistent, visually hidden `aria-live="polite"` region outside the replaced wait block announces answer arrival and errors. |
| **version-note** | `Alert` | `warn-tint`, 3px left rule `warn`, `{rounded.lg}`, 14–16px padding; title `{typography.title-xs}`; body `{typography.body-sm}`; action as an outlined button (string in the EXPERIENCE registry). | Shown inside the answer card, above the body, when the answer is grounded in an expired/old instrument. Distinct from the stale-answer freshness line. |
| **data-freshness-line** | custom | `{typography.caption}` (12px minimum, never 11px) in `muted-foreground`, wrapping allowed; clock/git-branch icon; global, compact and old-answer forms are listed in the string registry in EXPERIENCE.md. | The date is always the answer's stored `corpus_as_of`, not the current date. Visible text, never tooltip-only. |
| **history-rail** | `Sheet` (mobile) / `ScrollArea` (desktop) | `{colors.surface}` with a 1px right border `{colors.border}` (flush, no radius, no card) on desktop; sticky, full viewport height, `{spacing.history-rail}` wide; brand + tagline at the top, then the "Cuộc trò chuyện mới" button (the "Lịch sử trò chuyện" heading is visually hidden), the search field once there are at least 8 conversations, the list and the privacy line at the foot; conversation items 44px+ with first question truncated to two lines, date `{typography.caption}`, last-answer label `{typography.caption}`; active item `primary-tint` with 3px left primary rule and `aria-current="page"`; ⋯ menu at 44×44. | Mobile drawer from the left with scrim; desktop persistent column. After selection, focus moves to the conversation heading and the loaded state is announced. Empty state uses `empty-state`. |
| **auth-card** | `Card` | White, 1px border, `{rounded.2xl}`, 24px padding, max 420px; brand mark above; title `{typography.display}`; fields stacked 16px; primary button full width, min-height `{spacing.12}`. | All six auth screens use the same card. No social-login buttons (OAuth is deferred). Every dialog/screen H1 is stable; post-auth focus follows the EXPERIENCE rules. |
| **form-field** | `Input`, `Select`, `Label` | Label `{typography.label}` above; input min-height `{spacing.touch-target}`, `{rounded.md}`, white, 1px `border-strong`; focus ring primary; helper/error text `{typography.caption}` (12px minimum); required marker as text, not a red asterisk alone. | Error text in `destructive` plus icon; not color alone. G6 includes a "Mật khẩu hiện tại" field; its wrong-password error is bound to that field. |
| **admin-dropzone** | custom | 2px dashed `border-strong`, `{rounded.2xl}`, 32px padding, centered upload icon, `{typography.body}` instruction, `{typography.caption}` constraint line; hover/drag-over border primary and `primary-tint` wash. | Rejected file swaps to `error-alert`; the dropzone remains. Below 1024px the upload form stacks single-column. |
| **ingest-progress** | `Progress` + list | White card, 1px border, `{rounded.lg}`; four stages with 18px state icons; active stage `{typography.body-sm}` at weight 600; completed `ok`; pending `muted-foreground`; 6px progress bar in `primary` on `border` track; percentage only here (operational progress, not answer confidence). | The only percentage allowed in the product is upload/ingest progress. |
| **document-table** | `Table` | White card, 1px border, `{rounded.2xl}`; header row `{typography.caption-strong}` in `muted-foreground` on `surface-muted`; body `{typography.body-sm}`; row divider 1px `{colors.divider}`; 44px row actions.<br>Trash icon button 44×44 (visual icon may stay 20px) with an accessible name including the title, for example `aria-label="Xóa văn bản [tên]"`.<br>Horizontal scroll inside a focusable wrapper (`tabindex="0"`, `role="region"`, `aria-label="Bảng văn bản"`, visible focus ring).<br>Above the table: a search field with the visible label "Tìm văn bản", a result count, and a no-results state with "Xóa từ khóa". Each processed row shows its per-document search-check badge: check icon + "Kiểm tra tìm kiếm: 3/4 đạt", or "cần kiểm tra". | Admin area (`editor`/`admin`).<br>Below 1024px the table becomes stacked cards in definition-list form; the focusable-region contract applies to that reflow too.<br>Empty and loading states use `empty-state` / `Skeleton` rows. |
| **status-badge** | `Badge` | `{rounded.full}`, 2px 8px padding, `{typography.caption-strong}`. One variant set: `known` = `ok-tint`/`ok`; `expired` = `refuse-tint`/`refuse`; `not-yet` = `surface-muted`/`muted-foreground`; `processing` = `surface-muted`/`muted-foreground`; `ready` = `ok-tint`/`ok`; `failed` = `destructive-tint`/`destructive`. Visible strings and column mapping are in EXPERIENCE.md's string registry. | Always text, never a bare dot. `failed` is operational only and never a trust label. The effective label is computed from dates; admins do not type it. |
| **eval-table** | `Table` | Same surface treatment as `document-table`; columns run, split, corpus version, date, metric values; read-only, no row actions; focusable scroll wrapper (`tabindex="0"`, `role="region"`, `aria-label="Bảng kết quả đánh giá"`). | Optional screen F. `editor`/`admin`, read-only. |
| **account-panel** | `Card` | White card, `{rounded.2xl}`; sections separated by 1px rules; `{typography.body-md}`; destructive actions at the bottom, outlined `destructive` text, never solid red until the confirmation dialog. | Desktop max 640px; mobile full width. The password section includes "Mật khẩu hiện tại", "Mật khẩu mới", "Nhập lại mật khẩu mới". |
| **confirm-dialog** | `AlertDialog` | White, `{rounded.2xl}`, 24px padding, title `{typography.title}`, body `{typography.body}`, two buttons right-aligned: "Hủy" outlined, destructive action solid `destructive` with white text. Scrim 45%. | Used for deleting a conversation, deleting all history, deleting an account, and deleting a document. The destructive button never appears alone. |
| **empty-state** | custom | Dashed 1px `{colors.divider}` on white, `{rounded.lg}`, 24–32px padding, `{typography.body-sm}` in `muted-foreground`, optional single action. No illustration. | Used for no history, no documents, no eval runs. |
| **error-alert** | `Alert` | `destructive-tint`, `destructive` text, 1px `destructive` border at 30% opacity, `{rounded.lg}`, 14px padding, alert-triangle 18px icon. | Operational errors only: upload rejection, auth errors, network failure in admin. Answer-generation errors never use this component or the ❌ label; they use the inline retry row in EXPERIENCE.md. |

## Dos and don'ts

| Do | Don't |
|---|---|
| Keep the page quiet: one primary action per view, one navy accent, generous margins. | Don't decorate with gradients, glass, confetti, badges of honor, streaks or celebratory motion. |
| Use the six fixed brand hues exactly; keep supporting tints structural. | Don't introduce new brand hues, dark-mode variants or a second accent color. |
| Pair every trust glyph with its Vietnamese label and supporting sentence. | Don't convey a trust state by color alone, or use a bare dot for status. |
| Show the data date wherever an answer can be read. | Don't imply the answer is current when its stored corpus date is older than the header date. |
| Let law text be the visual hero of the source viewer: Noto Serif, full clause, one highlight. | Don't paraphrase, truncate or restyle verbatim law as UI copy. |
| Keep trust colors on trust states only; see the Colors usage rules. | Don't use trust colors on ordinary buttons, nav, links or page sections. |
| Make the not-found block neutral with a 1.5px dashed border and a search-minus icon. | Don't render the not-found block in red, with a warning triangle, or as an error alert. |
| Use `destructive` only for operational errors (rejected upload, invalid form, failed auth). | Don't use `destructive` for an answer with no grounds; that is `refuse` and neutral. |
| Show upload/ingest progress as the only percentage in the product. | Never show a confidence percentage, certainty score, gauge or meter for an answer. |
| Keep touch targets at least 44×44px and a visible focus ring. | Don't shrink icon buttons below 44px or remove focus outlines. |
| Use Be Vietnam Pro for everything the product says; use Noto Serif only for verbatim law. | Don't set Vietnamese UI copy in Noto Serif or law text in Be Vietnam Pro. |
| Use sentence case and the 12px overline for section labels. | Don't use all-caps sentences, letter-spaced body text or text below 12px. |
| Keep cards on 1px borders with no shadow; reserve shadow for overlays. | Don't add hover lifts, heavy shadows, glassmorphism or neumorphism. |
| Write "Không tìm thấy quy định trong các văn bản đã tra cứu" when no ground exists. | Never write "luật không quy định", "Chính xác", or any money/deadline number without a cited ground. |
| Let the answer appear only after generation, citation resolution and composition complete (the grounding check is offline, 2026-11-21); show the two processing steps while waiting. | Never stream answer text, claim bullets or gap statements before composition completes. Never put a per-claim trust badge on a shown claim. |
| Defer dark mode to after Project 3. | Don't ship a dark theme, dark tokens or an OS-dark auto-switch in Project 3. |
