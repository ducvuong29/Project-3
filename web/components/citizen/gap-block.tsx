import { SearchX } from "lucide-react";

import { ANSWER_CARD } from "@/lib/strings";

type GapBlockProps = {
  showHeading: boolean;
  gaps: string[];
  suggestions: string[];
};

// Neutral, dashed, never red and never collapsible. Backend text verbatim.
export function GapBlock({ showHeading, gaps, suggestions }: GapBlockProps) {
  if (gaps.length === 0 && suggestions.length === 0) return null;
  return (
    <div className="flex gap-3 rounded-lg border-[1.5px] border-dashed border-gap-border bg-surface-muted p-4">
      <SearchX
        aria-hidden="true"
        focusable="false"
        className="mt-0.5 size-[18px] shrink-0 text-refuse"
      />
      <div className="min-w-0 flex-1">
        {showHeading ? (
          <h3 className="text-title-xs text-refuse">{ANSWER_CARD.gapHeading}</h3>
        ) : null}
        <div
          className={`flex flex-col gap-2 text-body-sm break-words whitespace-pre-wrap text-foreground ${showHeading ? "mt-1" : ""}`}
        >
          {gaps.map((text, index) => (
            <p key={`g-${index}`}>{text}</p>
          ))}
          {suggestions.map((text, index) => (
            <p key={`s-${index}`}>{text}</p>
          ))}
        </div>
      </div>
    </div>
  );
}
