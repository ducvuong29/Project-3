# Căn Cứ — key-screen mocks and React reference

Reference material for BMad UX Finalize, surfaces A and B. **Not production
code**: there is no data fetching, no backend contract, and no state machine
beyond what is needed to show the states. Copy the pieces into the Next.js app
and wire them to the FastAPI responses.

Spines (do not edit from here): `../DESIGN.md`, `../EXPERIENCE.md`,
`../wireframes/wireframes-text.md`, `../.memlog.md`, and the owner's imports in
`../imports/`.

## What is here

| Path | What it is | Spines it implements |
|---|---|---|
| `mock-ask.html` | Surface A. Mobile 390px: empty state and waiting state. Desktop 1280px: empty state and waiting state with the three-column shell and the populated source viewer. Self-contained; open directly. | wireframes §Surface A; EXPERIENCE §Surface A; DESIGN |
| `mock-answer-full.html` | Surface B1 "Đủ căn cứ" and B4 Version Note, both at 390px. | wireframes §Surface B; EXPERIENCE §Answer card |
| `mock-answer-partial.html` | Surface B2 "Một phần" at 390px: interpretation box, grounded section, neutral dashed gap. | same |
| `mock-answer-refused.html` | Surface B3 "Không đủ căn cứ" at 390px: refusal gap block, static destinations, native corpus disclosure. | same |
| `react-code/design-tokens.css` | Every DESIGN color, spacing, layout and rounded token, plus font stacks and the Tailwind v4 `@theme inline` mapping. | DESIGN front matter |
| `react-code/AnswerCard.tsx` | One props-driven component for B1/B2/B3 plus the B4 Version Note. | EXPERIENCE §Answer card; DESIGN §Components |
| `react-code/AskScreen.tsx` | Surface A skeleton: header, rail, filters, empty/waiting states, guest/signed-in composer, source viewer. | wireframes §Surface A; EXPERIENCE §Surface A |
| `react-code/README.md` | This file. | — |

The mobile source sheet from `imports/SourceSheet.html` is a separate overlay in
the spine. The key-screen set renders the source column at 1280px; the React
skeleton renders the persistent column at ≥1280 and leaves the 1024–1279 overlay
to the project's Sheet primitive.

## Using the React files

1. Next.js 16 + React + Tailwind 4 + shadcn/ui.
2. Import `design-tokens.css` in `app/globals.css` after Tailwind:

   ```css
   @import "tailwindcss";
   @import "./design-tokens.css";
   ```

3. Load Be Vietnam Pro (UI) and Noto Serif (verbatim law), e.g. `next/font`.
   The tokens reference both families.
4. Keep shadcn's `cn` in `@/lib/utils`; the components import the usual
   `@/components/ui/*` primitives.

### AnswerCard

```tsx
<AnswerCard
  variant="grounded"
  supportingSentence="Mọi ý dưới đây đều có trong điều luật được trích."
  statusLine="Đã tra 4 điều luật · Đã kiểm tra căn cứ 3 ý"
  sections={[
    {
      id: "s1",
      claims: [
        {
          id: "c1",
          text: "…",
          citations: [{ id: "a81k2", label: "Điều 81 k2 · Luật HNGĐ 2014" }],
        },
      ],
    },
  ]}
  exception={{ heading: "Ngoại lệ cần lưu ý", body: "…", citations: [] }}
  disclaimer="Thông tin pháp luật, không phải tư vấn pháp lý. …"
  onCitationSelect={(citation) => openSource(citation)}
/>
```

For B4, pass the same component plus `versionNote={{ title, body, actionLabel:
"Hỏi lại với dữ liệu mới", onAction }}`. For B2, pass `interpretation`,
`variant="partial"`, and a section with a `gap` (its heading defaults to
"Chưa tìm thấy căn cứ"). For B3, pass `variant="refused"`, `gap`, `suggestions`,
and `corpusDisclosure`; there are no sections. The suggestion heading "Bạn nên
hỏi" and the corpus summary "Hệ thống đã tra những văn bản nào?" are fixed in
the component.

`AnswerCard` owns only presentation. The thread controller owns:
the answer-arrival announcement, the selected citation, the source viewer, and
the re-ask action.

### AskScreen

```tsx
<AskScreen
  isAuthenticated={false}
  onLogin={() => router.push("/auth/login")}
  onSend={(question, domain) => ask(question, domain)}
/>
```

The default `history`, `source`, `retrievedArticles` and `question` values are
example data so the file renders by eye. Pass real data in the app. The signed-in
composer is controlled by `AskScreen` so a sample tap can fill the draft; the
controller only needs to flip `isProcessing` and update `phase`.

## shadcn/ui components

| Component | Where | Notes |
|---|---|---|
| **Card** | Answer card, source viewer, trust legend | Used as the visual base (surface, 1px border, `rounded-2xl`). `AnswerCard` renders a plain `<article>` so the trust h2 labels the answer region; the same surface classes are applied. |
| **Badge** | Expired citation badge; source status badge | Neutral `refuse-tint` for "Hết hiệu lực"; `ok-tint` / `refuse-tint` / `surface-muted` for the source status. Never color alone — the text carries the meaning. |
| **Alert** | Exception callout, gap block, Version Note | Visual base only. These are persistent content, so they are `<section>`/`<aside>` with headings, **not** `role="alert"`. The gap block uses the neutral dashed border, never red. |
| **Button** | Send, new conversation, help "?", account, PDF, re-ask, guest send | 44px helpers use `min-h-11 min-w-11`; composer buttons use `min-h-[52px]`. Citation chips stay native `<button>`s so the shared Button height does not override the 28px chip (DESIGN §citation-chip). |
| **Textarea** | Signed-in composer | `maxLength={2000}`, `rows={1}`, min-height 52px, Ctrl/Cmd+Enter submits, Enter inserts a newline. Never disabled while processing. |
| **ToggleGroup** | Domain filter | `type="multiple"` so the root is `role="group"` with `aria-label="Lĩnh vực pháp luật"` and each item exposes `aria-pressed`; single-select is enforced in `onValueChange`. Chips are 44px min and wrap. Disabled while a query is in flight. |
| **Sheet** | Mobile history drawer | Left sheet, 320px max 86vw. The spine also uses a Sheet for the source at 1024–1279; this skeleton only renders the ≥1280 column. |
| **ScrollArea** | History list; source viewer | The source viewport contains the focusable `role="region"` with `aria-label="Nội dung điều luật"` so keyboard users can scroll it without tabbing through clauses. |
| **AlertDialog** | Delete conversation / account / document confirmations | Specified in the spine (surfaces A menu, F account, G6/E admin). Not exercised in these two files; the conversation ⋯ menu's delete item is the entry point. |
| **DropdownMenu** | Account menu; per-conversation ⋯ menu | The ⋯ trigger is a native 44×44 button inside `DropdownMenuTrigger asChild`. |
| **Table** | Admin document list (surface E) | Not in these files. |
| **Progress** | Admin ingest progress (surface D) | Not in these files. The answer wait deliberately uses a two-step status list, never a percentage or progress bar. |

## Layout and targets

- `<1024`: one column. History is a Sheet; the source is an overlay when opened.
- `1024–1279`: 280px history rail + Q&A (512px minimum). Source overlay.
- `≥1280`: 280px rail + Q&A (512px minimum; 524px at 1280) + 380px source +
  2×24px column gaps inside the 1360px content maximum, with 24px page
  gutters. At `≥1440` the source grows to 520px and the Q&A returns to its
  512px minimum: 280 + 24 + 512 + 24 + 520 = 1360.
- Design frame 390px; 320px reflow floor; 720px reading column.
- 44×44 minimum for controls. Inline citation chips are the documented
  exception: DESIGN §citation-chip sets a 28px minimum, and WCAG 2.2 2.5.8
  allows an inline target below 44px (24px floor) with at least 8px between
  neighbours. The composer is 52px tall.
- Focus rings are 2px primary with a 2px offset. The source scroll region and
  the skip link are keyboard reachable.

## Live regions and focus

- The waiting `role="status"` contains **only** the two phase strings
  ("Đang tra cứu", "Đang kiểm tra căn cứ"). The retrieved chips and the
  skeleton bars sit outside it in an `aria-live="off"` container and are
  `aria-hidden`.
- Exactly one persistent visually hidden polite region announces answer
  arrival: "Đã có câu trả lời. Nhãn: …".
- The composer keeps focus after submit; it never disables or unmounts the
  textarea. While processing, send is `aria-disabled` (not removed from the
  tab order) and points at a visually hidden "Đang xử lý câu trả lời trước".
- The mobile history drawer and the source overlay trap focus and return it
  (Sheet/AlertDialog behaviour). Enlarge shadcn's default Sheet close control
  to at least 44×44 in the project primitive.
- Native `<details>` is used for the corpus disclosure; the summary is 44px.
- `motion-safe` drives the spinner and skeleton pulse; `motion-reduce` removes
  the chevron transition.

## Locked copy and deliberate decisions

These are the choices made where the brief, the spines, the imports, or the
responsive context differ. The choice is listed so it can be approved or
changed in one place.

1. **Version Note action.** EXPERIENCE.md uses "Hỏi lại với dữ liệu mới" for
   re-asking an old answer, but lists "Hỏi lại với luật hiện hành" as an
   `[ASSUMPTION]` for the button inside the Version Note. The key-screen brief
   says "Hỏi lại với dữ liệu mới", and the mocks and the React prop follow the
   brief. The title is the spine's "Câu trả lời dựa trên văn bản đã hết hiệu
   lực"; the body opens with the brief's "Trả lời theo quy định tại thời điểm
   bạn hỏi." The action label is a prop, so changing it does not touch layout.
   If the owner prefers the spine's Version Note action, change the prop at the
   call site.
2. **Suggestion heading.** The suggestion block uses EXPERIENCE's "Bạn nên hỏi".
   The inline destinations sentence inside the partial gap block uses "Nên hỏi:"
   (the brief's shorthand). Both are static text; neither is a button.
3. **Domain chip height.** DESIGN's token block gives `domain-filter` a
   `min-height: 36px`, while its Accessibility Floor, its component table and
   EXPERIENCE require 44×44. The mocks and code use 44px.
4. **Trust band rule colours.** The tints are DESIGN tokens; the 1px bottom
   rules (#CFE3D7, #EED9AE, #D8DADE) come from the owner's visual imports and
   are applied as literal classes because DESIGN does not name them.
5. **Refused topic.** The mocks use the brief's marriage-with-a-foreigner /
   Sở Tư pháp question, not the wireframe's land-tax example. No locked string
   depends on the topic.
6. **Refusal presentation.** The refusal sentence lives in the neutral dashed
   gap block, not in a solid error paragraph as in the earlier imports. No red,
   no ❌ glyph in the body, no error semantics. The h2 "Không đủ căn cứ" and
   its neutral glyph are the only verdict.
7. **No follow-up suggestions, no exception applicability verdict, no
   confidence percentage, no global evaluation banner.** These are locked
   memlog decisions; the imports that show them are superseded.
8. **Compact data date.** The 390px answer mocks use "Dữ liệu đến 01/10/2026",
   which EXPERIENCE.md defines as the compact data date for the compact mobile
   answer header. The Surface A mock and `AskScreen.tsx` use the global
   "Dữ liệu pháp luật cập nhật đến 01/10/2026". Both are locked strings for
   their contexts, not variants to reconcile.
9. **Icons.** Trust glyphs, chevrons and UI icons are inline SVG (aria-hidden)
   so the reference has no icon dependency. Swap for the project's
   lucide-react set if preferred; keep the aria-hidden treatment.

## Preview

- HTML: double-click the four files. They are self-contained apart from the
  Google Fonts stylesheet; the layout still works if fonts are blocked.
- React: there is no standalone runner. Drop the files into a project with the
  primitives listed above. The default props make both screens render without a
  backend.
