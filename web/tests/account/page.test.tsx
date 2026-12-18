// @vitest-environment jsdom
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AccountPage from "@/app/account/page";
import { ACCOUNT } from "@/lib/strings";

const { getClaims, redirect } = vi.hoisted(() => ({
  getClaims: vi.fn(),
  redirect: vi.fn((path: string) => {
    throw new Error(`REDIRECT:${path}`);
  }),
}));

vi.mock("next/navigation", () => ({
  redirect,
  useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }),
}));
vi.mock("@/lib/supabase/server", () => ({
  getServerSupabase: async () => ({ auth: { getClaims } }),
}));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  apiFetch: vi.fn(async () => ({ items: [] })),
}));
vi.mock("@/lib/supabase/client", () => ({
  getSupabase: () => ({ auth: {} }),
  MissingSupabaseEnvError: class extends Error {},
}));

beforeEach(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  getClaims.mockReset();
  redirect.mockClear();
  window.sessionStorage.clear();
});

describe("/account page", () => {
  it("guest: redirects to login with this page as next", async () => {
    getClaims.mockResolvedValue({ data: null, error: null });
    await expect(AccountPage()).rejects.toThrow(
      `REDIRECT:/auth/login?next=${encodeURIComponent("/account")}`,
    );
  });

  it("signed in: email read-only, panel sections, no account deletion", async () => {
    getClaims.mockResolvedValue({ data: { claims: { email: "an@example.vn" } }, error: null });
    render(await AccountPage());
    expect(screen.getByRole("heading", { level: 1, name: ACCOUNT.title })).toBeInTheDocument();
    expect(screen.getByText("an@example.vn")).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.getByRole("button", { name: ACCOUNT.changePassword })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: ACCOUNT.signOut })).toBeInTheDocument();
    expect(screen.getByText(ACCOUNT.privacy)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: ACCOUNT.back })).toHaveAttribute("href", "/");
    expect(screen.queryByText("Xóa tài khoản")).toBeNull();
  });

  it("has three sections in order, with sign-out still reachable", async () => {
    getClaims.mockResolvedValue({ data: { claims: { email: "an@example.vn" } }, error: null });
    render(await AccountPage());
    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings).toEqual([ACCOUNT.loginInfoHeading, ACCOUNT.passwordHeading, ACCOUNT.historyHeading]);
    const toggle = screen.getByRole("button", { name: ACCOUNT.changePassword });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveAttribute("aria-controls");
    expect(screen.getByRole("button", { name: ACCOUNT.signOut })).toBeVisible();
  });

  it("takes the landing focus only when the post-login flag is set", async () => {
    getClaims.mockResolvedValue({ data: { claims: { email: "an@example.vn" } }, error: null });
    window.sessionStorage.setItem("auth.focusLanding", "1");
    render(await AccountPage());
    const heading = screen.getByRole("heading", { level: 1, name: ACCOUNT.title });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(window.sessionStorage.getItem("auth.focusLanding")).toBeNull();
  });

  it("does not steal focus on an ordinary visit", async () => {
    getClaims.mockResolvedValue({ data: { claims: { email: "an@example.vn" } }, error: null });
    render(await AccountPage());
    expect(await screen.findByText("an@example.vn")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: ACCOUNT.title })).not.toHaveFocus();
  });
});
