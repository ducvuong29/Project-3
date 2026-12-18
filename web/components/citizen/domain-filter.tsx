"use client";

import { Check } from "lucide-react";
import type { KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { DomainsState } from "@/lib/citizen/domains";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";

type DomainFilterProps = {
  domains: DomainsState;
  selected: string | null;
  onChange: (value: string | null) => void;
};

// Selected is never color-only: aria-pressed styles the chip and a check icon
// joins the label.
function FilterChip({
  pressed,
  label,
  onClick,
}: {
  pressed: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <Button
      type="button"
      variant="chip"
      aria-pressed={pressed}
      className="min-h-touch-target rounded-full border-transparent bg-surface px-3 text-caption aria-pressed:border-transparent aria-pressed:bg-primary-tint"
      onClick={onClick}
    >
      {pressed ? <Check aria-hidden="true" className="size-4" /> : null}
      {label}
    </Button>
  );
}

export function DomainFilter({
  domains,
  selected,
  onChange,
}: DomainFilterProps) {
  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const handled = [
      "ArrowRight",
      "ArrowLeft",
      "ArrowDown",
      "ArrowUp",
      "Home",
      "End",
    ];
    if (!handled.includes(event.key)) return;
    const buttons = Array.from(
      event.currentTarget.querySelectorAll<HTMLButtonElement>("button"),
    );
    if (buttons.length === 0) return;
    if (event.key === "Home") {
      event.preventDefault();
      buttons[0]?.focus();
      return;
    }
    if (event.key === "End") {
      event.preventDefault();
      buttons[buttons.length - 1]?.focus();
      return;
    }
    const forward = event.key === "ArrowRight" || event.key === "ArrowDown";
    const current = buttons.indexOf(
      document.activeElement as HTMLButtonElement,
    );
    const next =
      (current + (forward ? 1 : -1) + buttons.length) % buttons.length;
    event.preventDefault();
    buttons[next]?.focus();
  }

  // A compact row above the composer input: the filter scopes the next
  // question. Mobile scrolls sideways; from md the chips wrap.
  return (
    <div className="flex items-baseline gap-2">
      <p className="shrink-0 text-caption text-muted-foreground max-md:sr-only">
        {CITIZEN_DOMAINS.overline}
      </p>
      {domains.status === "error" ? (
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-body-sm text-muted-foreground">
            {CITIZEN_HEADER.domainsError}
          </p>
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target"
            onClick={domains.retry}
          >
            {CITIZEN_HEADER.retry}
          </Button>
        </div>
      ) : domains.status === "ready" ? (
        <div
          role="group"
          aria-label={CITIZEN_DOMAINS.groupLabel}
          className="flex min-w-0 flex-1 gap-1 overflow-x-auto px-1 py-1 [scrollbar-width:thin] md:mx-0 md:flex-wrap md:overflow-visible md:px-0 md:py-0"
          onKeyDown={handleKeyDown}
        >
          <FilterChip
            pressed={selected === null}
            label={CITIZEN_DOMAINS.all}
            onClick={() => onChange(null)}
          />
          {domains.domains.map((option) => (
            <FilterChip
              key={option.value}
              pressed={selected === option.value}
              label={option.label}
              onClick={() => onChange(option.value)}
            />
          ))}
        </div>
      ) : (
        <Skeleton className="h-11 w-24" />
      )}
    </div>
  );
}
