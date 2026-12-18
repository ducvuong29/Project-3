"use client";

import { useEffect, useRef, useState } from "react";

import { SourceViewer } from "@/components/citizen/source-viewer";
import type { Citation } from "@/lib/api-types";
import { useOverlayBack } from "@/lib/citizen/use-overlay-back";
import { SOURCE_VIEWER } from "@/lib/strings";

type SourceDialogProps = {
  citation: Citation | null;
  open: boolean;
  // Bumps when the same chip is selected again, so the viewer scrolls back to
  // the cited passage; the column receives the same counter.
  selection?: number;
  // Called for Esc, scrim and the close button; the owner restores focus.
  onClose: () => void;
};

// Native modal <dialog>: right-side panel at 1024-1279px, bottom sheet below.
// Closing via `open=false` (breakpoint change) never moves focus.
export function SourceDialog({
  citation,
  open,
  selection,
  onClose,
}: SourceDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const userClosing = useRef(false);
  const [openedAnnouncement, setOpenedAnnouncement] = useState("");
  const [closedAnnouncement, setClosedAnnouncement] = useState("");
  const dismiss = () => {
    userClosing.current = true;
    setOpenedAnnouncement("");
    setClosedAnnouncement(SOURCE_VIEWER.announceClosed);
    onClose();
  };
  useOverlayBack(open, dismiss);

  // The modal owns the scroll for its lifetime: the page behind it stays put.
  useEffect(() => {
    if (!open) return;
    const html = document.documentElement;
    const body = document.body;
    const htmlOverflow = html.style.overflow;
    const bodyOverflow = body.style.overflow;
    html.style.overflow = "hidden";
    body.style.overflow = "hidden";
    return () => {
      html.style.overflow = htmlOverflow;
      body.style.overflow = bodyOverflow;
    };
  }, [open]);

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
      setClosedAnnouncement("");
      // Inside the modal, so the polite region is not inert on open.
      setOpenedAnnouncement(SOURCE_VIEWER.announceOpened);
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
    <>
      <dialog
        ref={ref}
        id="source-dialog"
        aria-modal="true"
        aria-labelledby="source-dialog-heading"
        className="m-0 mt-auto mb-0 max-h-[90dvh] w-full max-w-none flex-col overflow-hidden rounded-t-sheet border border-border-strong bg-surface px-0 pt-0 pb-[env(safe-area-inset-bottom)] text-foreground shadow-overlay backdrop:bg-scrim open:flex min-[1024px]:mt-0 min-[1024px]:mr-0 min-[1024px]:mb-0 min-[1024px]:ml-auto min-[1024px]:h-dvh min-[1024px]:max-h-none min-[1024px]:w-[clamp(380px,40vw,520px)] min-[1024px]:pb-0 min-[1024px]:rounded-t-none min-[1024px]:rounded-l-2xl"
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
        <p
          role="status"
          aria-live="polite"
          aria-atomic="true"
          className="sr-only"
        >
          {openedAnnouncement}
        </p>
        {open && citation ? (
          <SourceViewer
            citation={citation}
            selection={selection}
            variant="dialog"
            headingId="source-dialog-heading"
            onClose={dismiss}
          />
        ) : null}
      </dialog>
      {/* Outside the modal: the only region that can announce once the dialog
          has closed. */}
      <p
        role="status"
        aria-live="polite"
        aria-atomic="true"
        className="sr-only"
      >
        {closedAnnouncement}
      </p>
    </>
  );
}
