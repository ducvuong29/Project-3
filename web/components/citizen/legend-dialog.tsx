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
      className="w-[min(28rem,calc(100vw-2rem))] rounded-2xl border border-border bg-surface p-6 text-foreground shadow-overlay backdrop:bg-scrim"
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
      <h2 id="legend-dialog-title" className="text-title">
        {TRUST_LEGEND.heading}
      </h2>
      <div className="mt-3">
        <LegendRows />
      </div>
      <p className="mt-3 text-body-sm">{TRUST_LEGEND.meaning}</p>
      <details className="mt-3 text-body-sm text-muted-foreground">
        <summary className="min-h-touch-target cursor-pointer py-2 font-medium text-foreground">
          {TRUST_LEGEND.moreHeading}
        </summary>
        <ul className="list-disc pl-4">
          {ANSWER_CARD.reminders.map((reminder) => (
            <li key={reminder}>{reminder}</li>
          ))}
        </ul>
      </details>
      <h3 className="mt-3 text-label text-foreground">
        {TRUST_LEGEND.dataHeading}
      </h3>
      <p className="mt-1 text-body-sm text-muted-foreground">
        {CITIZEN_COMPOSER.dataNotice}
      </p>
      <div className="mt-5 flex justify-end">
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
    </dialog>
  );
}
