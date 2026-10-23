import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET } from "@/app/auth/confirm/route";

const { verifyOtp, createServerClient } = vi.hoisted(() => {
  const verifyOtp = vi.fn();
  return {
    verifyOtp,
    createServerClient: vi.fn((_url: string, _key: string, _options: unknown) => ({
      auth: { verifyOtp },
    })),
  };
});

vi.mock("@supabase/ssr", () => ({ createServerClient }));
vi.mock("next/headers", () => ({
  cookies: () => {
    throw new Error("cookies() is outside a request scope");
  },
}));

type Options = {
  cookies: {
    setAll: (list: { name: string; value: string }[], headers: Record<string, string>) => void;
  };
};

const get = (search: string) =>
  GET(new NextRequest(`http://localhost:3000/auth/confirm${search}`));
const location = (res: Response) => res.headers.get("location");
const FAILED = "http://localhost:3000/auth/login?error=confirm_link";

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://supabase.test");
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon");
  verifyOtp.mockReset();
  createServerClient.mockClear();
});
afterEach(() => vi.unstubAllEnvs());

describe("GET /auth/confirm", () => {
  it("type=email with a good token redirects to ?notice=confirmed with the session cookies", async () => {
    verifyOtp.mockImplementation(async () => {
      const options = createServerClient.mock.calls[0][2] as Options;
      options.cookies.setAll([{ name: "sb-x-auth-token", value: "session" }], {
        "Cache-Control": "private, no-store",
      });
      return { data: {}, error: null };
    });
    const res = await get("?token_hash=abc&type=email");
    expect(verifyOtp).toHaveBeenCalledWith({ type: "email", token_hash: "abc" });
    expect(location(res)).toBe("http://localhost:3000/auth/login?notice=confirmed");
    expect(res.cookies.get("sb-x-auth-token")?.value).toBe("session");
    expect(res.headers.get("cache-control")).toBe("private, no-store");
  });

  it("a bad token redirects to ?error=confirm_link", async () => {
    verifyOtp.mockResolvedValue({ data: {}, error: { name: "AuthApiError", status: 403 } });
    expect(location(await get("?token_hash=bad&type=email"))).toBe(FAILED);
  });

  it("a thrown verifyOtp redirects to ?error=confirm_link", async () => {
    verifyOtp.mockRejectedValue(new Error("offline"));
    expect(location(await get("?token_hash=abc&type=email"))).toBe(FAILED);
  });

  it("another type never verifies", async () => {
    expect(location(await get("?token_hash=abc&type=magiclink"))).toBe(FAILED);
    expect(verifyOtp).not.toHaveBeenCalled();
  });

  it("no params never verifies", async () => {
    expect(location(await get(""))).toBe(FAILED);
    expect(verifyOtp).not.toHaveBeenCalled();
  });

  it("missing env fails closed", async () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "");
    expect(location(await get("?token_hash=abc&type=email"))).toBe(FAILED);
    expect(verifyOtp).not.toHaveBeenCalled();
  });
});

describe("GET /auth/confirm type=recovery", () => {
  const RESET_FAILED = "http://localhost:3000/auth/login?error=reset_link";

  it("a good token redirects to /auth/reset-password with the cookies and headers", async () => {
    verifyOtp.mockImplementation(async () => {
      const options = createServerClient.mock.calls[0][2] as Options;
      options.cookies.setAll([{ name: "sb-x-auth-token", value: "session" }], {
        "Cache-Control": "private, no-store",
      });
      return { data: {}, error: null };
    });
    const res = await get("?token_hash=abc&type=recovery");
    expect(verifyOtp).toHaveBeenCalledWith({ type: "recovery", token_hash: "abc" });
    expect(location(res)).toBe("http://localhost:3000/auth/reset-password");
    expect(res.cookies.get("sb-x-auth-token")?.value).toBe("session");
    expect(res.headers.get("cache-control")).toBe("private, no-store");
  });

  it("a bad token redirects to ?error=reset_link", async () => {
    verifyOtp.mockResolvedValue({ data: {}, error: { name: "AuthApiError", status: 403 } });
    expect(location(await get("?token_hash=bad&type=recovery"))).toBe(RESET_FAILED);
  });

  it("no token_hash never verifies", async () => {
    expect(location(await get("?type=recovery"))).toBe(RESET_FAILED);
    expect(verifyOtp).not.toHaveBeenCalled();
  });

  it("missing env fails closed", async () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "");
    expect(location(await get("?token_hash=abc&type=recovery"))).toBe(RESET_FAILED);
    expect(verifyOtp).not.toHaveBeenCalled();
  });

  it("a thrown verifyOtp redirects to ?error=reset_link", async () => {
    verifyOtp.mockRejectedValue(new Error("offline"));
    expect(location(await get("?token_hash=abc&type=recovery"))).toBe(RESET_FAILED);
  });
});
