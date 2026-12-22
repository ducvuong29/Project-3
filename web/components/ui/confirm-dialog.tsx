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
  // Must state the consequence and end with the irreversibility sentence.
  body: string;
  // Optional quoted item (e.g. a conversation title), clamped to 2 lines; the
  // full text stays in the title attribute and in the accessible description.
  preview?: string;
  // Optional controls shown under the body (e.g. an opt-in checkbox).
  extra?: ReactNode;
  actionLabel: string;
  cancelLabel?: string;
  confirmVariant?: "destructive" | "default";
  pending?: boolean;
  onConfirm: () => void;
  // With a trigger, Radix returns focus to it on close. Without one the
  // caller controls `open` and focus returns to `returnFocus`.
  trigger?: ReactNode;
  returnFocus?: RefObject<HTMLElement | null>;
};

// The one destructive confirmation for the whole app: Radix AlertDialog
// focuses Cancel first, closes on Esc and restores trigger focus. Area files
// (account/, admin/) are thin adapters over this component.
export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  body,
  preview,
  extra,
  actionLabel,
  cancelLabel = ACCOUNT.cancel,
  confirmVariant = "destructive",
  pending = false,
  onConfirm,
  trigger,
  returnFocus,
}: ConfirmDialogProps) {
  return (
    <AlertDialog.Root open={open} onOpenChange={onOpenChange}>
      {trigger ? (
        <AlertDialog.Trigger asChild>{trigger}</AlertDialog.Trigger>
      ) : null}
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-scrim p-4 motion-safe:animate-[cc-fade_var(--cc-duration-dialog)_var(--cc-ease-out)_both]">
          <AlertDialog.Content
            onCloseAutoFocus={(event) => {
              if (!returnFocus) return;
              event.preventDefault();
              returnFocus.current?.focus();
            }}
            className="animate-dialog-in flex max-h-[calc(100dvh-2rem)] w-full max-w-[420px] flex-col gap-4 rounded-2xl border border-border bg-surface p-6 shadow-overlay"
          >
            <AlertDialog.Title className="text-title">{title}</AlertDialog.Title>
            <div className="flex min-h-0 flex-col gap-3 overflow-y-auto">
              {preview ? (
                <p
                  title={preview}
                  aria-hidden="true"
                  className="rounded-control bg-muted px-3 py-2 text-body-sm font-semibold break-words"
                >
                  {/* Clamp on an inner box: padding on a clamped box shows a third line. */}
                  <span className="line-clamp-2">{preview}</span>
                </p>
              ) : null}
              <AlertDialog.Description className="text-body-sm text-muted-foreground">
                {preview ? <span className="sr-only">{preview}. </span> : null}
                {body}
              </AlertDialog.Description>
              {extra}
            </div>
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <AlertDialog.Cancel
                className={buttonVariants({
                  variant: "outline",
                  className: "min-h-touch-target w-full sm:w-auto",
                })}
              >
                {cancelLabel}
              </AlertDialog.Cancel>
              <AlertDialog.Action
                disabled={pending}
                onClick={(event) => {
                  // Keep the dialog open while the request is in flight; the
                  // caller closes it when the request settles.
                  event.preventDefault();
                  onConfirm();
                }}
                className={buttonVariants({
                  variant: confirmVariant,
                  className: "min-h-touch-target w-full sm:w-auto",
                })}
              >
                {pending ? (
                  <Loader2
                    aria-hidden="true"
                    className="animate-spin motion-reduce:animate-none"
                  />
                ) : null}
                {actionLabel}
              </AlertDialog.Action>
            </div>
          </AlertDialog.Content>
        </AlertDialog.Overlay>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
