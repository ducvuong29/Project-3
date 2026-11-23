import type { EffectiveStatus } from "@/lib/api-types";
import { SOURCE_VIEWER } from "@/lib/strings";

const BADGES: Record<EffectiveStatus, { label: string; tone: string }> = {
  in_force: {
    label: SOURCE_VIEWER.effective.inForce,
    tone: "bg-ok-tint text-ok",
  },
  // Expired is neutral here, never red.
  replaced_repealed: {
    label: SOURCE_VIEWER.effective.expired,
    tone: "bg-surface-muted text-muted-foreground",
  },
  not_yet_in_force: {
    label: SOURCE_VIEWER.effective.notYet,
    tone: "bg-surface-muted text-muted-foreground",
  },
};

// Maps the server's effective_status; dates are never consulted.
export function SourceBadge({ status }: { status: EffectiveStatus }) {
  const badge = BADGES[status];
  return (
    <span
      className={`inline-flex w-fit rounded-full px-2 py-1 text-caption font-semibold ${badge.tone}`}
    >
      {badge.label}
    </span>
  );
}
