// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";

import { DOMAINS, homeApi } from "./fixtures";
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
  apiFetch.mockImplementation(homeApi);
  window.sessionStorage.clear();
});

describe("citizen header", () => {
  it("shows brand, tagline, date, help and the filters", async () => {
    render(<CitizenHome signedIn={false} forbidden={false} />);
    await screen.findByRole("button", { name: DOMAIN_TRIGGER });

    expect(screen.getByText(CITIZEN_HEADER.brand)).toBeInTheDocument();
    // The tagline lives in the signed-in rail only; the guest bar stays quiet.
    expect(screen.queryByText(CITIZEN_HEADER.tagline)).toBeNull();
    expect(
      screen.getByText("Dữ liệu pháp luật cập nhật đến 15/09/2026"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: CITIZEN_HEADER.helpLabel }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: CITIZEN_HEADER.accountMenu }),
    ).toBeNull();
  });

  it("gives guests a touch-sized sign-in link in a reading-width bar", async () => {
    render(<CitizenHome signedIn={false} forbidden={false} />);
    await screen.findByRole("button", { name: DOMAIN_TRIGGER });

    const signIn = screen.getByRole("link", { name: CITIZEN_HEADER.signIn });
    expect(signIn).toHaveAttribute("href", "/auth/login");
    expect(signIn).toHaveClass("min-h-touch-target");
    const frame = screen.getByRole("banner").firstElementChild;
    expect(frame).toHaveClass("max-w-reading");
    expect(frame).not.toHaveClass("max-w-content");
  });

  it("shows the avatar only when signed in", async () => {
    render(<CitizenHome signedIn forbidden={false} />);
    await screen.findByRole("button", { name: DOMAIN_TRIGGER });

    const avatar = screen.getByRole("button", {
      name: CITIZEN_HEADER.accountMenu,
    });
    expect(avatar).toHaveClass("size-touch-target");
    expect(avatar).toHaveClass("min-h-touch-target");
    expect(avatar).toHaveClass("min-w-touch-target");
    expect(
      screen.queryByRole("link", { name: CITIZEN_HEADER.signIn }),
    ).toBeNull();
    expect(screen.getByRole("banner").firstElementChild).toHaveClass(
      "min-[1024px]:max-w-content",
    );
  });
});
