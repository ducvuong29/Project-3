// @vitest-environment jsdom
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { RegisterForm } from "@/app/auth/register/register-form";
import { cn } from "@/lib/utils";

vi.mock("@/lib/supabase/client", () => ({ getSupabase: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

describe("conformance classes (DESIGN Components)", () => {
  it("auth-card, field, label, error text, primary button, H1", async () => {
    const user = userEvent.setup();
    const { container } = render(<RegisterForm />);
    await user.click(screen.getByRole("button", { name: "Tạo tài khoản" }));

    expect(container.querySelector('[data-slot="card"]')).toHaveClass(
      "w-full",
      "max-w-[420px]",
      "rounded-2xl",
      "border",
      "border-border",
      "bg-surface",
      "p-6",
    );
    expect(screen.getByLabelText(/^Email/)).toHaveClass(
      "min-h-touch-target",
      "rounded-md",
      "border",
      "border-border-strong",
      "bg-surface",
      "focus-visible:ring-ring/50",
    );
    expect(container.querySelector("label")).toHaveClass("text-label");
    expect(screen.getByText("Email không hợp lệ.")).toHaveClass(
      "text-caption",
      "text-destructive",
    );
    expect(screen.getByRole("button", { name: "Tạo tài khoản" })).toHaveClass(
      "w-full",
      "min-h-12",
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveClass("text-display");
  });

  it("error-alert", async () => {
    const { AlertMessage } = await import("@/components/auth/alert-message");
    render(<AlertMessage message="Lỗi" />);
    expect(screen.getByRole("alert")).toHaveClass(
      "rounded-lg",
      "border",
      "border-destructive/30",
      "bg-destructive-tint",
      "text-destructive",
    );
  });
});

describe("cn", () => {
  it("keeps a custom font-size token next to a color token", () => {
    expect(cn("text-sm", "text-caption text-destructive")).toBe("text-caption text-destructive");
  });
});

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return sources(full);
    return /\.(tsx?|css)$/.test(name) ? [full] : [];
  });
}

describe("components/** palette guard", () => {
  const root = join(import.meta.dirname, "../../components");

  it("has no dark:, text-white or bg-black classes", () => {
    const offenders = sources(root).flatMap((file) =>
      readFileSync(file, "utf8")
        .split(/\r?\n/)
        .flatMap((line, index) =>
          /(^|[\s"'`:])dark:|text-white|bg-black/.test(line) ? [`${file}:${index + 1}`] : [],
        ),
    );
    expect(offenders).toEqual([]);
  });
});
