// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import {
  CITIZEN_COMPOSER,
  CITIZEN_HEADER,
  CITIZEN_HOME,
  SAMPLE_QUESTIONS,
} from "@/lib/strings";

import { DOMAINS, DRAFT_KEY, homeApi } from "./fixtures";

const { apiFetch, push, replace, refresh, router, signOut } = vi.hoisted(
  () => {
    const router = { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() };
    return {
      apiFetch: vi.fn(),
      push: router.push,
      replace: router.replace,
      refresh: router.refresh,
      router,
      signOut: vi.fn(),
    };
  },
);

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("@/lib/supabase/client", () => ({
  getSupabase: () => ({ auth: { signOut } }),
}));
// One stable router object: a fresh one per render would re-run effects that
// depend on it (src: use-conversation-list's load callback).
vi.mock("next/navigation", () => ({ useRouter: () => router }));

beforeAll(() => {
  Object.defineProperty(globalThis, "ResizeObserver", {
    configurable: true,
    value: class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  });
  Element.prototype.hasPointerCapture = () => false;
  Element.prototype.setPointerCapture = () => {};
  Element.prototype.releasePointerCapture = () => {};
  HTMLElement.prototype.scrollIntoView = () => {};
});

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(homeApi);
  push.mockReset();
  replace.mockReset();
  refresh.mockReset();
  signOut.mockReset();
  signOut.mockResolvedValue({ error: null });
  window.sessionStorage.clear();
});

async function renderSignedIn(): Promise<HTMLTextAreaElement> {
  render(<CitizenHome signedIn forbidden={false} />);
  return (await screen.findByLabelText(
    CITIZEN_COMPOSER.label,
  )) as HTMLTextAreaElement;
}

describe("signed-in home", () => {
  it("renders the textarea, notices, avatar and the guest empty state", async () => {
    const textarea = await renderSignedIn();

    expect(textarea.tagName).toBe("TEXTAREA");
    expect(textarea.closest(".border-border-strong")).toBeInTheDocument();
    expect(screen.getAllByText(CITIZEN_COMPOSER.dataNotice)[0]).toBeVisible();
    expect(screen.getByText(CITIZEN_COMPOSER.disclaimer)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: CITIZEN_HEADER.accountMenu })
        .className,
    ).toContain("min-h-touch-target");
    const send = screen.getByRole("button", {
      name: CITIZEN_COMPOSER.sendLabel,
    });
    expect(send).toBeInTheDocument();
    expect(send).not.toHaveAttribute("aria-disabled", "true");

    expect(
      screen.getByRole("heading", { level: 1, name: CITIZEN_HOME.heading }),
    ).toBeInTheDocument();
    for (const question of SAMPLE_QUESTIONS) {
      expect(
        screen.getByRole("button", { name: question }),
      ).toBeInTheDocument();
    }
  });

  it("restores the draft verbatim, focuses it, restores the domain and clears it", async () => {
    window.sessionStorage.setItem(
      DRAFT_KEY,
      JSON.stringify({
        question: "Câu hỏi được giữ lại",
        domain: "lao_dong",
        returnTo: "/",
      }),
    );
    const textarea = await renderSignedIn();

    await waitFor(() =>
      expect(textarea).toHaveValue("Câu hỏi được giữ lại"),
    );
    expect(textarea).toHaveFocus();
    expect(window.sessionStorage.getItem(DRAFT_KEY)).toBeNull();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Lao động" })).toHaveAttribute(
        "aria-pressed",
        "true",
      ),
    );
    expect(apiFetch.mock.calls.map(([path]) => path)).toEqual([
      "/v1/domains",
      "/v1/conversations",
    ]);
  });

  it("does not steal focus from the forbidden notice when restoring a draft", async () => {
    window.sessionStorage.setItem(
      DRAFT_KEY,
      JSON.stringify({
        question: "Câu hỏi được giữ lại",
        domain: null,
        returnTo: "/",
      }),
    );
    render(<CitizenHome signedIn forbidden />);
    const textarea = (await screen.findByLabelText(
      CITIZEN_COMPOSER.label,
    )) as HTMLTextAreaElement;

    await waitFor(() =>
      expect(textarea).toHaveValue("Câu hỏi được giữ lại"),
    );
    expect(textarea).not.toHaveFocus();
    expect(
      screen.getByRole("heading", { level: 1, name: CITIZEN_HOME.heading }),
    ).toHaveFocus();
  });

  it("leaves the composer empty for a malformed draft", async () => {
    window.sessionStorage.setItem(DRAFT_KEY, "{not json");
    const textarea = await renderSignedIn();
    expect(textarea).toHaveValue("");
  });

  it("focuses the empty-state heading after the login landing flag and clears it", async () => {
    window.sessionStorage.setItem("auth.focusLanding", "1");
    render(<CitizenHome signedIn forbidden={false} />);

    const heading = await screen.findByRole("heading", {
      level: 1,
      name: CITIZEN_HOME.heading,
    });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(heading).toHaveAttribute("tabindex", "-1");
    expect(window.sessionStorage.getItem("auth.focusLanding")).toBeNull();
  });

  it("focuses a restored draft instead of the heading and consumes the flag", async () => {
    window.sessionStorage.setItem("auth.focusLanding", "1");
    window.sessionStorage.setItem(
      DRAFT_KEY,
      JSON.stringify({
        question: "Câu hỏi được giữ lại",
        domain: null,
        returnTo: "/",
      }),
    );
    const textarea = await renderSignedIn();

    await waitFor(() => expect(textarea).toHaveValue("Câu hỏi được giữ lại"));
    expect(textarea).toHaveFocus();
    expect(window.sessionStorage.getItem("auth.focusLanding")).toBeNull();
    // Restoring a draft never sends it.
    expect(apiFetch.mock.calls.map(([path]) => path)).toEqual([
      "/v1/domains",
      "/v1/conversations",
    ]);
  });

  it("shows the counter only from 1800 and never exceeds 2000", async () => {
    const textarea = await renderSignedIn();

    fireEvent.change(textarea, { target: { value: "a".repeat(1799) } });
    expect(screen.queryByText("1799/2000")).toBeNull();

    fireEvent.change(textarea, { target: { value: "a".repeat(1800) } });
    expect(screen.getByText("1800/2000")).toBeInTheDocument();

    fireEvent.change(textarea, { target: { value: "a".repeat(2500) } });
    expect(textarea).toHaveValue("a".repeat(2000));
    expect(screen.getByText("2000/2000")).toBeInTheDocument();
  });

  it("normalizes pasted text to NFC", async () => {
    const textarea = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "é" } });
    expect(textarea).toHaveValue("é");
  });

  it("inserts a newline for Shift+Enter", async () => {
    const textarea = await renderSignedIn();
    await userEvent.type(textarea, "dòng một{Shift>}{Enter}{/Shift}dòng hai");
    expect(textarea).toHaveValue("dòng một\ndòng hai");
  });

  it("fills the composer from a sample without navigating", async () => {
    const textarea = await renderSignedIn();
    await userEvent.click(
      screen.getByRole("button", { name: SAMPLE_QUESTIONS[2] }),
    );
    expect(textarea).toHaveValue(SAMPLE_QUESTIONS[2]);
    expect(push).not.toHaveBeenCalled();
  });

  it("offers the account link and sign-out in the avatar menu", async () => {
    await renderSignedIn();
    const user = userEvent.setup();
    await user.click(
      screen.getByRole("button", { name: CITIZEN_HEADER.accountMenu }),
    );

    const item = await screen.findByRole("menuitem", {
      name: CITIZEN_HEADER.signOut,
    });
    expect(screen.getAllByRole("menuitem")).toHaveLength(2);
    expect(
      screen.getByRole("menuitem", { name: CITIZEN_HEADER.accountMenu }),
    ).toHaveAttribute("href", "/account");
    await user.click(item);

    await waitFor(() =>
      expect(signOut).toHaveBeenCalledWith({ scope: "local" }),
    );
    expect(replace).toHaveBeenCalledWith("/");
    expect(refresh).toHaveBeenCalledTimes(1);
  });
});
