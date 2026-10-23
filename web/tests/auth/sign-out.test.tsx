// @vitest-environment jsdom
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SessionControls } from "@/components/auth/session-controls";
import { SignOutButton } from "@/components/auth/sign-out-button";

const { signOut, getClaims, onAuthStateChange, unsubscribe, getSupabase, replace, refresh } =
  vi.hoisted(() => {
  const signOut = vi.fn();
  const getClaims = vi.fn();
  const unsubscribe = vi.fn();
  const onAuthStateChange = vi.fn();
  return {
    signOut,
    getClaims,
    onAuthStateChange,
    unsubscribe,
    getSupabase: vi.fn(() => ({ auth: { signOut, getClaims, onAuthStateChange } })),
    replace: vi.fn(),
    refresh: vi.fn(),
  };
});

vi.mock("@/lib/supabase/client", () => ({ getSupabase }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace, refresh }) }));

beforeEach(() => {
  for (const fn of [signOut, getClaims, onAuthStateChange, unsubscribe, replace, refresh]) {
    fn.mockReset();
  }
  onAuthStateChange.mockReturnValue({ data: { subscription: { unsubscribe } } });
  signOut.mockResolvedValue({ error: null });
  getSupabase.mockImplementation(() => ({ auth: { signOut, getClaims, onAuthStateChange } }));
});

describe("sign-out", () => {
  it("signs out this device only, then replaces to / and refreshes", async () => {
    render(<SignOutButton />);
    await userEvent.click(screen.getByRole("button", { name: "Đăng xuất" }));
    expect(signOut).toHaveBeenCalledTimes(1);
    expect(signOut).toHaveBeenCalledWith({ scope: "local" });
    expect(replace).toHaveBeenCalledWith("/");
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("still leaves when sign-out throws", async () => {
    signOut.mockRejectedValue(new Error("offline"));
    render(<SignOutButton />);
    await userEvent.click(screen.getByRole("button", { name: "Đăng xuất" }));
    expect(replace).toHaveBeenCalledWith("/");
  });
});

describe("home session controls", () => {
  it("shows Đăng xuất only while a session exists", async () => {
    getClaims.mockResolvedValue({ data: { claims: { sub: "u" } }, error: null });
    render(<SessionControls />);
    expect(await screen.findByRole("button", { name: "Đăng xuất" })).toBeInTheDocument();
  });

  it("shows nothing without a session", async () => {
    getClaims.mockResolvedValue({ data: null, error: { name: "AuthSessionMissingError" } });
    const { container } = render(<SessionControls />);
    await Promise.resolve();
    expect(container).toBeEmptyDOMElement();
  });

  it("shows nothing when the env is missing", async () => {
    getSupabase.mockImplementation(() => {
      throw new Error("no env");
    });
    const { container } = render(<SessionControls />);
    await Promise.resolve();
    expect(container).toBeEmptyDOMElement();
  });

  it("hides the button when a SIGNED_OUT event arrives and unsubscribes on unmount", async () => {
    getClaims.mockResolvedValue({ data: { claims: { sub: "u" } }, error: null });
    const { unmount } = render(<SessionControls />);
    expect(await screen.findByRole("button", { name: "Đăng xuất" })).toBeInTheDocument();
    const callback = onAuthStateChange.mock.calls[0][0];
    act(() => callback("SIGNED_OUT", null));
    expect(screen.queryByRole("button")).toBeNull();
    unmount();
    expect(unsubscribe).toHaveBeenCalledTimes(1);
  });
});
