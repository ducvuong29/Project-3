import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import {
  ASK_ENABLED,
  COUNTER_FROM,
  MAX_QUESTION_CHARS,
  clampQuestion,
  isImeEnter,
  questionLength,
} from "@/lib/citizen/limits";
import { formatDataDate } from "@/lib/strings";

const OPENAPI = JSON.parse(
  readFileSync(
    new URL("../../../api/openapi.json", import.meta.url),
    "utf8",
  ),
) as {
  components: {
    schemas: {
      AskRequest: { properties: { question: { maxLength: number } } };
    };
  };
};

describe("composer limits", () => {
  it("pins MAX_QUESTION_CHARS to AskRequest.question.maxLength", () => {
    expect(MAX_QUESTION_CHARS).toBe(
      OPENAPI.components.schemas.AskRequest.properties.question.maxLength,
    );
    expect(MAX_QUESTION_CHARS).toBe(2000);
    expect(COUNTER_FROM).toBe(1800);
    expect(ASK_ENABLED).toBe(false);
  });

  it("normalizes to NFC before clamping", () => {
    expect(clampQuestion("é")).toBe("é");
    expect(clampQuestion("a".repeat(2001))).toHaveLength(2000);
    expect(clampQuestion("a".repeat(2000))).toHaveLength(2000);
  });

  it("clamps and counts Unicode code points like the API", () => {
    expect(questionLength("😀")).toBe(1);
    expect(clampQuestion("a".repeat(1999) + "😀")).toBe(
      "a".repeat(1999) + "😀",
    );
    expect(clampQuestion("😀".repeat(2001))).toBe("😀".repeat(2000));
  });

  it("never treats an IME-confirming Enter as submit", () => {
    expect(isImeEnter({ nativeEvent: { isComposing: true } })).toBe(true);
    expect(isImeEnter({ keyCode: 229 })).toBe(true);
    expect(isImeEnter({ keyCode: 13 })).toBe(false);
  });
});

describe("formatDataDate", () => {
  it("formats a plain ISO date as dd/mm/yyyy", () => {
    expect(formatDataDate("2026-09-15")).toBe("15/09/2026");
    expect(formatDataDate("2026-09-15T00:00:00")).toBe("15/09/2026");
  });

  it("returns empty text for anything that is not an ISO date", () => {
    expect(formatDataDate("")).toBe("");
    expect(formatDataDate("15/09/2026")).toBe("");
  });
});
