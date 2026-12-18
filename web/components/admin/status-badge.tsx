import { cva } from "class-variance-authority";
import type { ReactNode } from "react";

import type { BadgeTone } from "@/lib/admin/documents";
import { cn } from "@/lib/utils";

// DESIGN status-badge: one variant set for effective, processing and
// search-check badges. Always text, never a bare dot.
const statusBadgeVariants = cva(
  "inline-flex max-w-full items-center gap-1 rounded-full px-2 py-0.5 text-caption font-semibold",
  {
    variants: {
      tone: {
        known: "bg-ok-tint text-ok",
        expired: "bg-refuse-tint text-refuse",
        "not-yet": "bg-surface-muted text-muted-foreground",
        processing: "bg-surface-muted text-muted-foreground",
        ready: "bg-ok-tint text-ok",
        stable: "bg-ok-tint text-ok",
        warn: "bg-warn-tint text-warn",
        failed: "bg-refuse-tint text-refuse",
      },
    },
  },
);

export function StatusBadge({
  tone,
  className,
  children,
}: {
  tone: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span className={cn(statusBadgeVariants({ tone }), className)}>
      {children}
    </span>
  );
}
