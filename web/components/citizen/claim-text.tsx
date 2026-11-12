import { CitationChip } from "@/components/citizen/citation-chip";
import type { AskEventClaim } from "@/lib/api-types";

export function ClaimText({ claim }: { claim: AskEventClaim }) {
  return (
    <p className="text-body break-words whitespace-pre-wrap text-foreground">
      {claim.text}
      {claim.citations.map((citation, index) => (
        <span key={`${citation.chunk_id}-${index}`}>
          {" "}
          <CitationChip citation={citation} />
        </span>
      ))}
    </p>
  );
}
