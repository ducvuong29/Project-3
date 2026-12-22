"use client";

import { ExternalLink, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useState, type ReactNode } from "react";

import { ReviewActions } from "@/components/admin/review-actions";
import { StatusBadge } from "@/components/admin/status-badge";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { canApprove } from "@/lib/admin/review";
import { apiFetch } from "@/lib/api";
import type {
  CrawlCandidateDetail,
  DomainOption,
  RelationGroup,
} from "@/lib/api-types";
import { formatDateICT } from "@/lib/format";
import { ADMIN_REVIEW } from "@/lib/strings";

type PanelState =
  | { kind: "loading" }
  | { kind: "error" }
  | { kind: "ready"; detail: CrawlCandidateDetail };

function Meta({ label, value }: { label: string; value: ReactNode }) {
  if (value === null || value === undefined || value === "") return null;
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-caption text-muted-foreground">{label}</dt>
      <dd className="text-body-sm break-words">{value}</dd>
    </div>
  );
}

function Relations({ title, groups }: { title: string; groups: RelationGroup[] }) {
  if (groups.length === 0) return null;
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-label font-semibold">{title}</h3>
      <ul className="flex flex-col gap-2">
        {groups.map((group) => (
          <li key={group.code} className="text-body-sm">
            <span className="font-semibold">
              {ADMIN_REVIEW.panel.relationGroup(group.code, group.count)}
            </span>
            <ul className="mt-1 flex flex-col gap-0.5 text-muted-foreground">
              {group.items.slice(0, 5).map((relation, index) => (
                <li key={relation.id ?? index} className="line-clamp-2">
                  {relation.name}
                  {relation.issue_date
                    ? ` (${formatDateICT(relation.issue_date)})`
                    : ""}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Body({
  detail,
  labels,
  domains,
  busy,
  onApprove,
  onReject,
}: {
  detail: CrawlCandidateDetail;
  labels: Map<string, string>;
  domains: DomainOption[];
  busy: boolean;
  onApprove: (domain: string | null) => void;
  onReject: (reason: string | null) => void;
}) {
  const { relations } = detail;
  const hasRelations = relations.outgoing.length + relations.incoming.length > 0;
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap gap-1">
        <StatusBadge tone="not-yet">
          {labels.get(detail.suggested_domain) ?? detail.suggested_domain}
        </StatusBadge>
        <StatusBadge tone="processing">{ADMIN_REVIEW.status[detail.status]}</StatusBadge>
        {detail.already_in_corpus ? (
          <StatusBadge tone="warn">{ADMIN_REVIEW.inCorpus}</StatusBadge>
        ) : null}
      </div>
      {detail.status === "failed" && detail.failure_code ? (
        <p className="text-body-sm text-destructive">
          {ADMIN_REVIEW.failureCode(detail.failure_code)}
        </p>
      ) : null}
      <section className="flex flex-col gap-3">
        <h3 className="text-label font-semibold">{ADMIN_REVIEW.panel.metadata}</h3>
        <dl className="grid gap-3 sm:grid-cols-2">
          <Meta label={ADMIN_REVIEW.columns.lawId} value={detail.law_id} />
          <Meta label={ADMIN_REVIEW.columns.docType} value={detail.doc_type_name} />
          <Meta label={ADMIN_REVIEW.columns.agency} value={detail.agency_name} />
          <Meta
            label={ADMIN_REVIEW.panel.issueDate}
            value={detail.issue_date ? formatDateICT(detail.issue_date) : null}
          />
          <Meta
            label={ADMIN_REVIEW.panel.effectiveDate}
            value={detail.effective_date ? formatDateICT(detail.effective_date) : null}
          />
          <Meta
            label={ADMIN_REVIEW.panel.expiryDate}
            value={detail.expiry_date ? formatDateICT(detail.expiry_date) : null}
          />
          <Meta label={ADMIN_REVIEW.columns.effect} value={detail.eff_status} />
          <Meta label={ADMIN_REVIEW.panel.nArticles} value={detail.n_articles} />
          <Meta label={ADMIN_REVIEW.panel.portalId} value={detail.portal_id} />
          <Meta label={ADMIN_REVIEW.panel.reviewedBy} value={detail.reviewed_by} />
        </dl>
      </section>
      <section className="flex flex-col gap-2">
        {hasRelations ? (
          <>
            <Relations title={ADMIN_REVIEW.panel.outgoing} groups={relations.outgoing} />
            <Relations title={ADMIN_REVIEW.panel.incoming} groups={relations.incoming} />
          </>
        ) : (
          <p className="text-body-sm text-muted-foreground">
            {ADMIN_REVIEW.panel.noRelations}
          </p>
        )}
      </section>
      <section className="flex flex-col gap-2">
        <h3 className="text-label font-semibold">{ADMIN_REVIEW.panel.preview}</h3>
        {detail.preview_available && detail.preview_lines.length > 0 ? (
          <>
            <div
              tabIndex={0}
              className="max-h-72 overflow-y-auto rounded-control bg-surface-muted p-3 text-body-sm"
            >
              {detail.preview_lines.map((line, index) => (
                <p key={index} className="break-words">
                  {line}
                </p>
              ))}
            </div>
            {detail.preview_total_lines > detail.preview_lines.length ? (
              <p className="text-caption text-muted-foreground">
                {ADMIN_REVIEW.panel.previewMore(
                  detail.preview_lines.length,
                  detail.preview_total_lines,
                )}
              </p>
            ) : null}
          </>
        ) : (
          <p className="text-body-sm text-muted-foreground">
            {ADMIN_REVIEW.panel.previewUnavailable}
          </p>
        )}
        <a
          href={detail.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-touch-target items-center gap-2 self-start text-body-sm text-primary underline underline-offset-4"
        >
          <ExternalLink aria-hidden="true" className="size-4" />
          {ADMIN_REVIEW.panel.source}
        </a>
      </section>
      {canApprove(detail.status) ? (
        <section
          aria-label={
            detail.status === "failed"
              ? ADMIN_REVIEW.panel.actionsRetry
              : ADMIN_REVIEW.panel.actions
          }
          className="flex flex-col gap-2 border-t border-divider pt-4"
        >
          <ReviewActions
            domains={domains}
            disabled={busy}
            allowReject={detail.status === "pending"}
            onApprove={onApprove}
            onReject={onReject}
          />
        </section>
      ) : null}
    </div>
  );
}

// Side drawer: Radix Dialog (focus trap, Esc, focus return) fixed to the right
// edge. It loads the candidate detail itself and hands approve/reject back to
// the queue, which owns the confirmation and the request.
export function ReviewPanel({
  candidateId,
  title,
  labels,
  domains,
  busy,
  onClose,
  onApprove,
  onReject,
}: {
  candidateId: string | null;
  title: string;
  labels: Map<string, string>;
  domains: DomainOption[];
  busy: boolean;
  onClose: () => void;
  onApprove: (domain: string | null) => void;
  onReject: (reason: string | null) => void;
}) {
  const [state, setState] = useState<PanelState>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!candidateId) return;
    const controller = new AbortController();
    setState({ kind: "loading" });
    apiFetch<CrawlCandidateDetail>(
      `/v1/admin/crawl-candidates/${encodeURIComponent(candidateId)}`,
      { signal: controller.signal },
    ).then(
      (detail) => {
        if (!controller.signal.aborted) setState({ kind: "ready", detail });
      },
      () => {
        if (!controller.signal.aborted) setState({ kind: "error" });
      },
    );
    return () => controller.abort();
  }, [candidateId, attempt]);

  return (
    <Dialog.Root
      open={candidateId !== null}
      onOpenChange={(next) => {
        if (!next) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-scrim motion-safe:animate-[cc-fade_var(--cc-duration-dialog)_var(--cc-ease-out)_both]" />
        <Dialog.Content className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col gap-4 overflow-y-auto border-l border-border bg-surface p-6 shadow-overlay">
          <div className="flex items-start justify-between gap-4">
            <Dialog.Title className="text-title break-words">{title}</Dialog.Title>
            <Dialog.Close asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={ADMIN_REVIEW.panel.close}
              >
                <X aria-hidden="true" />
              </Button>
            </Dialog.Close>
          </div>
          <Dialog.Description className="sr-only">
            {ADMIN_REVIEW.panel.description}
          </Dialog.Description>
          {state.kind === "loading" ? (
            <div role="status" aria-busy="true" className="flex flex-col gap-3">
              <span className="sr-only">{ADMIN_REVIEW.panel.loading}</span>
              <Skeleton className="h-4 w-1/2" />
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-32 w-full" />
            </div>
          ) : state.kind === "error" ? (
            <div className="flex flex-col gap-3">
              <AlertMessage message={ADMIN_REVIEW.panel.loadError} />
              <Button
                type="button"
                variant="outline"
                className="min-h-touch-target self-start"
                onClick={() => setAttempt((value) => value + 1)}
              >
                {ADMIN_REVIEW.retry}
              </Button>
            </div>
          ) : (
            <Body
              detail={state.detail}
              labels={labels}
              domains={domains}
              busy={busy}
              onApprove={onApprove}
              onReject={onReject}
            />
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
