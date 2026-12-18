import { SearchX } from "lucide-react";
import { useId } from "react";

import { ANSWER_CARD } from "@/lib/strings";

type GapBlockProps = {
  showHeading: boolean;
  gaps: string[];
  suggestions: string[];
};

// Neutral, dashed, never red and never collapsible. Backend text verbatim.
// Gaps and suggestions are list items; only fixed chrome strings are ours.
export function GapBlock({ showHeading, gaps, suggestions }: GapBlockProps) {
  const headingId = useId();
  if (gaps.length === 0 && suggestions.length === 0) return null;
  return (
    <section
      aria-labelledby={showHeading ? headingId : undefined}
      className="flex gap-3 rounded-lg border border-dashed border-gap-border bg-surface-muted p-4"
    >
      <SearchX
        aria-hidden="true"
        focusable="false"
        className="mt-1 size-4 shrink-0 text-refuse"
      />
      <div className="min-w-0 flex-1">
        {showHeading ? (
          <h3
            id={headingId}
            className="text-body-sm font-semibold text-refuse"
          >
            {ANSWER_CARD.gapHeading}
          </h3>
        ) : null}
        <ul
          className={`flex list-disc flex-col gap-2 pl-4 text-body-sm break-words whitespace-pre-wrap text-foreground ${showHeading ? "mt-1" : ""}`}
        >
          {gaps.map((text, index) => (
            <li key={`g-${index}`}>{text}</li>
          ))}
          {suggestions.map((text, index) => (
            <li key={`s-${index}`}>{text}</li>
          ))}
        </ul>
      </div>
    </section>
  );
}
