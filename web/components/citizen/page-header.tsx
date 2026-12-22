"use client";

import { Menu } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";

import { AvatarMenu } from "@/components/citizen/avatar-menu";
import { BrandMark } from "@/components/ui/brand-mark";
import { Button } from "@/components/ui/button";
import { ROUTES } from "@/lib/auth/strings";
import type { DomainsState } from "@/lib/citizen/domains";
import {
  CITIZEN_HEADER,
  CITIZEN_HISTORY,
  formatDataDate,
} from "@/lib/strings";

type PageHeaderProps = {
  signedIn: boolean;
  viewer?: { initial: string; isStaff: boolean } | null;
  domains: DomainsState;
  onHelp: (trigger: HTMLElement) => void;
  // Opens the history drawer (signed in, below 1024px).
  onOpenHistory: (trigger: HTMLElement) => void;
  // The open conversation's h1; replaces the brand in the bar while present.
  heading?: ReactNode;
};

// Brand and tagline: inline in the header, stacked at the top of the rail.
export function Brand({
  className,
  tagline = false,
}: {
  className: string;
  // Only the signed-in rail carries the tagline; the header stays quiet.
  tagline?: boolean;
}) {
  return (
    <div className={className}>
      <p className="inline-flex items-center gap-2 text-title tracking-tight text-foreground"><BrandMark className="size-6" />{CITIZEN_HEADER.brand}</p>
      {tagline ? (
        <p className="text-caption text-subtle-foreground max-compact-header-max:hidden">
          {CITIZEN_HEADER.tagline}
        </p>
      ) : null}
    </div>
  );
}

// A slim bar. The header frame matches the page body's (citizen-home.tsx): same
// max width and gutters, so the bar and the first column share one left edge.
// Signed in at >= 1024px the brand lives in the rail, so the bar keeps only the
// data date, help and the account menu.
export function PageHeader({
  signedIn,
  viewer = null,
  domains,
  onHelp,
  onOpenHistory,
  heading,
}: PageHeaderProps) {
  const headerRef = useRef<HTMLElement>(null);
  // Publish the measured height as --header-h for the sticky side columns.
  useEffect(() => {
    const node = headerRef.current;
    if (!node || typeof ResizeObserver === "undefined") return;
    const publish = () =>
      document.documentElement.style.setProperty(
        "--header-h",
        `${node.offsetHeight}px`,
      );
    publish();
    const observer = new ResizeObserver(publish);
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  const date =
    domains.status === "ready" && domains.corpusAsOf
      ? formatDataDate(domains.corpusAsOf)
      : "";

  return (
    <header
      ref={headerRef}
      className="border-b border-border bg-surface py-2 md:py-3"
    >
      <div
        className={`mx-auto w-full px-4 md:px-6 ${
          heading
            ? "max-w-none"
            : signedIn
              ? "max-w-reading min-[1024px]:max-w-content"
              : "max-w-reading"
        }`}
      >
        <div className="flex items-center gap-x-4">
          {signedIn ? (
            <Button
              type="button"
              variant="outline"
              size="icon"
              aria-label={CITIZEN_HISTORY.openRail}
              aria-haspopup="dialog"
              className="min-[1024px]:hidden"
              onClick={(event) => onOpenHistory(event.currentTarget)}
            >
              <Menu aria-hidden="true" className="size-5" />
            </Button>
          ) : null}
          <div className="min-w-0 flex-1 md:flex md:items-center md:gap-x-4">
            <Brand
              className={
                heading
                  ? "hidden"
                  : `flex flex-wrap items-baseline gap-x-4 ${
                      signedIn ? "min-[1024px]:hidden" : ""
                    }`
              }
            />
            {heading}
            {date ? (
              <p className="shrink-0 text-caption text-muted-foreground md:ml-auto">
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
            {signedIn ? (
              <AvatarMenu initial={viewer?.initial ?? "?"} isStaff={viewer?.isStaff ?? false} />
            ) : (
              <Button asChild variant="secondary" className="min-h-touch-target px-4">
                <Link href={ROUTES.login}>{CITIZEN_HEADER.signIn}</Link>
              </Button>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
