import type { Citation } from "@/lib/api-types";

// Styled text only: the source viewer and the open-source action belong to
// Story 3.12.
export function CitationChip({ citation }: { citation: Citation }) {
  const accessible = citation.display_accessible;
  return (
    <span className="inline-flex min-h-7 items-center rounded-sm border border-border-strong bg-primary-tint px-2 text-caption-strong break-words text-primary">
      {accessible ? (
        <>
          <span aria-hidden="true">{citation.display}</span>
          <span className="sr-only">{accessible}</span>
        </>
      ) : (
        citation.display
      )}
    </span>
  );
}
