// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AuthShell } from "@/components/auth/auth-shell";

describe("auth shell", () => {
  it("keeps the brand banner, the main landmark and a readable caption", () => {
    render(
      <AuthShell>
        <h1>Đăng nhập</h1>
      </AuthShell>,
    );
    expect(screen.getByRole("banner").querySelector("a")).toHaveAttribute("href", "/");
    expect(screen.getByRole("main")).toContainElement(screen.getByRole("heading", { level: 1 }));
    expect(screen.getByText(/^Minh họa:/)).toBeVisible();
    // The demo itself is decorative.
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  });
});
