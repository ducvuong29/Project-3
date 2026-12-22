"use client";

import { useEffect, useId, useRef, useState } from "react";

import { ClauseHighlight } from "@/components/citizen/clause-highlight";
import { SourceBadge } from "@/components/citizen/source-badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Citation } from "@/lib/api-types";
import { fetchArticle, openPdf, useArticle } from "@/lib/citizen/source";
import { formatDateICT } from "@/lib/format";
import { SOURCE_VIEWER } from "@/lib/strings";

type SourceViewerProps = {
  citation: Citation;
  variant: "column" | "dialog";
  headingId: string;
  onClose?: () => void;
  // Bumps when the same chip is selected again, so the pane scrolls back to
  // the cited passage. The column and the dialog both pass it.
  selection?: number;
};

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
  const [announcement, setAnnouncement] = useState("");
  const pdfPending = useRef<symbol | null>(null);
  const pdfErrorId = useId();
  const article = state.status === "ready" ? state.article : null;
  const clauseNo = /\d+/.exec(citation.clause ?? "")?.[0];
  const loading = state.status === "loading" || state.status === "idle";

  useEffect(() => {
    setPdfHref(null);
    setPdfError(false);
    pdfPending.current = null;
  }, [citation, selection]);

  useEffect(() => {
    const pane = regionRef.current;
    if (!article || !pane) return;
    const mark = pane.querySelector<HTMLElement>("[data-cited-clause]");
    const top = mark
      ? mark.getBoundingClientRect().top - pane.getBoundingClientRect().top + pane.scrollTop
      : 0;
    // Keep introductory context when the clause already fits on the first page;
    // otherwise centre the cited clause in the pane. Smooth unless reduced.
    const height = mark?.offsetHeight ?? 0;
    const fits = top + height <= pane.clientHeight;
    const target = fits
      ? 0
      : Math.max(0, top - (pane.clientHeight - height) / 2);
    const reduce =
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches === true;
    pane.scrollTo?.({ top: target, behavior: reduce ? "auto" : "smooth" });
  }, [article, selection]);

  // Heading falls back to the citation while loading or when the title is empty.
  const heading = article?.article_title || citation.display;

  // One polite live region: loading, loaded, error, deleted and PDF failure
  // replace this text. The loaded state announces the article title, so a
  // screen reader hears what arrived instead of a generic "loaded".
  useEffect(() => {
    if (loading) setAnnouncement(SOURCE_VIEWER.loading);
    else if (state.status === "error") setAnnouncement(SOURCE_VIEWER.error);
    else if (state.status === "deleted") setAnnouncement(SOURCE_VIEWER.deleted);
    else if (article) setAnnouncement(article.article_title || citation.display);
  }, [loading, state.status, article, citation.display, selection]);

  useEffect(() => {
    if (pdfError) setAnnouncement(SOURCE_VIEWER.pdfFailed);
  }, [pdfError]);

  // A deleted document still carries the stored citation header; the API
  // returns no article text for it, so the citation display above the note is
  // the saved excerpt the conversation kept.
  const metadata = article
    ? SOURCE_VIEWER.metadata(
        article.doc_number,
        formatDateICT(article.effective_date),
      )
    : state.status === "deleted"
      ? SOURCE_VIEWER.metadata(
          citation.doc_number,
          formatDateICT(citation.effective_date),
        )
      : null;

  function handlePdfClick(event: React.MouseEvent<HTMLAnchorElement>) {
    if (
      !article?.pdf_url ||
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
    const request = Symbol();
    pdfPending.current = request;
    setPdfError(false);
    const win = window.open("about:blank");
    const url = pdfHref ?? article.pdf_url;
    void openPdf(win, url, async () => {
      const fresh = (await fetchArticle(citation)).pdf_url;
      if (!fresh) throw new Error("article has no pdf_url");
      return fresh;
    })
      .then((outcome) => {
        if (pdfPending.current !== request) return;
        if (outcome.result === "failed") setPdfError(true);
        else if (outcome.result === "blocked") setPdfHref(outcome.url);
      })
      .catch(() => {
        if (pdfPending.current === request) setPdfError(true);
      })
      .finally(() => {
        if (pdfPending.current === request) pdfPending.current = null;
      });
  }

  return (
    <>
      {/* Outside the aria-busy panel so the loading message is announced
          instead of being held until the fetch settles. */}
      <p
        role="status"
        aria-live="polite"
        aria-atomic="true"
        className="sr-only"
      >
        {announcement}
      </p>
      <div
        aria-busy={loading}
        className={`flex min-h-0 min-w-0 flex-1 flex-col ${
          variant === "column"
            ? "rounded-2xl border border-border bg-surface-muted"
            : ""
        }`}
      >
        <div
          className={`flex shrink-0 items-start gap-3 px-4 pt-4 sm:px-5 sm:pt-5 ${
            variant === "dialog" ? "sticky top-0 z-10 bg-surface" : ""
          }`}
        >
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            {variant === "column" ? (
              <p className="text-overline text-muted-foreground">
                {SOURCE_VIEWER.overline}
              </p>
            ) : null}
            <h2
              id={headingId}
              tabIndex={-1}
              data-source-heading
              className="legal-title break-words text-foreground"
            >
              {heading}
            </h2>
            {article?.title_vi ? (
              <p className="text-caption break-words text-muted-foreground">
                {article.title_vi}
              </p>
            ) : null}
            {metadata ? (
              <p className="text-caption break-words text-muted-foreground">
                {metadata}
              </p>
            ) : null}
            {article ? (
              <div className="flex flex-wrap items-center gap-2">
                {clauseNo ? (
                  <span className="inline-flex w-fit rounded-full bg-primary-tint px-2 py-1 text-caption font-semibold text-primary">
                    {SOURCE_VIEWER.clauseLabel(clauseNo)}
                  </span>
                ) : null}
                <SourceBadge status={article.effective_status} />
              </div>
            ) : null}
          </div>
          {onClose ? (
            <Button
              type="button"
              variant="outline"
              onClick={onClose}
              className="min-h-touch-target min-w-touch-target shrink-0"
            >
              {SOURCE_VIEWER.close}
            </Button>
          ) : null}
        </div>

        <div className="flex min-h-0 flex-1 flex-col gap-3 px-4 py-4 sm:px-5">
          {loading ? (
            <div className="flex flex-col gap-2">
              {["w-full", "w-11/12", "w-full", "w-3/4"].map((width, index) => (
                <Skeleton key={index} className={`h-4 ${width}`} />
              ))}
            </div>
          ) : null}
          {state.status === "error" ? (
            <div className="flex flex-col items-start gap-2">
              <p className="text-body-sm text-foreground">
                {SOURCE_VIEWER.error}
              </p>
              <Button
                type="button"
                variant="outline"
                onClick={retry}
                className="min-h-touch-target"
              >
                {SOURCE_VIEWER.retry}
              </Button>
            </div>
          ) : null}
          {state.status === "deleted" ? (
            <div className="flex flex-col gap-1">
              <p className="text-body-sm font-semibold text-foreground">
                {SOURCE_VIEWER.deleted}
              </p>
              <p className="text-body-sm text-muted-foreground">
                {SOURCE_VIEWER.deletedNote}
              </p>
            </div>
          ) : null}
          {article ? (
            <>
              <div
                ref={regionRef}
                role="region"
                tabIndex={0}
                aria-label={SOURCE_VIEWER.viewport}
                className="min-h-0 flex-1 overflow-x-hidden overflow-y-auto rounded-md border border-border bg-surface p-3 sm:p-4"
              >
                <ClauseHighlight
                  text={article.text}
                  span={
                    article.article_ids.length > 1 ? null : article.clause_span
                  }
                  clause={citation.clause}
                  pulseKey={selection}
                />
              </div>
              {/* An html source without a url has no original to open: show
                  no action instead of a dead link or a PDF fallback. */}
              {article.source_kind === "html" && !article.source_url ? null : (
                <Button
                  asChild
                  variant="outline"
                  size="lg"
                  className="min-h-touch-target shrink-0 text-center whitespace-normal"
                >
                  {article.source_kind === "html" ? (
                    <a
                      href={article.source_url ?? undefined}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {SOURCE_VIEWER.officialAction}
                    </a>
                  ) : (
                    <a
                      href={pdfHref ?? article.pdf_url ?? undefined}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-describedby={pdfError ? pdfErrorId : undefined}
                      onClick={handlePdfClick}
                    >
                      {SOURCE_VIEWER.pdfAction}
                    </a>
                  )}
                </Button>
              )}
              {pdfError ? (
                <p id={pdfErrorId} className="text-body-sm text-foreground">
                  {SOURCE_VIEWER.pdfFailed}
                </p>
              ) : null}
            </>
          ) : null}
        </div>
      </div>
    </>
  );
}
