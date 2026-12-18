"use client";

import { motion } from "motion/react";
import { useEffect, useRef } from "react";

import { SourceViewer } from "@/components/citizen/source-viewer";
import type { Citation } from "@/lib/api-types";
import { panelRight, transition } from "@/lib/motion";
import { SOURCE_VIEWER } from "@/lib/strings";

// Right column (>= 1280px), rendered only while a citation is open; closing it
// gives the width back to the conversation. Sticky, with its own height. It
// slides in once; choosing another citation swaps the content in place
// (cross-fade) without moving focus off the chip.
export function SourceColumn({
  citation,
  selection,
  onClose,
}: {
  citation: Citation;
  // Re-selecting the chip returns the reading pane to its cited passage.
  selection?: number;
  onClose: () => void;
}) {
  const ref = useRef<HTMLElement>(null);

  // Focus moves to the panel heading only when the panel opens.
  useEffect(() => {
    ref.current
      ?.querySelector<HTMLElement>("[data-source-heading]")
      ?.focus({ preventScroll: true });
  }, []);

  return (
    <motion.aside
      ref={ref}
      aria-label={SOURCE_VIEWER.regionLabel}
      variants={panelRight}
      initial="hidden"
      animate="visible"
      exit="exit"
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
      className="min-w-0 min-[1280px]:flex"
    >
      <div className="sticky top-0 flex h-[calc(100dvh-var(--header-h))] min-h-0 w-full min-w-0 flex-col overflow-x-hidden py-6">
        <motion.div
          key={citation.chunk_id}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={transition.base}
          className="flex min-h-0 min-w-0 flex-1 flex-col"
        >
          <SourceViewer
            citation={citation}
            selection={selection}
            variant="column"
            headingId="source-column-heading"
            onClose={onClose}
          />
        </motion.div>
      </div>
    </motion.aside>
  );
}
