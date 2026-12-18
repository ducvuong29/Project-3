// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PasswordToggle } from "@/components/auth/password-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";

const ui = (name: string) => readFileSync(join(import.meta.dirname, "../../components/ui", name), "utf8");

describe("Button", () => {
  it.each(["default", "primary", "destructive", "outline", "secondary", "ghost", "link", "chip", "citation"] as const)(
    "%s shares the control radius and named transitions",
    (variant) => {
      render(<Button variant={variant}>x</Button>);
      const button = screen.getByRole("button");
      expect(button).toHaveClass("rounded-control", "motion-reduce:transition-none");
      expect(button.className).not.toContain("transition-all");
      expect(button.className).not.toMatch(/shadow-/);
      expect(button.className).toContain("hover:");
      expect(button.className).toContain("active:");
    },
  );

  it("gives press feedback (scale 0.98, off under reduced motion) and 44px on coarse pointers", () => {
    render(<Button size="sm">x</Button>);
    const button = screen.getByRole("button");
    expect(button).toHaveClass("active:scale-98", "motion-reduce:active:scale-100", "pointer-coarse:min-h-touch-target");
  });

  it("chip reads its selected state from aria-pressed", () => {
    render(<Button variant="chip" aria-pressed="true">Lao động</Button>);
    const chip = screen.getByRole("button", { name: "Lao động" });
    expect(chip.className).toContain("aria-pressed:border-primary");
    expect(chip.className).toContain("data-[state=on]:bg-primary-tint-strong");
  });

  it("citation chip is bordered at rest and gets the 1.5px selected rule", () => {
    render(<Button variant="citation">Điều 15</Button>);
    const chip = screen.getByRole("button", { name: "Điều 15" });
    expect(chip.className).toContain("border-border-strong");
    expect(chip.className).toContain("bg-primary-tint");
    expect(chip.className).toContain("aria-pressed:border-150");
  });

  it("text buttons carry no border-strong outline", () => {
    for (const variant of ["outline", "chip"] as const) {
      const { unmount } = render(<Button variant={variant}>x</Button>);
      expect(screen.getByRole("button").className).not.toContain("border-border-strong");
      unmount();
    }
  });

  it("icon is a 44px touch target and marks aria-disabled visibly", () => {
    render(<Button size="icon" aria-label="Đóng" aria-disabled="true" />);
    const button = screen.getByRole("button", { name: "Đóng" });
    expect(button).toHaveClass("size-touch-target");
    expect(button.className).toContain("aria-disabled:opacity-50");
  });

  it("lets a caller override the radius without keeping both", () => {
    render(<Button className="rounded-full">x</Button>);
    expect(screen.getByRole("button")).toHaveClass("rounded-full");
    expect(screen.getByRole("button")).not.toHaveClass("rounded-control");
  });
});

describe("depth by borders, not shadows", () => {
  it("Card and Input have no shadow", () => {
    const { container } = render(<><Card /><Input aria-label="e" /></>);
    for (const el of Array.from(container.children)) expect(el.className).not.toMatch(/shadow-/);
  });

  it("no ui primitive uses a shadow or transition-all", () => {
    for (const file of ["alert.tsx", "button.tsx", "card.tsx", "input.tsx", "label.tsx", "skeleton.tsx"]) {
      expect(ui(file), file).not.toMatch(/shadow-|transition-all/);
    }
  });
});

describe("Skeleton", () => {
  it("pulses only when motion is allowed", () => {
    const { container } = render(<Skeleton />);
    expect(container.firstElementChild).toHaveClass("motion-safe:animate-pulse");
  });
});

describe("PasswordToggle", () => {
  it("is an icon button whose name follows the state", () => {
    const { rerender } = render(<PasswordToggle visible={false} onToggle={() => {}} />);
    expect(screen.getByRole("button", { name: "Hiện mật khẩu" })).toHaveClass("size-touch-target");
    rerender(<PasswordToggle visible onToggle={() => {}} />);
    expect(screen.getByRole("button", { name: "Ẩn mật khẩu" })).toBeInTheDocument();
  });
});
