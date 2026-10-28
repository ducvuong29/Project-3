import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminDocumentsPage from "@/app/admin/documents/page";
import AdminLayout from "@/app/admin/layout";
import AdminPage from "@/app/admin/page";
import { ADMIN_DOCUMENTS, ADMIN_ROUTES } from "@/lib/strings";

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
vi.mock("@/components/admin/shell", () => ({
  AdminShell: ({ children }: { children: ReactNode }) => children,
}));
vi.mock("sonner", () => ({
  Toaster: () => null,
  toast: { success: vi.fn() },
}));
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

describe("/admin layout guard", () => {
  it("no env redirects to /auth/login", async () => {
    getServerSupabase.mockResolvedValue(null);
    await expect(AdminLayout({ children: null })).rejects.toThrow(
      "REDIRECT /auth/login",
    );
  });

  it("no session redirects to /auth/login", async () => {
    getClaims.mockResolvedValue({ data: null, error: null });
    await expect(AdminLayout({ children: null })).rejects.toThrow(
      "REDIRECT /auth/login",
    );
  });

  it("a thrown getClaims redirects to /auth/login", async () => {
    getClaims.mockRejectedValue(new Error("boom"));
    await expect(AdminLayout({ children: null })).rejects.toThrow(
      "REDIRECT /auth/login",
    );
  });

  it("role user redirects to /?notice=forbidden", async () => {
    getClaims.mockResolvedValue(claimsFor("user"));
    await expect(AdminLayout({ children: null })).rejects.toThrow(
      "REDIRECT /?notice=forbidden",
    );
  });

  it.each(["admin", "editor"])("%s renders the shell", async (role) => {
    getClaims.mockResolvedValue(claimsFor(role));
    const html = renderToStaticMarkup(
      await AdminLayout({ children: <p>child</p> }),
    );
    expect(html).toContain("<p>child</p>");
    expect(redirect).not.toHaveBeenCalled();
  });
});

describe("/admin page", () => {
  it("renders the documents screen header and loading state", () => {
    const html = renderToStaticMarkup(<AdminPage />);
    expect(html).toContain(ADMIN_DOCUMENTS.title);
    expect(html).toContain(`href="${ADMIN_ROUTES.upload}"`);
    expect(html).toContain(ADMIN_DOCUMENTS.loading);
    expect(html).not.toContain(ADMIN_DOCUMENTS.empty);
  });
});

describe("/admin/documents", () => {
  it("redirects to /admin", () => {
    expect(() => AdminDocumentsPage()).toThrow("REDIRECT /admin");
  });
});
