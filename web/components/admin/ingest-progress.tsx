"use client";

import { Check, CircleAlert } from "lucide-react";

import { ProgressBar } from "@/components/admin/progress-bar";
import { StatusBadge } from "@/components/admin/status-badge";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import type { JobStatusResponse } from "@/lib/api-types";
import { FILE_ERRORS, UPLOAD } from "@/lib/strings";
import { cn } from "@/lib/utils";
import type { ReactNode } from "react";

const STAGE_INDEX: Record<string, number> = {
  fetch: 0,
  gate: 0,
  parse: 1,
  chunk: 1,
  tokenize: 1,
  embed: 2,
  persist: 2,
  index: 2,
  verify: 3,
  ready: 3,
};

export function stageIndexFor(
  state: JobStatusResponse["state"],
  stage: string | null | undefined,
): number {
  if (state === "done") return UPLOAD.stages.length - 1;
  if (state === "queued") return 0;
  const index = stage ? STAGE_INDEX[stage] : undefined;
  return index ?? 0;
}

// Real percentage only: the worker writes `progress` per stage. Without it the
// bar stays indeterminate and the stage list names where the job is.
export function reportedProgress(job: JobStatusResponse): number | null {
  if (job.state === "done") return 100;
  return typeof job.progress === "number" ? job.progress : null;
}

function detailValue(value: unknown): string {
  if (typeof value === "string") return value;
  if (value === null || value === undefined) return "";
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

type IngestProgressProps = {
  job: JobStatusResponse;
  fileName: string;
  pagesUnindexed: number | null;
  onRetry: () => void;
  retryDisabled: boolean;
  // Next steps shown once the job is done (view the document, upload another).
  doneActions?: ReactNode;
};

export function IngestProgress({
  job,
  fileName,
  pagesUnindexed,
  onRetry,
  retryDisabled,
  doneActions,
}: IngestProgressProps) {
  const current = stageIndexFor(job.state, job.stage);
  const value = reportedProgress(job);
  const currentLabel = UPLOAD.stages[current] ?? UPLOAD.stages[0];
  const failed = job.state === "failed";
  const done = job.state === "done";
  const name = fileName.trim() || UPLOAD.fileFallback;
  const detail = job.detail ? Object.entries(job.detail) : [];
  // Real state only: a job exists, so the file is uploaded; ready means done.
  const phases = [
    { key: "uploaded", label: UPLOAD.phases.uploaded, done: true, current: false },
    {
      key: "processing",
      label: UPLOAD.phases.processing,
      done: done,
      current: !done,
    },
    { key: "ready", label: UPLOAD.phases.ready, done: false, current: done },
  ];

  return (
    <section
      aria-labelledby="ingest-title"
      className="flex flex-col gap-4 rounded-2xl border border-border bg-surface p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="ingest-title" className="text-body font-semibold">
          {UPLOAD.progressLabel}
        </h2>
        {done ? (
          <StatusBadge tone="ready">
            <Check aria-hidden="true" className="size-3.5" />
            {UPLOAD.ready}
          </StatusBadge>
        ) : null}
      </div>

      <ol
        aria-label={UPLOAD.phasesLabel}
        className="flex flex-wrap items-center gap-x-2 gap-y-1 text-body-sm"
      >
        {phases.map((phase, index) => (
          <li
            key={phase.key}
            aria-current={phase.current ? "step" : undefined}
            className={cn(
              "flex items-center gap-2",
              phase.done ? "text-ok" : phase.current ? "font-semibold text-foreground" : "text-muted-foreground",
              phase.current && failed && "text-destructive",
            )}
          >
            {phase.done ? <Check aria-hidden="true" className="size-4" /> : null}
            {phase.label}
            {index < phases.length - 1 ? (
              <span aria-hidden="true" className="text-border-strong">/</span>
            ) : null}
          </li>
        ))}
      </ol>

      <ol className="flex flex-col gap-2">
        {UPLOAD.stages.map((label, index) => {
          const complete = done || index < current;
          const active = !done && index === current;
          return (
            <li
              key={label}
              className={cn(
                "flex items-center gap-2 text-body-sm",
                complete && "text-ok",
                active && !failed && "font-semibold text-primary",
                active && failed && "font-semibold text-destructive",
                !complete && !active && "text-muted-foreground",
              )}
            >
              {complete ? (
                <Check aria-hidden="true" className="size-4 shrink-0" />
              ) : (
                <span
                  aria-hidden="true"
                  className={cn(
                    "size-2 shrink-0 rounded-full",
                    active
                      ? failed
                        ? "bg-destructive"
                        : "bg-primary"
                      : "bg-divider",
                  )}
                />
              )}
              {label}
            </li>
          );
        })}
      </ol>

      <ProgressBar
        value={failed ? null : value}
        label={UPLOAD.progressLabel}
        valueText={currentLabel}
      />
      {!done && !failed && value === null ? (
        <p className="text-caption text-muted-foreground">{UPLOAD.processingNote}</p>
      ) : null}

      {done ? (
        <div className="flex flex-col gap-2">
          <p role="status" className="text-body-sm">
            {UPLOAD.done}
          </p>
          {pagesUnindexed !== null && pagesUnindexed > 0 ? (
            <p className="flex items-start gap-2 rounded-xl bg-warn-tint p-3 text-body-sm text-warn">
              <CircleAlert
                aria-hidden="true"
                className="mt-0.5 size-4 shrink-0"
              />
              {UPLOAD.unindexed(pagesUnindexed)}
            </p>
          ) : null}
          {doneActions ? (
            <div className="flex flex-wrap gap-2">{doneActions}</div>
          ) : null}
        </div>
      ) : null}

      {failed ? (
        <div className="flex flex-col gap-3">
          <p role="alert" className="text-body-sm font-semibold text-destructive">
            {UPLOAD.failed}
          </p>
          {job.failure_code === "no_text_layer" ? (
            <AlertMessage message={FILE_ERRORS.scanned(name)} />
          ) : null}
          {job.failure_code === "file_too_large" ? (
            <AlertMessage message={FILE_ERRORS.rejected(name)} />
          ) : null}
          {job.failure_code || detail.length > 0 ? (
            <dl className="flex flex-col gap-1 rounded-xl border border-border bg-surface-muted p-3 text-caption">
              {job.failure_code ? (
                <div className="flex flex-wrap gap-2">
                  <dt className="font-semibold">{UPLOAD.failureCode}</dt>
                  <dd className="break-words text-muted-foreground">
                    {job.failure_code}
                  </dd>
                </div>
              ) : null}
              {detail.map(([key, entry]) => (
                <div key={key} className="flex flex-wrap gap-2">
                  <dt className="font-semibold">{key}</dt>
                  <dd className="break-words text-muted-foreground">
                    {detailValue(entry)}
                  </dd>
                </div>
              ))}
            </dl>
          ) : null}
          <Button
            type="button"
            className="min-h-touch-target self-start"
            onClick={onRetry}
            disabled={retryDisabled}
          >
            {UPLOAD.retry}
          </Button>
        </div>
      ) : null}
    </section>
  );
}
