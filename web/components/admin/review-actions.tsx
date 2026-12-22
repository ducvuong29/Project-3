"use client";

import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { DomainOption } from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

const SELECT_CLASS =
  "h-field min-h-touch-target w-full min-w-0 rounded-control border border-border-strong bg-surface px-3 text-body outline-none hover:border-foreground focus-visible:border-primary";

// Approve (with an optional domain override) and reject (with an optional
// reason); shared by the bulk bar and the detail panel.
export function ReviewActions({
  domains,
  disabled,
  allowReject = true,
  onApprove,
  onReject,
}: {
  domains: DomainOption[];
  disabled: boolean;
  // Only pending candidates can be rejected; failed ones can only be re-approved.
  allowReject?: boolean;
  onApprove: (domain: string | null) => void;
  onReject: (reason: string | null) => void;
}) {
  const uid = useId();
  const [domain, setDomain] = useState("");
  const [reason, setReason] = useState("");
  return (
    <div className={allowReject ? "grid gap-3 sm:grid-cols-2" : "grid gap-3"}>
      <div className="flex min-w-0 flex-col gap-2">
        <label htmlFor={`${uid}-domain`} className="text-label font-semibold">
          {ADMIN_REVIEW.bulk.domainLabel}
        </label>
        <select
          id={`${uid}-domain`}
          value={domain}
          onChange={(event) => setDomain(event.target.value)}
          className={SELECT_CLASS}
        >
          <option value="">{ADMIN_REVIEW.bulk.domainKeep}</option>
          {domains.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Button
          type="button"
          disabled={disabled}
          className="min-h-touch-target"
          onClick={() => onApprove(domain || null)}
        >
          {ADMIN_REVIEW.bulk.approve}
        </Button>
      </div>
      {allowReject ? (
      <div className="flex min-w-0 flex-col gap-2">
        <label htmlFor={`${uid}-reason`} className="text-label font-semibold">
          {ADMIN_REVIEW.bulk.reasonLabel}
        </label>
        <Input
          id={`${uid}-reason`}
          value={reason}
          maxLength={500}
          onChange={(event) => setReason(event.target.value)}
        />
        <Button
          type="button"
          variant="outline"
          disabled={disabled}
          className="min-h-touch-target"
          onClick={() => onReject(reason.trim() || null)}
        >
          {ADMIN_REVIEW.bulk.reject}
        </Button>
      </div>
      ) : null}
    </div>
  );
}
