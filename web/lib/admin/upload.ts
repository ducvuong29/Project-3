// Pure upload rules: file gate, metadata validation, and the exact
// DocumentCreateRequest mapping. No React and no network here.
import type { DocumentCreateRequest } from "@/lib/api-types";
import { FILE_ERRORS, UPLOAD_ERRORS } from "@/lib/strings";

export const MAX_FILE_BYTES = 52_428_800;

// The one accepted format; the picker, the gate and the shown limits read this.
export const ACCEPTED_MIME = "application/pdf";
export const ACCEPTED_LABEL = "PDF";

export const DOC_TYPES = ["luat", "nghi_dinh", "thong_tu", "other"] as const;

export type TestQuestionInput = {
  question: string;
  expected_article: string;
};

export type UploadInput = {
  title_vi: string;
  law_id: string;
  doc_type: string;
  domain: string;
  issued_date: string;
  effective_date: string;
  expiry_date: string;
  succeeds_law_id: string;
  succeeds_expiry_date: string;
  test_questions: TestQuestionInput[];
};

export type UploadField =
  | "title_vi"
  | "law_id"
  | "doc_type"
  | "domain"
  | "issued_date"
  | "effective_date"
  | "expiry_date"
  | "succeeds_law_id"
  | "succeeds_expiry_date"
  | "test_question_1"
  | "test_expected_1"
  | "test_question_2"
  | "test_expected_2";

export type UploadIssue = {
  field: UploadField;
  message: string;
};

export function emptyUploadInput(): UploadInput {
  return {
    title_vi: "",
    law_id: "",
    doc_type: "",
    domain: "",
    issued_date: "",
    effective_date: "",
    expiry_date: "",
    succeeds_law_id: "",
    succeeds_expiry_date: "",
    test_questions: [
      { question: "", expected_article: "" },
      { question: "", expected_article: "" },
    ],
  };
}

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;

// A real calendar day in YYYY-MM-DD form (2025-02-30 is not a date).
export function isIsoDate(value: string): boolean {
  const match = ISO_DATE.exec(value);
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (month < 1 || month > 12 || day < 1) return false;
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
  );
}

export function validateFile(
  file: Pick<File, "name" | "size" | "type">,
): string | null {
  if (
    file.type !== ACCEPTED_MIME ||
    !file.name.toLowerCase().endsWith(".pdf")
  ) {
    return FILE_ERRORS.wrongType(file.name);
  }
  if (file.size > MAX_FILE_BYTES) {
    return FILE_ERRORS.tooLarge(
      file.name,
      formatFileSize(file.size),
      formatFileSize(MAX_FILE_BYTES),
    );
  }
  return null;
}

export function successionFilled(input: UploadInput): boolean {
  return Boolean(
    input.succeeds_law_id.trim() || input.succeeds_expiry_date.trim(),
  );
}

export function validateUpload(input: UploadInput): UploadIssue[] {
  const issues: UploadIssue[] = [];
  const add = (field: UploadField, message: string) =>
    issues.push({ field, message });

  if (!input.title_vi.trim())
    add("title_vi", UPLOAD_ERRORS.required.title_vi);
  if (!input.law_id.trim()) add("law_id", UPLOAD_ERRORS.required.law_id);
  if (!input.doc_type) add("doc_type", UPLOAD_ERRORS.required.doc_type);
  if (!input.domain) add("domain", UPLOAD_ERRORS.required.domain);

  const issued = input.issued_date.trim();
  if (!issued) add("issued_date", UPLOAD_ERRORS.required.issued_date);
  else if (!isIsoDate(issued)) add("issued_date", UPLOAD_ERRORS.invalidDate);

  const effective = input.effective_date.trim();
  const effectiveValid = isIsoDate(effective);
  if (!effective) add("effective_date", UPLOAD_ERRORS.required.effective_date);
  else if (!effectiveValid)
    add("effective_date", UPLOAD_ERRORS.invalidDate);

  const expiry = input.expiry_date.trim();
  if (expiry) {
    if (!isIsoDate(expiry)) add("expiry_date", UPLOAD_ERRORS.invalidDate);
    else if (effectiveValid && expiry <= effective)
      add("expiry_date", UPLOAD_ERRORS.expiryOrder);
  }

  const oldLaw = input.succeeds_law_id.trim();
  const oldExpiry = input.succeeds_expiry_date.trim();
  if (oldLaw && !oldExpiry)
    add("succeeds_expiry_date", UPLOAD_ERRORS.successionPair);
  else if (!oldLaw && oldExpiry)
    add("succeeds_law_id", UPLOAD_ERRORS.successionPair);
  else if (oldLaw && oldExpiry) {
    if (!isIsoDate(oldExpiry))
      add("succeeds_expiry_date", UPLOAD_ERRORS.invalidDate);
    else if (effectiveValid && oldExpiry < effective)
      add("succeeds_expiry_date", UPLOAD_ERRORS.successionOrder);
  }

  input.test_questions.slice(0, 2).forEach((row, index) => {
    const questionField: UploadField =
      index === 0 ? "test_question_1" : "test_question_2";
    const expectedField: UploadField =
      index === 0 ? "test_expected_1" : "test_expected_2";
    const question = row.question.trim();
    const expected = row.expected_article.trim();
    if (question && !expected) add(expectedField, UPLOAD_ERRORS.questionPair);
    else if (!question && expected) add(questionField, UPLOAD_ERRORS.questionPair);
  });

  return issues;
}

export type CreateOptions = {
  docId: string;
  replacesDocId?: string;
};

// Legal succession wins over same-number replacement: when the pair is filled,
// replaces_doc_id is never sent. effective_status and replaced_by are never sent.
export function toDocumentCreateRequest(
  input: UploadInput,
  { docId, replacesDocId }: CreateOptions,
): DocumentCreateRequest {
  const expiry = input.expiry_date.trim();
  const questions: TestQuestionInput[] = input.test_questions
    .map((row) => ({
      question: row.question.trim(),
      expected_article: row.expected_article.trim(),
    }))
    .filter((row) => row.question && row.expected_article);
  const succession = successionFilled(input);

  return {
    doc_id: docId,
    title_vi: input.title_vi.trim(),
    law_id: input.law_id.trim(),
    domain: input.domain,
    doc_type: input.doc_type,
    issued_date: input.issued_date.trim(),
    effective_date: input.effective_date.trim(),
    ...(expiry ? { expiry_date: expiry } : {}),
    ...(succession
      ? {
          succeeds_law_id: input.succeeds_law_id.trim(),
          succeeds_expiry_date: input.succeeds_expiry_date.trim(),
        }
      : replacesDocId
        ? { replaces_doc_id: replacesDocId }
        : {}),
    ...(questions.length > 0 ? { test_questions: questions } : {}),
  };
}

export async function sha256Hex(file: Blob): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    await file.arrayBuffer(),
  );
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toLocaleString("vi-VN", {
    maximumFractionDigits: 1,
  })} MB`;
}
