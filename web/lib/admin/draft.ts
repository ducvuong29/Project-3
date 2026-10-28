// Metadata survives a reload or an expired session in sessionStorage. The
// selected File is never part of the draft and must be re-selected.
import type { TestQuestionInput, UploadInput } from "@/lib/admin/upload";

export const UPLOAD_DRAFT_KEY = "can-cu.admin.upload-draft";

function sessionStore(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.sessionStorage;
  } catch {
    return null;
  }
}

function isString(value: unknown): value is string {
  return typeof value === "string";
}

function parseDraft(raw: string): UploadInput | null {
  let data: unknown;
  try {
    data = JSON.parse(raw) as unknown;
  } catch {
    return null;
  }
  if (!data || typeof data !== "object") return null;
  const record = data as Record<string, unknown>;
  const scalarKeys = [
    "title_vi",
    "law_id",
    "doc_type",
    "domain",
    "issued_date",
    "effective_date",
    "expiry_date",
    "succeeds_law_id",
    "succeeds_expiry_date",
  ] as const;
  if (!scalarKeys.every((key) => isString(record[key]))) return null;
  const questions = record.test_questions;
  if (!Array.isArray(questions) || questions.length !== 2) return null;
  const rows: TestQuestionInput[] = [];
  for (const item of questions) {
    if (!item || typeof item !== "object") return null;
    const row = item as Record<string, unknown>;
    if (!isString(row.question) || !isString(row.expected_article)) return null;
    rows.push({
      question: row.question,
      expected_article: row.expected_article,
    });
  }
  return {
    title_vi: record.title_vi as string,
    law_id: record.law_id as string,
    doc_type: record.doc_type as string,
    domain: record.domain as string,
    issued_date: record.issued_date as string,
    effective_date: record.effective_date as string,
    expiry_date: record.expiry_date as string,
    succeeds_law_id: record.succeeds_law_id as string,
    succeeds_expiry_date: record.succeeds_expiry_date as string,
    test_questions: rows,
  };
}

export function readUploadDraft(store: Storage | null = sessionStore()) {
  if (!store) return null;
  try {
    const raw = store.getItem(UPLOAD_DRAFT_KEY);
    return raw ? parseDraft(raw) : null;
  } catch {
    return null;
  }
}

export function writeUploadDraft(
  input: UploadInput,
  store: Storage | null = sessionStore(),
): void {
  if (!store) return;
  try {
    store.setItem(UPLOAD_DRAFT_KEY, JSON.stringify(input));
  } catch {
    // Quota or privacy mode: the form still works without a draft.
  }
}

export function clearUploadDraft(store: Storage | null = sessionStore()): void {
  if (!store) return;
  try {
    store.removeItem(UPLOAD_DRAFT_KEY);
  } catch {
    // Nothing to clear.
  }
}
