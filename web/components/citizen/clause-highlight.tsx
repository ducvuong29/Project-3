import type { ClauseSpan } from "@/lib/api-types";
import { splitClause } from "@/lib/citizen/source";
import { SOURCE_VIEWER } from "@/lib/strings";

type ClauseHighlightProps = {
  text: string;
  span: ClauseSpan | null | undefined;
  clause: string | null | undefined;
  // Changes each time a citation is (re)selected so the pulse replays.
  pulseKey?: number | string;
};

// Verbatim law text as React text nodes with at most one highlighted block:
// the cited clause is a `legal-quote` (serif, ink-blue rule) that flashes the
// highlight tint once, then settles on the quiet quote ground.
export function ClauseHighlight({
  text,
  span,
  clause,
  pulseKey,
}: ClauseHighlightProps) {
  const { before, mark, after } = splitClause(text, span, clause);
  return (
    <div className="legal-body break-words whitespace-pre-wrap text-foreground">
      {before}
      {mark !== null ? (
        <span data-cited-clause className="legal-quote relative my-2 block">
          <span
            key={pulseKey}
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 animate-cite-pulse rounded-r-sm"
          />
          <span className="sr-only">{SOURCE_VIEWER.leadIn}</span>
          {mark}
        </span>
      ) : null}
      {after}
    </div>
  );
}
