"use client";

import { Check, ChevronDown, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { motion } from "motion/react";
import { useId, useState, type ReactNode } from "react";

import { RowMenu } from "@/components/admin/row-menu";
import { StatusBadge } from "@/components/admin/status-badge";
import {
  deleteBlockedReason,
  domainLabel,
  effectiveBadge,
  formatDateICT,
  processingBadge,
  processingJobHref,
  searchCheckBadge,
} from "@/lib/admin/documents";
import type { DocumentSummary, SearchCheckSummary } from "@/lib/api-types";
import { transition } from "@/lib/motion";
import { ADMIN_DOCUMENTS } from "@/lib/strings";
import { cn } from "@/lib/utils";

export type DeleteAlert = { docId: string; message: string };

type ListProps = {
  documents: DocumentSummary[];
  labels: Map<string, string>;
  blocked: ReadonlySet<string>;
  alert: DeleteAlert | null;
  // True only while the first load is revealing; rows then fade in staggered.
  intro: boolean;
  onRequestDelete: (doc: DocumentSummary, trigger: HTMLElement) => void;
};

// Missing data is a dash for sighted users and a phrase for screen readers.
function Missing() {
  return (
    <>
      <span aria-hidden="true">{ADMIN_DOCUMENTS.missing}</span>
      <span className="sr-only">{ADMIN_DOCUMENTS.missingSr}</span>
    </>
  );
}

function orMissing(value: string | null | undefined): ReactNode {
  return value && value.trim() ? value : <Missing />;
}

function SearchCheck({ check }: { check: SearchCheckSummary | null | undefined }) {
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
  if (!badge) return <Missing />;
  const content = (
    <StatusBadge tone={badge.tone} className="whitespace-nowrap">
      {badge.label}
    </StatusBadge>
  );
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

function EffectiveState({ doc }: { doc: DocumentSummary }) {
  const badge = effectiveBadge(doc.effective_status);
  return (
    <div className="flex flex-col items-start gap-1">
      <StatusBadge tone={badge.tone} className="whitespace-nowrap">
        {badge.label}
      </StatusBadge>
      <span className="text-caption text-muted-foreground">
        {ADMIN_DOCUMENTS.effectiveSince(formatDateICT(doc.effective_date))}
      </span>
    </div>
  );
}

// Title (2-line clamp, full text in the title attribute) with the document
// number under it, so long law titles keep the room.
function TitleCell({
  doc,
  alert,
}: {
  doc: DocumentSummary;
  alert: DeleteAlert | null;
}) {
  return (
    <div className="min-w-0">
      <p
        title={doc.title_vi}
        className="line-clamp-2 text-body-sm font-semibold break-words"
      >
        {doc.title_vi}
      </p>
      <p className="mt-0.5 text-caption break-words text-muted-foreground">
        {orMissing(doc.law_id)}
      </p>
      {doc.pages_unindexed > 0 ? (
        <p className="mt-1 text-caption text-warn">
          {ADMIN_DOCUMENTS.unindexed(doc.pages_unindexed)}
        </p>
      ) : null}
      <SearchCheck check={doc.search_check} />
      {alert?.docId === doc.doc_id ? (
        <p role="alert" className="mt-1 text-caption text-destructive">
          {alert.message}
        </p>
      ) : null}
    </div>
  );
}

function UploaderCell({ doc }: { doc: DocumentSummary }) {
  return (
    <>
      <span className="block break-words">{orMissing(doc.uploaded_by)}</span>
      <span className="block text-caption text-muted-foreground">
        {formatDateICT(doc.uploaded_at)}
      </span>
    </>
  );
}

function menuFor(
  doc: DocumentSummary,
  blocked: ReadonlySet<string>,
  onRequestDelete: ListProps["onRequestDelete"],
) {
  return (
    <RowMenu
      doc={doc}
      processing={processingBadge(doc.status, doc.latest_job_status)}
      blockedReason={deleteBlockedReason(doc, blocked.has(doc.doc_id))}
      onRequestDelete={onRequestDelete}
    />
  );
}

const rowDelay = (index: number) => Math.min(index, 8) * 0.03;

const TH = "px-3 py-3 text-left font-medium";

function DocumentsTableMarkup({
  documents,
  labels,
  blocked,
  alert,
  intro,
  onRequestDelete,
}: ListProps) {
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
          <thead className="border-b border-border bg-surface-muted text-caption text-muted-foreground">
            <tr>
              <th scope="col" className={cn(TH, "w-[36%]")}>
                {ADMIN_DOCUMENTS.columns.document}
              </th>
              <th scope="col" className={TH}>
                {ADMIN_DOCUMENTS.columns.effectiveStatus}
              </th>
              <th scope="col" className={TH}>
                {ADMIN_DOCUMENTS.columns.processing}
              </th>
              <th scope="col" className={TH}>
                {ADMIN_DOCUMENTS.columns.domain}
              </th>
              <th scope="col" className={TH}>
                {ADMIN_DOCUMENTS.columns.uploader}
              </th>
              <th scope="col" className="px-3 py-3 text-right">
                <span className="sr-only">{ADMIN_DOCUMENTS.columns.actions}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc, index) => (
              <motion.tr
                key={doc.doc_id}
                id={`doc-${doc.doc_id}`}
                initial={intro ? { opacity: 0 } : false}
                animate={{ opacity: 1 }}
                transition={{ ...transition.base, delay: rowDelay(index) }}
                className="border-t border-divider align-top first:border-t-0 hover:bg-surface-muted/50"
              >
                <td className="px-3 py-3">
                  <TitleCell doc={doc} alert={alert} />
                </td>
                <td className="px-3 py-3">
                  <EffectiveState doc={doc} />
                </td>
                <td className="px-3 py-3">
                  <ProcessingState doc={doc} />
                </td>
                <td className="px-3 py-3">
                  {doc.domain ? domainLabel(labels, doc.domain) : <Missing />}
                </td>
                <td className="px-3 py-3">
                  <UploaderCell doc={doc} />
                </td>
                <td className="px-3 py-2 text-right">
                  {menuFor(doc, blocked, onRequestDelete)}
                </td>
              </motion.tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// Narrow screens: title, number and both statuses stay visible; the rest sits
// behind a disclosure so nothing is lost.
function DocumentCard({
  doc,
  labels,
  blocked,
  alert,
  index,
  intro,
  onRequestDelete,
}: Omit<ListProps, "documents"> & { doc: DocumentSummary; index: number }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  return (
    <motion.div
      initial={intro ? { opacity: 0 } : false}
      animate={{ opacity: 1 }}
      transition={{ ...transition.base, delay: rowDelay(index) }}
      className="rounded-2xl border border-border bg-surface p-4"
    >
      <div className="flex items-start justify-between gap-2">
        <TitleCell doc={doc} alert={alert} />
        <div className="-mt-2 -mr-2">{menuFor(doc, blocked, onRequestDelete)}</div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <StatusBadge
          tone={effectiveBadge(doc.effective_status).tone}
          className="whitespace-nowrap"
        >
          {effectiveBadge(doc.effective_status).label}
        </StatusBadge>
        <ProcessingState doc={doc} />
      </div>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="mt-3 flex min-h-touch-target items-center gap-1 rounded-md text-body-sm font-semibold text-primary"
      >
        {open ? ADMIN_DOCUMENTS.hideDetails : ADMIN_DOCUMENTS.details}
        <ChevronDown
          aria-hidden="true"
          className={cn("size-4 transition-transform", open && "rotate-180")}
        />
      </button>
      <dl
        id={panelId}
        hidden={!open}
        className="mt-1 grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-2 text-body-sm"
      >
        <dt className="text-muted-foreground">{ADMIN_DOCUMENTS.columns.lawId}</dt>
        <dd className="break-words">{orMissing(doc.law_id)}</dd>
        <dt className="text-muted-foreground">{ADMIN_DOCUMENTS.columns.domain}</dt>
        <dd>{doc.domain ? domainLabel(labels, doc.domain) : <Missing />}</dd>
        <dt className="text-muted-foreground">
          {ADMIN_DOCUMENTS.columns.effectiveFrom}
        </dt>
        <dd>{formatDateICT(doc.effective_date)}</dd>
        <dt className="text-muted-foreground">{ADMIN_DOCUMENTS.columns.uploader}</dt>
        <dd>
          <UploaderCell doc={doc} />
        </dd>
      </dl>
    </motion.div>
  );
}

function DocumentsCards(props: ListProps) {
  const { documents, ...rest } = props;
  return (
    <div
      id="admin-documents-cards-region"
      role="region"
      aria-label={ADMIN_DOCUMENTS.regionLabel}
      tabIndex={0}
      className="flex flex-col gap-3 rounded-xl lg:hidden"
    >
      {documents.map((doc, index) => (
        <DocumentCard key={doc.doc_id} doc={doc} index={index} {...rest} />
      ))}
    </div>
  );
}

export function DocumentsList(props: ListProps) {
  return (
    <>
      <DocumentsTableMarkup {...props} />
      <DocumentsCards {...props} />
    </>
  );
}
