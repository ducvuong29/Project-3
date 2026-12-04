// The 32 DESIGN.md components and where each one lives. Paths are relative to
// web/. A component that is not built carries the owner decision that cut it.
export type InventoryEntry =
  | {
      files: string[];
      // {colors.X} tokens named in the DESIGN.md row but not used as a
      // Tailwind utility in these files, each with its reason.
      exceptions?: Record<string, string>;
    }
  | { notBuilt: string };

const C = "components/citizen/";

export const INVENTORY: Record<string, InventoryEntry> = {
  "page-header": { files: [`${C}page-header.tsx`] },
  "domain-filter": { files: [`${C}domain-filter.tsx`] },
  "sample-question-button": {
    files: [`${C}sample-question-button.tsx`],
    exceptions: {
      "border-strong":
        "Owner decision 2026-11-23: text buttons carry no border-strong outline; they use the <Button> outline variant.",
    },
  },
  "question-composer": { files: [`${C}question-composer.tsx`] },
  "user-bubble": { files: [`${C}user-bubble.tsx`] },
  "answer-card": { files: [`${C}answer-card.tsx`] },
  "trust-label": { files: [`${C}trust-label.tsx`] },
  "trust-legend": { files: [`${C}trust-legend.tsx`] },
  "citation-chip": { files: [`${C}citation-chip.tsx`] },
  "gap-block": { files: [`${C}gap-block.tsx`] },
  "corpus-disclosure": { files: [`${C}corpus-disclosure.tsx`] },
  // Rendered inside the gap block and the answer card, not a file of its own.
  "suggestion-list": { files: [`${C}gap-block.tsx`, `${C}answer-card.tsx`] },
  "exception-callout": { files: [`${C}exception-callout.tsx`] },
  "source-viewer": {
    files: [
      `${C}source-viewer.tsx`,
      `${C}source-column.tsx`,
      `${C}source-dialog.tsx`,
    ],
  },
  "clause-highlight": { files: [`${C}clause-highlight.tsx`] },
  "answer-status-line": { files: [`${C}answer-status-line.tsx`] },
  "interpretation-box": { files: [`${C}interpretation-box.tsx`] },
  "step-progress": { files: [`${C}step-progress.tsx`] },
  "version-note": {
    notBuilt: "FR-18 explicit-signal path and Version Note pre-cut (owner 2026-10-22)",
  },
  // The global date lives in the top bar (page-header); the old-answer line in replay-line.
  "data-freshness-line": {
    files: [`${C}page-header.tsx`, `${C}replay-line.tsx`],
  },
  // Restored 2026-12-02 (story 3.15); the drawer reuses the same list.
  "history-rail": {
    files: [`${C}history-nav.tsx`, `${C}history-drawer.tsx`],
  },
  "auth-card": { files: ["components/auth/auth-card.tsx"] },
  "form-field": {
    files: ["components/auth/form-field.tsx", "components/admin/field.tsx"],
  },
  "admin-dropzone": { files: ["components/admin/dropzone.tsx"] },
  "ingest-progress": { files: ["components/admin/ingest-progress.tsx"] },
  "document-table": { files: ["components/admin/documents-table.tsx"] },
  "status-badge": {
    files: ["components/admin/status-badge.tsx", `${C}source-badge.tsx`],
  },
  "eval-table": { notBuilt: "eval surface F moves to Epic 4" },
  // The G6 card is the page plus its two sections.
  "account-panel": {
    files: [
      "app/account/page.tsx",
      "components/account/history-section.tsx",
      "components/account/change-password-form.tsx",
    ],
  },
  "confirm-dialog": {
    files: [
      "components/account/confirm-dialog.tsx",
      "components/admin/confirm-dialog.tsx",
    ],
  },
  // The dashed empty box, inside document-table. The source column no longer
  // has one (story 3.15: it exists only while a citation is open).
  // `empty-state.tsx` is surface A's new-conversation screen, a different thing.
  "empty-state": { files: ["components/admin/documents-table.tsx"] },
  "error-alert": { files: ["components/auth/alert-message.tsx"] },
};
