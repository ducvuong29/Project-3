"use client";

import { useEffect, useRef, type ComponentProps } from "react";

import { Button } from "@/components/ui/button";

type ConfirmDialogProps = {
  open: boolean;
  title: string;
  body: string;
  cancelLabel: string;
  confirmLabel: string;
  confirmVariant?: ComponentProps<typeof Button>["variant"];
  onCancel: () => void;
  onConfirm: () => void;
};

// Native <dialog> gives the focus trap and the top layer; showModal/close are
// guarded because jsdom does not implement them.
export function ConfirmDialog({
  open,
  title,
  body,
  cancelLabel,
  confirmLabel,
  confirmVariant,
  onCancel,
  onConfirm,
}: ConfirmDialogProps) {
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
      aria-labelledby="confirm-title"
      aria-describedby="confirm-body"
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded-2xl border border-border-strong bg-surface p-6 text-foreground shadow-overlay backdrop:bg-scrim"
      onCancel={(event) => {
        event.preventDefault();
        onCancel();
      }}
      onClick={(event) => {
        // The dialog element also receives clicks on its own padding; only a
        // click outside its bounding box is a backdrop click.
        const rect = event.currentTarget.getBoundingClientRect();
        const outside =
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom;
        if (outside) onCancel();
      }}
    >
      <h2 id="confirm-title" className="text-title">
        {title}
      </h2>
      <p id="confirm-body" className="mt-2 text-body-sm text-muted-foreground">
        {body}
      </p>
      <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button
          type="button"
          variant="outline"
          className="min-h-touch-target"
          data-autofocus
          onClick={onCancel}
        >
          {cancelLabel}
        </Button>
        <Button
          type="button"
          variant={confirmVariant}
          className="min-h-touch-target"
          onClick={onConfirm}
        >
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  );
}
