import { describe, expect, it } from "vitest";

import { landingFor, roleFromClaims, safeReturnTo } from "@/lib/auth/landing";

const draft = (returnTo: string) => ({ question: "Q", domain: null, returnTo });

describe("roleFromClaims", () => {
  it.each(["admin", "editor", "user"])("reads app_metadata.user_role %s", (role) => {
    expect(roleFromClaims({ app_metadata: { user_role: role } })).toBe(role);
  });

  it.each([
    ["missing", {}],
    ["unknown value", { app_metadata: { user_role: "root" } }],
    ["non-string", { app_metadata: { user_role: 1 } }],
    ["top-level role only", { role: "admin" }],
    ["null claims", null],
  ])("%s counts as user", (_name, claims) => {
    expect(roleFromClaims(claims)).toBe("user");
  });
});

describe("safeReturnTo", () => {
  it.each(["/", "/hoi?x=1#a", "/admin", "/conversation/42"])("keeps %s", (value) => {
    expect(safeReturnTo(value)).toBe(value);
  });

  it.each([
    "//evil.com",
    "/\\evil.com",
    "/auth/login",
    "/auth/register?x=1",
    "/./auth/login",
    "/a b",
    "/a\tb",
    "/a\nb",
    "https://evil.com",
    "relative",
    "",
    42,
    null,
    undefined,
    { a: 1 },
  ])("rejects %j", (value) => {
    expect(safeReturnTo(value)).toBe("/");
  });
});

describe("landingFor", () => {
  it("a held draft wins for every role", () => {
    for (const role of ["user", "editor", "admin"] as const) {
      expect(landingFor(role, draft("/"))).toBe("/");
      expect(landingFor(role, draft("/q"))).toBe("/q");
    }
  });

  it("a held draft with a bad returnTo goes to /", () => {
    expect(landingFor("admin", draft("//evil.com"))).toBe("/");
  });

  it("without a draft: user -> /, editor/admin -> /admin", () => {
    expect(landingFor("user", null)).toBe("/");
    expect(landingFor("editor", null)).toBe("/admin");
    expect(landingFor("admin", null)).toBe("/admin");
  });
});

describe("landingFor next", () => {
  it("uses a safe next path when there is no draft", () => {
    expect(landingFor("user", null, "/account")).toBe("/account");
  });
  it("ignores an unsafe next and prefers the draft", () => {
    expect(landingFor("user", null, "//evil.com")).toBe("/");
    expect(landingFor("user", draft("/x"), "/account")).toBe("/x");
  });
});
