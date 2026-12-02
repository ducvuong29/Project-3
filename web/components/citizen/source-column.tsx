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
  // Bumps on every chip click so re-selecting the same chip scrolls to top.
  selection?: number;
  onClose: () => void;
}) {
  return (
    <aside
      aria-label={SOURCE_VIEWER.regionLabel}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
      className="min-[1280px]:flex"
    >
      <div className="sticky top-0 flex h-full max-h-[calc(100svh-var(--header-h))] min-h-0 w-full flex-col py-6">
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
