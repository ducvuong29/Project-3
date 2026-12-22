// Pure rules for the crawl review queue: URL query <-> filters, selection and
// bulk-result handling. No React and no network here.
import type {
  CandidateItemError,
  CandidateResult,
  CrawlCandidateSummary,
} from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

export const PAGE_SIZE = 25;

export const STATUS_VALUES = [
  "pending",
  "approved",
  "rejected",
  "ingested",
  "failed",
  "all",
] as const;
export type StatusFilter = (typeof STATUS_VALUES)[number];

export const SORT_VALUES = [
  "issue_date_desc",
  "issue_date_asc",
  "title_asc",
  "created_desc",
] as const;
export type SortKey = (typeof SORT_VALUES)[number];

export type ReviewFilters = {
  q: string;
  status: StatusFilter;
  domain: string;
  docType: string;
  agency: string;
  issuedFrom: string;
  issuedTo: string;
  inCorpus: boolean;
  sort: SortKey;
  page: number;
};

export const DEFAULT_FILTERS: ReviewFilters = {
  q: "",
  status: "pending",
  domain: "",
  docType: "",
  agency: "",
  issuedFrom: "",
  issuedTo: "",
  inCorpus: false,
  sort: "issue_date_desc",
  page: 1,
};

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function oneOf<T extends string>(
  values: readonly T[],
  raw: string | null,
  fallback: T,
): T {
  return values.includes(raw as T) ? (raw as T) : fallback;
}

function isoOrEmpty(raw: string | null): string {
  return raw && ISO_DATE.test(raw) ? raw : "";
}

export function parseFilters(params: {
  get(name: string): string | null;
}): ReviewFilters {
  const page = Number.parseInt(params.get("page") ?? "", 10);
  return {
    q: params.get("q")?.trim() ?? "",
    status: oneOf(STATUS_VALUES, params.get("status"), DEFAULT_FILTERS.status),
    domain: params.get("domain") ?? "",
    docType: params.get("doc_type") ?? "",
    agency: params.get("agency") ?? "",
    issuedFrom: isoOrEmpty(params.get("issued_from")),
    issuedTo: isoOrEmpty(params.get("issued_to")),
    inCorpus: params.get("in_corpus") === "1",
    sort: oneOf(SORT_VALUES, params.get("sort"), DEFAULT_FILTERS.sort),
    page: Number.isInteger(page) && page >= 1 ? page : 1,
  };
}

// Defaults are left out so the default view keeps a clean, shareable URL.
export function filtersToParams(filters: ReviewFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.status !== DEFAULT_FILTERS.status) params.set("status", filters.status);
  if (filters.domain) params.set("domain", filters.domain);
  if (filters.docType) params.set("doc_type", filters.docType);
  if (filters.agency) params.set("agency", filters.agency);
  if (filters.issuedFrom) params.set("issued_from", filters.issuedFrom);
  if (filters.issuedTo) params.set("issued_to", filters.issuedTo);
  if (filters.inCorpus) params.set("in_corpus", "1");
  if (filters.sort !== DEFAULT_FILTERS.sort) params.set("sort", filters.sort);
  if (filters.page > 1) params.set("page", String(filters.page));
  return params;
}

// Any filter change goes back to page 1; only an explicit page keeps its value.
export function withFilter(
  filters: ReviewFilters,
  patch: Partial<ReviewFilters>,
): ReviewFilters {
  return { ...filters, page: 1, ...patch };
}

// Page and sort are not narrowing: they never hide rows.
export function hasNarrowing(filters: ReviewFilters): boolean {
  return (
    filters.q !== "" ||
    filters.status !== DEFAULT_FILTERS.status ||
    filters.domain !== "" ||
    filters.docType !== "" ||
    filters.agency !== "" ||
    filters.issuedFrom !== "" ||
    filters.issuedTo !== "" ||
    filters.inCorpus
  );
}

export function apiQuery(filters: ReviewFilters): string {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  params.set("status", filters.status);
  if (filters.domain) params.set("domain", filters.domain);
  if (filters.docType) params.set("doc_type", filters.docType);
  if (filters.agency) params.set("agency", filters.agency);
  if (filters.issuedFrom) params.set("issued_from", filters.issuedFrom);
  if (filters.issuedTo) params.set("issued_to", filters.issuedTo);
  if (filters.inCorpus) params.set("already_in_corpus", "true");
  params.set("sort", filters.sort);
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", String((filters.page - 1) * PAGE_SIZE));
  return params.toString();
}

export function toggleId(
  selected: ReadonlySet<string>,
  id: string,
): ReadonlySet<string> {
  const next = new Set(selected);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  return next;
}

// Select every id on the page, or clear them all when they are already selected.
export function toggleAll(
  selected: ReadonlySet<string>,
  pageIds: readonly string[],
): ReadonlySet<string> {
  const next = new Set(selected);
  const allSelected = pageIds.length > 0 && pageIds.every((id) => next.has(id));
  for (const id of pageIds) {
    if (allSelected) next.delete(id);
    else next.add(id);
  }
  return next;
}

// The API approves pending candidates and re-approves failed ones; reject is
// pending only.
export function canApprove(status: CrawlCandidateSummary["status"]): boolean {
  return status === "pending" || status === "failed";
}

// The replace option is only meaningful when a chosen candidate already has a
// ready twin in the corpus.
export function anyInCorpus(
  ids: readonly string[],
  inCorpus: ReadonlyMap<string, boolean>,
): boolean {
  return ids.some((id) => inCorpus.get(id) === true);
}

// After a bulk action the total can shrink below the current page.
export function clampPage(page: number, total: number): number {
  const last = Math.max(1, Math.ceil(total / PAGE_SIZE));
  return Math.min(page, last);
}

// Compile-time guard: every API item error code needs a Vietnamese message.
const _itemErrorsExhaustive: Record<CandidateItemError, string> =
  ADMIN_REVIEW.itemErrors;
void _itemErrorsExhaustive;

export function itemErrorMessage(code: string | null | undefined): string {
  const messages: Record<string, string> = ADMIN_REVIEW.itemErrors;
  return (code && messages[code]) || ADMIN_REVIEW.itemErrors.unknown;
}

export type FailedItem = { id: string; title: string; message: string };

export function summarizeResults(
  results: readonly CandidateResult[],
  titles: ReadonlyMap<string, string>,
): { succeeded: string[]; failed: FailedItem[] } {
  const succeeded: string[] = [];
  const failed: FailedItem[] = [];
  for (const result of results) {
    if (result.ok) {
      succeeded.push(result.candidate_id);
    } else {
      failed.push({
        id: result.candidate_id,
        title: titles.get(result.candidate_id) ?? result.candidate_id,
        message: itemErrorMessage(result.error_code),
      });
    }
  }
  return { succeeded, failed };
}
