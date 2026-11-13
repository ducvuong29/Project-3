"use client";

import { useEffect, useId, useRef, useState } from "react";

import { ClauseHighlight } from "@/components/citizen/clause-highlight";
import { SourceBadge } from "@/components/citizen/source-badge";
import type { Citation } from "@/lib/api-types";
import { fetchArticle, openPdf, useArticle } from "@/lib/citizen/source";
import { formatDateICT } from "@/lib/format";
import { SOURCE_VIEWER } from "@/lib/strings";

type SourceViewerProps = {
  citation: Citation;
  variant: "column" | "dialog";
  headingId: string;
  onClose?: () => void;
  selection?: number;
};

const FOCUS_RING =
  "outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50";

export function SourceViewer({
  citation,
  variant,
  headingId,
  onClose,
  selection,
}: SourceViewerProps) {
  const { state, retry } = useArticle(citation);
  const regionRef = useRef<HTMLDivElement>(null);
  const [pdfHref, setPdfHref] = useState<string | null>(null);
  const [pdfError, setPdfError] = useState(false);
  const pdfPending = useRef(false);
  const pdfErrorId = useId();
  const article = state.status === "ready" ? state.article : null;

  // A new selection starts at the top of the text.
  useEffect(() => {
    regionRef.current?.scrollTo?.(0, 0);
    setPdfHref(null);
    setPdfError(false);
  }, [citation, selection]);

  // Heading falls back to the citation while loading or when the title is empty.
  const heading = article?.article_title || citation.display;

  function handlePdfClick(event: React.MouseEvent<HTMLAnchorElement>) {
    if (
      !article ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    // One probe at a time: a second plain click must not open another tab.
    if (pdfPending.current) return;
    pdfPending.current = true;
    setPdfError(false);
    const win = window.open("about:blank");
    const url = pdfHref ?? article.pdf_url;
    void openPdf(win, url, async () => (await fetchArticle(citation)).pdf_url)
      .then((outcome) => {
        if (outcome.result === "failed") setPdfError(true);
        else if (outcome.result === "blocked") setPdfHref(outcome.url);
      })
      .catch(() => setPdfError(true))
      .finally(() => {
        pdfPending.current = false;
      });
  }

  return (
    <div
      className={`flex min-h-0 flex-1 flex-col ${
        variant === "column"
          ? "rounded-2xl border border-border bg-surface"
          : ""
      }`}
    >
      <div className="flex items-start gap-3 px-4 pt-4 sm:px-5 sm:pt-5">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          {variant === "column" ? (
            <p className="text-caption-strong text-muted-foreground">
              {SOURCE_VIEWER.overline}
            </p>
          ) : null}
          <h2
            id={headingId}
            tabIndex={-1}
            data-source-heading
            className={`text-title break-words text-foreground ${FOCUS_RING}`}
          >
            {heading}
          </h2>
          {article?.title_vi ? (
            <p className="text-caption break-words text-muted-foreground">
              {article.title_vi}
            </p>
          ) : null}
          {article ? (
            <>
              <p className="text-caption break-words text-muted-foreground">
                {SOURCE_VIEWER.metadata(
                  article.doc_number,
                  formatDateICT(article.effective_date),
                )}
              </p>
              <SourceBadge status={article.effective_status} />
            </>
          ) : null}
        </div>
        {variant === "dialog" ? (
          <button
            type="button"
            onClick={onClose}
            className={`min-h-touch-target min-w-touch-target shrink-0 rounded-lg border border-border-strong bg-surface px-3 text-label text-foreground ${FOCUS_RING}`}
          >
            {SOURCE_VIEWER.close}
          </button>
        ) : null}
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-3 px-4 py-4 sm:px-5">
        {state.status === "loading" || state.status === "idle" ? (
          <div aria-busy="true" className="flex flex-col gap-2">
            <span className="sr-only">{SOURCE_VIEWER.loading}</span>
            {["w-full", "w-11/12", "w-full", "w-3/4"].map((width, index) => (
              <div
                key={index}
                aria-hidden="true"
                className={`h-4 rounded-md bg-surface-muted motion-safe:animate-pulse ${width}`}
              />
            ))}
          </div>
        ) : null}
        {state.status === "error" ? (
          <div className="flex flex-col items-start gap-2">
            <p className="text-body-sm text-foreground">
              {SOURCE_VIEWER.error}
            </p>
            <button
              type="button"
              onClick={retry}
              className={`min-h-touch-target rounded-lg border border-border-strong bg-surface px-4 text-label text-foreground ${FOCUS_RING}`}
            >
              {SOURCE_VIEWER.retry}
            </button>
          </div>
        ) : null}
        {state.status === "deleted" ? (
          <p className="text-body-sm text-foreground">
            {SOURCE_VIEWER.deleted}
          </p>
        ) : null}
        {article ? (
          <>
            <div
              ref={regionRef}
              role="region"
              tabIndex={0}
              aria-label={SOURCE_VIEWER.viewport}
              className={`min-h-0 flex-1 overflow-y-auto rounded-md border border-border p-3 ${FOCUS_RING}`}
            >
              <ClauseHighlight
                text={article.text}
                span={
                  article.article_ids.length > 1 ? null : article.clause_span
                }
                clause={citation.clause}
              />
            </div>
            <a
              href={pdfHref ?? article.pdf_url}
              target="_blank"
              rel="noopener noreferrer"
              aria-describedby={pdfError ? pdfErrorId : undefined}
              onClick={handlePdfClick}
              className={`flex min-h-12 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-surface px-4 text-center text-label text-foreground ${FOCUS_RING}`}
            >
              {SOURCE_VIEWER.pdfAction}
            </a>
            {pdfError ? (
              <p
                id={pdfErrorId}
                role="alert"
                className="text-body-sm text-foreground"
              >
                {SOURCE_VIEWER.error}
              </p>
            ) : null}
          </>
        ) : null}
      </div>
    </div>
  );
}
