"use client";

import { AvatarMenu } from "@/components/citizen/avatar-menu";
import { DomainFilter } from "@/components/citizen/domain-filter";
import { Button } from "@/components/ui/button";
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
  onHelp: (trigger: HTMLElement) => void;
};

// The header frame matches the page body's (citizen-home.tsx): same max width
// and gutters, so the brand and the first column share one left edge.
export function PageHeader({
  signedIn,
  domains,
  domain,
  onDomainChange,
  onHelp,
}: PageHeaderProps) {
  const date =
    domains.status === "ready" && domains.corpusAsOf
      ? formatDataDate(domains.corpusAsOf)
      : "";

  return (
    <header className="border-b border-border bg-surface py-2 md:py-4">
      <div className="mx-auto w-full max-w-reading px-4 md:px-6 min-[1280px]:max-w-content">
        <div className="flex items-center gap-x-4">
          <div className="min-w-0 flex-1 md:flex md:items-baseline md:gap-x-4">
            <div className="flex flex-wrap items-baseline gap-x-4">
              <p className="text-title text-foreground">
                {CITIZEN_HEADER.brand}
              </p>
              <p className="text-caption text-subtle-foreground max-compact-header-max:hidden">
                {CITIZEN_HEADER.tagline}
              </p>
            </div>
            {date ? (
              <p className="text-caption text-muted-foreground md:ml-auto">
                {CITIZEN_HEADER.dataDate(date)}
              </p>
            ) : null}
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <Button
              type="button"
              variant="outline"
              size="icon"
              aria-label={CITIZEN_HEADER.helpLabel}
              aria-haspopup="dialog"
              className="min-h-touch-target min-w-touch-target text-body font-semibold"
              onClick={(event) => onHelp(event.currentTarget)}
            >
              {CITIZEN_HEADER.helpGlyph}
            </Button>
            {signedIn ? <AvatarMenu /> : null}
          </div>
        </div>
        <DomainFilter
          domains={domains}
          selected={domain}
          onChange={onDomainChange}
        />
      </div>
    </header>
  );
}
