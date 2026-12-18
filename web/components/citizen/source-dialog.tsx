"use client";

import { useEffect, useState } from "react";
import { Drawer } from "vaul";

import { SourceViewer } from "@/components/citizen/source-viewer";
import type { Citation } from "@/lib/api-types";
import { useOverlayBack } from "@/lib/citizen/use-overlay-back";
import type { SourceLayout } from "@/lib/citizen/use-media";
import { SOURCE_VIEWER } from "@/lib/strings";

type SourceDialogProps = {
  citation: Citation | null;
  open: boolean;
  // Bumps when the same chip is selected again, so the viewer scrolls back to
  // the cited passage; the column receives the same counter.
  selection?: number;
  // "panel" (1024-1279px) slides in from the right, "sheet" from the bottom.
  layout?: Exclude<SourceLayout, "column"> | null;
  // Called for Esc, scrim, drag and the close button; the owner restores focus.
  onClose: () => void;
};

// Focus lands on the heading when the drawer opens (the chip keeps it only
// while the panel is a column).
function FocusHeading() {
  useEffect(() => {
    document
      .getElementById("source-dialog-heading")
      ?.focus({ preventScroll: true });
  }, []);
  return null;
}

// Vaul drawer (Radix Dialog underneath: focus trap, Esc, inert background):
// right-side panel at 1024-1279px, draggable bottom sheet below. Closing via
// `open=false` (breakpoint change) never moves focus.
export function SourceDialog({
  citation,
  open,
  selection,
  layout,
  onClose,
}: SourceDialogProps) {
  const [openedAnnouncement, setOpenedAnnouncement] = useState("");
  const [closedAnnouncement, setClosedAnnouncement] = useState("");
  const panel = layout === "panel";
  const dismiss = () => {
    setOpenedAnnouncement("");
    setClosedAnnouncement(SOURCE_VIEWER.announceClosed);
    onClose();
  };
  useOverlayBack(open, dismiss);

  // The drawer owns the scroll for its lifetime: the page behind it stays put.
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
    if (open) {
      setClosedAnnouncement("");
      setOpenedAnnouncement(SOURCE_VIEWER.announceOpened);
    }
  }, [open]);

  return (
    <>
      <Drawer.Root
        open={open}
        onOpenChange={(next) => {
          if (!next) dismiss();
        }}
        direction={panel ? "right" : "bottom"}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-50 bg-scrim" />
          <Drawer.Content
            id="source-dialog"
            aria-describedby={undefined}
            onCloseAutoFocus={(event) => event.preventDefault()}
            className={`fixed z-50 flex flex-col overflow-hidden border border-border-strong bg-surface text-foreground shadow-overlay outline-none ${
              panel
                ? "inset-y-0 right-0 w-[clamp(380px,40vw,520px)] rounded-l-2xl"
                : "inset-x-0 bottom-0 max-h-[90dvh] rounded-t-sheet pb-[env(safe-area-inset-bottom)]"
            }`}
          >
            <Drawer.Title className="sr-only">
              {citation
                ? `${SOURCE_VIEWER.regionLabel}: ${citation.display}`
                : SOURCE_VIEWER.regionLabel}
            </Drawer.Title>
            {panel ? null : (
              <div
                aria-hidden="true"
                className="mx-auto mt-2 h-1 w-10 shrink-0 rounded-full bg-border-strong"
              />
            )}
            <p
              role="status"
              aria-live="polite"
              aria-atomic="true"
              className="sr-only"
            >
              {openedAnnouncement}
            </p>
            {citation ? (
              <>
                <SourceViewer
                  citation={citation}
                  selection={selection}
                  variant="dialog"
                  headingId="source-dialog-heading"
                  onClose={dismiss}
                />
                <FocusHeading />
              </>
            ) : null}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
      {/* Outside the modal: the only region that can announce once the drawer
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
