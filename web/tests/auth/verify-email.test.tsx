// @vitest-environment jsdom
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { VerifyEmailPanel } from "@/app/auth/verify-email/verify-email-panel";

const { resend, getSupabase } = vi.hoisted(() => {
  const resend = vi.fn();
  return { resend, getSupabase: vi.fn(() => ({ auth: { resend } })) };
});

vi.mock("@/lib/supabase/client", () => ({ getSupabase }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const resendButton = () => screen.getByRole("button", { name: /^Gửi lại/ });
const status = () => screen.getByRole("status");

// Testing Library only advances fake timers when it sees a `jest` global.
Object.assign(globalThis, { jest: { advanceTimersByTime: vi.advanceTimersByTime } });

function setup() {
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  render(<VerifyEmailPanel />);
  return user;
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: false });
  resend.mockReset();
  getSupabase.mockImplementation(() => ({ auth: { resend } }));
  window.sessionStorage.clear();
  window.sessionStorage.setItem("auth.pendingEmail", "lan@mail.vn");
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("G2", () => {
  it("arrival: email shown, H1 focused, button counting down, status announced", () => {
    setup();
    const h1 = screen.getByRole("heading", { level: 1, name: "Kiểm tra email của bạn" });
    expect(h1).toHaveFocus();
    expect(h1).toHaveAttribute("tabindex", "-1");
    expect(
      screen.getByText("Chúng tôi đã gửi link xác nhận đến lan@mail.vn."),
    ).toBeInTheDocument();
    expect(screen.getByText("Mở link trong email để hoàn tất đăng ký.")).toBeInTheDocument();
    expect(resendButton()).toHaveTextContent("Gửi lại sau 60s");
    expect(resendButton()).toHaveAttribute("aria-disabled", "true");
    expect(status()).toHaveTextContent("Gửi lại sau 60s");
    expect(screen.getByRole("link", { name: "Đổi email" })).toHaveAttribute(
      "href",
      "/auth/register",
    );
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
  });

  it("milestones at 30 s, 50 s and 60 s", async () => {
    setup();
    await advance(30_000);
    expect(status()).toHaveTextContent("Gửi lại sau 30s");
    expect(resendButton()).toHaveTextContent("Gửi lại sau 30s");
    await advance(20_000);
    expect(status()).toHaveTextContent("Gửi lại sau 10s");
    await advance(10_000);
    expect(status()).toHaveTextContent("Có thể gửi lại");
    expect(resendButton()).toHaveTextContent("Gửi lại email");
    expect(resendButton()).not.toHaveAttribute("aria-disabled");
  });

  it("does not announce every second", async () => {
    setup();
    await advance(5_000);
    expect(status()).toHaveTextContent("Gửi lại sau 60s");
    expect(resendButton()).toHaveTextContent("Gửi lại sau 55s");
  });

  it("early click makes no call", async () => {
    const user = setup();
    await user.click(resendButton());
    expect(resend).not.toHaveBeenCalled();
    expect(resendButton()).toHaveFocus();
  });

  it("resend after 60 s: one call, pending state, countdown restarts", async () => {
    let settle: (value: unknown) => void = () => {};
    resend.mockReturnValue(new Promise((resolve) => (settle = resolve)));
    const user = setup();
    await advance(60_000);
    await user.click(resendButton());
    await user.click(resendButton());

    expect(resend).toHaveBeenCalledTimes(1);
    expect(resend).toHaveBeenCalledWith({
      type: "signup",
      email: "lan@mail.vn",
      options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
    });
    expect(resendButton()).toHaveAttribute("aria-disabled", "true");
    expect(resendButton().querySelector("svg.animate-spin")).not.toBeNull();

    await act(async () => settle({ data: {}, error: null }));
    expect(resendButton()).toHaveTextContent("Gửi lại sau 60s");
    expect(status()).toHaveTextContent("Gửi lại sau 60s");
    expect(resendButton().querySelector("svg.animate-spin")).toBeNull();
    expect(screen.queryByText("Chưa gửi lại được. Thử lại sau.")).toBeNull();
  });

  it("resend error: alert shown and countdown restarts", async () => {
    resend.mockResolvedValue({ data: {}, error: { name: "AuthApiError", status: 500 } });
    const user = setup();
    await advance(60_000);
    await user.click(resendButton());
    await advance(0);
    expect(screen.getByRole("alert")).toHaveTextContent("Chưa gửi lại được. Thử lại sau.");
    expect(resendButton()).toHaveTextContent("Gửi lại sau 60s");
    expect(status()).toHaveTextContent("Gửi lại sau 60s");
  });

  it("resend that throws shows the alert", async () => {
    resend.mockRejectedValue(new TypeError("fetch failed"));
    const user = setup();
    await advance(60_000);
    await user.click(resendButton());
    await advance(0);
    expect(screen.getByRole("alert")).toHaveTextContent("Chưa gửi lại được. Thử lại sau.");
  });

  it("countdown follows the deadline when timers are throttled", async () => {
    setup();
    // One late tick after 45 s of wall time must show the real remaining time.
    vi.setSystemTime(Date.now() + 45_000);
    await advance(1_000);
    expect(resendButton()).toHaveTextContent("Gửi lại sau 14s");
  });

  it("Đổi email clears the stored email", async () => {
    const user = setup();
    await user.click(screen.getByRole("link", { name: "Đổi email" }));
    expect(window.sessionStorage.getItem("auth.pendingEmail")).toBeNull();
  });

  it("no stored email: no email line, no resend, links shown", () => {
    window.sessionStorage.clear();
    setup();
    expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
    expect(screen.queryByText(/Chúng tôi đã gửi/)).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByRole("link", { name: "Đổi email" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toBeInTheDocument();
  });

  it("throwing storage behaves like no email", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    setup();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toBeInTheDocument();
  });
});
