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
    <button
      type="button"
      aria-label={chipAccessibleName(citation, expired)}
      aria-pressed={mode === "column" ? pressed : undefined}
      aria-haspopup={mode === "dialog" ? "dialog" : undefined}
      onClick={(event) => onOpen(event.currentTarget)}
      className={`m-1 inline-flex min-h-7 min-w-6 cursor-pointer flex-wrap items-center gap-x-1.5 rounded-sm border px-2 text-left text-caption-strong break-words text-primary outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 ${
        pressed
          ? "border-[1.5px] border-primary bg-primary-tint-strong font-bold"
          : "border-border-strong bg-primary-tint"
      }`}
    >
      <span>{citation.display}</span>
      {expired ? (
        <span className="text-muted-foreground">
          {SOURCE_VIEWER.effective.expired}
        </span>
      ) : null}
    </button>
  );
}
