"use client";

import type { KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";
import type { DomainsState } from "@/lib/citizen/domains";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";

type DomainFilterProps = {
  domains: DomainsState;
  selected: string | null;
  onChange: (value: string | null) => void;
};

function chipClass(pressed: boolean): string {
  return [
    "min-h-touch-target rounded-full border px-4 text-body-sm outline-none",
    "focus-visible:ring-[3px] focus-visible:ring-ring/50",
    pressed
      ? "border-primary bg-primary text-primary-foreground"
      : "border-border-strong bg-surface text-foreground",
  ].join(" ");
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

  return (
    <div className="mt-3">
      <p className="text-overline text-muted-foreground">
        {CITIZEN_DOMAINS.overline}
      </p>
      {domains.status === "error" ? (
        <div className="mt-1 flex flex-wrap items-center gap-2">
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
          className="mt-1 flex flex-wrap gap-2"
          onKeyDown={handleKeyDown}
        >
          <button
            type="button"
            aria-pressed={selected === null}
            className={chipClass(selected === null)}
            onClick={() => onChange(null)}
          >
            {CITIZEN_DOMAINS.all}
          </button>
          {domains.domains.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={selected === option.value}
              className={chipClass(selected === option.value)}
              onClick={() => onChange(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      ) : (
        <div
          aria-hidden="true"
          className="mt-1 h-11 w-24 animate-pulse rounded-full bg-surface-muted"
        />
      )}
    </div>
  );
}
