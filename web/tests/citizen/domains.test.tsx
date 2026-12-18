// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";

import { DOMAINS } from "./fixtures";
import { DOMAIN_TRIGGER } from "./domain-helpers";

const { apiFetch, router } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  router: { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() },
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
// One stable router object: a fresh one per render would re-run effects that
// depend on it (src: use-conversation-list's load callback).
vi.mock("next/navigation", () => ({ useRouter: () => router }));

beforeEach(() => {
  apiFetch.mockReset();
  window.sessionStorage.clear();
});

describe("domains loading", () => {
  it("shows an error and a retry that restores the filter and the date", async () => {
    apiFetch.mockRejectedValueOnce(new Error("offline"));
    apiFetch.mockResolvedValue(DOMAINS);
    const user = userEvent.setup();
    render(<CitizenHome signedIn={false} forbidden={false} />);

    expect(
      await screen.findByText(CITIZEN_HEADER.domainsError),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: DOMAIN_TRIGGER }),
    ).toBeNull();
    expect(screen.queryByText(/Dữ liệu pháp luật cập nhật/)).toBeNull();

    await user.click(
      screen.getByRole("button", { name: CITIZEN_HEADER.retry }),
    );

    expect(
      await screen.findByRole("button", { name: DOMAIN_TRIGGER }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Dữ liệu pháp luật cập nhật đến 15/09/2026"),
    ).toBeInTheDocument();
  });

  it("omits the date when corpus_as_of is null", async () => {
    apiFetch.mockResolvedValue({ ...DOMAINS, corpus_as_of: null });
    render(<CitizenHome signedIn={false} forbidden={false} />);

    await screen.findByRole("button", { name: DOMAIN_TRIGGER });
    expect(screen.queryByText(/Dữ liệu pháp luật cập nhật/)).toBeNull();
  });
});
