// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SignOutButton } from "@/components/auth/sign-out-button";

const { signOut, getSupabase, replace, refresh } = vi.hoisted(() => {
  const signOut = vi.fn();
  return {
    signOut,
    getSupabase: vi.fn(() => ({ auth: { signOut } })),
    replace: vi.fn(),
    refresh: vi.fn(),
  };
});

vi.mock("@/lib/supabase/client", () => ({ getSupabase }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace, refresh }) }));

beforeEach(() => {
  for (const fn of [signOut, getSupabase, replace, refresh]) fn.mockReset();
  getSupabase.mockImplementation(() => ({ auth: { signOut } }));
  signOut.mockResolvedValue({ error: null });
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
