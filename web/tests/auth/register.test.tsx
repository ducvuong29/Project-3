// @vitest-environment jsdom
import { AuthRetryableFetchError } from "@supabase/supabase-js";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { RegisterForm } from "@/app/auth/register/register-form";
import { REGISTER_ERRORS } from "@/lib/auth/strings";

const { signUp, push, getSupabase } = vi.hoisted(() => {
  const signUp = vi.fn();
  return {
    signUp,
    push: vi.fn(),
    getSupabase: vi.fn(() => ({ auth: { signUp } })),
  };
});

vi.mock("@/lib/supabase/client", () => ({ getSupabase }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const field = (name: RegExp) => screen.getByLabelText(name);
const submit = () => screen.getByRole("button", { name: "Tạo tài khoản" });

async function fill(
  user: ReturnType<typeof userEvent.setup>,
  email: string,
  password: string,
  confirm: string,
) {
  if (email) await user.type(field(/^Email/), email);
  if (password) await user.type(field(/^Mật khẩu/), password);
  if (confirm) await user.type(field(/^Nhập lại mật khẩu/), confirm);
}

beforeEach(() => {
  signUp.mockReset();
  push.mockReset();
  getSupabase.mockImplementation(() => ({ auth: { signUp } }));
  window.sessionStorage.clear();
});

describe("G1 render", () => {
  it("shows brand, heading, labelled fields, toggle, button, link and no disclaimer", () => {
    render(<RegisterForm />);
    expect(screen.getByRole("link", { name: "Căn Cứ" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("heading", { level: 1, name: "Đăng ký" })).toBeInTheDocument();
    expect(screen.getByText("Tạo tài khoản để lưu lịch sử và hỏi tiếp.")).toBeInTheDocument();

    const email = field(/^Email \(bắt buộc\)$/);
    expect(email).toHaveAttribute("type", "email");
    expect(email).toHaveAttribute("inputmode", "email");
    expect(email).toHaveAttribute("autocomplete", "email");
    expect(email).toHaveAttribute("autocapitalize", "none");
    expect(email).toHaveAttribute("spellcheck", "false");

    for (const name of [/^Mật khẩu \(bắt buộc\)$/, /^Nhập lại mật khẩu \(bắt buộc\)$/]) {
      expect(field(name)).toHaveAttribute("autocomplete", "new-password");
    }
    for (const input of screen.getAllByLabelText(/bắt buộc/)) {
      expect(input).not.toHaveAttribute("required");
    }
    expect(screen.getByText("Ít nhất 8 ký tự.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hiện mật khẩu" })).toBeInTheDocument();
    expect(submit()).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Đã có tài khoản? Đăng nhập" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
    expect(
      screen.queryByText("Thông tin pháp luật, không phải tư vấn pháp lý."),
    ).not.toBeInTheDocument();
    expect(document.querySelector("form")).toHaveAttribute("novalidate");
  });

  it("does not prefill the email from the pending-email storage", () => {
    window.sessionStorage.setItem("auth.pendingEmail", "old@mail.vn");
    render(<RegisterForm />);
    expect(field(/^Email/)).toHaveValue("");
  });

  it("one toggle reveals and hides both password fields", async () => {
    const user = userEvent.setup();
    render(<RegisterForm />);
    await user.click(screen.getByRole("button", { name: "Hiện mật khẩu" }));
    expect(field(/^Mật khẩu/)).toHaveAttribute("type", "text");
    expect(field(/^Nhập lại/)).toHaveAttribute("type", "text");
    await user.click(screen.getByRole("button", { name: "Ẩn mật khẩu" }));
    expect(field(/^Mật khẩu/)).toHaveAttribute("type", "password");
    expect(field(/^Nhập lại/)).toHaveAttribute("type", "password");
  });
});

describe("G1 behaviour", () => {
  it("Valid: one normalized signUp, stored email, push to G2", async () => {
    signUp.mockResolvedValue({ data: { user: { identities: [{}] } }, error: null });
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, " Lan@Mail.VN ", "12345678", "12345678");
    await user.click(submit());

    expect(signUp).toHaveBeenCalledTimes(1);
    expect(signUp).toHaveBeenCalledWith({
      email: "lan@mail.vn",
      password: "12345678",
      options: { emailRedirectTo: `${window.location.origin}/auth/confirm` },
    });
    expect(window.sessionStorage.getItem("auth.pendingEmail")).toBe("lan@mail.vn");
    expect(push).toHaveBeenCalledWith("/auth/verify-email");
  });

  it("Existing email: DOM and push identical to a new email", async () => {
    async function run(identities: unknown[]) {
      signUp.mockReset();
      push.mockReset();
      signUp.mockResolvedValue({ data: { user: { identities } }, error: null });
      const user = userEvent.setup();
      const { container } = render(<RegisterForm />);
      await fill(user, "lan@mail.vn", "12345678", "12345678");
      await user.click(submit());
      const result = { html: container.innerHTML, pushed: [...push.mock.calls] };
      cleanup();
      return result;
    }
    const fresh = await run([{}]);
    const existing = await run([]);
    expect(existing.html).toBe(fresh.html);
    expect(existing.pushed).toEqual(fresh.pushed);
  });

  it("7 characters: field error, focus, no call; 8 characters: call", async () => {
    signUp.mockResolvedValue({ data: {}, error: null });
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "1234567", "1234567");
    await user.click(submit());

    const password = field(/^Mật khẩu/);
    expect(signUp).not.toHaveBeenCalled();
    expect(screen.getByText("Mật khẩu cần ít nhất 8 ký tự")).toBeInTheDocument();
    expect(password).toHaveFocus();
    expect(password).toHaveAttribute("aria-invalid", "true");

    await user.type(password, "8");
    await user.type(field(/^Nhập lại/), "8");
    await user.click(submit());
    expect(signUp).toHaveBeenCalledTimes(1);
  });

  it("Bad email: error, focus on email, no call; error is bound to the input", async () => {
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@", "12345678", "12345678");
    await user.click(submit());

    const email = field(/^Email/);
    const error = screen.getByText("Email không hợp lệ.");
    expect(error).toHaveAttribute("role", "alert");
    expect(email).toHaveAttribute("aria-invalid", "true");
    expect(email.getAttribute("aria-describedby")).toContain(error.id);
    expect(email).toHaveFocus();
    expect(signUp).not.toHaveBeenCalled();
  });

  it("Mismatch: error on the confirmation field, no call", async () => {
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345679");
    await user.click(submit());

    const confirm = field(/^Nhập lại/);
    expect(screen.getByText("Mật khẩu nhập lại không khớp.")).toBeInTheDocument();
    expect(confirm).toHaveAttribute("aria-invalid", "true");
    expect(confirm).toHaveFocus();
    expect(signUp).not.toHaveBeenCalled();
  });

  it("shows all errors at once and focuses the first field", async () => {
    const user = userEvent.setup();
    render(<RegisterForm />);
    await user.click(submit());
    expect(screen.getByText("Email không hợp lệ.")).toBeInTheDocument();
    expect(screen.getByText("Mật khẩu cần ít nhất 8 ký tự")).toBeInTheDocument();
    expect(field(/^Email/)).toHaveFocus();
  });

  it("Pending: spinner, aria-disabled, second click makes no second call", async () => {
    signUp.mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup();
    const { container } = render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    const confirm = field(/^Nhập lại/);
    await user.click(submit());
    await user.click(submit());

    expect(signUp).toHaveBeenCalledTimes(1);
    expect(submit()).toHaveAttribute("aria-disabled", "true");
    expect(submit()).not.toBeDisabled();
    expect(container.querySelector("button[type=submit] svg.animate-spin")).not.toBeNull();
    expect(field(/^Email/)).toHaveValue("lan@mail.vn");
    expect(confirm).toBeVisible();
  });

  it("Network: a retryable fetch error shows the focused network alert and keeps values", async () => {
    signUp.mockResolvedValue({
      data: {},
      error: new AuthRetryableFetchError("offline", 0),
    });
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    await user.click(submit());

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(REGISTER_ERRORS.network);
    expect(alert).toHaveFocus();
    expect(field(/^Email/)).toHaveValue("lan@mail.vn");
    expect(field(/^Mật khẩu/)).toHaveValue("12345678");
    expect(push).not.toHaveBeenCalled();
    expect(submit()).not.toHaveAttribute("aria-disabled");
  });

  it("Network: a thrown exception shows the network alert", async () => {
    signUp.mockRejectedValue(new TypeError("fetch failed"));
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    await user.click(submit());
    expect(screen.getByRole("alert")).toHaveTextContent(REGISTER_ERRORS.network);
    expect(screen.getByRole("alert")).toHaveFocus();
  });

  it("Network: a missing env var shows the network alert", async () => {
    getSupabase.mockImplementation(() => {
      throw new Error("missing env");
    });
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    await user.click(submit());
    expect(screen.getByRole("alert")).toHaveTextContent(REGISTER_ERRORS.network);
  });

  it("Rate limited: status 429 shows the rate-limit alert, no push, nothing stored", async () => {
    signUp.mockResolvedValue({ data: {}, error: { name: "AuthApiError", status: 429 } });
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    await user.click(submit());
    expect(screen.getByRole("alert")).toHaveTextContent(REGISTER_ERRORS.rateLimit);
    expect(push).not.toHaveBeenCalled();
    expect(window.sessionStorage.getItem("auth.pendingEmail")).toBeNull();
  });

  it("a throwing sessionStorage.setItem still navigates to G2", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    signUp.mockResolvedValue({ data: {}, error: null });
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    await user.click(submit());
    expect(push).toHaveBeenCalledWith("/auth/verify-email");
    expect(screen.queryByRole("alert")).toBeNull();
    vi.restoreAllMocks();
  });

  it("API error: status 500 shows the generic alert and clears on the next submit", async () => {
    signUp.mockResolvedValueOnce({ data: {}, error: { name: "AuthApiError", status: 500 } });
    signUp.mockReturnValueOnce(new Promise(() => {}));
    const user = userEvent.setup();
    render(<RegisterForm />);
    await fill(user, "lan@mail.vn", "12345678", "12345678");
    await user.click(submit());

    expect(screen.getByRole("alert")).toHaveTextContent(REGISTER_ERRORS.generic);
    expect(screen.getByRole("alert")).toHaveFocus();
    expect(push).not.toHaveBeenCalled();

    await user.click(submit());
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
