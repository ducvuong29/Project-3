import { AuthRetryableFetchError } from "@supabase/supabase-js";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { config, proxy } from "@/proxy";

const { getClaims, createServerClient } = vi.hoisted(() => {
  const getClaims = vi.fn();
  return {
    getClaims,
    createServerClient: vi.fn((_url: string, _key: string, _options: unknown) => ({
      auth: { getClaims },
    })),
  };
});

vi.mock("@supabase/ssr", () => ({ createServerClient }));

type Options = {
  cookies: {
    getAll: () => unknown[];
    setAll: (
      list: { name: string; value: string; options?: object }[],
      headers: Record<string, string>,
    ) => void;
  };
};

const CACHE = { "Cache-Control": "private, no-store" };

function request(path: string, cookies: Record<string, string> = {}) {
  const header = Object.entries(cookies)
    .map(([name, value]) => `${name}=${value}`)
    .join("; ");
  return new NextRequest(`http://localhost:3000${path}`, {
    headers: header ? { cookie: header } : {},
  });
}

const claimsFor = (role?: string) => ({
  data: { claims: { sub: "u1", app_metadata: role ? { user_role: role } : {} } },
  error: null,
});
const NO_SESSION = { data: null, error: { name: "AuthSessionMissingError" } };
const STALE = { "sb-x-auth-token.0": "stale" };

const location = (res: Response) => res.headers.get("location");

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://supabase.test");
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon");
  getClaims.mockReset();
  createServerClient.mockClear();
  getClaims.mockResolvedValue(NO_SESSION);
});
afterEach(() => vi.unstubAllEnvs());

describe("proxy", () => {
  it("stale session cookie on / redirects to ?reason=expired with cookie deletions", async () => {
    getClaims.mockImplementation(async () => {
      const options = createServerClient.mock.calls[0][2] as Options;
      options.cookies.setAll([{ name: "sb-x-auth-token.0", value: "", options: { maxAge: 0 } }], CACHE);
      return NO_SESSION;
    });
    const res = await proxy(request("/", STALE));
    expect(location(res)).toBe("http://localhost:3000/auth/login?reason=expired&next=%2F");
    expect(res.cookies.get("sb-x-auth-token.0")?.value).toBe("");
    expect(res.headers.get("cache-control")).toBe(CACHE["Cache-Control"]);
  });

  it("the expired redirect carries the current same-origin path and search as next", async () => {
    const res = await proxy(request("/account?tab=password", STALE));
    expect(location(res)).toBe(
      "http://localhost:3000/auth/login?reason=expired&next=%2Faccount%3Ftab%3Dpassword",
    );
  });

  it("deletes stale cookies even when the client wrote none", async () => {
    const res = await proxy(request("/", STALE));
    expect(location(res)).toContain("reason=expired");
    expect(res.cookies.get("sb-x-auth-token.0")?.value).toBe("");
  });

  it("a code-verifier cookie alone passes through", async () => {
    const res = await proxy(request("/", { "sb-x-auth-token-code-verifier": "v" }));
    expect(location(res)).toBeNull();
  });

  it("a stale cookie under /auth/* is not redirected", async () => {
    const res = await proxy(request("/auth/login", STALE));
    expect(location(res)).toBeNull();
  });

  it("a retryable error passes through, even with a session cookie", async () => {
    getClaims.mockResolvedValue({ data: null, error: new AuthRetryableFetchError("offline", 0) });
    const res = await proxy(request("/", STALE));
    expect(location(res)).toBeNull();
  });

  it("a thrown getClaims passes through", async () => {
    getClaims.mockRejectedValue(new Error("boom"));
    const res = await proxy(request("/admin", STALE));
    expect(location(res)).toBeNull();
  });

  it("/admin without a session redirects to /auth/login", async () => {
    const res = await proxy(request("/admin"));
    expect(location(res)).toBe("http://localhost:3000/auth/login");
  });

  it("/account without a session redirects to login carrying the return path", async () => {
    const res = await proxy(request("/account"));
    expect(location(res)).toBe("http://localhost:3000/auth/login?next=%2Faccount");
  });

  it("/account with a session passes through", async () => {
    getClaims.mockResolvedValue(claimsFor("user"));
    const res = await proxy(request("/account", STALE));
    expect(location(res)).toBeNull();
  });

  it("role user on /admin redirects to /?notice=forbidden", async () => {
    getClaims.mockResolvedValue(claimsFor("user"));
    const res = await proxy(request("/admin/x", STALE));
    expect(location(res)).toBe("http://localhost:3000/?notice=forbidden");
  });

  it.each(["admin", "editor"])("role %s on /admin passes through", async (role) => {
    getClaims.mockResolvedValue(claimsFor(role));
    const res = await proxy(request("/admin", STALE));
    expect(location(res)).toBeNull();
  });

  it("refreshed cookies and cache headers ride on a pass-through response", async () => {
    getClaims.mockImplementation(async () => {
      const options = createServerClient.mock.calls[0][2] as Options;
      options.cookies.setAll([{ name: "sb-x-auth-token", value: "fresh" }], CACHE);
      return claimsFor("user");
    });
    const res = await proxy(request("/", { "sb-x-auth-token": "old" }));
    expect(res.cookies.get("sb-x-auth-token")?.value).toBe("fresh");
    expect(res.headers.get("cache-control")).toBe(CACHE["Cache-Control"]);
  });

  it("refreshed cookies and cache headers ride on a redirect too", async () => {
    getClaims.mockImplementation(async () => {
      const options = createServerClient.mock.calls[0][2] as Options;
      options.cookies.setAll([{ name: "sb-x-auth-token", value: "fresh" }], CACHE);
      return claimsFor("user");
    });
    const res = await proxy(request("/admin", { "sb-x-auth-token": "old" }));
    expect(location(res)).toBe("http://localhost:3000/?notice=forbidden");
    expect(res.cookies.get("sb-x-auth-token")?.value).toBe("fresh");
    expect(res.headers.get("cache-control")).toBe(CACHE["Cache-Control"]);
  });

  it("without env it passes through and never builds a client", async () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "");
    const res = await proxy(request("/admin", STALE));
    expect(location(res)).toBeNull();
    expect(createServerClient).not.toHaveBeenCalled();
  });

  it("the matcher skips _next, fonts and favicon.ico but not pages", () => {
    const pattern = new RegExp(`^${config.matcher[0]}$`);
    for (const skipped of ["/_next/static/a.js", "/favicon.ico", "/fonts/a.woff2"]) {
      expect(pattern.test(skipped), skipped).toBe(false);
    }
    for (const matched of ["/", "/admin", "/auth/login"]) {
      expect(pattern.test(matched), matched).toBe(true);
    }
  });
});
