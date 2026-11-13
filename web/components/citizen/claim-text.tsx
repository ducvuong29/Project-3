import { CitationChip } from "@/components/citizen/citation-chip";
import type { AskEventClaim, Citation } from "@/lib/api-types";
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
  claim: AskEventClaim;
  source: SourceBinding;
  turnId: number;
}) {
  const now = new Date();
  return (
    <p className="text-body break-words whitespace-pre-wrap text-foreground">
      {claim.text}
      {claim.citations.map((citation, index) => {
        // claim ids restart per answer, so the turn id scopes the key.
        const key = `${turnId}:${claim.claim_id}:${index}`;
        return (
          <span key={`${citation.chunk_id}-${index}`}>
            {" "}
            <CitationChip
              citation={citation}
              selected={source.selectedKey === key}
              mode={source.mode}
              expired={isExpiredToday(citation.expiry_date, now)}
              onOpen={(trigger) => source.onOpenSource(citation, key, trigger)}
            />
          </span>
        );
      })}
    </p>
  );
}
