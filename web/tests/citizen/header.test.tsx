// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";

import { DOMAINS } from "./fixtures";

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockResolvedValue(DOMAINS);
  window.sessionStorage.clear();
});

describe("citizen header", () => {
  it("shows brand, tagline, date, help and the filters", async () => {
    render(<CitizenHome signedIn={false} forbidden={false} />);
    await screen.findByRole("group", { name: CITIZEN_DOMAINS.groupLabel });

    expect(screen.getByText(CITIZEN_HEADER.brand)).toBeInTheDocument();
    expect(screen.getByText(CITIZEN_HEADER.tagline)).toHaveClass(
      "max-compact-header-max:hidden",
    );
    expect(
      screen.getByText("Dữ liệu pháp luật cập nhật đến 15/09/2026"),
    ).toHaveClass("max-compact-header-max:w-full");
    expect(
      screen.getByRole("button", { name: CITIZEN_HEADER.helpLabel }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: CITIZEN_HEADER.accountMenu }),
    ).toBeNull();
  });

  it("shows the avatar only when signed in", async () => {
    render(<CitizenHome signedIn forbidden={false} />);
    await screen.findByRole("group", { name: CITIZEN_DOMAINS.groupLabel });

    const avatar = screen.getByRole("button", {
      name: CITIZEN_HEADER.accountMenu,
    });
    expect(avatar).toHaveClass("size-11");
    expect(avatar).toHaveClass("min-h-touch-target");
    expect(avatar).toHaveClass("min-w-touch-target");
  });
});
