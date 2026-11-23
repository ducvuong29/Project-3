// @vitest-environment jsdom
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import type { MessageItem } from "@/lib/api-types";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { messagesToDrafts } from "@/lib/citizen/history";
import { CITIZEN_ASK, CITIZEN_COMPOSER, CITIZEN_HISTORY } from "@/lib/strings";

import { DOMAINS } from "./fixtures";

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

const CONVERSATION = "00000000-0000-4000-8000-0000000000c1";
const CITATION = {
  article_id: "dieu-36",
  chunk_id: "40000000-0000-4000-8000-000000000001",
  clause: "khoản 2",
  display: "Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động",
  display_accessible: null,
  doc_id: "10000000-0000-4000-8000-000000000001",
  doc_number: "45/2019/QH14",
  effective_date: "2020-01-01",
  expiry_date: null,
  law_id: "45/2019/QH14",
  source: "checker",
  version_note: null,
};

function message(over: Partial<MessageItem>): MessageItem {
  return {
    message_id: "00000000-0000-4000-8000-0000000000a1",
    role: "assistant",
    content: "",
    citations: [],
    created_at: "2026-11-02T10:00:00Z",
    ...over,
  } as MessageItem;
}

const USER = message({ role: "user", content: "Nghỉ việc cần báo trước bao lâu?" });
const ANSWER = message({
  answer_status: "fully",
  content: "Phải báo trước theo loại hợp đồng.",
  citations: [CITATION],
  answer_payload: {
    payload_version: 1,
    claims: [
      {
        claim_id: "c1",
        part_id: "p1",
        text: "Phải báo trước theo loại hợp đồng.",
        verdict: "grounded",
        kind: "answer",
        citations: [CITATION],
      },
    ],
    gaps: [],
    trust_summary: {
      emoji: "✅",
      label: "Đủ căn cứ",
      text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
    },
    suggestions: [],
    reminders: [],
  },
} as Partial<MessageItem>);

describe("messagesToDrafts", () => {
  it("maps user, answer, failure and plain assistant messages", () => {
    const drafts = messagesToDrafts([
      USER,
      ANSWER,
      message({ role: "user", content: "Câu hai" }),
      message({ content: "Lỗi", error_code: "grounding_unavailable" }),
      message({ content: "Bạn có thể nói rõ hơn không?" }),
      message({ content: "Mã lạ", error_code: "something_new" }),
    ]);
    expect(drafts.map((draft) => draft.kind)).toEqual([
      "user",
      "answer",
      "user",
      "failure",
      "text",
      "failure",
    ]);
    expect(drafts[1]).toMatchObject({ variant: "fully", label: "Đủ căn cứ" });
    expect(drafts[3]).toMatchObject({
      cause: "grounding_unavailable",
      question: "Câu hai",
      domain: null,
      restored: true,
    });
    expect(drafts[5]).toMatchObject({ cause: null });
  });

  it("degrades an answer with an unknown label to plain text", () => {
    const odd = {
      ...ANSWER,
      answer_payload: {
        ...ANSWER.answer_payload!,
        trust_summary: { emoji: "?", label: "Nhãn lạ", text: "x" },
      },
    } as MessageItem;
    expect(messagesToDrafts([odd])[0]).toMatchObject({ kind: "text" });
  });
});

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

function stubApi(messages: () => unknown) {
  apiFetch.mockImplementation(async (path: string) => {
    if (path.startsWith("/v1/domains")) return DOMAINS;
    return messages();
  });
}

function renderHome() {
  return render(
    <CitizenHome
      signedIn
      forbidden={false}
      initialConversationId={CONVERSATION}
    />,
  );
}

beforeEach(() => {
  apiFetch.mockReset();
  push.mockReset();
  window.history.replaceState(null, "", `/?c=${CONVERSATION}`);
});

describe("reopening a conversation", () => {
  it("shows a loading state, then the stored turns, and keeps one h1", async () => {
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    stubApi(async () => {
      await gate;
      return { items: [USER, ANSWER], has_more: false, next_cursor: null };
    });
    renderHome();
    expect(await screen.findByText(CITIZEN_HISTORY.loading)).toBeInTheDocument();
    release();
    expect(await screen.findByText(USER.content)).toBeInTheDocument();
    expect(screen.getByText("Phải báo trước theo loại hợp đồng.")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.queryByText(CITIZEN_HISTORY.loading)).toBeNull();
    expect(
      screen.getByRole("button", { name: CITIZEN_HISTORY.newConversation }),
    ).toBeInTheDocument();
    expect(
      apiFetch.mock.calls.some(
        ([path]) => path === `/v1/conversations/${CONVERSATION}/messages`,
      ),
    ).toBe(true);
  });

  it("follows next_cursor across pages", async () => {
    let call = 0;
    stubApi(() => {
      call += 1;
      return call === 1
        ? { items: [USER], has_more: true, next_cursor: "abc" }
        : { items: [ANSWER], has_more: false, next_cursor: null };
    });
    renderHome();
    expect(await screen.findByText("Phải báo trước theo loại hợp đồng.")).toBeInTheDocument();
    expect(
      apiFetch.mock.calls.some(([path]) => String(path).endsWith("?cursor=abc")),
    ).toBe(true);
  });

  it("explains a missing conversation and offers a new one", async () => {
    stubApi(() => {
      throw new ApiEnvelopeError(404, "conversation_not_found", "Không tìm thấy.");
    });
    renderHome();
    expect(await screen.findByText(CITIZEN_HISTORY.notFoundTitle)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: CITIZEN_HISTORY.openAccount })).toHaveAttribute(
      "href",
      "/account",
    );
    await userEvent.click(
      screen.getAllByRole("button", { name: CITIZEN_HISTORY.newConversation })[0],
    );
    expect(window.location.search).toBe("");
    expect(screen.queryByText(CITIZEN_HISTORY.notFoundTitle)).toBeNull();
  });

  it("retries after a network error", async () => {
    let fail = true;
    stubApi(() => {
      if (fail) throw new ApiNetworkError();
      return { items: [USER, ANSWER], has_more: false, next_cursor: null };
    });
    renderHome();
    expect(await screen.findByText(CITIZEN_HISTORY.errorTitle)).toBeInTheDocument();
    fail = false;
    await userEvent.click(screen.getByRole("button", { name: CITIZEN_HISTORY.retry }));
    expect(await screen.findByText(USER.content)).toBeInTheDocument();
  });

  it("sends to login when the session expired", async () => {
    stubApi(() => {
      throw new ApiEnvelopeError(401, "unauthorized", "Hết hạn.");
    });
    renderHome();
    await waitFor(() => expect(push).toHaveBeenCalledWith("/auth/login?reason=expired"));
  });

  it("new conversation clears the thread and the URL and focuses the composer", async () => {
    stubApi(() => ({ items: [USER, ANSWER], has_more: false, next_cursor: null }));
    renderHome();
    await screen.findByText(USER.content);
    await waitFor(() => expect(window.location.search).toBe(`?c=${CONVERSATION}`));
    await userEvent.click(
      screen.getByRole("button", { name: CITIZEN_HISTORY.newConversation }),
    );
    expect(screen.queryByText(USER.content)).toBeNull();
    expect(window.location.search).toBe("");
    expect(screen.getByLabelText(CITIZEN_COMPOSER.label)).toHaveFocus();
    expect(
      screen.queryByRole("button", { name: CITIZEN_HISTORY.newConversation }),
    ).toBeNull();
    await waitFor(() =>
      expect(document.querySelector('[role="status"].sr-only')).toHaveTextContent(
        CITIZEN_ASK.announceNew,
      ),
    );
  });

  it("does not load for a guest", async () => {
    apiFetch.mockResolvedValue(DOMAINS);
    render(
      <CitizenHome
        signedIn={false}
        forbidden={false}
        initialConversationId={CONVERSATION}
      />,
    );
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    expect(
      apiFetch.mock.calls.some(([path]) => String(path).includes("/messages")),
    ).toBe(false);
  });
});
