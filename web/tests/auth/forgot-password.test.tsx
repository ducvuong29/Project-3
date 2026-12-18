// @vitest-environment jsdom
import { AuthApiError, AuthRetryableFetchError } from "@supabase/supabase-js";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ForgotPasswordForm } from "@/app/auth/forgot-password/forgot-password-form";

const { resetPasswordForEmail, getSupabase } = vi.hoisted(() => {
  const resetPasswordForEmail = vi.fn();
  return {
    resetPasswordForEmail,
    getSupabase: vi.fn(() => ({ auth: { resetPasswordForEmail } })),
  };
});

vi.mock("@/lib/supabase/client", () => ({ getSupabase }));

// Testing Library only advances fake timers when it sees a `jest` global.
Object.assign(globalThis, { jest: { advanceTimersByTime: vi.advanceTimersByTime } });

const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const email = () => screen.getByLabelText(/^Email/);
const submit = () => screen.getByRole("button", { name: /^(Gửi link đặt lại|Gửi lại sau)/ });
const status = () => screen.getByRole("status");
const SENT = "Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu.";

async function send(user: ReturnType<typeof userEvent.setup>, address = "Lan@Mail.vn") {
  await user.type(email(), address);
  await user.click(submit());
  await advance(0);
}

function setup() {
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  const view = render(<ForgotPasswordForm />);
  return { user, view };
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: false });
  resetPasswordForEmail.mockReset();
  resetPasswordForEmail.mockResolvedValue({ data: {}, error: null });
  getSupabase.mockImplementation(() => ({ auth: { resetPasswordForEmail } }));
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("G4 render", () => {
  it("shows the shared card, copy, labelled email, full-width button and link to G3", () => {
    setup();
    expect(screen.getByRole("heading", { level: 1, name: "Quên mật khẩu" })).toBeInTheDocument();
    expect(
      screen.getByText("Nhập email đã đăng ký. Chúng tôi sẽ gửi link đặt lại mật khẩu."),
    ).toBeInTheDocument();
    expect(email()).toHaveAttribute("autocomplete", "email");
    expect(email()).toHaveAttribute("type", "email");
    expect(email()).toHaveFocus();
    expect(email()).toHaveClass("min-h-touch-target", "border-border-strong");
    expect(submit()).toHaveTextContent("Gửi link đặt lại");
    expect(submit()).toHaveClass("w-full", "min-h-12");
    expect(document.querySelector("form")).toHaveAttribute("novalidate");
    expect(screen.getByRole("link", { name: "Về trang đăng nhập" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
    const card = document.querySelector("main > div");
    expect(card).toHaveClass("w-full", "max-w-[420px]", "rounded-2xl", "border", "bg-surface", "p-6");
  });

  it("renders the polite status region at mount, empty", () => {
    setup();
    expect(status()).toHaveTextContent("");
  });
});

describe("G4 outcomes", () => {
  it("sent: one call with the normalized email and redirectTo, sent status, focus stays", async () => {
    const { user } = setup();
    await send(user);
    expect(resetPasswordForEmail).toHaveBeenCalledTimes(1);
    expect(resetPasswordForEmail).toHaveBeenCalledWith("lan@mail.vn", {
      redirectTo: `${window.location.origin}/auth/confirm`,
    });
    expect(status()).toHaveTextContent(SENT);
    expect(screen.getByText(SENT)).toHaveFocus();
    expect(email()).toHaveValue("Lan@Mail.vn");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("known and unknown emails give an identical DOM, calls and URL", async () => {
    const html: string[] = [];
    const urls: string[] = [];
    for (const address of ["known@mail.vn", "nobody@mail.vn"]) {
      resetPasswordForEmail.mockReset();
      resetPasswordForEmail.mockResolvedValue({ data: {}, error: null });
      const { user, view } = setup();
      await send(user, address);
      expect(resetPasswordForEmail).toHaveBeenCalledTimes(1);
      html.push(view.container.innerHTML.replaceAll(address, "{email}"));
      urls.push(window.location.href);
      view.unmount();
    }
    expect(html[0]).toBe(html[1]);
    expect(urls[0]).toBe(urls[1]);
  });

  it.each([
    ["429", new AuthApiError("limit", 429, "over_email_send_rate_limit")],
    ["500", new AuthRetryableFetchError("server", 500)],
  ])("HTTP %s shows the same sent status as success", async (_name, error) => {
    resetPasswordForEmail.mockResolvedValue({ data: null, error });
    const { user } = setup();
    await send(user);
    expect(status()).toHaveTextContent(SENT);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(submit()).toHaveTextContent("Gửi lại sau 60s");
  });

  it("an HTTP error renders the same DOM as success", async () => {
    const html: string[] = [];
    for (const result of [
      { data: {}, error: null },
      { data: null, error: new AuthRetryableFetchError("server", 500) },
    ]) {
      resetPasswordForEmail.mockReset();
      resetPasswordForEmail.mockResolvedValue(result);
      const { user, view } = setup();
      await send(user, "lan@mail.vn");
      html.push(view.container.innerHTML);
      view.unmount();
    }
    expect(html[0]).toBe(html[1]);
  });

  it.each([
    [
      "retryable status 0",
      () =>
        resetPasswordForEmail.mockResolvedValue({
          data: null,
          error: new AuthRetryableFetchError("offline", 0),
        }),
    ],
    ["a throw", () => resetPasswordForEmail.mockRejectedValue(new TypeError("fetch failed"))],
  ])("no response (%s): focused error alert, no sent status, no countdown", async (_name, arrange) => {
    arrange();
    const { user } = setup();
    await send(user);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Chưa gửi được link. Thử lại.");
    expect(alert).toHaveFocus();
    expect(status()).not.toHaveTextContent(SENT);
    expect(submit()).toHaveTextContent("Gửi link đặt lại");
    expect(email()).toHaveValue("Lan@Mail.vn");
  });

  it("missing env is a no-response failure", async () => {
    getSupabase.mockImplementation(() => {
      throw new Error("no env");
    });
    const { user } = setup();
    await send(user);
    expect(screen.getByRole("alert")).toHaveTextContent("Chưa gửi được link. Thử lại.");
  });
});

describe("G4 cooldown", () => {
  it("blocks a second call, counts down with milestones, then re-enables", async () => {
    const { user } = setup();
    await send(user);
    expect(submit()).toHaveAttribute("aria-disabled", "true");
    expect(submit()).toHaveTextContent("Gửi lại sau 60s");
    expect(status()).toHaveTextContent("Gửi lại sau 60s");

    await user.click(submit());
    await advance(0);
    expect(resetPasswordForEmail).toHaveBeenCalledTimes(1);

    await advance(30_000);
    expect(status()).toHaveTextContent("Gửi lại sau 30s");
    await advance(20_000);
    expect(status()).toHaveTextContent("Gửi lại sau 10s");
    await advance(10_000);
    expect(status()).toHaveTextContent("Có thể gửi lại");
    expect(submit()).toHaveTextContent("Gửi link đặt lại");
    expect(submit()).not.toHaveAttribute("aria-disabled");

    await user.click(submit());
    await advance(0);
    expect(resetPasswordForEmail).toHaveBeenCalledTimes(2);
  });
});

describe("G4 failure after a sent", () => {
  it("a later no-response failure replaces the sent status with the alert", async () => {
    const { user } = setup();
    await send(user);
    expect(status()).toHaveTextContent(SENT);
    await advance(60_000);
    resetPasswordForEmail.mockRejectedValue(new TypeError("fetch failed"));
    await user.click(submit());
    await advance(0);
    expect(screen.getByRole("alert")).toHaveTextContent("Chưa gửi được link. Thử lại.");
    expect(status()).not.toHaveTextContent(SENT);
  });
});

describe("G4 validation", () => {
  it("empty: 'Nhập email.', focus the field, no call", async () => {
    const { user } = setup();
    await user.click(submit());
    expect(screen.getByText("Nhập email.")).toBeInTheDocument();
    expect(email()).toHaveFocus();
    expect(resetPasswordForEmail).not.toHaveBeenCalled();
  });

  it("bad format: 'Email không hợp lệ.', focus the field, no call", async () => {
    const { user } = setup();
    await user.type(email(), "lan@");
    await user.click(submit());
    expect(screen.getByText("Email không hợp lệ.")).toBeInTheDocument();
    expect(email()).toHaveFocus();
    expect(resetPasswordForEmail).not.toHaveBeenCalled();
  });

  it("pending submit ignores a second click", async () => {
    resetPasswordForEmail.mockReturnValue(new Promise(() => {}));
    const { user } = setup();
    await user.type(email(), "lan@mail.vn");
    await user.click(submit());
    await user.click(submit());
    expect(resetPasswordForEmail).toHaveBeenCalledTimes(1);
    expect(submit()).toHaveAttribute("aria-disabled", "true");
  });
});
