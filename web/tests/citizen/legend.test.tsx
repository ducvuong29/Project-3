// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import { CITIZEN_HEADER, TRUST_LEGEND } from "@/lib/strings";

import { DOMAINS, homeApi } from "./fixtures";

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
  apiFetch.mockImplementation(homeApi);
  window.sessionStorage.clear();
});

describe("empty-state legend", () => {
  it("shows the compact three-row legend without expanding anything", () => {
    const { container } = render(
      <CitizenHome signedIn={false} forbidden={false} />,
    );
    const legend = container.querySelector(
      'section[aria-labelledby="trust-legend-heading"]',
    ) as HTMLElement;
    expect(legend).not.toBeNull();
    expect(
      within(legend).getByRole("heading", { name: TRUST_LEGEND.heading }),
    ).toBeInTheDocument();
    // Persistent, not a disclosure: all three rows are present at rest.
    expect(legend.querySelector("details")).toBeNull();
    const rows = within(legend).getAllByRole("listitem");
    expect(rows).toHaveLength(TRUST_LEGEND.rows.length);
    for (const row of TRUST_LEGEND.rows) {
      expect(within(legend).getByText(row.label)).toBeInTheDocument();
      expect(
        within(legend).getByText(row.text, { exact: false }),
      ).toBeInTheDocument();
    }
  });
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

describe("label help from the header", () => {
  it("shows the FR-22 sentence and restores focus to the header trigger on cancel", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <CitizenHome signedIn={false} forbidden={false} />,
    );
    const dialog = container.querySelector("dialog") as HTMLDialogElement;
    const trigger = screen.getByRole("button", {
      name: CITIZEN_HEADER.helpLabel,
    });
    await user.click(trigger);
    expect(
      within(dialog).getByText(TRUST_LEGEND.meaning),
    ).toBeInTheDocument();
    expect(dialog).toHaveAttribute("open");

    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    await waitFor(() => expect(dialog).not.toHaveAttribute("open"));
    expect(trigger).toHaveFocus();
  });
});
