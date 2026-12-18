// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import {
  CITIZEN_COMPOSER,
  CITIZEN_DOMAINS,
  CITIZEN_HOME,
  CITIZEN_HEADER,
} from "@/lib/strings";

import { DOMAINS } from "./fixtures";
import { DOMAIN_TRIGGER, pickDomain } from "./domain-helpers";

const { apiFetch, askMock, router } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  askMock: vi.fn(),
  router: { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() },
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("@/lib/sse", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/sse")>();
  return { ...actual, ask: askMock };
});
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
  HTMLElement.prototype.scrollIntoView = () => {};
});

beforeEach(() => {
  apiFetch.mockReset();
  askMock.mockReset();
  apiFetch.mockImplementation(async (path: string) =>
    path === "/v1/conversations" ? { items: [] } : DOMAINS,
  );
  window.history.replaceState(null, "", "/");
  window.sessionStorage.clear();
  document.title = CITIZEN_HEADER.brand;
});

async function renderSignedIn() {
  render(<CitizenHome signedIn forbidden={false} />);
  return (await screen.findByLabelText(
    CITIZEN_COMPOSER.label,
  )) as HTMLTextAreaElement;
}

// The composer is the sticky region that holds the textarea.
function composerRegion(textarea: HTMLElement): HTMLElement {
  return textarea.closest("div.sticky") as HTMLElement;
}

describe("composer chrome", () => {
  it("puts the domain filter in the composer footer, below the input and out of the header", async () => {
    const textarea = await renderSignedIn();
    const region = composerRegion(textarea);
    const group = await within(region).findByRole("button", { name: DOMAIN_TRIGGER });
    expect(
      group.compareDocumentPosition(textarea) & Node.DOCUMENT_POSITION_PRECEDING,
    ).toBeTruthy();
    expect(
      within(screen.getByRole("banner")).queryByRole("button", { name: DOMAIN_TRIGGER }),
    ).toBeNull();
  });

  it("gives guests the textarea, the filter below it and one send control", async () => {
    render(<CitizenHome signedIn={false} forbidden={false} />);
    const textarea = (await screen.findByLabelText(
      CITIZEN_COMPOSER.label,
    )) as HTMLTextAreaElement;
    const region = composerRegion(textarea);
    const group = await within(region).findByRole("button", { name: DOMAIN_TRIGGER });
    expect(
      group.compareDocumentPosition(textarea) & Node.DOCUMENT_POSITION_PRECEDING,
    ).toBeTruthy();
    expect(
      within(region).getByRole("button", {
        name: CITIZEN_COMPOSER.sendGuestLabel,
      }),
    ).toBeInTheDocument();
    expect(
      within(region).getByText(CITIZEN_COMPOSER.guestHint),
    ).toBeInTheDocument();
    expect(
      within(region).queryByText(CITIZEN_COMPOSER.dataNotice),
    ).toBeNull();
    expect(
      within(region).queryByRole("button", {
        name: CITIZEN_COMPOSER.sendLabel,
      }),
    ).toBeNull();
  });

  it("sends the chosen domain with the next question", async () => {
    askMock.mockImplementation(async (_request, { onOpen }) => onOpen());
    const textarea = await renderSignedIn();
    const region = composerRegion(textarea);
    await pickDomain(userEvent, "Lao động", region);
    fireEvent.change(textarea, { target: { value: "Nghỉ việc báo trước bao lâu?" } });
    fireEvent.keyDown(textarea, { key: "Enter" });
    await waitFor(() => expect(askMock).toHaveBeenCalledTimes(1));
    expect(askMock.mock.calls[0]![0]).toMatchObject({
      question: "Nghỉ việc báo trước bao lâu?",
      domain: "lao_dong",
    });
  });

  it("keeps one disclaimer line, a hidden hint and a hidden label", async () => {
    const textarea = await renderSignedIn();
    const region = composerRegion(textarea);
    expect(within(region).getAllByText(CITIZEN_COMPOSER.disclaimer)).toHaveLength(1);
    const hint = document.getElementById("citizen-question-hint");
    expect(hint).toHaveClass("sr-only");
    expect(hint).toHaveTextContent(CITIZEN_COMPOSER.hint);
    expect(textarea.getAttribute("aria-describedby")).toContain(
      "citizen-question-hint",
    );
    const label = region.querySelector(`label[for="citizen-question"]`);
    expect(label).toHaveClass("sr-only");
  });

  it("shows the third-party data notice only before the first question", async () => {
    askMock.mockImplementation(async (_request, { onOpen }) => onOpen());
    const textarea = await renderSignedIn();
    const region = composerRegion(textarea);
    expect(within(region).getByText(CITIZEN_COMPOSER.dataNotice)).toBeInTheDocument();

    fireEvent.change(textarea, { target: { value: "Câu hỏi đầu" } });
    fireEvent.keyDown(textarea, { key: "Enter" });
    await screen.findByRole("heading", { level: 1, name: "Câu hỏi đầu" });
    expect(
      within(composerRegion(textarea)).queryByText(CITIZEN_COMPOSER.dataNotice),
    ).toBeNull();
  });

  it("keeps the full data notice in the label-help dialog", async () => {
    await renderSignedIn();
    const dialog = document.querySelector("dialog") as HTMLElement;
    expect(within(dialog).getByText(CITIZEN_COMPOSER.dataNotice)).toBeInTheDocument();
  });

  it("does not send on the Enter that confirms an IME composition", async () => {
    const textarea = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "ly hôn" } });
    fireEvent.keyDown(textarea, { key: "Enter", isComposing: true });
    fireEvent.keyDown(textarea, { key: "Enter", keyCode: 229 });
    expect(askMock).not.toHaveBeenCalled();
    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: true });
    expect(askMock).not.toHaveBeenCalled();
  });
});

describe("conversation title", () => {
  it("keeps the stable heading on an empty conversation", async () => {
    await renderSignedIn();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      CITIZEN_HOME.heading,
    );
    expect(document.title).toBe(CITIZEN_HEADER.brand);
  });

  it("becomes the first question in the h1 and the tab title", async () => {
    askMock.mockImplementation(async (_request, { onOpen }) => onOpen());
    const textarea = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Ly hôn thì con ở với ai?" } });
    fireEvent.keyDown(textarea, { key: "Enter" });

    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "Ly hôn thì con ở với ai?",
    });
    // The h1 lives in the top bar, one line, full text in the title attribute.
    expect(within(screen.getByRole("banner")).getByRole("heading", { level: 1 })).toBe(
      heading,
    );
    expect(heading).toHaveClass("truncate");
    expect(heading).toHaveAttribute("title", "Ly hôn thì con ở với ai?");
    expect(heading).toHaveAttribute("tabindex", "-1");
    // No second visible title in the content: the question appears once there
    // (the bubble) and is not a heading.
    const main = screen.getByRole("main");
    expect(within(main).queryByRole("heading", { level: 1 })).toBeNull();
    expect(within(main).getAllByText("Ly hôn thì con ở với ai?")).toHaveLength(1);
    expect(document.title).toBe(CITIZEN_HOME.documentTitle("Ly hôn thì con ở với ai?"));
    expect(document.title).toBe("Ly hôn thì con ở với ai? · Căn Cứ");

    await userEvent.click(
      within(screen.getByRole("main")).getByRole("button", {
        name: "Cuộc trò chuyện mới",
      }),
    );
    await waitFor(() =>
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
        CITIZEN_HOME.heading,
      ),
    );
    expect(document.title).toBe(CITIZEN_HEADER.brand);
  });
});
