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
} from "@/lib/strings";

import { DOMAINS, DRAFT_KEY } from "./fixtures";

const { apiFetch, push } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  push: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn(), refresh: vi.fn() }),
}));

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockResolvedValue(DOMAINS);
  push.mockReset();
  window.sessionStorage.clear();
});

async function renderGuest() {
  render(<CitizenHome signedIn={false} forbidden={false} />);
  await screen.findByRole("group", { name: CITIZEN_DOMAINS.groupLabel });
  return userEvent.setup();
}

describe("guest home", () => {
  it("renders the shell content and the backend data date", async () => {
    await renderGuest();

    expect(screen.getByText(CITIZEN_HEADER.brand)).toBeInTheDocument();
    expect(screen.getByText(CITIZEN_HEADER.tagline)).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 1, name: CITIZEN_HOME.heading }),
    ).toBeInTheDocument();
    expect(screen.getByText(CITIZEN_HOME.subline)).toBeInTheDocument();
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

  it("has no avatar and no history control", async () => {
    await renderGuest();
    expect(
      screen.queryByRole("button", { name: CITIZEN_HEADER.accountMenu }),
    ).toBeNull();
    expect(document.body.textContent).not.toContain("☰");
  });

  it("makes the guest composer two buttons in tab order", async () => {
    await renderGuest();
    const entry = screen.getByRole("button", {
      name: CITIZEN_COMPOSER.guestEntry,
    });
    const send = screen.getByRole("button", {
      name: CITIZEN_COMPOSER.sendLabel,
    });
    expect(entry).toHaveAttribute("type", "button");
    expect(send).toHaveAttribute("type", "button");
    expect(
      entry.compareDocumentPosition(send) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("holds a tapped sample in the draft and opens login without sending", async () => {
    const user = await renderGuest();
    await user.click(
      screen.getByRole("button", { name: SAMPLE_QUESTIONS[0] }),
    );

    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toEqual({
      question: SAMPLE_QUESTIONS[0],
      domain: null,
      returnTo: "/",
    });
    expect(push).toHaveBeenCalledWith("/auth/login");
    expect(apiFetch.mock.calls.map(([path]) => path)).toEqual(["/v1/domains"]);
  });

  it("carries the selected domain into the guest draft", async () => {
    const user = await renderGuest();
    await user.click(screen.getByRole("button", { name: "Lao động" }));
    await user.click(
      screen.getByRole("button", { name: SAMPLE_QUESTIONS[1] }),
    );

    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toEqual({
      question: SAMPLE_QUESTIONS[1],
      domain: "lao_dong",
      returnTo: "/",
    });
  });

  it("holds an empty question when the guest composer is used", async () => {
    const user = await renderGuest();
    await user.click(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.guestEntry }),
    );

    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toEqual({ question: "", domain: null, returnTo: "/" });
    expect(push).toHaveBeenCalledWith("/auth/login");
  });
});
