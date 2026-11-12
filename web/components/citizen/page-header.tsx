"use client";

import { useState } from "react";

import { AvatarMenu } from "@/components/citizen/avatar-menu";
import { DomainFilter } from "@/components/citizen/domain-filter";
import { LegendDialog } from "@/components/citizen/legend-dialog";
import type { DomainsState } from "@/lib/citizen/domains";
import {
  CITIZEN_HEADER,
  formatDataDate,
} from "@/lib/strings";

type PageHeaderProps = {
  signedIn: boolean;
  domains: DomainsState;
  domain: string | null;
  onDomainChange: (value: string | null) => void;
};

export function PageHeader({
  signedIn,
  domains,
  domain,
  onDomainChange,
}: PageHeaderProps) {
  const [legendOpen, setLegendOpen] = useState(false);
  const date =
    domains.status === "ready" && domains.corpusAsOf
      ? formatDataDate(domains.corpusAsOf)
      : "";

  return (
    <header className="border-b border-border bg-surface px-4 py-4 md:px-6">
      <div className="mx-auto w-full max-w-content">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <p className="order-1 text-title-lg text-foreground">
            {CITIZEN_HEADER.brand}
          </p>
          <p className="order-2 text-caption text-muted-foreground max-compact-header-max:hidden">
            {CITIZEN_HEADER.tagline}
          </p>
          {date ? (
            <p className="order-3 ml-auto text-caption text-muted-foreground max-compact-header-max:order-4 max-compact-header-max:ml-0 max-compact-header-max:w-full">
              {CITIZEN_HEADER.dataDate(date)}
            </p>
          ) : null}
          <div className="order-4 flex items-center gap-1 max-compact-header-max:order-2 max-compact-header-max:ml-auto">
            <button
              type="button"
              aria-label={CITIZEN_HEADER.helpLabel}
              aria-haspopup="dialog"
              className="flex size-11 min-h-touch-target min-w-touch-target items-center justify-center rounded-full border border-border-strong bg-surface text-title-sm text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
              onClick={() => setLegendOpen(true)}
            >
              {CITIZEN_HEADER.helpGlyph}
            </button>
            {signedIn ? <AvatarMenu /> : null}
          </div>
        </div>
        <DomainFilter
          domains={domains}
          selected={domain}
          onChange={onDomainChange}
        />
      </div>
      <LegendDialog open={legendOpen} onClose={() => setLegendOpen(false)} />
    </header>
  );
}
