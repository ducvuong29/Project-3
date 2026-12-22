// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AdminShell } from "@/components/admin/shell";
import { ADMIN_ROUTES, ADMIN_SHELL } from "@/lib/strings";

const { pathname, signOut, replace, refresh } = vi.hoisted(() => ({
  pathname: { value: "/admin" },
  signOut: vi.fn(),
  replace: vi.fn(),
  refresh: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => pathname.value,
  useRouter: () => ({ push: vi.fn(), replace, refresh }),
}));

vi.mock("@/lib/supabase/client", () => ({
  getSupabase: () => ({ auth: { signOut } }),
}));

beforeEach(() => {
  pathname.value = "/admin";
  signOut.mockReset();
  signOut.mockResolvedValue({ error: null });
});

function renderShell() {
  render(
    <AdminShell>
      <p>nội dung</p>
    </AdminShell>,
  );
  return screen.getByRole("navigation", { name: ADMIN_SHELL.navLabel });
}

describe("AdminShell", () => {
  it("renders the brand, both nav links, sign-out and the children", () => {
    const nav = renderShell();
    expect(screen.getAllByText(ADMIN_SHELL.brand).length).toBeGreaterThan(0);
    const documents = within(nav).getByRole("link", {
      name: ADMIN_SHELL.documents,
    });
    const upload = within(nav).getByRole("link", {
      name: ADMIN_SHELL.upload,
    });
    expect(documents).toHaveAttribute("href", ADMIN_ROUTES.home);
    expect(upload).toHaveAttribute("href", ADMIN_ROUTES.upload);
    expect(
      within(nav).getByRole("link", { name: ADMIN_SHELL.review }),
    ).toHaveAttribute("href", ADMIN_ROUTES.review);
    expect(screen.getByRole("button", { name: "Đăng xuất" })).toBeInTheDocument();
    expect(screen.getByText("nội dung")).toBeInTheDocument();
  });

  it("marks the exact documents route as the current page", () => {
    const nav = renderShell();
    expect(
      within(nav).getByRole("link", { name: ADMIN_SHELL.documents }),
    ).toHaveAttribute("aria-current", "page");
    expect(
      within(nav).getByRole("link", { name: ADMIN_SHELL.upload }),
    ).not.toHaveAttribute("aria-current");
  });

  it("marks the upload route (and its children) as the current page", () => {
    pathname.value = "/admin/upload";
    const nav = renderShell();
    expect(
      within(nav).getByRole("link", { name: ADMIN_SHELL.upload }),
    ).toHaveAttribute("aria-current", "page");
    expect(
      within(nav).getByRole("link", { name: ADMIN_SHELL.documents }),
    ).not.toHaveAttribute("aria-current");
  });

  it("has no auto-check nav item and no /eval link", () => {
    const nav = renderShell();
    expect(within(nav).getAllByRole("link")).toHaveLength(3);
    expect(screen.queryByText(/Kiểm tra tự động/)).toBeNull();
    expect(document.querySelector('a[href="/eval"]')).toBeNull();
  });

  it("offers a skip link to the main landmark", () => {
    renderShell();
    const skip = screen.getByRole("link", { name: ADMIN_SHELL.skipLink });
    expect(skip).toHaveAttribute("href", "#main");
    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main");
    expect(main).toHaveAttribute("tabindex", "-1");
    expect(main).toHaveClass("max-w-admin");
  });
});
