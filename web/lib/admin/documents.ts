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
  | "warn"
  | "failed";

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

// The latest job state is the source of truth for the processing column: a
// queued or failed job must not look like a running one. Fall back to the
// document status when the API has no job (older rows).
export function processingBadge(
  status: string,
  latestJobStatus: DocumentSummary["latest_job_status"] = null,
): Badge | null {
  if (latestJobStatus === "queued") {
    return { label: ADMIN_DOCUMENTS.processingQueued, tone: "processing" };
  }
  if (latestJobStatus === "running") {
    return { label: ADMIN_DOCUMENTS.processing, tone: "processing" };
  }
  if (latestJobStatus === "failed") {
    return { label: ADMIN_DOCUMENTS.processingFailed, tone: "failed" };
  }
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
// itself fails. Only a queued/running job blocks delete; a failed job leaves
// the row deletable instead of wedging it forever.
export function deleteBlockedReason(
  doc: DocumentSummary,
  blocked: boolean,
): string | null {
  const running =
    doc.latest_job_status === "queued" || doc.latest_job_status === "running";
  if (running || blocked) {
    return ADMIN_DOCUMENTS.deleteDisabled;
  }
  return null;
}

// Client-side filters: GET /v1/documents takes no query parameters, so the
// whole list is loaded once and narrowed here. DocumentSummary has no doc_type,
// so there is no document-type filter.
export type ProcessingFilter = "all" | "ready" | "processing" | "failed";

export type DocumentFilters = {
  effective: EffectiveStatus | "all";
  processing: ProcessingFilter;
  domain: string;
};

export const NO_FILTERS: DocumentFilters = {
  effective: "all",
  processing: "all",
  domain: "all",
};

export function hasActiveFilters(filters: DocumentFilters): boolean {
  return (
    filters.effective !== "all" ||
    filters.processing !== "all" ||
    filters.domain !== "all"
  );
}

export function filterDocuments(
  documents: DocumentSummary[],
  filters: DocumentFilters,
): DocumentSummary[] {
  return documents.filter((doc) => {
    if (filters.effective !== "all" && doc.effective_status !== filters.effective)
      return false;
    if (filters.domain !== "all" && doc.domain !== filters.domain) return false;
    if (filters.processing !== "all") {
      const badge = processingBadge(doc.status, doc.latest_job_status);
      const key =
        badge?.tone === "ready"
          ? "ready"
          : badge?.tone === "failed"
            ? "failed"
            : badge?.tone === "processing"
              ? "processing"
              : null;
      if (key !== filters.processing) return false;
    }
    return true;
  });
}
