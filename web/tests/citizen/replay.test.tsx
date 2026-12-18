// @vitest-environment jsdom
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import type { MessageItem } from "@/lib/api-types";
import { isStaleAnswer, messagesToDrafts } from "@/lib/citizen/history";
import { CITIZEN_ASK, CITIZEN_HISTORY } from "@/lib/strings";

import { DOMAINS } from "./fixtures";

const { apiFetch, askMock } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  askMock: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("@/lib/sse", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/sse")>();
  return { ...actual, ask: askMock };
});
// Next returns a stable router; a fresh object each render would re-create the
// history loader's callbacks and loop the signed-in tree.
vi.mock("next/navigation", () => {
  const router = { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() };
  return { useRouter: () => router };
});

const CONVERSATION = "00000000-0000-4000-8000-0000000000c1";
const QUESTION = "Nghỉ việc cần báo trước bao lâu?";

function user(): MessageItem {
  return {
    message_id: "00000000-0000-4000-8000-0000000000a1",
    role: "user",
    content: QUESTION,
    citations: [],
    created_at: "2026-08-02T03:00:00Z",
  } as MessageItem;
}

function answer(corpusAsOf: string | null): MessageItem {
  return {
    message_id: "00000000-0000-4000-8000-0000000000a2",
    role: "assistant",
    content: "Phải báo trước theo loại hợp đồng.",
    citations: [],
    created_at: "2026-08-02T03:00:05Z",
    corpus_as_of: corpusAsOf,
    answer_status: "fully",
    answer_payload: {
      payload_version: 1,
      claims: [
        {
          claim_id: "c1",
          part_id: "p1",
          text: "Phải báo trước theo loại hợp đồng.",
          verdict: "grounded",
          kind: "answer",
          citations: [],
        },
      ],
      gaps: [],
      trust_summary: { emoji: "✅", label: "Đủ căn cứ", text: "Có căn cứ." },
      suggestions: [],
      reminders: [],
    },
  } as unknown as MessageItem;
}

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
  window.history.replaceState(null, "", `/?c=${CONVERSATION}`);
});

function open(corpusAsOf: string | null) {
  apiFetch.mockImplementation(async (path: string) => {
    if (path.startsWith("/v1/domains")) return DOMAINS;
    if (path === "/v1/conversations") return { items: [] };
    return {
      items: [user(), answer(corpusAsOf)],
      has_more: false,
      next_cursor: null,
    };
  });
  return render(
    <CitizenHome
      signedIn
      forbidden={false}
      initialConversationId={CONVERSATION}
    />,
  );
}

// The current corpus build date is 15/09/2026 (fixtures DOMAINS).
describe("stored answers", () => {
  it("carries the question, answer time and corpus date into the draft", () => {
    const drafts = messagesToDrafts([user(), answer("2026-08-01")]);
    expect(drafts[1]).toMatchObject({
      kind: "answer",
      replay: {
        question: QUESTION,
        answeredAt: "2026-08-02T03:00:05Z",
        corpusAsOf: "2026-08-01",
      },
    });
  });

  it("is stale only when its corpus date is older than the current one", () => {
    expect(isStaleAnswer("2026-08-01", "2026-09-15")).toBe(true);
    expect(isStaleAnswer("2026-08-01T00:00:00Z", "2026-09-15")).toBe(true);
    expect(isStaleAnswer("2026-09-15", "2026-09-15T00:00:00Z")).toBe(false);
    expect(isStaleAnswer(null, "2026-09-15")).toBe(false);
    expect(isStaleAnswer("2026-08-01", null)).toBe(false);
  });
});

describe("replay line", () => {
  it("shows both dates and offers a re-ask when the corpus has moved on", async () => {
    open("2026-08-01");
    const line = await screen.findByText(
      "Trả lời ngày 02/08/2026 · dữ liệu đến 01/08/2026",
    );
    const button = screen.getByRole("button", { name: CITIZEN_HISTORY.reask });
    // Both live in the answer card's footer, beside the disclaimer; nothing
    // replay-related sits between the bubble and the card.
    const footer = line.closest("footer");
    expect(footer).not.toBeNull();
    expect(footer).toContainElement(button);
    expect(footer).toHaveTextContent("không phải tư vấn pháp lý");
    expect(footer!.closest("article")).not.toBeNull();
    // One sentence, and the action is a sibling rather than a nested control.
    expect(line).toHaveTextContent(
      "Trả lời ngày 02/08/2026 · dữ liệu đến 01/08/2026",
    );
    expect(line.querySelector("button")).toBeNull();
    expect(line.closest("button")).toBeNull();
    expect(button).toHaveClass("min-h-touch-target", "min-w-touch-target");
  });

  it("has no re-ask when the answer used the current corpus", async () => {
    open("2026-09-15");
    expect(
      await screen.findByText("Trả lời ngày 02/08/2026 · dữ liệu đến 15/09/2026"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: CITIZEN_HISTORY.reask }),
    ).toBeNull();
  });

  it("shows only the answer date when no corpus date was stored", async () => {
    open(null);
    expect(await screen.findByText("Trả lời ngày 02/08/2026")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: CITIZEN_HISTORY.reask }),
    ).toBeNull();
  });

  it("announces busy instead of starting a second re-ask", async () => {
    askMock.mockImplementationOnce(() => new Promise<never>(() => {}));
    open("2026-08-01");
    const button = await screen.findByRole("button", {
      name: CITIZEN_HISTORY.reask,
    });
    await userEvent.click(button);
    await waitFor(() => expect(askMock).toHaveBeenCalledTimes(1));
    await waitFor(() =>
      expect(
        document.querySelector('[data-slot="step-progress"]'),
      ).not.toBeNull(),
    );

    await userEvent.click(button);

    await waitFor(() =>
      expect(
        document.querySelector('div.sr-only[role="status"]'),
      ).toHaveTextContent(CITIZEN_ASK.busy),
    );
    expect(askMock).toHaveBeenCalledTimes(1);
  });

  it("re-asks the same question in this conversation and keeps the old answer", async () => {
    askMock.mockImplementation(async (_request, { onOpen }) => onOpen());
    open("2026-08-01");
    await userEvent.click(
      await screen.findByRole("button", { name: CITIZEN_HISTORY.reask }),
    );

    expect(askMock).toHaveBeenCalledTimes(1);
    expect(askMock.mock.calls[0]![0]).toMatchObject({
      question: QUESTION,
      domain: null,
      conversation_id: CONVERSATION,
    });
    const main = screen.getByRole("main");
    // Old question and answer stay; the re-asked question is a new bubble.
    expect(within(main).getAllByText(QUESTION, { selector: "span" })).toHaveLength(2);
    expect(within(main).getByText("Phải báo trước theo loại hợp đồng.")).toBeInTheDocument();
  });
});
