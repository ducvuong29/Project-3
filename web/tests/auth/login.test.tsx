// @vitest-environment jsdom
import { AuthRetryableFetchError } from "@supabase/supabase-js";
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LoginForm } from "@/app/auth/login/login-form";
import { DRAFT_PREVIEW, LOGIN_ALERTS, RESET_LINK, VERIFY } from "@/lib/auth/strings";

const { signInWithPassword, getClaims, resend, getSupabase, replace, push, refresh, query } =
  vi.hoisted(() => {
    const signInWithPassword = vi.fn();
    const getClaims = vi.fn();
    const resend = vi.fn();
    return {
      signInWithPassword,
      getClaims,
      resend,
      getSupabase: vi.fn(() => ({ auth: { signInWithPassword, getClaims, resend } })),
      replace: vi.fn(),
      push: vi.fn(),
      refresh: vi.fn(),
      query: { value: "" },
    };
  });

vi.mock("@/lib/supabase/client", () => ({ getSupabase }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace, refresh }),
  useSearchParams: () => new URLSearchParams(query.value),
}));

// The draft preview reads the public domain catalog for its label.
const { useDomains } = vi.hoisted(() => ({ useDomains: vi.fn() }));
vi.mock("@/lib/citizen/domains", () => ({ useDomains }));

// Testing Library only advances fake timers when it sees a `jest` global.
Object.assign(globalThis, { jest: { advanceTimersByTime: vi.advanceTimersByTime } });

const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const claimsFor = (role?: string) => ({
  data: { claims: { sub: "u1", app_metadata: role ? { user_role: role } : {} } },
  error: null,
});
const NO_SESSION = { data: null, error: { name: "AuthSessionMissingError" } };
const DRAFT = { question: "Q", domain: null, returnTo: "/" };

async function setup(search = "", { signedIn }: { signedIn?: string | false } = {}) {
  query.value = search;
  if (signedIn !== undefined && signedIn !== false) {
    getClaims.mockResolvedValue(claimsFor(signedIn));
  }
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  const view = render(<LoginForm />);
  await advance(0);
  return { user, view };
}

const email = () => screen.getByLabelText(/^Email/);
const pw = () => screen.getByLabelText(/^Mật khẩu/);
const submit = () => screen.getByRole("button", { name: "Đăng nhập" });
const resendButton = () => screen.getByRole("button", { name: /^Gửi lại/ });
const status = () => screen.getByRole("status");

async function login(user: ReturnType<typeof userEvent.setup>, address = "Lan@Mail.vn") {
  await user.type(email(), address);
  await user.type(pw(), "secret123");
  await user.click(submit());
  await advance(0);
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: false });
  for (const fn of [signInWithPassword, getClaims, resend, replace, push, refresh]) fn.mockReset();
  getClaims.mockResolvedValue(NO_SESSION);
  signInWithPassword.mockResolvedValue({ data: {}, error: null });
  getSupabase.mockImplementation(() => ({ auth: { signInWithPassword, getClaims, resend } }));
  useDomains.mockReturnValue({
    status: "ready",
    domains: [{ value: "hon_nhan", label: "Hôn nhân và gia đình" }],
    corpusAsOf: null,
    retry: vi.fn(),
  });
  window.sessionStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("G3 render", () => {
  it("shows the shared auth-card, labelled fields, toggle, button and links", async () => {
    await setup();
    expect(screen.getByRole("heading", { level: 1, name: "Đăng nhập" })).toBeInTheDocument();
    expect(email()).toHaveFocus();
    expect(email()).toHaveAttribute("autocomplete", "email");
    expect(email()).toHaveAttribute("type", "email");
    expect(pw()).toHaveAttribute("autocomplete", "current-password");
    expect(screen.getByRole("button", { name: "Hiện mật khẩu" })).toBeInTheDocument();
    expect(submit()).toHaveClass("w-full", "min-h-12");
    expect(document.querySelector("form")).toHaveAttribute("novalidate");
    expect(screen.getByRole("link", { name: "Quên mật khẩu?" })).toHaveAttribute(
      "href",
      "/auth/forgot-password",
    );
    expect(screen.getByRole("link", { name: "Đăng ký" })).toHaveAttribute(
      "href",
      "/auth/register",
    );
  });

  it("puts the forgot link on the password label row and the register link below the button", async () => {
    await setup();
    const forgot = screen.getByRole("link", { name: "Quên mật khẩu?" });
    const label = screen.getByText(/^Mật khẩu/, { selector: "label" });
    // Same grid as the label and the input, on the label's row (right column).
    expect(label.parentElement).toBe(forgot.closest("div")?.parentElement);
    expect(forgot.closest("div")).toHaveClass("col-start-2", "row-start-1");
    expect(label).toHaveClass("col-start-1", "row-start-1");
    // Tab order: input, then forgot link, then submit.
    const tabbable = Array.from(
      document.querySelectorAll<HTMLElement>("input, button, a[href]"),
    );
    const idx = (el: HTMLElement) => tabbable.indexOf(el);
    expect(idx(forgot)).toBeGreaterThan(idx(pw()));
    expect(idx(forgot)).toBeLessThan(idx(submit()));
    expect(forgot).toHaveClass("min-h-touch-target");

    const register = screen.getByRole("link", { name: "Đăng ký" });
    expect(screen.getByText("Chưa có tài khoản?")).toBeInTheDocument();
    expect(
      submit().compareDocumentPosition(register) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(document.querySelector("form")).not.toContainElement(register);
    expect(register).toHaveClass("min-h-touch-target");
    const card = document.querySelector("main > div");
    expect(card).toHaveClass("w-full", "max-w-[420px]", "rounded-2xl", "border", "bg-surface", "p-6");
    expect(screen.getByLabelText(/^Email/)).toHaveClass("min-h-touch-target", "border-border-strong");
  });

  it("shows only the H1 until the session check settles", async () => {
    getClaims.mockReturnValue(new Promise(() => {}));
    query.value = "";
    render(<LoginForm />);
    await advance(0);
    expect(screen.getByRole("heading", { level: 1, name: "Đăng nhập" })).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByLabelText(/^Email/)).toBeNull();
  });

  it("missing env: the form still renders", async () => {
    getSupabase.mockImplementation(() => {
      throw new Error("no env");
    });
    await setup();
    expect(email()).toBeInTheDocument();
  });
});

describe("G3 login outcomes", () => {
  it("user without a draft: one sign-in call, replace('/'), pending email cleared", async () => {
    window.sessionStorage.setItem("auth.pendingEmail", "lan@mail.vn");
    const { user } = await setup();
    getClaims.mockResolvedValue(claimsFor("user"));
    await login(user);
    expect(signInWithPassword).toHaveBeenCalledTimes(1);
    expect(signInWithPassword).toHaveBeenCalledWith({
      email: "lan@mail.vn",
      password: "secret123",
    });
    expect(replace).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/");
    expect(window.sessionStorage.getItem("auth.pendingEmail")).toBeNull();
    // The destination page takes focus from this one-shot flag.
    expect(window.sessionStorage.getItem("auth.focusLanding")).toBe("1");
    expect(submit()).toHaveAttribute("aria-disabled", "true");
  });

  it("a successful sign-in with next=/account goes to /account", async () => {
    const { user } = await setup("next=%2Faccount");
    getClaims.mockResolvedValue(claimsFor("user"));
    await login(user);
    expect(replace).toHaveBeenCalledWith("/account");
  });

  it.each(["admin", "editor"])("%s without a draft goes to /admin", async (role) => {
    const { user } = await setup();
    getClaims.mockResolvedValue(claimsFor(role));
    await login(user);
    expect(replace).toHaveBeenCalledWith("/admin");
  });

  it("a held draft sends every role to its returnTo and stays unchanged", async () => {
    const raw = JSON.stringify(DRAFT);
    window.sessionStorage.setItem("auth.draft", raw);
    const { user } = await setup();
    getClaims.mockResolvedValue(claimsFor("editor"));
    await login(user);
    expect(replace).toHaveBeenCalledWith("/");
    expect(window.sessionStorage.getItem("auth.draft")).toBe(raw);
  });

  it("a bad returnTo falls back to /", async () => {
    window.sessionStorage.setItem(
      "auth.draft",
      JSON.stringify({ ...DRAFT, returnTo: "//evil.com" }),
    );
    const { user } = await setup();
    getClaims.mockResolvedValue(claimsFor("admin"));
    await login(user);
    expect(replace).toHaveBeenCalledWith("/");
  });

  it("an unreadable claims call after sign-in still lands as user", async () => {
    const { user } = await setup();
    getClaims.mockRejectedValue(new Error("boom"));
    await login(user);
    expect(replace).toHaveBeenCalledWith("/");
  });

  it("wrong credentials: identical DOM for known and unknown emails, focus Email", async () => {
    window.sessionStorage.setItem("auth.draft", JSON.stringify(DRAFT));
    signInWithPassword.mockResolvedValue({
      data: {},
      error: { name: "AuthApiError", status: 400, code: "invalid_credentials" },
    });
    const html: string[] = [];
    const urls: string[] = [];
    for (const address of ["known@mail.vn", "nobody@mail.vn"]) {
      const { user, view } = await setup("", { signedIn: false });
      await login(user, address);
      expect(screen.getByRole("alert")).toHaveTextContent("Email hoặc mật khẩu không đúng");
      expect(email()).toHaveFocus();
      expect(replace).not.toHaveBeenCalled();
      // The typed address is the only legitimate difference between the two renders.
      html.push(view.container.innerHTML.replaceAll(address, "{email}"));
      urls.push(window.location.href);
      view.unmount();
    }
    expect(html[0]).toBe(html[1]);
    expect(urls[0]).toBe(urls[1]);
    expect(window.sessionStorage.getItem("auth.draft")).toBe(JSON.stringify(DRAFT));
  });

  it("network errors show the focused network alert (retryable, throw)", async () => {
    const failures = [
      () => signInWithPassword.mockResolvedValue({
        data: {},
        error: new AuthRetryableFetchError("offline", 0),
      }),
      () => signInWithPassword.mockRejectedValue(new TypeError("fetch failed")),
    ];
    for (const arrange of failures) {
      arrange();
      const { user, view } = await setup();
      await login(user);
      const alert = screen.getByRole("alert");
      expect(alert).toHaveTextContent("Không kết nối được. Kiểm tra mạng và thử lại.");
      expect(alert).toHaveFocus();
      expect(email()).toHaveValue("Lan@Mail.vn");
      view.unmount();
    }
  });

  it("429 shows a rate-limit alert with a reset link, not the offline message", async () => {
    signInWithPassword.mockResolvedValue({
      data: {},
      error: { name: "AuthApiError", status: 429, code: "over_request_rate_limit" },
    });
    const { user } = await setup();
    await login(user);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(LOGIN_ALERTS.rateLimit);
    expect(alert).not.toHaveTextContent("Không kết nối được");
    expect(alert).toHaveFocus();
    expect(within(alert).getByRole("link", { name: "Quên mật khẩu?" })).toHaveAttribute(
      "href",
      "/auth/forgot-password",
    );
  });

  it("invalid input: field errors, focus the first, no call", async () => {
    const { user } = await setup();
    await user.type(email(), "lan@");
    await user.click(submit());
    expect(screen.getByText("Email không hợp lệ.")).toBeInTheDocument();
    expect(screen.getByText("Nhập mật khẩu.")).toBeInTheDocument();
    expect(email()).toHaveFocus();
    expect(signInWithPassword).not.toHaveBeenCalled();
  });

  it("empty password only: focus the password field", async () => {
    const { user } = await setup();
    await user.type(email(), "lan@mail.vn");
    await user.click(submit());
    expect(pw()).toHaveFocus();
    expect(signInWithPassword).not.toHaveBeenCalled();
  });

  it("pending submit ignores a second click", async () => {
    signInWithPassword.mockReturnValue(new Promise(() => {}));
    const { user } = await setup();
    await user.type(email(), "lan@mail.vn");
    await user.type(pw(), "secret123");
    await user.click(submit());
    await user.click(submit());
    expect(signInWithPassword).toHaveBeenCalledTimes(1);
    expect(submit()).toHaveAttribute("aria-disabled", "true");
  });
});

describe("G3 unconfirmed email", () => {
  const unconfirmed = {
    data: {},
    error: { name: "AuthApiError", status: 400, code: "email_not_confirmed" },
  };

  it("shows the alert with an active resend that is focused; click resends and counts down", async () => {
    signInWithPassword.mockResolvedValue(unconfirmed);
    resend.mockResolvedValue({ data: {}, error: null });
    const { user } = await setup();
    await login(user);

    expect(screen.getAllByRole("alert")[0]).toHaveTextContent(LOGIN_ALERTS.unconfirmed);
    expect(resendButton()).toHaveTextContent(VERIFY.resend);
    expect(resendButton()).not.toHaveAttribute("aria-disabled");
    expect(resendButton()).toHaveFocus();

    await user.click(resendButton());
    await advance(0);
    expect(resend).toHaveBeenCalledTimes(1);
    expect(resend).toHaveBeenCalledWith({
      type: "signup",
      email: "lan@mail.vn",
      options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
    });
    expect(resendButton()).toHaveTextContent("Gửi lại sau 60s");
    expect(status()).toHaveTextContent("Gửi lại sau 60s");

    await user.click(resendButton());
    expect(resend).toHaveBeenCalledTimes(1);

    await advance(30_000);
    expect(status()).toHaveTextContent("Gửi lại sau 30s");
    await advance(20_000);
    expect(status()).toHaveTextContent("Gửi lại sau 10s");
    await advance(10_000);
    expect(status()).toHaveTextContent("Có thể gửi lại");
    expect(resendButton()).toHaveTextContent(VERIFY.resend);
  });

  it("a failed resend shows the resend error", async () => {
    signInWithPassword.mockResolvedValue(unconfirmed);
    resend.mockResolvedValue({ data: {}, error: { name: "AuthApiError", status: 500 } });
    const { user } = await setup();
    await login(user);
    await user.click(resendButton());
    await advance(0);
    expect(screen.getByText("Chưa gửi lại được. Thử lại sau.")).toBeInTheDocument();
  });
});

describe("G3 arrival", () => {
  it("confirmed with a session replaces at once and keeps the status readable", async () => {
    await setup("notice=confirmed", { signedIn: "user" });
    expect(replace).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/");
    expect(status()).toHaveTextContent("Email đã được xác nhận.");
    expect(window.sessionStorage.getItem("auth.focusLanding")).toBe("1");
  });

  it("a session without a notice replaces at once and shows no draft preview", async () => {
    window.sessionStorage.setItem("auth.draft", JSON.stringify(DRAFT));
    await setup("", { signedIn: "admin" });
    expect(replace).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/");
    expect(screen.queryByText(DRAFT_PREVIEW.heading)).toBeNull();
  });

  it("an existing session with next=/account goes to /account", async () => {
    await setup("next=%2Faccount", { signedIn: "user" });
    expect(replace).toHaveBeenCalledWith("/account");
  });

  it("a session without a notice or draft sends editors to /admin", async () => {
    await setup("", { signedIn: "editor" });
    expect(replace).toHaveBeenCalledWith("/admin");
  });

  it("race: the arrival and a login allow only one replace", async () => {
    const { user } = await setup("notice=confirmed", { signedIn: "user" });
    await login(user);
    expect(replace).toHaveBeenCalledTimes(1);
    await advance(5_000);
    expect(replace).toHaveBeenCalledTimes(1);
  });

  it("bad link: expired alert with resend focused; resend uses the typed email", async () => {
    resend.mockResolvedValue({ data: {}, error: null });
    const { user } = await setup("error=confirm_link");
    expect(screen.getByRole("alert")).toHaveTextContent(LOGIN_ALERTS.confirmLink);
    expect(resendButton()).toHaveFocus();

    await user.click(resendButton());
    expect(resend).not.toHaveBeenCalled();
    expect(screen.getByText("Email không hợp lệ.")).toBeInTheDocument();
    expect(email()).toHaveFocus();

    await user.type(email(), "lan@mail.vn");
    await user.click(resendButton());
    await advance(0);
    expect(resend).toHaveBeenCalledTimes(1);
    expect(resend.mock.calls[0][0].email).toBe("lan@mail.vn");
  });

  it("expired with a draft: banner focused, preview shown, draft unchanged", async () => {
    const raw = JSON.stringify(DRAFT);
    window.sessionStorage.setItem("auth.draft", raw);
    await setup("reason=expired");
    const banner = screen.getByRole("alert");
    expect(banner).toHaveTextContent("Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.");
    expect(banner).toHaveFocus();
    expect(screen.getByText(DRAFT_PREVIEW.heading)).toBeInTheDocument();
    expect(window.sessionStorage.getItem("auth.draft")).toBe(raw);
  });

  it("expired plus a bad link shows only the expired banner", async () => {
    await setup("reason=expired&error=confirm_link");
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Phiên đăng nhập đã hết hạn");
    expect(screen.getByRole("alert")).toHaveFocus();
    expect(screen.queryByRole("button", { name: /^Gửi lại/ })).toBeNull();
  });

  it("confirmed without a session shows the status and the normal form", async () => {
    await setup("notice=confirmed");
    expect(status()).toHaveTextContent("Email đã được xác nhận.");
    expect(email()).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a held draft shows the question and domain preview without any query", async () => {
    const draft = { question: "Ly hôn thì con ở với ai?", domain: "hon_nhan", returnTo: "/" };
    window.sessionStorage.setItem("auth.draft", JSON.stringify(draft));
    await setup();
    expect(screen.getByRole("heading", { level: 2, name: DRAFT_PREVIEW.heading })).toBeInTheDocument();
    expect(screen.getByText("Ly hôn thì con ở với ai?")).toBeInTheDocument();
    expect(screen.getByText("Lĩnh vực: Hôn nhân và gia đình")).toBeInTheDocument();
    expect(screen.getByText(DRAFT_PREVIEW.restoreNote)).toBeInTheDocument();
  });

  it("a null domain reads as all domains", async () => {
    window.sessionStorage.setItem("auth.draft", JSON.stringify(DRAFT));
    await setup();
    expect(screen.getByText("Lĩnh vực: Tất cả")).toBeInTheDocument();
  });

  it("discard clears the held draft, announces it and focuses the email", async () => {
    const raw = JSON.stringify(DRAFT);
    window.sessionStorage.setItem("auth.draft", raw);
    const { user } = await setup();
    await user.click(screen.getByRole("button", { name: DRAFT_PREVIEW.discard }));
    expect(window.sessionStorage.getItem("auth.draft")).toBeNull();
    expect(screen.queryByText(DRAFT_PREVIEW.heading)).toBeNull();
    expect(status()).toHaveTextContent(DRAFT_PREVIEW.discarded);
    expect(email()).toHaveFocus();
  });
});

describe("G3 password reset (1.6b)", () => {
  const RESET_ALERT = RESET_LINK.message;

  it("bad reset link: alert with the 'Gửi link mới' link to G4, link focused", async () => {
    await setup("error=reset_link");
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(RESET_ALERT);
    const link = screen.getByRole("link", { name: "Gửi link mới" });
    expect(alert).toContainElement(link);
    expect(link).toHaveAttribute("href", "/auth/forgot-password");
    expect(link).toHaveFocus();
  });

  it("after reset, no session: the status and the normal form", async () => {
    await setup("notice=password_reset");
    expect(status()).toHaveTextContent("Đã đặt mật khẩu mới. Đăng nhập để tiếp tục.");
    expect(status()).not.toHaveTextContent("Email đã được xác nhận.");
    expect(email()).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  it("password_reset with reason=expired: the expired banner only", async () => {
    await setup("notice=password_reset&reason=expired");
    expect(screen.getByRole("alert")).toHaveTextContent("Phiên đăng nhập đã hết hạn");
    expect(status()).not.toHaveTextContent("Đã đặt mật khẩu mới");
  });

  it("password_reset with error=reset_link: the reset-link alert only", async () => {
    await setup("notice=password_reset&error=reset_link");
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent(RESET_ALERT);
    expect(status()).not.toHaveTextContent("Đã đặt mật khẩu mới");
  });

  it("reason=expired beats error=reset_link", async () => {
    await setup("reason=expired&error=reset_link");
    expect(screen.getByRole("alert")).toHaveTextContent("Phiên đăng nhập đã hết hạn");
  });

  it("password_reset with confirmed: the password-reset status only", async () => {
    await setup("notice=confirmed&notice=password_reset");
    expect(status()).toHaveTextContent("Đã đặt mật khẩu mới. Đăng nhập để tiếp tục.");
    expect(status()).not.toHaveTextContent("Email đã được xác nhận.");
  });

  it("a session keeps the 1.6a behaviour: replace at once, notice dropped", async () => {
    await setup("notice=password_reset", { signedIn: "user" });
    expect(replace).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/");
    expect(status()).not.toHaveTextContent("Đã đặt mật khẩu mới");
  });
});
