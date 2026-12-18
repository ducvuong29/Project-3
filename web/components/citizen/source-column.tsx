import { SourceViewer } from "@/components/citizen/source-viewer";
import type { Citation } from "@/lib/api-types";
import { SOURCE_VIEWER } from "@/lib/strings";

// Right column (>= 1280px), rendered only while a citation is open; closing it
// gives the width back to the conversation. Sticky, with its own height.
export function SourceColumn({
  citation,
  selection,
  onClose,
}: {
  citation: Citation;
  // Re-selecting the chip returns the reading pane to its cited passage.
  selection?: number;
  onClose: () => void;
}) {
  return (
    <aside
      aria-label={SOURCE_VIEWER.regionLabel}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
      className="min-w-0 min-[1280px]:flex"
    >
      <div className="sticky top-0 flex h-[calc(100dvh-var(--header-h))] min-h-0 w-full min-w-0 flex-col overflow-x-hidden py-6">
        <SourceViewer
          citation={citation}
          selection={selection}
          variant="column"
          headingId="source-column-heading"
          onClose={onClose}
        />
      </div>
    </aside>
  );
}
