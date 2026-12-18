import type { ClauseSpan } from "@/lib/api-types";
import { splitClause } from "@/lib/citizen/source";
import { SOURCE_VIEWER } from "@/lib/strings";

type ClauseHighlightProps = {
  text: string;
  span: ClauseSpan | null | undefined;
  clause: string | null | undefined;
};

// Verbatim law text as React text nodes with at most one highlighted block.
export function ClauseHighlight({ text, span, clause }: ClauseHighlightProps) {
  const { before, mark, after } = splitClause(text, span, clause);
  return (
    <div className="legal-body break-words whitespace-pre-wrap text-foreground">
      {before}
      {mark !== null ? (
        <span data-cited-clause className="my-2 block rounded-md border-l-3 border-highlight-rule bg-highlight px-3 py-3">
          <span className="sr-only">{SOURCE_VIEWER.leadIn}</span>
          {mark}
        </span>
      ) : null}
      {after}
    </div>
  );
}
