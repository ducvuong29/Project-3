"use client";

import { Check, Trash2, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { StatusBadge } from "@/components/admin/status-badge";
import { Input } from "@/components/ui/input";
import { takeLandingFocus } from "@/lib/auth/focus";
import { normalizeSearchText } from "@/lib/search-text";
import { Skeleton } from "@/components/ui/skeleton";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import {
  deleteBlockedReason,
  domainLabel,
  domainLabelMap,
  effectiveBadge,
  formatDateICT,
  processingBadge,
  processingJobHref,
  searchCheckBadge,
} from "@/lib/admin/documents";
import { ApiEnvelopeError, apiFetch } from "@/lib/api";
import type {
  DocumentListResponse,
  DocumentSummary,
  DomainsResponse,
  SearchCheckSummary,
} from "@/lib/api-types";
import { ADMIN_DOCUMENTS, ADMIN_ROUTES } from "@/lib/strings";

type LoadState = "loading" | "ready" | "error";

type DeleteAlert = { docId: string; message: string };

function SearchCheck({
  check,
}: {
  check: SearchCheckSummary | null | undefined;
}) {
  const badge = searchCheckBadge(check);
  if (!badge) return null;
  const Icon = badge.tone === "stable" ? Check : TriangleAlert;
  return (
    <StatusBadge tone={badge.tone} className="mt-1">
      <Icon aria-hidden="true" className="size-3.5 shrink-0" />
      {badge.label}
    </StatusBadge>
  );
}

function ProcessingState({ doc }: { doc: DocumentSummary }) {
  const badge = processingBadge(doc.status, doc.latest_job_status);
  if (!badge) return null;
  const content = (
    <StatusBadge tone={badge.tone} className="whitespace-nowrap">
      {badge.label}
    </StatusBadge>
  );
  // Every open job state links to its progress card; a ready document has no
  // job to inspect.
  if (doc.latest_job_id && badge.tone !== "ready") {
    return (
      <Link
        href={processingJobHref(doc.latest_job_id)}
        aria-label={ADMIN_DOCUMENTS.processingLink(doc.title_vi, badge.label)}
        className="rounded-full"
      >
        {content}
      </Link>
    );
  }
  return content;
}

function DeleteButton({
  doc,
  description,
  idSuffix,
  onRequest,
}: {
  doc: DocumentSummary;
  description: string | null;
  idSuffix: string;
  onRequest: (doc: DocumentSummary, trigger: HTMLButtonElement) => void;
}) {
  const descriptionId = description
    ? `delete-desc-${idSuffix}-${doc.doc_id}`
    : undefined;
  return (
    <>
      <Button
        type="button"
        variant="outline"
        size="icon"
        className="shrink-0 aria-disabled:border-dashed aria-disabled:text-muted-foreground aria-disabled:hover:bg-surface aria-disabled:active:bg-surface"
        aria-label={ADMIN_DOCUMENTS.deleteName(doc.title_vi)}
        title={description ?? undefined}
        aria-disabled={description ? true : undefined}
        aria-describedby={descriptionId}
        onClick={(event) => {
          if (!description) onRequest(doc, event.currentTarget);
        }}
      >
        <Trash2 aria-hidden="true" className="size-5" />
      </Button>
      {description ? (
        <span id={descriptionId} className="sr-only">
          {description}
        </span>
      ) : null}
    </>
  );
}

function Unindexed({ pages }: { pages: number }) {
  if (pages <= 0) return null;
  return (
    <p className="mt-1 text-caption text-warn">{ADMIN_DOCUMENTS.unindexed(pages)}</p>
  );
}

function DocumentCell({ doc }: { doc: DocumentSummary }) {
  return (
    <div className="min-w-0">
      <p className="text-body-sm font-semibold break-words">{doc.title_vi}</p>
      <Unindexed pages={doc.pages_unindexed} />
      <SearchCheck check={doc.search_check} />
    </div>
  );
}

function UploaderCell({ doc }: { doc: DocumentSummary }) {
  return (
    <>
      <span className="block break-words">{doc.uploaded_by ?? ""}</span>
      <span className="block text-caption text-muted-foreground">
        {formatDateICT(doc.uploaded_at)}
      </span>
    </>
  );
}

function DocumentsTableMarkup({
  documents,
  labels,
  blocked,
  alert,
  onRequestDelete,
}: {
  documents: DocumentSummary[];
  labels: Map<string, string>;
  blocked: ReadonlySet<string>;
  alert: DeleteAlert | null;
  onRequestDelete: (doc: DocumentSummary, trigger: HTMLButtonElement) => void;
}) {
  return (
    <div className="hidden lg:block">
      <div
        id="admin-documents-table-region"
        role="region"
        aria-label={ADMIN_DOCUMENTS.regionLabel}
        tabIndex={0}
        className="relative overflow-x-auto rounded-2xl border border-border bg-surface"
      >
        <table className="w-full min-w-[820px] border-collapse text-body-sm">
          <caption className="sr-only">{ADMIN_DOCUMENTS.caption}</caption>
          <thead className="border-b border-border bg-surface-muted text-caption font-semibold text-muted-foreground">
            <tr>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.document}
              </th>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.lawId}
              </th>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.domain}
              </th>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.effectiveFrom}
              </th>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.effectiveStatus}
              </th>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.processing}
              </th>
              <th scope="col" className="px-3 py-3 text-left">
                {ADMIN_DOCUMENTS.columns.uploader}
              </th>
              <th scope="col" className="px-3 py-3 text-right">
                <span className="sr-only">
                  {ADMIN_DOCUMENTS.columns.actions}
                </span>
              </th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => {
              const effective = effectiveBadge(doc.effective_status);
              const description = deleteBlockedReason(
                doc,
                blocked.has(doc.doc_id),
              );
              return (
                <tr
                  key={doc.doc_id}
                  id={`doc-${doc.doc_id}`}
                  className="border-t border-divider align-top"
                >
                  <td className="px-3 py-3">
                    <DocumentCell doc={doc} />
                  </td>
                  <td className="px-3 py-3 break-words">{doc.law_id}</td>
                  <td className="px-3 py-3">
                    {domainLabel(labels, doc.domain)}
                  </td>
                  <td className="px-3 py-3 whitespace-nowrap">
                    {formatDateICT(doc.effective_date)}
                  </td>
                  <td className="px-3 py-3">
                    <StatusBadge tone={effective.tone} className="whitespace-nowrap">
                      {effective.label}
                    </StatusBadge>
                  </td>
                  <td className="px-3 py-3">
                    <ProcessingState doc={doc} />
                  </td>
                  <td className="px-3 py-3">
                    <UploaderCell doc={doc} />
                  </td>
                  <td className="px-3 py-3 text-right">
                    <div className="flex flex-col items-end gap-1">
                      <DeleteButton
                        doc={doc}
                        description={description}
                        idSuffix="row"
                        onRequest={onRequestDelete}
                      />
                      {alert?.docId === doc.doc_id ? (
                        <p
                          role="alert"
                          className="max-w-56 text-left text-caption text-destructive"
                        >
                          {alert.message}
                        </p>
                      ) : null}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function DocumentCard({
  doc,
  labels,
  blocked,
  alert,
  onRequestDelete,
}: {
  doc: DocumentSummary;
  labels: Map<string, string>;
  blocked: ReadonlySet<string>;
  alert: DeleteAlert | null;
  onRequestDelete: (doc: DocumentSummary, trigger: HTMLButtonElement) => void;
}) {
  const effective = effectiveBadge(doc.effective_status);
  const description = deleteBlockedReason(doc, blocked.has(doc.doc_id));
  return (
    <div className="rounded-2xl border border-border bg-surface p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-body font-semibold break-words">{doc.title_vi}</p>
          <Unindexed pages={doc.pages_unindexed} />
          <SearchCheck check={doc.search_check} />
          {description ? (
            <p
              aria-hidden="true"
              className="mt-1 text-caption text-muted-foreground"
            >
              {ADMIN_DOCUMENTS.deleteBlockedHint}
            </p>
          ) : null}
        </div>
        <div className="flex flex-col items-end gap-1">
          <DeleteButton
            doc={doc}
            description={description}
            idSuffix="card"
            onRequest={onRequestDelete}
          />
          {alert?.docId === doc.doc_id ? (
            <p
              role="alert"
              className="text-right text-caption text-destructive"
            >
              {alert.message}
            </p>
          ) : null}
        </div>
      </div>
      <dl className="mt-3 grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-2 text-body-sm">
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.lawId}
        </dt>
        <dd className="break-words">{doc.law_id}</dd>
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.domain}
        </dt>
        <dd>{domainLabel(labels, doc.domain)}</dd>
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.effectiveFrom}
        </dt>
        <dd>{formatDateICT(doc.effective_date)}</dd>
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.effectiveStatus}
        </dt>
        <dd>
          <StatusBadge tone={effective.tone} className="whitespace-nowrap">{effective.label}</StatusBadge>
        </dd>
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.processing}
        </dt>
        <dd>
          <ProcessingState doc={doc} />
        </dd>
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.uploader}
        </dt>
        <dd>
          <UploaderCell doc={doc} />
        </dd>
      </dl>
    </div>
  );
}

function DocumentsCards({
  documents,
  labels,
  blocked,
  alert,
  onRequestDelete,
}: {
  documents: DocumentSummary[];
  labels: Map<string, string>;
  blocked: ReadonlySet<string>;
  alert: DeleteAlert | null;
  onRequestDelete: (doc: DocumentSummary, trigger: HTMLButtonElement) => void;
}) {
  return (
    <div
      id="admin-documents-cards-region"
      role="region"
      aria-label={ADMIN_DOCUMENTS.regionLabel}
      tabIndex={0}
      className="flex flex-col gap-3 rounded-xl lg:hidden"
    >
      {documents.map((doc) => (
        <DocumentCard
          key={doc.doc_id}
          doc={doc}
          labels={labels}
          blocked={blocked}
          alert={alert}
          onRequestDelete={onRequestDelete}
        />
      ))}
    </div>
  );
}

export function DocumentsTable() {
  const [query, setQuery] = useState("");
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
  const deleteTriggerRef = useRef<HTMLButtonElement | null>(null);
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

  function retry() {
    void loadDocuments();
    void loadDomains();
  }

  function requestDelete(doc: DocumentSummary, trigger: HTMLButtonElement) {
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
  const matches = needle ? documents.filter((doc) =>
    normalizeSearchText(doc.title_vi).includes(needle) || normalizeSearchText(doc.law_id).includes(needle),
  ) : documents;

  const subline = ADMIN_DOCUMENTS.subline(
    corpusAsOf ? formatDateICT(corpusAsOf) : null,
  );

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 ref={headingRef} tabIndex={-1} className="text-display">
            {ADMIN_DOCUMENTS.title}
          </h1>
          <Button asChild className="min-h-touch-target">
            <Link href={ADMIN_ROUTES.upload}>
              {ADMIN_DOCUMENTS.uploadAction}
            </Link>
          </Button>
        </div>
        <p className="text-body text-muted-foreground">{subline}</p>
      </div>

      {state === "loading" ? (
        <div
          role="status"
          aria-busy="true"
          className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4"
        >
          <span className="sr-only">{ADMIN_DOCUMENTS.loading}</span>
          {[0, 1, 2].map((index) => (
            <Skeleton key={index} className="h-14 rounded-lg" />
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
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <label
                htmlFor="admin-documents-search"
                className="text-label font-semibold"
              >
                {ADMIN_DOCUMENTS.searchLabel}
              </label>
              <Input
                ref={searchRef}
                id="admin-documents-search"
                type="search"
                placeholder={ADMIN_DOCUMENTS.search}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                className="min-h-touch-target w-full max-w-sm"
              />
            </div>
            {needle && matches.length > 0 ? (
              <p role="status" className="text-body-sm text-muted-foreground">
                {ADMIN_DOCUMENTS.matchCount(matches.length)}
              </p>
            ) : null}
          </div>
          {needle && matches.length === 0 ? (
            <div
              id="admin-documents-no-results"
              role="status"
              className="flex flex-col gap-4 rounded-2xl border border-dashed border-divider bg-surface p-6"
            >
              <p className="text-body text-muted-foreground">
                {ADMIN_DOCUMENTS.noResults(query.trim())}
              </p>
              <Button
                type="button"
                variant="outline"
                className="min-h-touch-target self-start"
                onClick={() => {
                  setQuery("");
                  searchRef.current?.focus();
                }}
              >
                {ADMIN_DOCUMENTS.clearSearch}
              </Button>
            </div>
          ) : (
            <>
              <DocumentsTableMarkup
                documents={matches}
                labels={labels}
                blocked={blocked}
                alert={deleteAlert}
                onRequestDelete={requestDelete}
              />
              <DocumentsCards
                documents={matches}
                labels={labels}
                blocked={blocked}
                alert={deleteAlert}
                onRequestDelete={requestDelete}
              />
            </>
          )}
        </>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title={
          deleteTarget ? ADMIN_DOCUMENTS.deleteTitle(deleteTarget.title_vi) : ""
        }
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
