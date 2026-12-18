"use client";

import { Dialog } from "radix-ui";
import type { ComponentProps } from "react";

import { HistoryNav } from "@/components/citizen/history-nav";
import { Button } from "@/components/ui/button";
import { CITIZEN_HISTORY } from "@/lib/strings";

type HistoryDrawerProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  // Returns true when the owner moved focus after a selection or "new"; false
  // keeps Radix's return to the menu button (dismissed without a selection).
  onCloseFocus: () => boolean;
  // The ☰ button. Radix has no Trigger here, so it cannot return focus itself.
  returnFocusTo: HTMLElement | null;
  nav: Omit<ComponentProps<typeof HistoryNav>, "onNavigate" | "showHeading">;
  // An answer is streaming: the list inside is switched off.
  busy?: boolean;
};

// Below 1024px the history is a left drawer: scrim, focus trap, Esc, 44px close.
export function HistoryDrawer({
  open,
  onOpenChange,
  onCloseFocus,
  returnFocusTo,
  nav,
  busy,
}: HistoryDrawerProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-scrim" />
        <Dialog.Content
          aria-describedby={undefined}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (!onCloseFocus()) returnFocusTo?.focus();
          }}
          className="fixed inset-y-0 left-0 z-50 flex w-[min(20rem,calc(100vw-3rem))] flex-col gap-3 border-r border-border bg-surface p-4 shadow-overlay"
        >
          <div className="flex items-center justify-between gap-2">
            <Dialog.Title className="text-title">
              {CITIZEN_HISTORY.railLabel}
            </Dialog.Title>
            <Dialog.Close asChild>
              <Button
                type="button"
                variant="outline"
                className="min-h-touch-target min-w-touch-target"
              >
                {CITIZEN_HISTORY.close}
              </Button>
            </Dialog.Close>
          </div>
          <HistoryNav
            {...nav}
            busy={busy ?? nav.busy}
            showHeading={false}
            onNavigate={() => onOpenChange(false)}
          />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
