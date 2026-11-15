"use client";

import { useEffect, useRef } from "react";

import { SourceViewer } from "@/components/citizen/source-viewer";
import type { Citation } from "@/lib/api-types";
import { useOverlayBack } from "@/lib/citizen/use-overlay-back";

type SourceDialogProps = {
  citation: Citation | null;
  open: boolean;
  // Called for Esc, scrim and the close button; the owner restores focus.
  onClose: () => void;
};

// Native modal <dialog>: right-side panel at 1024-1279px, bottom sheet below.
// Closing via `open=false` (breakpoint change) never moves focus.
export function SourceDialog({ citation, open, onClose }: SourceDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const userClosing = useRef(false);
  const dismiss = () => {
    userClosing.current = true;
    onClose();
  };
  useOverlayBack(open, dismiss);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open) {
      try {
        dialog.showModal();
      } catch {
        dialog.setAttribute("open", "");
      }
      userClosing.current = false;
      dialog.querySelector<HTMLElement>("[data-source-heading]")?.focus();
    } else {
      // close() hands focus back to the opener, after it returns and before
      // the close event. A close that is not a user dismissal (breakpoint
      // change) must not move focus; the owner re-focuses the chip itself on
      // dismissal.
      // (The viewer unmounts in the same commit, so focus may already have
      // left the dialog; "was open" is the reliable signal.)
      const wasOpen = dialog.open;
      try {
        if (dialog.open) dialog.close();
      } catch {
        dialog.removeAttribute("open");
      }
      if (wasOpen && !userClosing.current) {
        const blur = () => {
          const active = document.activeElement;
          if (active instanceof HTMLElement && active !== document.body) {
            active.blur();
          }
        };
        blur();
        dialog.addEventListener("close", blur, { once: true });
      }
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-modal="true"
      aria-labelledby="source-dialog-heading"
      className="m-0 mt-auto mb-0 max-h-[min(640px,90vh)] w-full max-w-none flex-col overflow-hidden rounded-t-sheet border border-border-strong bg-surface p-0 text-foreground shadow-overlay backdrop:bg-scrim open:flex min-[1024px]:mt-0 min-[1024px]:mr-0 min-[1024px]:mb-0 min-[1024px]:ml-auto min-[1024px]:h-dvh min-[1024px]:max-h-none min-[1024px]:w-[clamp(380px,40vw,520px)] min-[1024px]:rounded-t-none min-[1024px]:rounded-l-2xl"
      onCancel={(event) => {
        event.preventDefault();
        dismiss();
      }}
      onClick={(event) => {
        // Keyboard activation of inner controls dispatches clicks at 0,0.
        if (event.target !== event.currentTarget) return;
        const rect = event.currentTarget.getBoundingClientRect();
        const outside =
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom;
        if (outside) dismiss();
      }}
    >
      <div
        aria-hidden="true"
        className="mx-auto mt-2 h-1 w-10 shrink-0 rounded-full bg-border-strong min-[1024px]:hidden"
      />
      {open && citation ? (
        <SourceViewer
          citation={citation}
          variant="dialog"
          headingId="source-dialog-heading"
          onClose={dismiss}
        />
      ) : null}
    </dialog>
  );
}
