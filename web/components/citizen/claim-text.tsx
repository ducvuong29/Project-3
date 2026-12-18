import { CitationChip } from "@/components/citizen/citation-chip";
import type { Citation } from "@/lib/api-types";
import type { DisplayClaim } from "@/lib/citizen/answer";
import { isExpiredToday } from "@/lib/citizen/source";
import type { SourceMode } from "@/lib/citizen/use-media";

export type SourceBinding = {
  mode: SourceMode | null;
  selectedKey: string | null;
  onOpenSource: (citation: Citation, key: string, trigger: HTMLElement) => void;
};

export function ClaimText({
  claim,
  source,
  turnId,
}: {
  claim: DisplayClaim;
  source: SourceBinding;
  turnId: number;
}) {
  const now = new Date();
  const citations = claim.citations.map((citation, index) => {
    // claim ids restart per answer, so the turn id scopes the key.
    const key = `${turnId}:${claim.claim_id}:${index}`;
    // A chip without a chunk_id cannot open a source: plain text, logged.
    if (!citation.chunk_id) {
      console.error("claim contract: citation has no chunk_id", {
        claim_id: claim.claim_id,
      });
      return <span key={`plain-${index}`}>{citation.display}</span>;
    }
    return (
      <CitationChip
        key={`${citation.chunk_id}-${index}`}
        citation={citation}
        selected={source.selectedKey === key}
        mode={source.mode}
        expired={isExpiredToday(citation.expiry_date, now)}
        onOpen={(trigger) => source.onOpenSource(citation, key, trigger)}
      />
    );
  });
  return (
    <p className="max-w-reading text-reading break-words whitespace-pre-wrap text-foreground">
      {claim.text}
      {/* One wrapping row per claim: 8px gaps, no per-chip margins, each chip
          stays a single unit (whitespace-nowrap on the chip). */}
      {citations.length > 0 ? (
        <span className="mt-2 flex flex-wrap items-center gap-2">
          {citations}
        </span>
      ) : null}
    </p>
  );
}
