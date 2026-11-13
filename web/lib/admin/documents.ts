// Pure document-table rules: badge text/tone, ICT dates, domain labels and the
// delete-disabled reason. No React and no network here.
import type {
  DocumentSummary,
  DomainOption,
  EffectiveStatus,
  SearchCheckSummary,
} from "@/lib/api-types";
import { ADMIN_DOCUMENTS, ADMIN_ROUTES } from "@/lib/strings";
import { formatDateICT } from "@/lib/format";

export { formatDateICT };

export type BadgeTone =
  | "known"
  | "expired"
  | "not-yet"
  | "processing"
  | "ready"
  | "stable"
  | "warn";

export type Badge = {
  label: string;
  tone: BadgeTone;
};

const EFFECTIVE_BADGES: Record<EffectiveStatus, Badge> = {
  in_force: { label: ADMIN_DOCUMENTS.effective.inForce, tone: "known" },
  replaced_repealed: {
    label: ADMIN_DOCUMENTS.effective.expired,
    tone: "expired",
  },
  not_yet_in_force: {
    label: ADMIN_DOCUMENTS.effective.notYet,
    tone: "not-yet",
  },
};

// The effective label is always the server's computed value; map it, never
// derive it from dates.
export function effectiveBadge(status: EffectiveStatus): Badge {
  return EFFECTIVE_BADGES[status];
}

// processing / ready render a badge; replaced (and anything else) is blank.
export function processingBadge(status: string): Badge | null {
  if (status === "processing") {
    return { label: ADMIN_DOCUMENTS.processing, tone: "processing" };
  }
  if (status === "ready") {
    return { label: ADMIN_DOCUMENTS.ready, tone: "ready" };
  }
  return null;
}

export function searchCheckBadge(
  check: SearchCheckSummary | null | undefined,
): Badge | null {
  if (!check) return null;
  if (check.status === "stable") {
    return {
      label: ADMIN_DOCUMENTS.searchCheck.stable(
        check.summary_hits,
        check.summary_total,
      ),
      tone: "stable",
    };
  }
  return {
    label: ADMIN_DOCUMENTS.searchCheck.warn(
      check.summary_hits,
      check.summary_total,
    ),
    tone: "warn",
  };
}

export function domainLabelMap(options: DomainOption[]): Map<string, string> {
  return new Map(options.map((option) => [option.value, option.label]));
}

// A missing label falls back to the raw domain value.
export function domainLabel(
  labels: Map<string, string>,
  value: string,
): string {
  return labels.get(value) ?? value;
}

export function processingJobHref(jobId: string): string {
  return `${ADMIN_ROUTES.upload}?job=${encodeURIComponent(jobId)}`;
}

// A 409 marks the row locally too, so it stays disabled even if the refresh
// itself fails.
export function deleteBlockedReason(
  doc: DocumentSummary,
  blocked: boolean,
): string | null {
  if (doc.status === "processing" || blocked) {
    return ADMIN_DOCUMENTS.deleteDisabled;
  }
  return null;
}
