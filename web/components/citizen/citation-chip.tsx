import { Check } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Citation } from "@/lib/api-types";
import { chipAccessibleName } from "@/lib/citizen/source";
import type { SourceMode } from "@/lib/citizen/use-media";
import { SOURCE_VIEWER } from "@/lib/strings";

type CitationChipProps = {
  citation: Citation;
  selected: boolean;
  // null while the breakpoint is unknown (SSR): a plain button.
  mode: SourceMode | null;
  expired: boolean;
  onOpen: (trigger: HTMLElement) => void;
};

// The visible text is the backend's short form; the accessible name is the
// full citation (plus the expired badge) ending with the open action.
export function CitationChip({
  citation,
  selected,
  mode,
  expired,
  onOpen,
}: CitationChipProps) {
  const pressed = mode === "column" && selected;
  return (
    <Button
      type="button"
      variant="citation"
      size="xs"
      aria-label={chipAccessibleName(citation, expired)}
      aria-pressed={mode === "column" ? pressed : undefined}
      aria-haspopup={mode === "dialog" ? "dialog" : undefined}
      aria-controls={mode === "dialog" ? "source-dialog" : undefined}
      onClick={(event) => onOpen(event.currentTarget)}
      className="h-auto min-h-7 min-w-6 max-w-full flex-wrap rounded-sm whitespace-normal px-2 text-left break-words pointer-coarse:min-h-touch-target pointer-coarse:min-w-touch-target"
    >
      {pressed ? <Check aria-hidden="true" className="size-3" /> : null}
      <span>{citation.display}</span>
      {expired ? (
        <span className="font-normal text-muted-foreground">
          {SOURCE_VIEWER.effective.expired}
        </span>
      ) : null}
    </Button>
  );
}
