"use client";

import { Loader2 } from "lucide-react";
import { AlertDialog } from "radix-ui";
import type { ReactNode, RefObject } from "react";

import { buttonVariants } from "@/components/ui/button";
import { ACCOUNT } from "@/lib/strings";

type ConfirmDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  // Must end with the irreversibility sentence.
  body: string;
  actionLabel: string;
  pending: boolean;
  onConfirm: () => void;
  // With a trigger, Radix returns focus to it on close. Without one the
  // caller controls `open` and focus returns to the previously focused element.
  trigger?: ReactNode;
  // Without a trigger, focus returns here on close.
  returnFocus?: RefObject<HTMLElement | null>;
};

// Every destructive action on /account goes through this dialog. Radix
// AlertDialog focuses Cancel first, closes on Esc and restores trigger focus.
export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  body,
  actionLabel,
  pending,
  onConfirm,
  trigger,
  returnFocus,
}: ConfirmDialogProps) {
  return (
    <AlertDialog.Root open={open} onOpenChange={onOpenChange}>
      {trigger ? <AlertDialog.Trigger asChild>{trigger}</AlertDialog.Trigger> : null}
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 z-50 bg-scrim" />
        <AlertDialog.Content
          onCloseAutoFocus={(event) => {
            if (!returnFocus) return;
            event.preventDefault();
            returnFocus.current?.focus();
          }}
          className="fixed top-1/2 left-1/2 z-50 flex w-[calc(100vw-2rem)] max-w-[420px] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-2xl border border-border bg-surface p-6 shadow-overlay">
          <AlertDialog.Title className="text-title">{title}</AlertDialog.Title>
          <AlertDialog.Description className="text-body-sm text-muted-foreground">
            {body}
          </AlertDialog.Description>
          <div className="flex flex-wrap justify-end gap-2">
            <AlertDialog.Cancel
              className={buttonVariants({ variant: "outline", className: "min-h-touch-target" })}
            >
              {ACCOUNT.cancel}
            </AlertDialog.Cancel>
            <AlertDialog.Action
              disabled={pending}
              onClick={(event) => {
                // Keep the dialog open while the request is in flight; the
                // caller closes it when the request settles.
                event.preventDefault();
                onConfirm();
              }}
              className={buttonVariants({ variant: "destructive", className: "min-h-touch-target" })}
            >
              {pending ? <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : null}
              {actionLabel}
            </AlertDialog.Action>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
