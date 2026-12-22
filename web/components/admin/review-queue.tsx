"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { AdminPageHeader } from "@/components/admin/page-header";
import { ReviewActions } from "@/components/admin/review-actions";
import { ReviewPanel } from "@/components/admin/review-panel";
import { ReviewSkeleton, ReviewTable } from "@/components/admin/review-table";
import { ReviewToolbar } from "@/components/admin/review-toolbar";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import { domainLabelMap } from "@/lib/admin/documents";
import {
  PAGE_SIZE,
  anyInCorpus,
  apiQuery,
  clampPage,
  filtersToParams,
  hasNarrowing,
  parseFilters,
  summarizeResults,
  toggleAll,
  toggleId,
  withFilter,
  type FailedItem,
  type ReviewFilters,
} from "@/lib/admin/review";
import { ApiEnvelopeError, apiFetch } from "@/lib/api";
import type {
  CandidateBatchResponse,
  CrawlCandidateFacets,
  CrawlCandidateListResponse,
  CrawlCandidateSummary,
  DomainsResponse,
} from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

const SEARCH_DEBOUNCE_MS = 300;
const API = "/v1/admin/crawl-candidates";

type LoadState = "loading" | "ready" | "error";
type PendingAction = {
  kind: "approve" | "reject";
  ids: string[];
  domain: string | null;
  reason: string | null;
  // True when a chosen candidate already has a ready twin in the corpus.
  offerReplace: boolean;
};
type Outcome = {
  kind: "approve" | "reject";
  succeeded: number;
  failed: FailedItem[];
  requestError: string | null;
};

export function ReviewQueue() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const filters = useMemo(() => parseFilters(searchParams), [searchParams]);
  const listKey = apiQuery(filters);

  const [items, setItems] = useState<CrawlCandidateSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [state, setState] = useState<LoadState>("loading");
  const [facets, setFacets] = useState<CrawlCandidateFacets | null>(null);
  const [domains, setDomains] = useState<DomainsResponse["domains"]>([]);
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set());
  const [panelId, setPanelId] = useState<string | null>(null);
  const [action, setAction] = useState<PendingAction | null>(null);
  const [busy, setBusy] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [reload, setReload] = useState(0);
  const [replace, setReplace] = useState(false);
  const titles = useRef(new Map<string, string>());
  const inCorpus = useRef(new Map<string, boolean>());
  const triggerRef = useRef<HTMLElement | null>(null);
  const busyRef = useRef(false);

  // Search box: typing is debounced into the URL (replace, so history is not
  // flooded); other filters push, so Back restores the previous view.
  const [query, setQuery] = useState(filters.q);
  const pushedQuery = useRef(filters.q);
  useEffect(() => {
    if (filters.q !== pushedQuery.current) {
      pushedQuery.current = filters.q;
      setQuery(filters.q);
    }
  }, [filters.q]);

  const navigate = useCallback(
    (next: ReviewFilters, mode: "push" | "replace") => {
      const qs = filtersToParams(next).toString();
      const href = qs ? `${pathname}?${qs}` : pathname;
      if (mode === "push") router.push(href);
      else router.replace(href);
    },
    [pathname, router],
  );

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed === pushedQuery.current) return;
    const timer = window.setTimeout(() => {
      pushedQuery.current = trimmed;
      navigate(withFilter(filters, { q: trimmed }), "replace");
    }, SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [query, filters, navigate]);

  function change(patch: Partial<ReviewFilters>) {
    if ("q" in patch) {
      pushedQuery.current = patch.q ?? "";
      setQuery(patch.q ?? "");
    }
    navigate(withFilter(filters, patch), "push");
  }

  // Selection belongs to one list view: any change of the query (filters, page,
  // Back/Forward, a hand-edited URL) starts a fresh selection.
  useEffect(() => {
    setSelected(new Set());
  }, [listKey]);

  // A stale request is aborted when the query changes or the queue unmounts.
  useEffect(() => {
    const controller = new AbortController();
    setState("loading");
    apiFetch<CrawlCandidateListResponse>(`${API}?${listKey}`, {
      signal: controller.signal,
    }).then(
      (data) => {
        if (controller.signal.aborted) return;
        for (const item of data.items) {
          titles.current.set(item.candidate_id, item.title);
          inCorpus.current.set(item.candidate_id, item.already_in_corpus);
        }
        setItems(data.items);
        setTotal(data.total);
        setState("ready");
      },
      () => {
        if (!controller.signal.aborted) setState("error");
      },
    );
    return () => controller.abort();
  }, [listKey, reload]);

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<CrawlCandidateFacets>(`${API}/facets`, {
      signal: controller.signal,
    }).then(
      (data) => {
        if (!controller.signal.aborted) setFacets(data);
      },
      () => {},
    );
    return () => controller.abort();
  }, [reload]);

  // After a bulk action on the last page the total can fall below the current
  // page; step back instead of showing an empty page with no way out.
  useEffect(() => {
    if (state !== "ready") return;
    const page = clampPage(filters.page, total);
    if (page !== filters.page) navigate({ ...filters, page }, "replace");
  }, [state, total, filters, navigate]);

  useEffect(() => {
    apiFetch<DomainsResponse>("/v1/domains").then(
      (data) => setDomains(data.domains),
      () => {
        // Labels are enrichment only; raw domain codes stay readable.
      },
    );
  }, []);

  const labels = useMemo(() => domainLabelMap(domains), [domains]);
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const pageIds = items.map((item) => item.candidate_id);

  function request(next: Omit<PendingAction, "offerReplace">) {
    setOutcome(null);
    setReplace(false);
    setAction({
      ...next,
      offerReplace:
        next.kind === "approve" && anyInCorpus(next.ids, inCorpus.current),
    });
  }

  async function confirm() {
    if (!action || busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    const body =
      action.kind === "approve"
        ? {
            candidate_ids: action.ids,
            domain: action.domain,
            replace: action.offerReplace && replace,
          }
        : { candidate_ids: action.ids, reason: action.reason };
    let next: Outcome;
    try {
      const data = await apiFetch<CandidateBatchResponse>(`${API}/${action.kind}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      const summary = summarizeResults(data.results, titles.current);
      next = {
        kind: action.kind,
        succeeded: summary.succeeded.length,
        failed: summary.failed,
        requestError: null,
      };
      const done = new Set(summary.succeeded);
      setSelected((previous) => new Set([...previous].filter((id) => !done.has(id))));
      if (panelId && done.has(panelId)) setPanelId(null);
    } catch (error) {
      next = {
        kind: action.kind,
        succeeded: 0,
        failed: [],
        requestError:
          error instanceof ApiEnvelopeError
            ? error.message_vi
            : ADMIN_REVIEW.bulk.requestFailed,
      };
    } finally {
      busyRef.current = false;
      setBusy(false);
      setAction(null);
    }
    setOutcome(next);
    setReload((value) => value + 1);
  }

  const selectedIds = [...selected];
  const narrowed = hasNarrowing(filters);
  const first = (filters.page - 1) * PAGE_SIZE + 1;

  return (
    <div className="flex flex-col gap-6">
      <AdminPageHeader title={ADMIN_REVIEW.title} description={ADMIN_REVIEW.subline} />

      <ReviewToolbar
        filters={filters}
        query={query}
        onQueryChange={setQuery}
        onChange={change}
        facets={facets}
        domainLabels={labels}
      />

      {outcome ? (
        <div
          role="status"
          aria-label={ADMIN_REVIEW.result.region}
          className="flex flex-col gap-2 rounded-2xl border border-border bg-surface-muted p-4"
        >
          {outcome.requestError ? (
            <p className="text-body-sm text-destructive">{outcome.requestError}</p>
          ) : null}
          {outcome.succeeded > 0 ? (
            <p className="text-body-sm font-semibold">
              {outcome.kind === "approve"
                ? ADMIN_REVIEW.result.approved(outcome.succeeded)
                : ADMIN_REVIEW.result.rejected(outcome.succeeded)}
            </p>
          ) : null}
          {outcome.failed.length > 0 ? (
            <>
              <p className="text-body-sm font-semibold">
                {ADMIN_REVIEW.result.failed(outcome.failed.length)}
              </p>
              <ul className="flex flex-col gap-1 text-body-sm">
                {outcome.failed.map((item) => (
                  <li key={item.id}>
                    <span className="font-semibold">{item.title}</span>: {item.message}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          <Button
            type="button"
            variant="ghost"
            className="min-h-touch-target self-start"
            onClick={() => setOutcome(null)}
          >
            {ADMIN_REVIEW.result.dismiss}
          </Button>
        </div>
      ) : null}

      {selectedIds.length > 0 ? (
        <section
          aria-label={ADMIN_REVIEW.bulk.selected(selectedIds.length)}
          className="sticky top-2 z-10 flex flex-col gap-3 rounded-2xl border border-primary bg-surface p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p role="status" className="text-body-sm font-semibold">
              {ADMIN_REVIEW.bulk.selected(selectedIds.length)}
            </p>
            <Button
              type="button"
              variant="ghost"
              className="min-h-touch-target"
              onClick={() => setSelected(new Set())}
            >
              {ADMIN_REVIEW.bulk.clearSelection}
            </Button>
          </div>
          {selectedIds.length > 50 ? (
            <p className="text-body-sm text-destructive">{ADMIN_REVIEW.bulk.maxBatch}</p>
          ) : null}
          <ReviewActions
            domains={domains}
            disabled={busy || selectedIds.length > 50}
            onApprove={(domain) =>
              request({ kind: "approve", ids: selectedIds, domain, reason: null })
            }
            onReject={(reason) =>
              request({ kind: "reject", ids: selectedIds, domain: null, reason })
            }
          />
        </section>
      ) : null}

      {state === "loading" ? (
        <ReviewSkeleton />
      ) : state === "error" ? (
        <div className="flex flex-col gap-4 rounded-2xl border border-border bg-surface p-6">
          <AlertMessage message={ADMIN_REVIEW.loadError} />
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target self-start"
            onClick={() => setReload((value) => value + 1)}
          >
            {ADMIN_REVIEW.retry}
          </Button>
        </div>
      ) : items.length === 0 ? (
        <div
          role="status"
          className="rounded-2xl border border-dashed border-divider bg-surface p-6"
        >
          <p className="text-body text-muted-foreground">
            {narrowed ? ADMIN_REVIEW.emptyFiltered : ADMIN_REVIEW.emptyPending}
          </p>
        </div>
      ) : (
        <>
          <ReviewTable
            items={items}
            selected={selected}
            labels={labels}
            onToggle={(id) => setSelected((previous) => toggleId(previous, id))}
            onToggleAll={() => setSelected((previous) => toggleAll(previous, pageIds))}
            onOpen={(item, trigger) => {
              triggerRef.current = trigger;
              setPanelId(item.candidate_id);
            }}
          />
          <nav
            aria-label={ADMIN_REVIEW.pagination.label}
            className="flex flex-wrap items-center justify-between gap-3"
          >
            <p className="text-body-sm text-muted-foreground">
              {ADMIN_REVIEW.pagination.range(
                first,
                Math.min(first + items.length - 1, total),
                total,
              )}
            </p>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                className="min-h-touch-target"
                disabled={filters.page <= 1}
                onClick={() => change({ page: filters.page - 1 })}
              >
                {ADMIN_REVIEW.pagination.previous}
              </Button>
              <Button
                type="button"
                variant="outline"
                className="min-h-touch-target"
                disabled={filters.page >= pageCount}
                onClick={() => change({ page: filters.page + 1 })}
              >
                {ADMIN_REVIEW.pagination.next}
              </Button>
            </div>
          </nav>
        </>
      )}

      <ReviewPanel
        candidateId={panelId}
        title={panelId ? (titles.current.get(panelId) ?? "") : ""}
        labels={labels}
        domains={domains}
        busy={busy}
        onClose={() => setPanelId(null)}
        onApprove={(domain) =>
          panelId && request({ kind: "approve", ids: [panelId], domain, reason: null })
        }
        onReject={(reason) =>
          panelId && request({ kind: "reject", ids: [panelId], domain: null, reason })
        }
      />

      <ConfirmDialog
        open={action !== null}
        title={
          action?.kind === "reject"
            ? ADMIN_REVIEW.bulk.rejectTitle(action.ids.length)
            : ADMIN_REVIEW.bulk.approveTitle(action?.ids.length ?? 0)
        }
        body={
          action?.kind === "reject"
            ? ADMIN_REVIEW.bulk.rejectBody
            : ADMIN_REVIEW.bulk.approveBody
        }
        cancelLabel={ADMIN_REVIEW.bulk.cancel}
        confirmLabel={
          action?.kind === "reject" ? ADMIN_REVIEW.bulk.reject : ADMIN_REVIEW.bulk.approve
        }
        confirmVariant={action?.kind === "reject" ? "destructive" : "default"}
        pending={busy}
        extra={
          action?.offerReplace ? (
            <div className="flex items-start gap-2 text-body-sm">
              <input
                id="review-replace"
                type="checkbox"
                checked={replace}
                aria-describedby="review-replace-help"
                onChange={(event) => setReplace(event.target.checked)}
                className="mt-1 size-4 shrink-0 accent-primary"
              />
              <div className="flex flex-col gap-1">
                <label htmlFor="review-replace" className="font-semibold">
                  {ADMIN_REVIEW.bulk.replaceLabel}
                </label>
                <p id="review-replace-help" className="text-muted-foreground">
                  {ADMIN_REVIEW.bulk.replaceHelp}
                </p>
              </div>
            </div>
          ) : null
        }
        returnFocus={triggerRef}
        onCancel={() => {
          if (!busyRef.current) setAction(null);
        }}
        onConfirm={() => void confirm()}
      />
    </div>
  );
}
