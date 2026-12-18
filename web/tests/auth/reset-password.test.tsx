// @vitest-environment jsdom
import {
  AuthApiError,
  AuthRetryableFetchError,
  AuthSessionMissingError,
} from "@supabase/supabase-js";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ResetPasswordForm } from "@/app/auth/reset-password/reset-password-form";
import { RESET_LINK } from "@/lib/auth/strings";

const { getClaims, updateUser, signOut, getSupabase, replace, Missing } = vi.hoisted(() => {
  class Missing extends Error {}
  const getClaims = vi.fn();
  const updateUser = vi.fn();
  const signOut = vi.fn();
  return {
    getClaims,
    updateUser,
    signOut,
    Missing,
    getSupabase: vi.fn(() => ({ auth: { getClaims, updateUser, signOut } })),
    replace: vi.fn(),
  };
});

vi.mock("@/lib/supabase/client", () => ({ getSupabase, MissingSupabaseEnvError: Missing }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn(), refresh: vi.fn() }),
}));

const flush = () => act(async () => {});
const pw = () => screen.getByLabelText(/^Mật khẩu mới/);
const submit = () => screen.getByRole("button", { name: "Đặt mật khẩu mới" });
const LINK_ALERT = RESET_LINK.message;
const CLAIMS = { data: { claims: { sub: "u1" } }, error: null };

async function setup() {
  const user = userEvent.setup();
  const view = render(<ResetPasswordForm />);
  await flush();
  return { user, view };
}

async function set(user: ReturnType<typeof userEvent.setup>, value = "newsecret1") {
  await user.type(pw(), value);
  await user.click(submit());
  await flush();
}

beforeEach(() => {
  for (const fn of [getClaims, updateUser, signOut, replace]) fn.mockReset();
  getClaims.mockResolvedValue(CLAIMS);
  updateUser.mockResolvedValue({ data: {}, error: null });
  signOut.mockResolvedValue({ error: null });
  getSupabase.mockImplementation(() => ({ auth: { getClaims, updateUser, signOut } }));
  window.sessionStorage.clear();
});

afterEach(() => vi.restoreAllMocks());

describe("G5 arrival", () => {
  it("H1 and the way back to login until the claims check settles", async () => {
    getClaims.mockReturnValue(new Promise(() => {}));
    render(<ResetPasswordForm />);
    await flush();
    expect(screen.getByRole("heading", { level: 1, name: "Đặt mật khẩu mới" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("claims: the form, H1 focused (tabIndex -1), one field, no confirm", async () => {
    await setup();
    const h1 = screen.getByRole("heading", { level: 1, name: "Đặt mật khẩu mới" });
    expect(h1).toHaveFocus();
    expect(h1).toHaveAttribute("tabindex", "-1");
    expect(pw()).toHaveAttribute("autocomplete", "new-password");
    expect(pw()).toHaveAttribute("type", "password");
    expect(screen.getByText("Ít nhất 8 ký tự.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hiện mật khẩu" })).toBeInTheDocument();
    expect(screen.queryByLabelText(/Nhập lại/)).toBeNull();
    expect(document.querySelectorAll("input")).toHaveLength(1);
    expect(submit()).toHaveClass("w-full", "min-h-12");
    expect(document.querySelector("form")).toHaveAttribute("novalidate");
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
    const card = document.querySelector("main > div");
    expect(card).toHaveClass("w-full", "max-w-[420px]", "rounded-2xl", "border", "bg-surface", "p-6");
  });

  it.each([
    ["no claims, no error", { data: null, error: null }],
    ["a non-retryable error", { data: null, error: new AuthSessionMissingError() }],
  ])("%s: reset-link alert, link to G4 focused, no form", async (_name, result) => {
    getClaims.mockResolvedValue(result);
    await setup();
    expect(screen.getByRole("alert")).toHaveTextContent(LINK_ALERT);
    const link = screen.getByRole("link", { name: "Gửi link mới" });
    expect(link).toHaveAttribute("href", "/auth/forgot-password");
    expect(link).toHaveFocus();
    expect(screen.getByRole("alert")).toContainElement(link);
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
    expect(document.querySelector("input")).toBeNull();
  });

  it("missing env: reset-link alert, link focused", async () => {
    getSupabase.mockImplementation(() => {
      throw new Missing("no env");
    });
    await setup();
    expect(screen.getByRole("alert")).toHaveTextContent(LINK_ALERT);
    expect(screen.getByRole("link", { name: "Gửi link mới" })).toHaveFocus();
  });

  it.each([
    [
      "a retryable error",
      () =>
        getClaims.mockResolvedValue({
          data: null,
          error: new AuthRetryableFetchError("offline", 0),
        }),
    ],
    ["a throw", () => getClaims.mockRejectedValue(new TypeError("fetch failed"))],
  ])("%s: focused network alert, no form", async (_name, arrange) => {
    arrange();
    await setup();
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Không kết nối được. Kiểm tra mạng và thử lại.");
    expect(alert).toHaveFocus();
    expect(document.querySelector("input")).toBeNull();
    expect(screen.queryByRole("link", { name: "Gửi link mới" })).toBeNull();
  });
});

describe("G5 submit", () => {
  it("7 characters: field error, focus, no call", async () => {
    const { user } = await setup();
    await set(user, "1234567");
    expect(screen.getByText("Mật khẩu cần ít nhất 8 ký tự")).toBeInTheDocument();
    expect(pw()).toHaveFocus();
    expect(updateUser).not.toHaveBeenCalled();
  });

  it("success: updateUser, global signOut, replace to the notice URL, draft unchanged", async () => {
    const raw = JSON.stringify({ question: "Q", domain: null, returnTo: "/" });
    window.sessionStorage.setItem("auth.draft", raw);
    const { user } = await setup();
    await set(user);
    expect(updateUser).toHaveBeenCalledTimes(1);
    expect(updateUser).toHaveBeenCalledWith({ password: "newsecret1" });
    expect(signOut).toHaveBeenCalledWith({ scope: "global" });
    expect(replace).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/auth/login?notice=password_reset");
    expect(window.sessionStorage.getItem("auth.draft")).toBe(raw);
    expect(submit()).toHaveAttribute("aria-disabled", "true");
  });

  it.each([
    [
      "returns an error",
      () => signOut.mockResolvedValue({ error: new AuthApiError("x", 500, undefined) }),
    ],
    ["throws", () => signOut.mockRejectedValue(new Error("offline"))],
  ])("signOut that %s still navigates", async (_name, arrange) => {
    arrange();
    const { user } = await setup();
    await set(user);
    expect(replace).toHaveBeenCalledWith("/auth/login?notice=password_reset");
  });

  it.each([
    ["AuthSessionMissingError", new AuthSessionMissingError()],
    ["reauthentication_needed", new AuthApiError("reauth", 400, "reauthentication_needed")],
    ["401", new AuthApiError("nope", 401, undefined)],
  ])("%s: reset-link alert, no form, no sign-out", async (_name, error) => {
    updateUser.mockResolvedValue({ data: {}, error });
    const { user } = await setup();
    await set(user);
    expect(screen.getByRole("alert")).toHaveTextContent(LINK_ALERT);
    expect(screen.getByRole("link", { name: "Gửi link mới" })).toHaveFocus();
    expect(document.querySelector("input")).toBeNull();
    expect(signOut).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["same_password", "Mật khẩu mới phải khác mật khẩu cũ."],
    ["weak_password", "Mật khẩu chưa đủ mạnh. Thử mật khẩu khác."],
  ])("%s: field error, focused", async (code, message) => {
    updateUser.mockResolvedValue({ data: {}, error: new AuthApiError(code, 422, code) });
    const { user } = await setup();
    await set(user);
    expect(screen.getByText(message)).toBeInTheDocument();
    expect(pw()).toHaveFocus();
    expect(pw()).toHaveAttribute("aria-invalid", "true");
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    [
      "retryable",
      () =>
        updateUser.mockResolvedValue({ data: {}, error: new AuthRetryableFetchError("offline", 0) }),
    ],
    ["a throw", () => updateUser.mockRejectedValue(new TypeError("fetch failed"))],
    [
      "429",
      () =>
        updateUser.mockResolvedValue({
          data: {},
          error: new AuthApiError("limit", 429, "over_request_rate_limit"),
        }),
    ],
  ])("%s: focused network alert, form stays", async (_name, arrange) => {
    arrange();
    const { user } = await setup();
    await set(user);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Không kết nối được. Kiểm tra mạng và thử lại.");
    expect(alert).toHaveFocus();
    expect(pw()).toHaveValue("newsecret1");
    expect(replace).not.toHaveBeenCalled();
  });

  it("other errors: generic focused alert", async () => {
    updateUser.mockResolvedValue({
      data: {},
      error: new AuthApiError("boom", 500, "unexpected_failure"),
    });
    const { user } = await setup();
    await set(user);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Chưa đặt được mật khẩu mới. Thử lại.");
    expect(alert).toHaveFocus();
  });

  it("pending submit ignores a second click", async () => {
    updateUser.mockReturnValue(new Promise(() => {}));
    const { user } = await setup();
    await user.type(pw(), "newsecret1");
    await user.click(submit());
    await user.click(submit());
    expect(updateUser).toHaveBeenCalledTimes(1);
  });
});
