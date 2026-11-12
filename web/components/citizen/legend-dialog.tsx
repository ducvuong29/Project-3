"use client";

import { useEffect, useRef } from "react";

import { LegendRows } from "@/components/citizen/trust-legend";
import { Button } from "@/components/ui/button";
import { TRUST_LEGEND } from "@/lib/strings";

type LegendDialogProps = {
  open: boolean;
  onClose: () => void;
};

// Static legend only (Story 3.11 owns the full help dialog). Native <dialog>
// gives the focus trap and top layer; showModal/close are guarded for jsdom.
export function LegendDialog({ open, onClose }: LegendDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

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
    } else {
      try {
        if (dialog.open) dialog.close();
      } catch {
        dialog.removeAttribute("open");
      }
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-modal="true"
      aria-labelledby="legend-dialog-title"
      className="w-[min(28rem,calc(100vw-2rem))] rounded-xl border border-border-strong bg-surface p-6 text-foreground shadow-overlay backdrop:bg-scrim"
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
      <h2 id="legend-dialog-title" className="text-title-md">
        {TRUST_LEGEND.heading}
      </h2>
      <div className="mt-3">
        <LegendRows />
      </div>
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
