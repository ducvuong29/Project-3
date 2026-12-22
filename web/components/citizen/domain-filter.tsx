"use client";

import { ChevronDown } from "lucide-react";
import { useId, useRef, useState, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { DomainsState } from "@/lib/citizen/domains";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";

type DomainFilterProps = {
  domains: DomainsState;
  selected: string | null;
  onChange: (value: string | null) => void;
};

const ALL = "__all__";

// One control in the composer footer ("<label> · <current domain>"). Opening it
// expands the choices inline, inside the composer, as a row of toggle chips
// (no popup). Choosing one applies it and collapses the row; Esc collapses it.
// The selected chip is also marked aria-pressed, never color alone.
export function DomainFilter({
  domains,
  selected,
  onChange,
}: DomainFilterProps) {
  const [open, setOpen] = useState(false);
  const listId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);

  if (domains.status === "error") {
    return (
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
    );
  }
  if (domains.status !== "ready") return <Skeleton className="h-11 w-36" />;

  const options = [
    { value: ALL, label: CITIZEN_DOMAINS.all },
    ...domains.domains,
  ];
  const current =
    domains.domains.find((option) => option.value === selected)?.label ??
    CITIZEN_DOMAINS.all;

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape" && open) {
      event.stopPropagation();
      setOpen(false);
      triggerRef.current?.focus();
    }
  }

  return (
    <div
      className="flex flex-wrap items-center gap-1"
      onKeyDown={handleKeyDown}
    >
      <Button
        ref={triggerRef}
        type="button"
        variant="ghost"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        data-state={open ? "open" : "closed"}
        className="group/filter min-h-touch-target max-w-full gap-1 px-3 text-body-sm text-muted-foreground data-[state=open]:bg-accent data-[state=open]:text-accent-foreground"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="truncate">{CITIZEN_DOMAINS.trigger(current)}</span>
        <ChevronDown
          aria-hidden="true"
          className="size-4 shrink-0 transition-transform duration-fast group-data-[state=open]/filter:rotate-180 motion-reduce:transition-none"
        />
      </Button>
      {open ? (
        <div
          id={listId}
          role="group"
          aria-label={CITIZEN_DOMAINS.groupLabel}
          className="flex flex-wrap items-center gap-1"
        >
          {options.map((option) => {
            const active = (selected ?? ALL) === option.value;
            return (
              <Button
                key={option.value}
                type="button"
                variant="chip"
                size="sm"
                aria-pressed={active}
                className="min-h-touch-target"
                onClick={() => {
                  onChange(option.value === ALL ? null : option.value);
                  setOpen(false);
                  triggerRef.current?.focus();
                }}
              >
                {option.label}
              </Button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
