"use client";

import type { ReactNode, RefObject } from "react";

import { ConfirmDialog as SharedConfirmDialog } from "@/components/ui/confirm-dialog";

type ConfirmDialogProps = {
  open: boolean;
  title: string;
  body: string;
  // Optional quoted item (the document title), clamped to 2 lines.
  preview?: string;
  extra?: ReactNode;
  cancelLabel: string;
  confirmLabel: string;
  confirmVariant?: "destructive" | "default";
  pending?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
  // Focus target when the dialog closes; the row's delete trigger is removed
  // after a successful delete, so callers may point at another stable node.
  returnFocus?: RefObject<HTMLElement | null>;
};

// Admin adapter over the one shared destructive confirmation. The path stays
// so the component inventory and the upload/documents call sites stay stable.
export function ConfirmDialog({
  open,
  title,
  body,
  preview,
  extra,
  cancelLabel,
  confirmLabel,
  confirmVariant,
  pending = false,
  onCancel,
  onConfirm,
  returnFocus,
}: ConfirmDialogProps) {
  return (
    <SharedConfirmDialog
      open={open}
      onOpenChange={(next) => {
        if (!next) onCancel();
      }}
      title={title}
      body={body}
      preview={preview}
      extra={extra}
      cancelLabel={cancelLabel}
      actionLabel={confirmLabel}
      confirmVariant={confirmVariant}
      pending={pending}
      onConfirm={onConfirm}
      returnFocus={returnFocus}
    />
  );
}
