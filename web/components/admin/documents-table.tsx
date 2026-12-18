"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { AdminPageHeader } from "@/components/admin/page-header";
import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import {
  DocumentsList,
  type DeleteAlert,
} from "@/components/admin/documents-list";
import { DocumentsToolbar } from "@/components/admin/documents-toolbar";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import { NumberTicker } from "@/components/ui/number-ticker";
import { Skeleton } from "@/components/ui/skeleton";
import {
  domainLabel,
  domainLabelMap,
  filterDocuments,
  formatDateICT,
  hasActiveFilters,
  NO_FILTERS,
  type DocumentFilters,
} from "@/lib/admin/documents";
import { ApiEnvelopeError, apiFetch } from "@/lib/api";
import type {
  DocumentListResponse,
  DocumentSummary,
  DomainsResponse,
} from "@/lib/api-types";
import { takeLandingFocus } from "@/lib/auth/focus";
import { normalizeSearchText } from "@/lib/search-text";
import { ADMIN_DOCUMENTS, ADMIN_ROUTES } from "@/lib/strings";

type LoadState = "loading" | "ready" | "error";

export function DocumentsTable() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<DocumentFilters>(NO_FILTERS);
  const [intro, setIntro] = useState(true);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [state, setState] = useState<LoadState>("loading");
  const [labels, setLabels] = useState<Map<string, string>>(() => new Map());
  const [corpusAsOf, setCorpusAsOf] = useState<string | null>(null);
  const [blocked, setBlocked] = useState<ReadonlySet<string>>(() => new Set());
  const [deleteTarget, setDeleteTarget] = useState<DocumentSummary | null>(
    null,
  );
  const [deleteAlert, setDeleteAlert] = useState<DeleteAlert | null>(null);
  const [deleting, setDeleting] = useState(false);
  const deletingRef = useRef(false);
  const deleteTriggerRef = useRef<HTMLElement | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const deletedIdsRef = useRef<Set<string>>(new Set());

  const loadDocuments = useCallback(async () => {
    setState("loading");
    try {
      const data = await apiFetch<DocumentListResponse>("/v1/documents");
      setDocuments(data.documents);
      setState("ready");
    } catch {
      setState("error");
    }
  }, []);

  const loadDomains = useCallback(async () => {
    try {
      const data = await apiFetch<DomainsResponse>("/v1/domains");
      setLabels(domainLabelMap(data.domains));
      setCorpusAsOf(data.corpus_as_of ?? null);
    } catch {
      // Labels and the corpus date are enrichment only; documents decide the
      // screen state.
    }
  }, []);

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await apiFetch<DocumentListResponse>("/v1/documents");
      const refreshed = data.documents.filter(
        (item) => !deletedIdsRef.current.has(item.doc_id),
      );
      setDocuments(refreshed);
      setState("ready");
      setBlocked((previous) => {
        const stillBlocked = new Set(
          [...previous].filter((id) =>
            refreshed.some(
              (item) =>
                item.doc_id === id &&
                (item.latest_job_status === "queued" ||
                  item.latest_job_status === "running"),
            ),
          ),
        );
        return stillBlocked.size === previous.size ? previous : stillBlocked;
      });
    } catch {
      // Keep the rows on screen; a 409 also marks the row blocked locally.
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
    void loadDomains();
  }, [loadDocuments, loadDomains]);

  // After an admin signs in, the login form marks the landing focus flag; the
  // documents heading is this page's landing point.
  useEffect(() => {
    if (!takeLandingFocus()) return;
    headingRef.current?.focus();
  }, []);

  // Rows fade in staggered on the first reveal only; later renders are static.
  useEffect(() => {
    if (state !== "ready") return;
    const timer = window.setTimeout(() => setIntro(false), 800);
    return () => window.clearTimeout(timer);
  }, [state]);

  function retry() {
    void loadDocuments();
    void loadDomains();
  }

  function requestDelete(doc: DocumentSummary, trigger: HTMLElement) {
    deleteTriggerRef.current = trigger;
    setDeleteAlert(null);
    setDeleteTarget(doc);
  }

  function cancelDelete() {
    // A pending DELETE cannot be dismissed; Radix closes only when `open` flips.
    if (deletingRef.current) return;
    setDeleteTarget(null);
  }

  function focusListRegion() {
    window.setTimeout(() => {
      const regionId =
        window.innerWidth >= 1024
          ? "admin-documents-table-region"
          : "admin-documents-cards-region";
      const target =
        document.getElementById(regionId) ??
        document.getElementById("admin-documents-empty");
      target?.focus();
    }, 0);
  }

  async function confirmDelete() {
    const doc = deleteTarget;
    if (!doc || deletingRef.current) return;
    deletingRef.current = true;
    setDeleting(true);
    try {
      await apiFetch<void>(`/v1/documents/${encodeURIComponent(doc.doc_id)}`, {
        method: "DELETE",
      });
      deletedIdsRef.current.add(doc.doc_id);
      setDocuments((previous) =>
        previous.filter((item) => item.doc_id !== doc.doc_id),
      );
      setBlocked((previous) => {
        if (!previous.has(doc.doc_id)) return previous;
        const next = new Set(previous);
        next.delete(doc.doc_id);
        return next;
      });
      setDeleteAlert(null);
      setDeleteTarget(null);
      toast.success(ADMIN_DOCUMENTS.deleted);
      focusListRegion();
    } catch (error) {
      // The dialog closes and the message stays beside this row's action.
      setDeleteTarget(null);
      if (
        error instanceof ApiEnvelopeError &&
        (error.status === 409 || error.code === "job_running")
      ) {
        setBlocked((previous) => new Set(previous).add(doc.doc_id));
        setDeleteAlert({
          docId: doc.doc_id,
          message: ADMIN_DOCUMENTS.deleteDisabled,
        });
        void refreshDocuments();
      } else if (error instanceof ApiEnvelopeError) {
        setDeleteAlert({ docId: doc.doc_id, message: error.message_vi });
      } else {
        setDeleteAlert({ docId: doc.doc_id, message: ADMIN_DOCUMENTS.deleteError });
      }
    } finally {
      deletingRef.current = false;
      setDeleting(false);
    }
  }

  const needle = normalizeSearchText(query);
  const filtered = filterDocuments(documents, filters);
  const matches = needle
    ? filtered.filter(
        (doc) =>
          normalizeSearchText(doc.title_vi).includes(needle) ||
          normalizeSearchText(doc.law_id).includes(needle),
      )
    : filtered;
  const narrowed = Boolean(needle) || hasActiveFilters(filters);

  const domainOptions = useMemo(
    () =>
      [...new Set(documents.map((doc) => doc.domain).filter(Boolean))]
        .map((value) => ({ value, label: domainLabel(labels, value) }))
        .sort((x, y) => x.label.localeCompare(y.label, "vi")),
    [documents, labels],
  );

  function clearNarrowing() {
    setQuery("");
    setFilters(NO_FILTERS);
    searchRef.current?.focus();
  }

  const subline = ADMIN_DOCUMENTS.subline(
    corpusAsOf ? formatDateICT(corpusAsOf) : null,
  );

  return (
    <div className="flex flex-col gap-6">
      <AdminPageHeader
        title={ADMIN_DOCUMENTS.title}
        description={subline}
        headingRef={headingRef}
        action={
          <Button asChild className="min-h-touch-target">
            <Link href={ADMIN_ROUTES.upload}>{ADMIN_DOCUMENTS.uploadAction}</Link>
          </Button>
        }
      />

      {state === "loading" ? (
        <div
          role="status"
          aria-busy="true"
          className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4"
        >
          <span className="sr-only">{ADMIN_DOCUMENTS.loading}</span>
          {[0, 1, 2, 3, 4].map((index) => (
            <div key={index} className="flex items-center gap-4">
              <div className="flex min-w-0 flex-1 flex-col gap-2">
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-3 w-1/4" />
              </div>
              <Skeleton className="hidden h-6 w-24 rounded-full sm:block" />
              <Skeleton className="hidden h-6 w-24 rounded-full sm:block" />
              <Skeleton className="size-8" />
            </div>
          ))}
        </div>
      ) : state === "error" ? (
        <div className="flex flex-col gap-4 rounded-2xl border border-border bg-surface p-6">
          <AlertMessage message={ADMIN_DOCUMENTS.loadError} />
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target self-start"
            onClick={retry}
          >
            {ADMIN_DOCUMENTS.retry}
          </Button>
        </div>
      ) : documents.length === 0 ? (
        <div
          id="admin-documents-empty"
          tabIndex={-1}
          className="flex flex-col gap-4 rounded-lg border border-dashed border-divider bg-surface p-6"
        >
          <p className="text-body text-muted-foreground">
            {ADMIN_DOCUMENTS.empty}
          </p>
          <Button asChild className="min-h-touch-target self-start">
            <Link href={ADMIN_ROUTES.upload}>
              {ADMIN_DOCUMENTS.emptyAction}
            </Link>
          </Button>
        </div>
      ) : (
        <>
          <DocumentsToolbar
            query={query}
            onQueryChange={setQuery}
            searchRef={searchRef}
            filters={filters}
            onFiltersChange={setFilters}
            domains={domainOptions}
          />
          {narrowed && matches.length > 0 ? (
            <p role="status" className="text-body-sm text-muted-foreground">
              {ADMIN_DOCUMENTS.matchCount(matches.length)}
            </p>
          ) : !narrowed ? (
            <p className="text-body-sm text-muted-foreground">
              <span className="sr-only">
                {ADMIN_DOCUMENTS.totalCount(documents.length)}
              </span>
              <span aria-hidden="true">
                <NumberTicker
                  value={documents.length}
                  className="font-semibold text-foreground"
                />{" "}
                {ADMIN_DOCUMENTS.totalSuffix}
              </span>
            </p>
          ) : null}
          {narrowed && matches.length === 0 ? (
            <div
              id="admin-documents-no-results"
              role="status"
              className="flex flex-col gap-4 rounded-2xl border border-dashed border-divider bg-surface p-6"
            >
              <p className="text-body text-muted-foreground">
                {needle
                  ? ADMIN_DOCUMENTS.noResults(query.trim())
                  : ADMIN_DOCUMENTS.noResultsFiltered}
              </p>
              <Button
                type="button"
                variant="outline"
                className="min-h-touch-target self-start"
                onClick={clearNarrowing}
              >
                {needle ? ADMIN_DOCUMENTS.clearSearch : ADMIN_DOCUMENTS.clearFilters}
              </Button>
            </div>
          ) : (
            <DocumentsList
              documents={matches}
              labels={labels}
              blocked={blocked}
              alert={deleteAlert}
              intro={intro}
              onRequestDelete={requestDelete}
            />
          )}
        </>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title={ADMIN_DOCUMENTS.deleteTitle}
        preview={deleteTarget?.title_vi}
        body={ADMIN_DOCUMENTS.deleteBody}
        cancelLabel={ADMIN_DOCUMENTS.cancel}
        confirmLabel={ADMIN_DOCUMENTS.confirmDelete}
        confirmVariant="destructive"
        pending={deleting}
        returnFocus={deleteTriggerRef}
        onCancel={cancelDelete}
        onConfirm={() => void confirmDelete()}
      />
    </div>
  );
}
