import { describe, expect, it } from "vitest";

import { REGISTER_ERRORS } from "@/lib/auth/strings";
import { normalizeEmail, validateSignUp } from "@/lib/auth/validate";

const ok = { email: "lan@mail.vn", password: "12345678", confirm: "12345678" };

describe("normalizeEmail", () => {
  it("trims and lowercases", () => {
    expect(normalizeEmail(" Lan@Mail.VN ")).toBe("lan@mail.vn");
  });
});

describe("validateSignUp", () => {
  it("accepts a valid form", () => {
    expect(validateSignUp(ok)).toEqual([]);
  });

  it("accepts an email with surrounding spaces and capitals", () => {
    expect(validateSignUp({ ...ok, email: " Lan@Mail.VN " })).toEqual([]);
  });

  it.each(["", "lan", "lan@", "@mail.vn", "lan@mail", "la n@mail.vn"])(
    "rejects email %j",
    (email) => {
      expect(validateSignUp({ ...ok, email })).toEqual([
        { field: "email", message: REGISTER_ERRORS.email },
      ]);
    },
  );

  it("rejects 7 characters and accepts 8", () => {
    const seven = { ...ok, password: "1234567", confirm: "1234567" };
    expect(validateSignUp(seven)).toEqual([
      { field: "password", message: REGISTER_ERRORS.password },
    ]);
    expect(validateSignUp(ok)).toEqual([]);
  });

  it("counts code points, not UTF-16 units", () => {
    const emoji = "😀".repeat(8); // 16 UTF-16 units, 8 code points
    expect(validateSignUp({ ...ok, password: emoji, confirm: emoji })).toEqual([]);
    const seven = "😀".repeat(7);
    expect(validateSignUp({ ...ok, password: seven, confirm: seven })).toHaveLength(1);
  });

  it("reports a mismatch on the confirmation", () => {
    expect(validateSignUp({ ...ok, confirm: "12345679" })).toEqual([
      { field: "confirm", message: REGISTER_ERRORS.confirm },
    ]);
  });

  it("checks the confirmation only when the password is valid", () => {
    expect(validateSignUp({ ...ok, password: "123", confirm: "999" })).toEqual([
      { field: "password", message: REGISTER_ERRORS.password },
    ]);
  });

  it("returns all issues in field order", () => {
    const issues = validateSignUp({ email: "x", password: "1", confirm: "2" });
    expect(issues.map((issue) => issue.field)).toEqual(["email", "password"]);
  });
});
