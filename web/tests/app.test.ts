import { describe, expect, it } from "vitest";

import { APP_NAME } from "../lib/app";

describe("web shell", () => {
  it("exposes the product name used by the root route", () => {
    expect(APP_NAME).toBe("Vietnamese Legal RAG");
  });
});
