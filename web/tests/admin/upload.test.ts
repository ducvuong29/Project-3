import { describe, expect, it } from "vitest";

import {
  MAX_FILE_BYTES,
  emptyUploadInput,
  formatFileSize,
  isIsoDate,
  successionFilled,
  toDocumentCreateRequest,
  validateFile,
  validateUpload,
  type UploadInput,
} from "@/lib/admin/upload";
import { FILE_ERRORS, UPLOAD_ERRORS } from "@/lib/strings";

function validInput(): UploadInput {
  return {
    ...emptyUploadInput(),
    title_vi: "Bộ luật Lao động",
    law_id: "45/2019/QH14",
    doc_type: "luat",
    domain: "lao_dong",
    issued_date: "2019-11-20",
    effective_date: "2021-01-01",
  };
}

const fieldsOf = (issues: { field: string }[]) => issues.map((i) => i.field);
const messageOf = (
  issues: { field: string; message: string }[],
  field: string,
) => issues.find((i) => i.field === field)?.message;

describe("isIsoDate", () => {
  it("accepts real calendar days and rejects impossible ones", () => {
    expect(isIsoDate("2024-02-29")).toBe(true);
    expect(isIsoDate("2023-02-29")).toBe(false);
    expect(isIsoDate("2025-02-30")).toBe(false);
    expect(isIsoDate("2025-13-01")).toBe(false);
    expect(isIsoDate("2025-1-01")).toBe(false);
    expect(isIsoDate("")).toBe(false);
  });
});

describe("validateFile", () => {
  const pdf = { name: "a.pdf", size: 10, type: "application/pdf" };

  it("accepts a PDF at the size limit", () => {
    expect(validateFile(pdf)).toBeNull();
    expect(
      validateFile({ ...pdf, size: MAX_FILE_BYTES }),
    ).toBeNull();
  });

  it("rejects a non-PDF type, a non-.pdf name and an oversized file", () => {
    expect(validateFile({ ...pdf, type: "text/plain" })).toBe(
      FILE_ERRORS.wrongType("a.pdf"),
    );
    expect(validateFile({ ...pdf, name: "a.txt" })).toBe(
      FILE_ERRORS.wrongType("a.txt"),
    );
    expect(validateFile({ ...pdf, size: MAX_FILE_BYTES + 1 })).toBe(
      FILE_ERRORS.tooLarge("a.pdf", formatFileSize(MAX_FILE_BYTES + 1), "50 MB"),
    );
  });
});

describe("formatFileSize", () => {
  it("formats bytes, KB and MB", () => {
    expect(formatFileSize(512)).toBe("512 B");
    expect(formatFileSize(2048)).toBe("2 KB");
    expect(formatFileSize(5 * 1024 * 1024)).toBe("5 MB");
  });
});

describe("validateUpload", () => {
  it("requires every mandatory field with its own message", () => {
    const issues = validateUpload(emptyUploadInput());
    expect(fieldsOf(issues)).toEqual([
      "title_vi",
      "law_id",
      "doc_type",
      "domain",
      "issued_date",
      "effective_date",
    ]);
    expect(messageOf(issues, "title_vi")).toBe(
      UPLOAD_ERRORS.required.title_vi,
    );
    expect(messageOf(issues, "effective_date")).toBe(
      UPLOAD_ERRORS.required.effective_date,
    );
  });

  it("accepts the valid minimum", () => {
    expect(validateUpload(validInput())).toEqual([]);
  });

  it("rejects impossible dates and expiry not after effective", () => {
    expect(
      messageOf(
        validateUpload({ ...validInput(), issued_date: "2025-02-30" }),
        "issued_date",
      ),
    ).toBe(UPLOAD_ERRORS.invalidDate);
    expect(
      messageOf(
        validateUpload({ ...validInput(), expiry_date: "2021-01-01" }),
        "expiry_date",
      ),
    ).toBe(UPLOAD_ERRORS.expiryOrder);
    expect(
      validateUpload({
        ...validInput(),
        effective_date: "2020-01-01",
        expiry_date: "2021-01-01",
      }),
    ).toEqual([]);
  });

  it("requires the succession pair both or neither, in order", () => {
    expect(
      messageOf(
        validateUpload({
          ...validInput(),
          succeeds_law_id: "10/2012/QH13",
        }),
        "succeeds_expiry_date",
      ),
    ).toBe(UPLOAD_ERRORS.successionPair);
    expect(
      messageOf(
        validateUpload({
          ...validInput(),
          succeeds_expiry_date: "2020-12-31",
        }),
        "succeeds_law_id",
      ),
    ).toBe(UPLOAD_ERRORS.successionPair);
    expect(
      messageOf(
        validateUpload({
          ...validInput(),
          effective_date: "2021-01-01",
          succeeds_law_id: "10/2012/QH13",
          succeeds_expiry_date: "2020-12-31",
        }),
        "succeeds_expiry_date",
      ),
    ).toBe(UPLOAD_ERRORS.successionOrder);
    expect(
      validateUpload({
        ...validInput(),
        effective_date: "2021-01-01",
        succeeds_law_id: "10/2012/QH13",
        succeeds_expiry_date: "2021-01-01",
      }),
    ).toEqual([]);
  });

  it("requires each test-question row to be complete or empty", () => {
    const input = validInput();
    input.test_questions[0].question = "Lương tối thiểu là bao nhiêu?";
    expect(messageOf(validateUpload(input), "test_expected_1")).toBe(
      UPLOAD_ERRORS.questionPair,
    );
    input.test_questions[0].expected_article = "Điều 90";
    expect(validateUpload(input)).toEqual([]);
    input.test_questions[1].expected_article = "Điều 91";
    expect(messageOf(validateUpload(input), "test_question_2")).toBe(
      UPLOAD_ERRORS.questionPair,
    );
  });
});

describe("toDocumentCreateRequest", () => {
  const docId = "11111111-1111-1111-1111-111111111111";
  const oldDocId = "22222222-2222-2222-2222-222222222222";

  it("trims, omits empty optional values and sends no derived status", () => {
    const input = validInput();
    input.title_vi = "  Bộ luật Lao động  ";
    input.law_id = " 45/2019/QH14 ";
    input.test_questions[0].question = "  Câu hỏi  ";
    input.test_questions[0].expected_article = "  Điều 90 ";
    const body = toDocumentCreateRequest(input, { docId });
    expect(body).toMatchObject({
      doc_id: docId,
      title_vi: "Bộ luật Lao động",
      law_id: "45/2019/QH14",
      domain: "lao_dong",
      doc_type: "luat",
      issued_date: "2019-11-20",
      effective_date: "2021-01-01",
      test_questions: [{ question: "Câu hỏi", expected_article: "Điều 90" }],
    });
    expect(body).not.toHaveProperty("expiry_date");
    expect(body).not.toHaveProperty("effective_status");
    expect(body).not.toHaveProperty("replaced_by");
    expect(body).not.toHaveProperty("replaces_doc_id");
    expect(body).not.toHaveProperty("succeeds_law_id");
  });

  it("sends replaces_doc_id for a confirmed same-number replacement", () => {
    const body = toDocumentCreateRequest(validInput(), {
      docId,
      replacesDocId: oldDocId,
    });
    expect(body.replaces_doc_id).toBe(oldDocId);
  });

  it("legal succession wins: never sends replaces_doc_id with the pair", () => {
    const input = validInput();
    input.succeeds_law_id = "10/2012/QH13";
    input.succeeds_expiry_date = "2020-12-31";
    expect(successionFilled(input)).toBe(true);
    const body = toDocumentCreateRequest(input, {
      docId,
      replacesDocId: oldDocId,
    });
    expect(body.succeeds_law_id).toBe("10/2012/QH13");
    expect(body.succeeds_expiry_date).toBe("2020-12-31");
    expect(body).not.toHaveProperty("replaces_doc_id");
  });

  it("keeps a filled expiry_date", () => {
    const input = validInput();
    input.expiry_date = "2026-01-01";
    expect(
      toDocumentCreateRequest(input, { docId }).expiry_date,
    ).toBe("2026-01-01");
  });

  it("omits test_questions when both rows are empty", () => {
    expect(
      toDocumentCreateRequest(validInput(), { docId }),
    ).not.toHaveProperty("test_questions");
  });
});
