import { SourceViewer } from "@/components/citizen/source-viewer";
import type { Citation } from "@/lib/api-types";
import { SOURCE_VIEWER } from "@/lib/strings";

// Persistent right column (>= 1280px): sticky, with its own height.
export function SourceColumn({
  citation,
  selection,
}: {
  citation: Citation | null;
  // Bumps on every chip click so re-selecting the same chip scrolls to top.
  selection?: number;
}) {
  return (
    <aside
      aria-label={SOURCE_VIEWER.regionLabel}
      className="sticky top-0 flex h-svh min-h-0 flex-col self-start py-6"
    >
      {citation ? (
        <SourceViewer
          citation={citation}
          selection={selection}
          variant="column"
          headingId="source-column-heading"
        />
      ) : (
        <p className="rounded-2xl border border-dashed border-divider p-6 text-body-sm text-muted-foreground">
          {SOURCE_VIEWER.empty}
        </p>
      )}
    </aside>
  );
}
