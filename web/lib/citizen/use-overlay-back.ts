"use client";

import { useEffect, useRef } from "react";

// Browser/hardware back closes an open overlay first. Opening pushes one
// history entry (same URL); `popstate` closes the overlay; closing by any other
// path (Esc, close button, scrim, breakpoint change) pops that entry so a later
// back navigates normally. The `popstate` caused by our own `history.back()` is
// ignored.
export function useOverlayBack(open: boolean, onBack: () => void) {
  const onBackRef = useRef(onBack);
  const hasEntry = useRef(false);
  const ignorePop = useRef(false);
  const openRef = useRef(open);

  useEffect(() => {
    onBackRef.current = onBack;
    openRef.current = open;
  });

  useEffect(() => {
    // Strict Mode re-runs this effect; the ref keeps the push to one entry.
    if (open && !hasEntry.current) {
      // Reopened before our own pop landed: pushing now would be undone by it.
      // handlePop pushes once the pop has settled.
      if (ignorePop.current) return;
      window.history.pushState({ overlayBack: true }, "");
      hasEntry.current = true;
    } else if (!open && hasEntry.current) {
      hasEntry.current = false;
      ignorePop.current = true;
      window.history.back();
    }
  }, [open]);

  useEffect(() => {
    function handlePop() {
      if (ignorePop.current) {
        ignorePop.current = false;
        if (openRef.current && !hasEntry.current) {
          window.history.pushState({ overlayBack: true }, "");
          hasEntry.current = true;
        }
        return;
      }
      if (!hasEntry.current) return;
      hasEntry.current = false;
      onBackRef.current();
    }
    window.addEventListener("popstate", handlePop);
    return () => window.removeEventListener("popstate", handlePop);
  }, []);
}
