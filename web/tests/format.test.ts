import { describe, expect, it } from "vitest";

import { formatDateICT } from "@/lib/format";
import { formatFileSize } from "@/lib/admin/upload";

describe("formatDateICT", () => {
  it("formats a date-only value as dd/mm/yyyy without shifting it", () => {
    expect(formatDateICT("2025-06-01")).toBe("01/06/2025");
  });

  it("formats a UTC instant in Asia/Ho_Chi_Minh", () => {
    expect(formatDateICT("2025-06-01T05:00:00Z")).toBe("01/06/2025");
  });

  it("rolls the day over at the ICT boundary (UTC+7)", () => {
    expect(formatDateICT("2025-05-31T16:59:59Z")).toBe("31/05/2025");
    expect(formatDateICT("2025-05-31T17:00:00Z")).toBe("01/06/2025");
  });

  it("returns an empty string for an invalid value", () => {
    expect(formatDateICT("not a date")).toBe("");
  });
});

describe("formatFileSize", () => {
  it("uses Vietnamese grouping and decimal separators", () => {
    expect(formatFileSize(1234.5 * 1024 * 1024)).toBe("1.234,5 MB");
  });
});
