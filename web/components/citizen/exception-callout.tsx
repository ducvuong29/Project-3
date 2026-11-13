import { TriangleAlert } from "lucide-react";

import { ClaimText, type SourceBinding } from "@/components/citizen/claim-text";
import type { AskEventClaim } from "@/lib/api-types";
import { ANSWER_CARD } from "@/lib/strings";

export function ExceptionCallout({
  claims,
  source,
  turnId,
}: {
  claims: AskEventClaim[];
  source: SourceBinding;
  turnId: number;
}) {
  return (
    <div className="rounded-lg bg-warn-tint p-4">
      <h3 className="flex items-center gap-2 text-title-xs text-warn">
        <TriangleAlert
          aria-hidden="true"
          focusable="false"
          className="size-[18px] shrink-0"
        />
        {ANSWER_CARD.exceptionHeading}
      </h3>
      <div className="mt-2 flex flex-col gap-2 rounded-md bg-surface p-3">
        {claims.map((claim) => (
          <ClaimText
            key={claim.claim_id}
            claim={claim}
            source={source}
            turnId={turnId}
          />
        ))}
      </div>
    </div>
  );
}
