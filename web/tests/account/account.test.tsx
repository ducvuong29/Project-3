// @vitest-environment jsdom
import { AuthApiError, AuthRetryableFetchError } from "@supabase/supabase-js";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChangePasswordForm } from "@/components/account/change-password-form";
import { HistorySection } from "@/components/account/history-section";
import { SignOutButton } from "@/components/account/sign-out-button";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { ACCOUNT } from "@/lib/strings";

const { apiFetch, signInWithPassword, updateUser, signOut, replace, toastSuccess } =
  vi.hoisted(() => ({
    apiFetch: vi.fn(),
    signInWithPassword: vi.fn(),
    updateUser: vi.fn(),
    signOut: vi.fn(),
    replace: vi.fn(),
    toastSuccess: vi.fn(),
  }));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  apiFetch,
}));
vi.mock("@/lib/supabase/client", () => ({
  getSupabase: () => ({ auth: { signInWithPassword, updateUser, signOut } }),
  MissingSupabaseEnvError: class extends Error {},
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: replace, replace, refresh: vi.fn() }),
}));
vi.mock("sonner", () => ({ toast: { success: toastSuccess } }));

const flush = () => act(async () => {});

const ROW_A = {
  conversation_id: "00000000-0000-4000-8000-00000000000a",
  title: "Ly hôn đơn phương",
  created_at: "2026-11-01T10:00:00Z",
  updated_at: "2026-11-02T10:00:00Z",
  last_answer_status: null,
};
const ROW_B = {
  ...ROW_A,
  conversation_id: "00000000-0000-4000-8000-00000000000b",
  title: "Hợp đồng lao động",
};

const deleteName = (title: string) => ACCOUNT.deleteOneLabel(title);

beforeEach(() => {
  for (const fn of [
    apiFetch,
    signInWithPassword,
    updateUser,
    signOut,
    replace,
    toastSuccess,
  ]) {
    fn.mockReset();
  }
  signInWithPassword.mockResolvedValue({ data: {}, error: null });
  updateUser.mockResolvedValue({ data: {}, error: null });
  signOut.mockResolvedValue({ error: null });
  window.history.replaceState(null, "", "/account");
});

describe("change password", () => {
  async function open() {
    const user = userEvent.setup();
    render(<ChangePasswordForm email="a@b.vn" />);
    await user.click(screen.getByRole("button", { name: ACCOUNT.changePassword }));
    return user;
  }
  async function fill(
    user: ReturnType<typeof userEvent.setup>,
    cur: string,
    next: string,
    again: string,
  ) {
    await user.type(screen.getByLabelText(/^Mật khẩu hiện tại/), cur);
    await user.type(screen.getByLabelText(/^Mật khẩu mới/), next);
    await user.type(screen.getByLabelText(/^Nhập lại mật khẩu mới/), again);
    await user.click(screen.getByRole("button", { name: ACCOUNT.savePassword }));
    await flush();
  }

  it("sets the autocomplete attributes", async () => {
    await open();
    expect(screen.getByLabelText(/^Mật khẩu hiện tại/)).toHaveAttribute(
      "autocomplete",
      "current-password",
    );
    expect(screen.getByLabelText(/^Mật khẩu mới/)).toHaveAttribute("autocomplete", "new-password");
    expect(screen.getByLabelText(/^Nhập lại mật khẩu mới/)).toHaveAttribute(
      "autocomplete",
      "new-password",
    );
  });

  it("each field has its own toggle with a per-field name and keeps the value", async () => {
    const user = await open();
    const fields = [
      [/^Mật khẩu hiện tại/, ACCOUNT.showCurrentPassword, ACCOUNT.hideCurrentPassword],
      [/^Mật khẩu mới/, ACCOUNT.showNewPassword, ACCOUNT.hideNewPassword],
      [/^Nhập lại mật khẩu mới/, ACCOUNT.showConfirmPassword, ACCOUNT.hideConfirmPassword],
    ] as const;
    expect(screen.queryByRole("button", { name: "Hiện mật khẩu" })).toBeNull();
    await user.type(screen.getByLabelText(fields[1][0]), "secret123");
    for (const [label, show, hide] of fields) {
      expect(screen.getByLabelText(label)).toHaveAttribute("type", "password");
      await user.click(screen.getByRole("button", { name: show }));
      expect(screen.getByLabelText(label)).toHaveAttribute("type", "text");
      // Only the pressed field is revealed.
      for (const [other] of fields) {
        if (other !== label) expect(screen.getByLabelText(other)).toHaveAttribute("type", "password");
      }
      await user.click(screen.getByRole("button", { name: hide }));
      expect(screen.getByLabelText(label)).toHaveAttribute("type", "password");
    }
    expect(screen.getByLabelText(fields[1][0])).toHaveValue("secret123");
  });

  it("the trigger reports expanded state and controls the panel", async () => {
    const user = userEvent.setup();
    render(<ChangePasswordForm email="a@b.vn" />);
    const trigger = screen.getByRole("button", { name: ACCOUNT.changePassword });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByLabelText(/^Mật khẩu hiện tại/)).toBeNull();
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    const panel = document.getElementById(trigger.getAttribute("aria-controls") ?? "");
    expect(panel).not.toBeNull();
    expect(panel).toContainElement(screen.getByLabelText(/^Mật khẩu hiện tại/));
    await waitFor(() => expect(screen.getByLabelText(/^Mật khẩu hiện tại/)).toHaveFocus());
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await waitFor(() => expect(screen.queryByLabelText(/^Mật khẩu hiện tại/)).toBeNull());
    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it("short new password: field error, no network call", async () => {
    const user = await open();
    await fill(user, "oldsecret", "1234567", "1234567");
    expect(screen.getByText("Mật khẩu cần ít nhất 8 ký tự")).toBeInTheDocument();
    expect(signInWithPassword).not.toHaveBeenCalled();
  });

  it("mismatch: error directly under the confirm field", async () => {
    const user = await open();
    await fill(user, "oldsecret", "newsecret1", "newsecret2");
    const error = screen.getByText("Mật khẩu nhập lại không khớp.");
    expect(error).toBeInTheDocument();
    expect(screen.getByLabelText(/^Nhập lại mật khẩu mới/).getAttribute("aria-describedby")).toContain(error.id);
    expect(signInWithPassword).not.toHaveBeenCalled();
  });

  it("wrong current password: alert bound to the field, focus moved, updateUser not called", async () => {
    signInWithPassword.mockResolvedValue({
      data: {},
      error: new AuthApiError("bad", 400, "invalid_credentials"),
    });
    const user = await open();
    await fill(user, "wrongpass", "newsecret1", "newsecret1");
    const field = screen.getByLabelText(/^Mật khẩu hiện tại/);
    const error = screen.getByText(ACCOUNT.currentWrong);
    expect(error).toHaveAttribute("role", "alert");
    expect(field.getAttribute("aria-describedby")).toContain(error.id);
    expect(field).toHaveFocus();
    expect(updateUser).not.toHaveBeenCalled();
  });

  it("success: re-auths, updates, toasts, clears the fields and collapses", async () => {
    const user = await open();
    await fill(user, "oldsecret", "newsecret1", "newsecret1");
    expect(signInWithPassword).toHaveBeenCalledWith({ email: "a@b.vn", password: "oldsecret" });
    expect(updateUser).toHaveBeenCalledWith({ password: "newsecret1" });
    expect(toastSuccess).toHaveBeenCalledWith(ACCOUNT.passwordChanged);
    await waitFor(() => expect(screen.queryByLabelText(/^Mật khẩu mới/)).toBeNull());
    await user.click(screen.getByRole("button", { name: ACCOUNT.changePassword }));
    expect(screen.getByLabelText(/^Mật khẩu hiện tại/)).toHaveValue("");
    expect(screen.getByLabelText(/^Mật khẩu mới/)).toHaveValue("");
    expect(screen.getByLabelText(/^Nhập lại mật khẩu mới/)).toHaveValue("");
  });

  it("Cancel is disabled while a change is in flight", async () => {
    signInWithPassword.mockReturnValue(new Promise(() => {}));
    const user = await open();
    await fill(user, "oldsecret", "newsecret1", "newsecret1");
    expect(screen.getByRole("button", { name: ACCOUNT.cancel })).toBeDisabled();
  });

  it("same_password maps to the new field", async () => {
    updateUser.mockResolvedValue({
      data: {},
      error: new AuthApiError("same", 422, "same_password"),
    });
    const user = await open();
    await fill(user, "oldsecret", "newsecret1", "newsecret1");
    expect(screen.getByText("Mật khẩu mới phải khác mật khẩu cũ.")).toBeInTheDocument();
    expect(screen.getByLabelText(/^Mật khẩu mới/)).toHaveFocus();
  });

  it("network failure: page-level alert, inputs kept", async () => {
    signInWithPassword.mockResolvedValue({
      data: {},
      error: new AuthRetryableFetchError("off", 0),
    });
    const user = await open();
    await fill(user, "oldsecret", "newsecret1", "newsecret1");
    expect(screen.getByText("Không kết nối được. Kiểm tra mạng và thử lại.")).toBeInTheDocument();
    expect(screen.getByLabelText(/^Mật khẩu mới/)).toHaveValue("newsecret1");
    expect(updateUser).not.toHaveBeenCalled();
  });
});

describe("history section", () => {
  type Step = (path: string, init?: RequestInit) => unknown;
  function script(...steps: Step[]) {
    const queue = [...steps];
    apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
      const next = queue.shift();
      if (!next) throw new Error(`unexpected call ${path}`);
      return next(path, init);
    });
  }

  it("shows privacy copy, rows with date and delete names, and no account deletion", async () => {
    script(() => ({ items: [ROW_A, ROW_B] }));
    render(<HistorySection />);
    await flush();
    expect(screen.getByText(ACCOUNT.privacy)).toBeInTheDocument();
    expect(screen.getByText(ACCOUNT.logsNote)).toBeInTheDocument();
    expect(screen.getAllByText("02/11/2026")).toHaveLength(2);
    expect(screen.getByRole("button", { name: deleteName(ROW_A.title) })).toBeInTheDocument();
    expect(screen.queryByText("Xóa tài khoản")).toBeNull();
    // Each row opens its conversation on the citizen home.
    expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
      `/?c=${ROW_A.conversation_id}`,
      `/?c=${ROW_B.conversation_id}`,
    ]);
    expect(screen.getByRole("link", { name: /Ly hôn đơn phương/ })).toBeInTheDocument();
  });

  it("empty history: empty state and no delete-all", async () => {
    script(() => ({ items: [] }));
    render(<HistorySection />);
    await flush();
    expect(screen.getByText(ACCOUNT.empty)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: ACCOUNT.deleteAll })).toBeNull();
  });

  it("loading: busy skeleton with hidden text, then the list", async () => {
    let release: (value: unknown) => void = () => {};
    script(() => new Promise((resolve) => (release = resolve)));
    const { container } = render(<HistorySection />);
    expect(container.querySelector('[aria-busy="true"]')).not.toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent(ACCOUNT.loading);
    expect(screen.queryByText(ACCOUNT.empty)).toBeNull();
    release({ items: [ROW_A] });
    expect(await screen.findByText(ROW_A.title)).toBeInTheDocument();
    expect(container.querySelector('[aria-busy="true"]')).toBeNull();
  });

  it("load failure then retry", async () => {
    script(
      () => {
        throw new ApiNetworkError();
      },
      () => ({ items: [ROW_A] }),
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    expect(screen.getByRole("alert")).toHaveTextContent(ACCOUNT.loadFailed);
    await user.click(screen.getByRole("button", { name: ACCOUNT.retry }));
    expect(await screen.findByText(ROW_A.title)).toBeInTheDocument();
  });

  it("dialog: focus on Hủy, body warns, Esc cancels with no request, focus returns", async () => {
    script(() => ({ items: [ROW_A] }));
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    const trigger = screen.getByRole("button", { name: ACCOUNT.deleteAll });
    await user.click(trigger);
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText(/Không thể hoàn tác\.$/)).toBeInTheDocument();
    await waitFor(() =>
      expect(within(dialog).getByRole("button", { name: ACCOUNT.cancel })).toHaveFocus(),
    );
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(trigger).toHaveFocus();
  });

  it("delete-one dialog: fixed heading, clamped full-title preview, focus on Hủy, Esc returns focus", async () => {
    const longTitle = "Tôi thuê nhà và chủ nhà tự ý tăng giá thuê giữa kỳ hợp đồng ".repeat(6).trim();
    script(() => ({ items: [{ ...ROW_A, title: longTitle }] }));
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    const opener = screen.getByRole("button", { name: deleteName(longTitle) });
    await user.click(opener);
    const dialog = await screen.findByRole("alertdialog", { name: "Xóa cuộc trò chuyện?" });
    const preview = dialog.querySelector("p[title]") as HTMLElement;
    expect(preview).toHaveAttribute("title", longTitle);
    expect(preview).toHaveClass("break-words");
    // The clamp sits on an inner box: padding on a clamped box shows line 3.
    expect(preview.firstElementChild).toHaveClass("line-clamp-2");
    expect(dialog).toHaveAccessibleDescription(new RegExp(ACCOUNT.deleteOneBody.slice(0, 20)));
    const cancel = within(dialog).getByRole("button", { name: ACCOUNT.cancel });
    await waitFor(() => expect(cancel).toHaveFocus());
    await user.tab();
    expect(within(dialog).getByRole("button", { name: ACCOUNT.deleteOneConfirm })).toHaveFocus();
    await user.tab();
    expect(cancel).toHaveFocus(); // focus stays trapped
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(opener).toHaveFocus();
  });

  it("delete all: DELETE, empty state, toast", async () => {
    script(
      () => ({ items: [ROW_A] }),
      (path, init) => {
        expect(path).toBe("/v1/conversations");
        expect(init?.method).toBe("DELETE");
        return undefined;
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: ACCOUNT.deleteAll }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteAllConfirm }));
    expect(await screen.findByText(ACCOUNT.empty)).toBeInTheDocument();
    expect(toastSuccess).toHaveBeenCalledWith(ACCOUNT.deleteAllDone);
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("delete all fails: alert, dialog closed, data unchanged", async () => {
    script(
      () => ({ items: [ROW_A] }),
      () => {
        throw new ApiEnvelopeError(500, "internal", "x", true);
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: ACCOUNT.deleteAll }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteAllConfirm }));
    expect(await screen.findByText(ACCOUNT.deleteAllFailed)).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.getByText(ROW_A.title)).toBeInTheDocument();
    expect(toastSuccess).not.toHaveBeenCalled();
  });

  it("delete one: DELETE by id removes only that row", async () => {
    script(
      () => ({ items: [ROW_A, ROW_B] }),
      (path) => {
        expect(path).toBe(`/v1/conversations/${ROW_A.conversation_id}`);
        return undefined;
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: deleteName(ROW_A.title) }));
    const dialog = await screen.findByRole("alertdialog", {
      name: "Xóa cuộc trò chuyện?",
    });
    expect(within(dialog).getByText(ROW_A.title)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: ACCOUNT.deleteOneConfirm }));
    await waitFor(() => expect(screen.queryByText(ROW_A.title)).toBeNull());
    expect(screen.getByText(ROW_B.title)).toBeInTheDocument();
    expect(toastSuccess).toHaveBeenCalledWith(ACCOUNT.deleteOneDone);
  });

  it("delete one success: focus lands on the history heading", async () => {
    script(() => ({ items: [ROW_A] }), () => undefined);
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: deleteName(ROW_A.title) }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteOneConfirm }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: ACCOUNT.historyHeading })).toHaveFocus(),
    );
  });

  it("delete all success: focus lands on the history heading", async () => {
    script(() => ({ items: [ROW_A] }), () => undefined);
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: ACCOUNT.deleteAll }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteAllConfirm }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: ACCOUNT.historyHeading })).toHaveFocus(),
    );
  });

  it("delete all: a 404 is a failure, list kept", async () => {
    script(
      () => ({ items: [ROW_A] }),
      () => {
        throw new ApiEnvelopeError(404, "not_found", "x");
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: ACCOUNT.deleteAll }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteAllConfirm }));
    expect(await screen.findByText(ACCOUNT.deleteAllFailed)).toBeInTheDocument();
    expect(screen.getByText(ROW_A.title)).toBeInTheDocument();
  });

  it("delete one: 404 removes the row", async () => {
    script(
      () => ({ items: [ROW_A] }),
      () => {
        throw new ApiEnvelopeError(404, "conversation_not_found", "x");
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: deleteName(ROW_A.title) }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteOneConfirm }));
    expect(await screen.findByText(ACCOUNT.empty)).toBeInTheDocument();
  });

  it("delete one: other error keeps the row and alerts", async () => {
    script(
      () => ({ items: [ROW_A] }),
      () => {
        throw new ApiNetworkError();
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: deleteName(ROW_A.title) }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteOneConfirm }));
    expect(await screen.findByRole("alert")).toHaveTextContent(ACCOUNT.deleteOneFailed);
    expect(screen.getByText(ROW_A.title)).toBeInTheDocument();
  });

  it("load 401: sends an expired session to login with /account as next", async () => {
    script(() => {
      throw new ApiEnvelopeError(401, "unauthorized", "Hết hạn.");
    });
    render(<HistorySection />);
    await waitFor(() =>
      expect(replace).toHaveBeenCalledWith(
        `/auth/login?reason=expired&next=${encodeURIComponent("/account")}`,
      ),
    );
  });

  it("delete 401: redirects to login and keeps the row", async () => {
    script(
      () => ({ items: [ROW_A] }),
      () => {
        throw new ApiEnvelopeError(401, "unauthorized", "Hết hạn.");
      },
    );
    const user = userEvent.setup();
    render(<HistorySection />);
    await flush();
    await user.click(screen.getByRole("button", { name: deleteName(ROW_A.title) }));
    await user.click(await screen.findByRole("button", { name: ACCOUNT.deleteOneConfirm }));
    await waitFor(() =>
      expect(replace).toHaveBeenCalledWith(
        `/auth/login?reason=expired&next=${encodeURIComponent("/account")}`,
      ),
    );
    expect(screen.getByText(ROW_A.title)).toBeInTheDocument();
  });
});

describe("sign out", () => {
  it("keeps the button busy while the local session clears", async () => {
    signOut.mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup();
    render(<SignOutButton />);
    const button = screen.getByRole("button", { name: ACCOUNT.signOut });
    await user.click(button);
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAttribute("aria-busy", "true");
    await user.click(button);
    expect(signOut).toHaveBeenCalledTimes(1);
  });
});
