"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { Dropzone } from "@/components/admin/dropzone";
import { AdminPageHeader } from "@/components/admin/page-header";
import { Field } from "@/components/admin/field";
import { IngestProgress } from "@/components/admin/ingest-progress";
import { UploadProgress } from "@/components/admin/upload-progress";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { clearUploadDraft, readUploadDraft, writeUploadDraft } from "@/lib/admin/draft";
import {
  DOC_TYPES,
  emptyUploadInput,
  sha256Hex,
  successionFilled,
  toDocumentCreateRequest,
  validateFile,
  validateUpload,
  type UploadField,
  type UploadInput,
} from "@/lib/admin/upload";
import { ApiEnvelopeError, ApiNetworkError, apiFetch, putFile } from "@/lib/api";
import type {
  DocumentCreateResponse,
  DocumentDetail,
  DomainOption,
  DomainsResponse,
  ExistingDocument,
  JobStatusResponse,
  LawCheckResponse,
  UploadUrlResponse,
} from "@/lib/api-types";
import { ADMIN_ROUTES, UPLOAD, UPLOAD_ALERTS } from "@/lib/strings";
import { cn } from "@/lib/utils";

const POLL_MS = 2000;

const SELECT_CLASS =
  "min-h-touch-target w-full min-w-0 rounded-control border border-border-strong bg-surface px-3 py-1 text-base aria-invalid:border-destructive aria-invalid:ring-destructive/20 disabled:cursor-not-allowed disabled:opacity-50 md:text-sm";

const TEXTAREA_CLASS =
  "w-full min-w-0 rounded-control border border-border-strong bg-surface px-3 py-2 text-base aria-invalid:border-destructive aria-invalid:ring-destructive/20 md:text-sm";

const QUESTION_FIELDS = {
  0: { question: "test_question_1", expected_article: "test_expected_1" },
  1: { question: "test_question_2", expected_article: "test_expected_2" },
} as const satisfies Record<
  0 | 1,
  Record<"question" | "expected_article", UploadField>
>;

type ScalarField = Exclude<keyof UploadInput, "test_questions">;

type DomainsState = "loading" | "ready" | "error";

export function UploadForm({ resumeJobId }: { resumeJobId: string | null }) {
  const [input, setInput] = useState<UploadInput>(emptyUploadInput);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [errors, setErrors] = useState<
    Partial<Record<UploadField, string>>
  >({});
  const [alert, setAlert] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploadPercent, setUploadPercent] = useState<number | null>(null);
  const [duplicate, setDuplicate] = useState<ExistingDocument | null>(null);
  const [confirmDoc, setConfirmDoc] = useState<ExistingDocument | null>(null);
  const [job, setJob] = useState<JobStatusResponse | null>(() =>
    resumeJobId
      ? { job_id: resumeJobId, doc_id: "", state: "queued" }
      : null,
  );
  const [pagesUnindexed, setPagesUnindexed] = useState<number | null>(null);

  const [domains, setDomains] = useState<DomainOption[]>([]);
  const [domainsState, setDomainsState] = useState<DomainsState>("loading");

  const busyRef = useRef(false);
  const draftReadyRef = useRef(false);
  const alertRef = useRef<HTMLDivElement>(null);
  const progressRef = useRef<HTMLDivElement>(null);
  const confirmResolveRef = useRef<((confirmed: boolean) => void) | null>(null);

  const loadDomains = useCallback(async () => {
    setDomainsState("loading");
    try {
      const data = await apiFetch<DomainsResponse>("/v1/domains");
      setDomains(data.domains);
      setDomainsState("ready");
    } catch {
      setDomainsState("error");
    }
  }, []);

  useEffect(() => {
    void loadDomains();
  }, [loadDomains]);

  // Draft restore is a mount effect so the server and the first client render
  // agree; persistence starts only after the stored draft has been applied.
  useEffect(() => {
    if (draftReadyRef.current) writeUploadDraft(input);
  }, [input]);

  useEffect(() => {
    const stored = readUploadDraft();
    if (stored) setInput(stored);
    draftReadyRef.current = true;
  }, []);

  const jobId = job?.job_id ?? null;
  const terminal = job?.state === "done" || job?.state === "failed";

  useEffect(() => {
    if (!jobId || terminal) return;
    // Capture the narrowed id: the closure must not re-read the nullable state.
    const pollId = jobId;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    async function tick() {
      try {
        const next = await apiFetch<JobStatusResponse>(
          `/v1/jobs/${encodeURIComponent(pollId)}`,
        );
        if (cancelled) return;
        setJob(next);
        setPollError(null);
        if (next.state !== "done" && next.state !== "failed") {
          timer = setTimeout(() => void tick(), POLL_MS);
        }
      } catch (error) {
        if (cancelled) return;
        setPollError(
          error instanceof ApiNetworkError
            ? UPLOAD_ALERTS.pollNetwork
            : error instanceof ApiEnvelopeError
              ? error.message_vi
              : UPLOAD_ALERTS.generic,
        );
        // A non-retryable envelope (stale ?job=, revoked session) can never
        // recover: stop polling and return to the form instead of locking it.
        if (error instanceof ApiEnvelopeError && !error.retryable) {
          setJob(null);
          setJobParam(null);
          return;
        }
        timer = setTimeout(() => void tick(), POLL_MS);
      }
    }

    void tick();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [jobId, terminal]);

  const doneDocId =
    job?.state === "done" && job.doc_id ? job.doc_id : null;

  useEffect(() => {
    if (!doneDocId) return;
    clearUploadDraft();
    let cancelled = false;
    apiFetch<DocumentDetail>(`/v1/documents/${doneDocId}`)
      .then((detail) => {
        if (!cancelled) setPagesUnindexed(detail.pages_unindexed);
      })
      .catch(() => {
        if (!cancelled) setPagesUnindexed(null);
      });
    return () => {
      cancelled = true;
    };
  }, [doneDocId]);

  // A submit error renders beside the submit button; move focus to it so the
  // failure is announced where the user is looking, not left on <body>.
  useEffect(() => {
    if (alert) alertRef.current?.focus();
  }, [alert]);

  // The ingest card sits above the (long) form; bring it on screen when a new
  // job starts. Focus stays on the submit button.
  useEffect(() => {
    if (!jobId) return;
    const node = progressRef.current;
    if (!node || typeof node.scrollIntoView !== "function") return;
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)")
      .matches;
    node.scrollIntoView({
      block: "start",
      behavior: reduce ? "auto" : "smooth",
    });
  }, [jobId]);

  function setField(key: ScalarField, value: string) {
    setInput((previous) => ({ ...previous, [key]: value }));
    clearError(key);
  }

  function setQuestion(
    index: 0 | 1,
    key: "question" | "expected_article",
    value: string,
  ) {
    setInput((previous) => ({
      ...previous,
      test_questions: previous.test_questions.map((row, rowIndex) =>
        rowIndex === index ? { ...row, [key]: value } : row,
      ),
    }));
    clearError(QUESTION_FIELDS[index][key]);
  }

  function clearError(field: UploadField) {
    setErrors((previous) => {
      if (!(field in previous)) return previous;
      const next = { ...previous };
      delete next[field];
      return next;
    });
  }

  function selectFile(next: File) {
    const error = validateFile(next);
    if (error) {
      setFileError(error);
      return;
    }
    setFileError(null);
    // A file chosen after a finished job starts a clean card instead of
    // attaching to the old outcome.
    if (job && (job.state === "done" || job.state === "failed")) {
      setJob(null);
      setPagesUnindexed(null);
      setJobParam(null);
      setDuplicate(null);
      setPollError(null);
      setAlert(null);
    }
    setFile(next);
  }

  function clearFile() {
    setFile(null);
    setFileError(null);
  }

  function setJobParam(nextJobId: string | null) {
    const url = new URL(window.location.href);
    if (nextJobId) url.searchParams.set("job", nextJobId);
    else url.searchParams.delete("job");
    window.history.replaceState(null, "", `${url.pathname}${url.search}`);
  }

  function askReplace(existing: ExistingDocument): Promise<boolean> {
    setConfirmDoc(existing);
    return new Promise((resolve) => {
      confirmResolveRef.current = resolve;
    });
  }

  function settleConfirm(confirmed: boolean) {
    const resolve = confirmResolveRef.current;
    confirmResolveRef.current = null;
    setConfirmDoc(null);
    resolve?.(confirmed);
  }

  function resetForm() {
    setFile(null);
    setFileError(null);
    setInput(emptyUploadInput());
    setErrors({});
    setAlert(null);
    setPollError(null);
    setDuplicate(null);
    setJob(null);
    setPagesUnindexed(null);
    setJobParam(null);
    window.setTimeout(() => document.getElementById("file-picker")?.focus(), 0);
  }

  async function runSubmit() {
    if (busyRef.current || !file) return;
    // A live or finished job locks the form; only a failed job may be retried.
    if (job && job.state !== "failed") return;

    const issues = validateUpload(input);
    if (issues.length > 0) {
      const next: Partial<Record<UploadField, string>> = {};
      for (const issue of issues) {
        if (!next[issue.field]) next[issue.field] = issue.message;
      }
      setErrors(next);
      setAlert(null);
      const first = document.getElementById(issues[0].field);
      if (first && "disabled" in first && (first as HTMLInputElement).disabled) {
        // A disabled domain select cannot take focus; land on its retry
        // action when present, otherwise on the section heading.
        (
          document.getElementById("domain-retry") ??
          document.getElementById("meta-section")
        )?.focus();
      } else {
        first?.focus();
      }
      return;
    }

    setErrors({});
    setAlert(null);
    setPollError(null);
    setDuplicate(null);
    busyRef.current = true;
    setBusy(true);

    try {
      let replacesDocId: string | undefined;
      if (!successionFilled(input)) {
        const check = await apiFetch<LawCheckResponse>(
          `/v1/documents/check?law_id=${encodeURIComponent(input.law_id.trim())}`,
        );
        if (check.existing) {
          const confirmed = await askReplace(check.existing);
          if (!confirmed) return;
          replacesDocId = check.existing.doc_id;
        }
      }

      // Only now discard the previous failed job: cancelling the replace
      // confirmation above must leave its failure details intact.
      setJob(null);
      setPagesUnindexed(null);
      setJobParam(null);

      setUploadPercent(0);
      const contentHash = await sha256Hex(file);
      const issued = await apiFetch<UploadUrlResponse>(
        "/v1/documents/upload-url",
        {
          method: "POST",
          body: JSON.stringify({
            file_name: file.name,
            file_size: file.size,
            content_hash: contentHash,
          }),
        },
      );
      await putFile(issued.upload_url, file, (fraction) =>
        setUploadPercent(fraction * 100),
      );
      setUploadPercent(null);

      const created = await apiFetch<
        DocumentCreateResponse | ExistingDocument
      >("/v1/documents", {
        method: "POST",
        body: JSON.stringify(
          toDocumentCreateRequest(input, {
            docId: issued.doc_id,
            replacesDocId,
          }),
        ),
      });

      if ("job_id" in created) {
        setJob({
          job_id: created.job_id,
          doc_id: issued.doc_id,
          state: "queued",
        });
        setJobParam(created.job_id);
      } else {
        setDuplicate(created);
      }
    } catch (error) {
      if (error instanceof ApiNetworkError)
        setAlert(UPLOAD_ALERTS.uploadNetwork);
      else if (error instanceof ApiEnvelopeError) {
        setAlert(
          error.status === 507
            ? UPLOAD_ALERTS.storageFull
            : error.message_vi,
        );
      } else setAlert(UPLOAD_ALERTS.generic);
    } finally {
      busyRef.current = false;
      setBusy(false);
      setUploadPercent(null);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void runSubmit();
  }

  const jobLive = job !== null && !terminal;
  const showMeta = file !== null && !doneDocId;

  return (
    <>
      <div className="flex flex-col gap-6">
        <AdminPageHeader
          title={UPLOAD.title}
          description={UPLOAD.subline}
          action={
            <Button asChild variant="outline">
              <Link href={ADMIN_ROUTES.home}>{UPLOAD.backToStore}</Link>
            </Button>
          }
        />

        <form noValidate onSubmit={handleSubmit}>
          <fieldset
            disabled={busy || jobLive}
            className="m-0 min-w-0 border-0 p-0"
          >
          <div
            className={cn(
              "flex flex-col gap-6",
              showMeta
                ? "lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] lg:items-start"
                : "lg:max-w-reading",
            )}
          >
            <section
              aria-labelledby="file-section"
              className="flex min-w-0 flex-col gap-4 rounded-2xl bg-surface-muted p-4 sm:p-6"
            >
              <h2 id="file-section" className="text-body font-semibold">
                {UPLOAD.fileSection}
              </h2>
              <Dropzone
                file={file}
                error={fileError}
                disabled={busy || jobLive}
                showNext={!job}
                onSelect={selectFile}
                onClear={clearFile}
              />

              {duplicate ? (
                <div
                  role="status"
                  className="flex flex-col gap-1 rounded-2xl border border-border bg-surface p-4"
                >
                  <p className="text-body font-semibold">{UPLOAD.duplicateTitle}</p>
                  <p className="text-body-sm">{duplicate.title_vi}</p>
                  <Link
                    href={`${ADMIN_ROUTES.home}#doc-${duplicate.doc_id}`}
                    className="self-start text-body-sm font-semibold text-primary underline underline-offset-4"
                  >
                    {UPLOAD.viewDocument}
                  </Link>
                </div>
              ) : null}

              {pollError ? <AlertMessage message={pollError} /> : null}

              {job ? (
                <div ref={progressRef} className="scroll-mt-4">
                  <IngestProgress
                    job={job}
                    fileName={file?.name ?? ""}
                    pagesUnindexed={pagesUnindexed}
                    onRetry={() => void runSubmit()}
                    retryDisabled={!file || busy}
                    doneActions={
                      <>
                        <Button asChild className="min-h-touch-target">
                          <Link
                            href={`${ADMIN_ROUTES.home}#doc-${doneDocId}`}
                          >
                            {UPLOAD.viewInStore}
                          </Link>
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          className="min-h-touch-target"
                          onClick={resetForm}
                        >
                          {UPLOAD.uploadAnother}
                        </Button>
                      </>
                    }
                  />
                </div>
              ) : null}
            </section>

            {showMeta ? (
              <section
                aria-labelledby="meta-section"
                className="flex min-w-0 flex-col gap-4 rounded-2xl border border-border bg-surface p-4"
              >
                <h2
                  id="meta-section"
                  tabIndex={-1}
                  className="text-body font-semibold"
                >
                  {UPLOAD.metaSection}
                </h2>

                <div className="grid gap-4 lg:grid-cols-2">
                  <Field
                    id="title_vi"
                    label={UPLOAD.labels.title_vi}
                    error={errors.title_vi}
                    className="lg:col-span-2"
                  >
                    {(control) => (
                      <Input
                        {...control}
                        value={input.title_vi}
                        onChange={(event) =>
                          setField("title_vi", event.target.value)
                        }
                      />
                    )}
                  </Field>

                  <Field
                    id="law_id"
                    label={UPLOAD.labels.law_id}
                    error={errors.law_id}
                  >
                    {(control) => (
                      <Input
                        {...control}
                        value={input.law_id}
                        onChange={(event) =>
                          setField("law_id", event.target.value)
                        }
                      />
                    )}
                  </Field>

                  <Field
                    id="doc_type"
                    label={UPLOAD.labels.doc_type}
                    error={errors.doc_type}
                  >
                    {(control) => (
                      <select
                        {...control}
                        className={SELECT_CLASS}
                        value={input.doc_type}
                        onChange={(event) =>
                          setField("doc_type", event.target.value)
                        }
                      >
                        <option value="">{UPLOAD.selectPlaceholder}</option>
                        {DOC_TYPES.map((value) => (
                          <option key={value} value={value}>
                            {UPLOAD.docTypeLabels[value]}
                          </option>
                        ))}
                      </select>
                    )}
                  </Field>

                  <Field
                    id="domain"
                    label={UPLOAD.labels.domain}
                    error={errors.domain}
                  >
                    {(control) => (
                      <div className="flex flex-col gap-2">
                        <select
                          {...control}
                          className={SELECT_CLASS}
                          value={input.domain}
                          disabled={domainsState !== "ready"}
                          onChange={(event) =>
                            setField("domain", event.target.value)
                          }
                        >
                          <option value="">
                            {domainsState === "loading"
                              ? UPLOAD.domainLoading
                              : UPLOAD.selectPlaceholder}
                          </option>
                          {domains.map((option) => (
                            <option key={option.value} value={option.value}>
                              {option.label}
                            </option>
                          ))}
                        </select>
                        {domainsState === "error" ? (
                          <div className="flex flex-wrap items-center gap-2">
                            <p
                              role="alert"
                              className="text-caption text-destructive"
                            >
                              {UPLOAD.domainError}
                            </p>
                            <Button
                              id="domain-retry"
                              type="button"
                              variant="outline"
                              className="min-h-touch-target"
                              onClick={() => void loadDomains()}
                            >
                              {UPLOAD.retry}
                            </Button>
                          </div>
                        ) : null}
                      </div>
                    )}
                  </Field>

                  <Field
                    id="issued_date"
                    label={UPLOAD.labels.issued_date}
                    error={errors.issued_date}
                  >
                    {(control) => (
                      <Input
                        {...control}
                        type="date"
                        value={input.issued_date}
                        onChange={(event) =>
                          setField("issued_date", event.target.value)
                        }
                      />
                    )}
                  </Field>

                  <Field
                    id="effective_date"
                    label={UPLOAD.labels.effective_date}
                    error={errors.effective_date}
                  >
                    {(control) => (
                      <Input
                        {...control}
                        type="date"
                        value={input.effective_date}
                        onChange={(event) =>
                          setField("effective_date", event.target.value)
                        }
                      />
                    )}
                  </Field>

                  <Field
                    id="expiry_date"
                    label={UPLOAD.labels.expiry_date}
                    error={errors.expiry_date}
                    optional
                  >
                    {(control) => (
                      <Input
                        {...control}
                        type="date"
                        value={input.expiry_date}
                        onChange={(event) =>
                          setField("expiry_date", event.target.value)
                        }
                      />
                    )}
                  </Field>

                  <p className="text-caption text-muted-foreground lg:col-span-2">
                    {UPLOAD.effectiveNote}
                  </p>

                  <fieldset className="flex min-w-0 flex-col gap-3 lg:col-span-2">
                    <legend className="text-label">
                      {UPLOAD.labels.succession}
                    </legend>
                    <div className="grid gap-4 lg:grid-cols-2">
                      <Field
                        id="succeeds_law_id"
                        label={UPLOAD.labels.succeeds_law_id}
                        error={errors.succeeds_law_id}
                      >
                        {(control) => (
                          <Input
                            {...control}
                            value={input.succeeds_law_id}
                            onChange={(event) =>
                              setField(
                                "succeeds_law_id",
                                event.target.value,
                              )
                            }
                          />
                        )}
                      </Field>
                      <Field
                        id="succeeds_expiry_date"
                        label={UPLOAD.labels.succeeds_expiry_date}
                        error={errors.succeeds_expiry_date}
                      >
                        {(control) => (
                          <Input
                            {...control}
                            type="date"
                            value={input.succeeds_expiry_date}
                            onChange={(event) =>
                              setField(
                                "succeeds_expiry_date",
                                event.target.value,
                              )
                            }
                          />
                        )}
                      </Field>
                    </div>
                  </fieldset>

                  {([0, 1] as const).map((index) => {
                    const row = input.test_questions[index];
                    const fields = QUESTION_FIELDS[index];
                    const legend =
                      index === 0
                        ? UPLOAD.labels.test_question_1
                        : UPLOAD.labels.test_question_2;
                    return (
                      <fieldset
                        key={index}
                        className="flex min-w-0 flex-col gap-3 rounded-xl border border-border p-3 lg:col-span-2"
                      >
                        <legend className="px-1 text-label">{legend}</legend>
                        <Field
                          id={fields.question}
                          label={UPLOAD.labels.question}
                          error={errors[fields.question]}
                        >
                          {(control) => (
                            <textarea
                              {...control}
                              rows={2}
                              value={row.question}
                              onChange={(event) =>
                                setQuestion(
                                  index,
                                  "question",
                                  event.target.value,
                                )
                              }
                              className={TEXTAREA_CLASS}
                            />
                          )}
                        </Field>
                        <Field
                          id={fields.expected_article}
                          label={UPLOAD.labels.expected_article}
                          error={errors[fields.expected_article]}
                        >
                          {(control) => (
                            <>
                              <Input
                                {...control}
                                value={row.expected_article}
                                placeholder={
                                  UPLOAD.expectedArticlePlaceholder
                                }
                                onChange={(event) =>
                                  setQuestion(
                                    index,
                                    "expected_article",
                                    event.target.value,
                                  )
                                }
                              />
                              <p className="text-caption text-muted-foreground">
                                {UPLOAD.expectedArticleHint}
                              </p>
                            </>
                          )}
                        </Field>
                      </fieldset>
                    );
                  })}
                </div>

                <div className="flex flex-col gap-3">
                  {uploadPercent !== null ? (
                    <UploadProgress percent={uploadPercent} />
                  ) : null}
                  {alert ? (
                    <div id="submit-error">
                      <AlertMessage message={alert} ref={alertRef} />
                    </div>
                  ) : null}
                  <div className="flex justify-end">
                    <Button
                      type="submit"
                      className="min-h-touch-target"
                      aria-disabled={busy || jobLive ? true : undefined}
                      aria-describedby={alert ? "submit-error" : undefined}
                      onClick={(event) => {
                        if (busy || jobLive) event.preventDefault();
                      }}
                    >
                      {busy ? UPLOAD.submitting : UPLOAD.submit}
                    </Button>
                  </div>
                </div>
              </section>
            ) : null}
          </div>
          </fieldset>
        </form>
      </div>

      <ConfirmDialog
        open={confirmDoc !== null}
        title={UPLOAD.confirmTitle}
        body={confirmDoc ? UPLOAD.confirmBody(confirmDoc.title_vi) : ""}
        cancelLabel={UPLOAD.cancel}
        confirmLabel={UPLOAD.confirmReplace}
        onCancel={() => settleConfirm(false)}
        onConfirm={() => settleConfirm(true)}
      />
    </>
  );
}
