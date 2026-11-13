"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiEnvelopeError, apiFetch } from "@/lib/api";
import type { ArticleResponse, Citation, ClauseSpan } from "@/lib/api-types";
import { SOURCE_VIEWER } from "@/lib/strings";

// Port of api/rag/citations.py normalize_clause: "khoản 2" / "k2" -> "k2".
export function normalizeClause(clause: string | null | undefined) {
  const match = /^(?:khoản\s*|k)([1-9]\d*)$/i.exec((clause ?? "").trim());
  return match ? `k${match[1]}` : null;
}

export type ClauseParts = {
  before: string;
  mark: string | null;
  after: string;
};

// Offsets are code points, so slice through Array.from. A span that is out of
// range or names a different Khoan than the citation is never highlighted.
export function splitClause(
  text: string,
  span: ClauseSpan | null | undefined,
  clause: string | null | undefined,
): ClauseParts {
  const plain = { before: text, mark: null, after: "" };
  if (!span || clause == null) return plain;
  const chars = Array.from(text);
  const { start_char: start, end_char: end } = span;
  const valid =
    Number.isInteger(start) &&
    Number.isInteger(end) &&
    0 <= start &&
    start < end &&
    end <= chars.length;
  if (!valid || span.clause_id !== normalizeClause(clause)) {
    console.error("source viewer: clause_span contract violation", {
      clause_id: span.clause_id,
      start_char: start,
      end_char: end,
    });
    return plain;
  }
  return {
    before: chars.slice(0, start).join(""),
    mark: chars.slice(start, end).join(""),
    after: chars.slice(end).join(""),
  };
}

const ICT_ISO = new Intl.DateTimeFormat("en-CA", {
  timeZone: "Asia/Ho_Chi_Minh",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

// expiry_date is the last day in force: expired once today (ICT) is later.
export function isExpiredToday(
  expiry: string | null | undefined,
  now: Date,
): boolean {
  if (!expiry) return false;
  return expiry.slice(0, 10) < ICT_ISO.format(now);
}

// Backend display_accessible already ends with the open suffix; the expired
// badge text goes before it, and the suffix is never duplicated.
export function chipAccessibleName(citation: Citation, expired: boolean) {
  const suffix = SOURCE_VIEWER.openSuffix;
  const base = citation.display_accessible || `${citation.display}. ${suffix}`;
  if (!expired) return base;
  const label = SOURCE_VIEWER.effective.expired;
  if (base.endsWith(suffix)) {
    const head = base.slice(0, -suffix.length).trim();
    return `${head} ${label}. ${suffix}`;
  }
  return `${base} ${label}.`;
}

export function fetchArticle(citation: Citation, signal?: AbortSignal) {
  const query = citation.clause
    ? `?clause=${encodeURIComponent(citation.clause)}`
    : "";
  return apiFetch<ArticleResponse>(
    `/v1/articles/${citation.chunk_id}${query}`,
    { signal },
  );
}

export type ArticleState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ready"; article: ArticleResponse }
  | { status: "deleted" }
  | { status: "error" };

// One fetch per selection; a new selection or unmount aborts the previous one
// and its result is dropped by checking the signal (apiFetch maps aborts to
// ApiNetworkError, so the error type cannot tell an abort apart).
export function useArticle(citation: Citation | null) {
  const [attempt, setAttempt] = useState(0);
  const [held, setHeld] = useState<{
    citation: Citation | null;
    state: ArticleState;
  }>({ citation: null, state: { status: "idle" } });

  useEffect(() => {
    const setState = (state: ArticleState) => setHeld({ citation, state });
    if (!citation) {
      setState({ status: "idle" });
      return;
    }
    const controller = new AbortController();
    setState({ status: "loading" });
    fetchArticle(citation, controller.signal)
      .then((article) => {
        if (controller.signal.aborted) return;
        setState({ status: "ready", article });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setState(
          error instanceof ApiEnvelopeError && error.status === 404
            ? { status: "deleted" }
            : { status: "error" },
        );
      });
    return () => controller.abort();
  }, [citation, attempt]);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);
  // State that belongs to a previous selection is never shown for this one.
  const state: ArticleState = !citation
    ? { status: "idle" }
    : held.citation === citation
      ? held.state
      : { status: "loading" };
  return { state, retry };
}

type Probe = "ok" | "denied" | "unknown";

async function probe(url: string): Promise<Probe> {
  try {
    const response = await fetch(url.split("#")[0], {
      headers: { Range: "bytes=0-0" },
    });
    if (response.ok) return "ok";
    if (response.status >= 400 && response.status < 500) return "denied";
    return "unknown";
  } catch {
    return "unknown";
  }
}

export type PdfOutcome = {
  result: "opened" | "blocked" | "failed";
  url: string;
};

function navigate(win: Window | null, url: string): "opened" | "blocked" {
  if (win) {
    win.opener = null;
    win.location.href = url;
    return "opened";
  }
  return window.open(url, "_blank", "noopener") ? "opened" : "blocked";
}

// Probe the signed URL (it may have expired since the article was loaded); on a
// 4xx refetch once. A probe that cannot answer (network/CORS) navigates anyway.
// `win` is the tab the click handler opened synchronously, or null if blocked.
export async function openPdf(
  win: Window | null,
  pdfUrl: string,
  refetchUrl: () => Promise<string>,
): Promise<PdfOutcome> {
  let url = pdfUrl;
  if ((await probe(url)) === "denied") {
    try {
      url = await refetchUrl();
    } catch {
      win?.close();
      return { result: "failed", url: pdfUrl };
    }
    if ((await probe(url)) === "denied") {
      win?.close();
      return { result: "failed", url };
    }
  }
  return { result: navigate(win, url), url };
}
