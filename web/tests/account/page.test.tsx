// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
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
  getClaims.mockReset();
  redirect.mockClear();
});

describe("/account page", () => {
  it("guest: redirects to login", async () => {
    getClaims.mockResolvedValue({ data: null, error: null });
    await expect(AccountPage()).rejects.toThrow("REDIRECT:/auth/login");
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
});
