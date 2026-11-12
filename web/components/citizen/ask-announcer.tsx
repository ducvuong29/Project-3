"use client";

import { useEffect, useRef } from "react";

import type { AskAnnouncement } from "@/lib/citizen/use-ask";

// One persistent polite channel that survives the wait block being replaced by
// the terminal turn. Clearing then setting the text lets a repeated message
// (for example a second busy send) announce again.
export function AskAnnouncer({
  announcement,
}: {
  announcement: AskAnnouncement | null;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node || !announcement) return;
    node.textContent = "";
    const timer = window.setTimeout(() => {
      node.textContent = announcement.text;
    }, 0);
    return () => window.clearTimeout(timer);
  }, [announcement]);

  return <div ref={ref} role="status" aria-live="polite" className="sr-only" />;
}
