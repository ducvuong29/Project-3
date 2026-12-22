"use client";

import { useEffect, useRef } from "react";

import { LegendRows } from "@/components/citizen/trust-legend";
import { Button } from "@/components/ui/button";
import { useOverlayBack } from "@/lib/citizen/use-overlay-back";
import { ANSWER_CARD, CITIZEN_COMPOSER, TRUST_LEGEND } from "@/lib/strings";

type LegendDialogProps = {
  open: boolean;
  onClose: () => void;
  // The control that opened the dialog; focus returns here on close.
  returnFocusTo?: HTMLElement | null;
};

// Shared label-help dialog: legend rows plus the FR-22 sentence. Native <dialog>
// gives the focus trap and top layer; showModal/close are guarded for jsdom.
export function LegendDialog({
  open,
  onClose,
  returnFocusTo,
}: LegendDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const wasOpen = useRef(false);
  useOverlayBack(open, onClose);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open) {
      try {
        dialog.showModal();
      } catch {
        dialog.setAttribute("open", "");
      }
      dialog.querySelector<HTMLButtonElement>("[data-autofocus]")?.focus();
      wasOpen.current = true;
    } else {
      try {
        if (dialog.open) dialog.close();
      } catch {
        dialog.removeAttribute("open");
      }
      if (wasOpen.current) {
        wasOpen.current = false;
        returnFocusTo?.focus();
      }
    }
  }, [open, returnFocusTo]);

  return (
    <dialog
      ref={ref}
      aria-modal="true"
      aria-labelledby="legend-dialog-title"
      // Preflight zeroes the UA's `margin: auto`; m-auto restores centring.
      className="m-auto w-[min(32rem,calc(100vw-2rem))] max-h-[calc(100dvh-2rem)] overflow-hidden rounded-2xl border border-border bg-surface p-0 text-foreground shadow-overlay backdrop:bg-scrim open:animate-dialog-in"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        const rect = event.currentTarget.getBoundingClientRect();
        const outside =
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom;
        if (outside) onClose();
      }}
    >
      <div className="flex max-h-[calc(100dvh-2rem)] flex-col">
        <div className="border-b border-border px-6 py-4">
          <h2 id="legend-dialog-title" className="text-title">
            {TRUST_LEGEND.heading}
          </h2>
        </div>
        <div className="flex min-h-0 flex-col gap-4 overflow-y-auto px-6 py-5">
          <div className="rounded-xl bg-surface-muted p-4">
            <LegendRows />
          </div>
          <p className="text-body-sm">{TRUST_LEGEND.meaning}</p>
          <details className="text-body-sm text-muted-foreground">
            <summary className="min-h-touch-target cursor-pointer py-2 font-medium text-foreground">
              {TRUST_LEGEND.moreHeading}
            </summary>
            <ul className="list-disc pl-4">
              {ANSWER_CARD.reminders.map((reminder) => (
                <li key={reminder}>{reminder}</li>
              ))}
            </ul>
          </details>
          <div>
            <h3 className="text-label text-foreground">
              {TRUST_LEGEND.dataHeading}
            </h3>
            <p className="mt-1 text-body-sm text-muted-foreground">
              {CITIZEN_COMPOSER.dataNotice}
            </p>
          </div>
        </div>
        <div className="flex justify-end border-t border-border px-6 py-4">
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target"
            data-autofocus
            onClick={onClose}
          >
            {TRUST_LEGEND.close}
          </Button>
        </div>
      </div>
    </dialog>
  );
}
