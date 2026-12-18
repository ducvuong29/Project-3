// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import {
  CITIZEN_COMPOSER,
  CITIZEN_DOMAINS,
  CITIZEN_HEADER,
  CITIZEN_HOME,
  SAMPLE_QUESTIONS,
  SMALL_TALK,
} from "@/lib/strings";

import { DOMAINS, DRAFT_KEY } from "./fixtures";
import { DOMAIN_TRIGGER, pickDomain } from "./domain-helpers";

const { apiFetch, router, push } = vi.hoisted(() => {
  const router = { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() };
  return { apiFetch: vi.fn(), router, push: router.push };
});

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
// One stable router object: a fresh one per render would re-run effects that
// depend on it (src: use-conversation-list's load callback).
vi.mock("next/navigation", () => ({ useRouter: () => router }));

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockResolvedValue(DOMAINS);
  push.mockReset();
  window.sessionStorage.clear();
  window.history.replaceState(null, "", "/");
});

async function renderGuest() {
  render(<CitizenHome signedIn={false} forbidden={false} />);
  await screen.findByRole("button", { name: DOMAIN_TRIGGER });
  return userEvent.setup();
}

describe("guest home", () => {
  it("renders the shell content and the backend data date", async () => {
    await renderGuest();

    expect(screen.getByText(CITIZEN_HEADER.brand)).toBeInTheDocument();
    expect(screen.queryByText(CITIZEN_HEADER.tagline)).toBeNull();
    expect(
      screen.getByRole("heading", { level: 1, name: CITIZEN_HOME.heading }),
    ).toBeInTheDocument();
    expect(screen.getByText(CITIZEN_HOME.subline)).toBeInTheDocument();
    expect(screen.getByText(CITIZEN_HOME.samplesLabel)).toBeInTheDocument();
    expect(
      screen.getByText("Dữ liệu pháp luật cập nhật đến 15/09/2026"),
    ).toBeInTheDocument();
    // The OD-2 placeholder is registry-only and never rendered.
    expect(screen.queryByText(CITIZEN_HEADER.dataDatePlaceholder)).toBeNull();
    for (const question of SAMPLE_QUESTIONS) {
      expect(
        screen.getByRole("button", { name: question }),
      ).toBeInTheDocument();
    }
    expect(
      screen.getByRole("region", { name: "Cách đọc nhãn ở đầu mỗi câu trả lời" }),
    ).toBeInTheDocument();
  });

  it("shows the guest sign-in link but no avatar or history control", async () => {
    await renderGuest();
    const signIn = screen.getByRole("link", { name: CITIZEN_HEADER.signIn });
    expect(signIn).toHaveAttribute("href", "/auth/login");
    expect(signIn).toHaveClass("min-h-touch-target");
    expect(
      screen.queryByRole("button", { name: CITIZEN_HEADER.accountMenu }),
    ).toBeNull();
    expect(document.body.textContent).not.toContain("☰");
  });

  it("gives guests the real composer with one deferred-auth send control", async () => {
    await renderGuest();
    const textarea = screen.getByLabelText(CITIZEN_COMPOSER.label);
    expect(textarea.tagName).toBe("TEXTAREA");
    expect(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.sendGuestLabel }),
    ).toBeEnabled();
    expect(screen.getByText(CITIZEN_COMPOSER.guestHint)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: CITIZEN_COMPOSER.sendLabel }),
    ).toBeNull();
  });

  it("fills and focuses the composer from a sample without navigating", async () => {
    const user = await renderGuest();
    await user.click(
      screen.getByRole("button", { name: SAMPLE_QUESTIONS[0] }),
    );

    const textarea = screen.getByLabelText(
      CITIZEN_COMPOSER.label,
    ) as HTMLTextAreaElement;
    expect(textarea).toHaveValue(SAMPLE_QUESTIONS[0]);
    expect(textarea).toHaveFocus();
    expect(window.sessionStorage.getItem(DRAFT_KEY)).toBeNull();
    expect(push).not.toHaveBeenCalled();
  });

  it("holds the trimmed question and selected domain for login instead of sending", async () => {
    const user = await renderGuest();
    await pickDomain(user, "Lao động");
    const textarea = screen.getByLabelText(CITIZEN_COMPOSER.label);
    await user.type(textarea, `  ${SAMPLE_QUESTIONS[1]}  `);
    await user.click(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.sendGuestLabel }),
    );

    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toEqual({
      question: SAMPLE_QUESTIONS[1],
      domain: "lao_dong",
      returnTo: "/",
    });
    expect(push).toHaveBeenCalledWith("/auth/login");
    expect(apiFetch.mock.calls.map(([path]) => path)).toEqual(["/v1/domains"]);
  });

  it("holds the current path and search as the return target", async () => {
    window.history.replaceState(null, "", "/?notice=forbidden");
    const user = await renderGuest();
    const textarea = screen.getByLabelText(CITIZEN_COMPOSER.label);
    await user.type(textarea, SAMPLE_QUESTIONS[2]);
    await user.click(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.sendGuestLabel }),
    );

    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toEqual({
      question: SAMPLE_QUESTIONS[2],
      domain: null,
      returnTo: "/?notice=forbidden",
    });
  });

  it("is a no-op on an empty guest submit", async () => {
    const user = await renderGuest();
    await user.click(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.sendGuestLabel }),
    );

    expect(window.sessionStorage.getItem(DRAFT_KEY)).toBeNull();
    expect(push).not.toHaveBeenCalled();
    expect(apiFetch.mock.calls.map(([path]) => path)).toEqual(["/v1/domains"]);
  });

  it("answers small talk locally without auth or a held draft", async () => {
    const user = await renderGuest();
    const textarea = screen.getByLabelText(CITIZEN_COMPOSER.label);
    await user.type(textarea, "Xin chào{Enter}");

    // The reply is both in the thread (a paragraph) and in the sr-only
    // announcer; target the visible turn.
    expect(
      await screen.findByText(SMALL_TALK.greeting, { selector: "p" }),
    ).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
    expect(window.sessionStorage.getItem(DRAFT_KEY)).toBeNull();
    expect(apiFetch.mock.calls.map(([path]) => path)).toEqual(["/v1/domains"]);
  });
});
