"use client";

import { Check, ChevronDown } from "lucide-react";
import { DropdownMenu } from "radix-ui";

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

const ITEM_CLASS =
  "flex min-h-touch-target cursor-pointer items-center gap-2 rounded-sm px-2 text-body-sm text-foreground outline-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground";

// One control in the composer footer ("<label> · <current domain>"). It opens a Radix
// radio menu (arrows, Home/End, type-ahead, Enter, Esc; focus returns to the
// trigger). The selected row carries a check icon, never color alone.
export function DomainFilter({ domains, selected, onChange }: DomainFilterProps) {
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

  const current =
    domains.domains.find((option) => option.value === selected)?.label ??
    CITIZEN_DOMAINS.all;

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <Button
          type="button"
          variant="ghost"
          className="group/filter min-h-touch-target max-w-full gap-1 px-3 text-body-sm text-muted-foreground data-[state=open]:bg-accent data-[state=open]:text-accent-foreground"
        >
          <span className="truncate">{CITIZEN_DOMAINS.trigger(current)}</span>
          <ChevronDown
            aria-hidden="true"
            className="size-4 shrink-0 transition-transform duration-fast group-data-[state=open]/filter:rotate-180 motion-reduce:transition-none"
          />
        </Button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="start"
          side="top"
          sideOffset={8}
          collisionPadding={8}
          className="z-50 max-h-(--radix-dropdown-menu-content-available-height) min-w-56 animate-dialog-in overflow-y-auto rounded-md border border-border bg-surface p-1 shadow-overlay"
        >
          <DropdownMenu.RadioGroup
            value={selected ?? ALL}
            onValueChange={(value) => onChange(value === ALL ? null : value)}
          >
            {[
              { value: ALL, label: CITIZEN_DOMAINS.all },
              ...domains.domains,
            ].map((option) => (
              <DropdownMenu.RadioItem
                key={option.value}
                value={option.value}
                className={ITEM_CLASS}
              >
                <span className="flex-1">{option.label}</span>
                <DropdownMenu.ItemIndicator>
                  <Check aria-hidden="true" className="size-4 text-primary" />
                </DropdownMenu.ItemIndicator>
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
