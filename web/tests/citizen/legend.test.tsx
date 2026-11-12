// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import { CITIZEN_HEADER, TRUST_LEGEND } from "@/lib/strings";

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

describe("help legend dialog", () => {
  it("opens the static legend from ? and closes again", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <CitizenHome signedIn={false} forbidden={false} />,
    );
    const dialog = container.querySelector("dialog");
    expect(dialog).not.toBeNull();
    expect(dialog).not.toHaveAttribute("open");

    await user.click(
      screen.getByRole("button", { name: CITIZEN_HEADER.helpLabel }),
    );

    expect(dialog).toHaveAttribute("open");
    const scope = within(dialog as HTMLElement);
    for (const row of TRUST_LEGEND.rows) {
      expect(scope.getByText(row.label)).toBeInTheDocument();
      expect(scope.getByText(row.text, { exact: false })).toBeInTheDocument();
    }

    await user.click(scope.getByRole("button", { name: TRUST_LEGEND.close }));
    expect(dialog).not.toHaveAttribute("open");
  });
});
