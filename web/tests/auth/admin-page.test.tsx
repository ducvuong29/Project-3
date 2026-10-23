import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminPage from "@/app/admin/page";

const { getServerSupabase, getClaims, redirect } = vi.hoisted(() => {
  const getClaims = vi.fn();
  return {
    getClaims,
    getServerSupabase: vi.fn(),
    // next/navigation's redirect() throws to stop rendering; mirror that.
    redirect: vi.fn((path: string) => {
      throw new Error(`REDIRECT ${path}`);
    }),
  };
});

vi.mock("@/lib/supabase/server", () => ({ getServerSupabase }));
vi.mock("next/navigation", () => ({
  redirect,
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

const claimsFor = (role: string) => ({
  data: { claims: { sub: "u1", app_metadata: { user_role: role } } },
  error: null,
});

beforeEach(() => {
  getClaims.mockReset();
  redirect.mockClear();
  getServerSupabase.mockResolvedValue({ auth: { getClaims } });
});

describe("/admin page re-check", () => {
  it("no env redirects to /auth/login", async () => {
    getServerSupabase.mockResolvedValue(null);
    await expect(AdminPage()).rejects.toThrow("REDIRECT /auth/login");
  });

  it("no session redirects to /auth/login", async () => {
    getClaims.mockResolvedValue({ data: null, error: null });
    await expect(AdminPage()).rejects.toThrow("REDIRECT /auth/login");
  });

  it("role user redirects to /", async () => {
    getClaims.mockResolvedValue(claimsFor("user"));
    await expect(AdminPage()).rejects.toThrow("REDIRECT /");
  });

  it.each(["admin", "editor"])("%s sees the heading, the role and Đăng xuất", async (role) => {
    getClaims.mockResolvedValue(claimsFor(role));
    const html = renderToStaticMarkup(await AdminPage());
    expect(html).toContain("<h1");
    expect(html).toContain("Quản trị");
    expect(html).toContain(`Vai trò: ${role}`);
    expect(html).toContain("Đăng xuất");
    expect(redirect).not.toHaveBeenCalled();
  });
});
