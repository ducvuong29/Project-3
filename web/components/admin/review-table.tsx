"use client";

import { StatusBadge } from "@/components/admin/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { BadgeTone } from "@/lib/admin/documents";
import { formatDateICT } from "@/lib/format";
import type { CrawlCandidateSummary } from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

const STATUS_TONE: Record<CrawlCandidateSummary["status"], BadgeTone> = {
  pending: "processing",
  approved: "known",
  rejected: "expired",
  ingested: "ready",
  failed: "failed",
};

function Cell({ value }: { value: string | null | undefined }) {
  if (value && value.trim()) return <>{value}</>;
  return (
    <>
      <span aria-hidden="true">{ADMIN_REVIEW.missing}</span>
      <span className="sr-only">{ADMIN_REVIEW.missingSr}</span>
    </>
  );
}

const TH = "px-3 py-2 text-left text-label font-semibold whitespace-nowrap";
const TD = "px-3 py-3 align-top text-body-sm";

export function ReviewTable({
  items,
  selected,
  labels,
  onToggle,
  onToggleAll,
  onOpen,
}: {
  items: CrawlCandidateSummary[];
  selected: ReadonlySet<string>;
  labels: Map<string, string>;
  onToggle: (id: string) => void;
  onToggleAll: () => void;
  onOpen: (item: CrawlCandidateSummary, trigger: HTMLElement) => void;
}) {
  const allSelected =
    items.length > 0 && items.every((item) => selected.has(item.candidate_id));
  const someSelected = items.some((item) => selected.has(item.candidate_id));
  return (
    <div
      id="admin-review-region"
      role="region"
      aria-label={ADMIN_REVIEW.regionLabel}
      tabIndex={0}
      className="overflow-x-auto rounded-2xl border border-border bg-surface"
    >
      <table className="w-full min-w-3xl border-collapse">
        <caption className="sr-only">{ADMIN_REVIEW.caption}</caption>
        <thead className="border-b border-border bg-surface-muted">
          <tr>
            <th scope="col" className="w-10 px-3 py-2">
              <input
                type="checkbox"
                aria-label={ADMIN_REVIEW.selectAll}
                checked={allSelected}
                ref={(node) => {
                  if (node) node.indeterminate = someSelected && !allSelected;
                }}
                onChange={onToggleAll}
                className="size-4 accent-primary"
              />
            </th>
            <th scope="col" className={TH}>{ADMIN_REVIEW.columns.lawId}</th>
            <th scope="col" className={TH}>{ADMIN_REVIEW.columns.title}</th>
            <th scope="col" className={`${TH} hidden lg:table-cell`}>{ADMIN_REVIEW.columns.docType}</th>
            <th scope="col" className={`${TH} hidden xl:table-cell`}>{ADMIN_REVIEW.columns.agency}</th>
            <th scope="col" className={TH}>{ADMIN_REVIEW.columns.issueDate}</th>
            <th scope="col" className={`${TH} hidden lg:table-cell`}>{ADMIN_REVIEW.columns.effect}</th>
            <th scope="col" className={TH}>{ADMIN_REVIEW.columns.domain}</th>
            <th scope="col" className={TH}>{ADMIN_REVIEW.columns.status}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const checked = selected.has(item.candidate_id);
            return (
              <tr
                key={item.candidate_id}
                data-selected={checked || undefined}
                className="border-b border-divider last:border-b-0 data-selected:bg-primary-tint"
              >
                <td className={TD}>
                  <input
                    type="checkbox"
                    aria-label={ADMIN_REVIEW.selectRow(item.law_id)}
                    checked={checked}
                    onChange={() => onToggle(item.candidate_id)}
                    className="size-4 accent-primary"
                  />
                </td>
                <td className={`${TD} font-semibold whitespace-nowrap`}>{item.law_id}</td>
                <td className={`${TD} max-w-sm`}>
                  <button
                    type="button"
                    aria-label={`${ADMIN_REVIEW.openRow(item.law_id)}: ${item.title}`}
                    title={item.title}
                    onClick={(event) => onOpen(item, event.currentTarget)}
                    className="line-clamp-2 min-h-touch-target w-full cursor-pointer text-left text-primary hover:underline"
                  >
                    {item.title}
                  </button>
                </td>
                <td className={`${TD} hidden lg:table-cell`}><Cell value={item.doc_type_name} /></td>
                <td className={`${TD} hidden xl:table-cell`}><Cell value={item.agency_name} /></td>
                <td className={`${TD} whitespace-nowrap`}>
                  <Cell value={item.issue_date ? formatDateICT(item.issue_date) : null} />
                </td>
                <td className={`${TD} hidden lg:table-cell`}>
                  <Cell value={item.eff_status} />
                  {item.effective_date ? (
                    <span className="block text-caption text-muted-foreground">
                      {formatDateICT(item.effective_date)}
                    </span>
                  ) : null}
                </td>
                <td className={TD}>
                  <StatusBadge tone="not-yet">
                    {labels.get(item.suggested_domain) ?? item.suggested_domain}
                  </StatusBadge>
                </td>
                <td className={TD}>
                  <div className="flex flex-wrap gap-1">
                    <StatusBadge tone={STATUS_TONE[item.status]}>
                      {ADMIN_REVIEW.status[item.status]}
                    </StatusBadge>
                    {item.already_in_corpus ? (
                      <span title={ADMIN_REVIEW.inCorpusHint}>
                        <StatusBadge tone="warn">{ADMIN_REVIEW.inCorpus}</StatusBadge>
                      </span>
                    ) : null}
                  </div>
                  {item.status === "failed" && item.failure_code ? (
                    <span className="mt-1 block text-caption text-destructive">
                      {ADMIN_REVIEW.failureCode(item.failure_code)}
                    </span>
                  ) : null}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function ReviewSkeleton() {
  return (
    <div
      role="status"
      aria-busy="true"
      className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4"
    >
      <span className="sr-only">{ADMIN_REVIEW.loading}</span>
      {[0, 1, 2, 3, 4, 5].map((index) => (
        <div key={index} className="flex items-center gap-4">
          <Skeleton className="size-4" />
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-4 flex-1" />
          <Skeleton className="hidden h-4 w-20 sm:block" />
          <Skeleton className="hidden h-6 w-24 rounded-full sm:block" />
        </div>
      ))}
    </div>
  );
}
