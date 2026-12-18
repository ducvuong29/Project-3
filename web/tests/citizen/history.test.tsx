// @vitest-environment jsdom
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import { HistoryNav } from "@/components/citizen/history-nav";
import type { ConversationSummary, MessageItem } from "@/lib/api-types";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { messagesToDrafts } from "@/lib/citizen/history";
import { ACCOUNT, CITIZEN_ASK, CITIZEN_COMPOSER, CITIZEN_HISTORY } from "@/lib/strings";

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

function stubApi(
  messages: (path: string) => unknown,
  list: { items: ConversationSummary[] } = { items: [] },
) {
  apiFetch.mockImplementation(async (path: string, init?: { method?: string }) => {
    if (path.startsWith("/v1/domains")) return DOMAINS;
    if (path === "/v1/conversations") return list;
    if (init?.method === "DELETE") return undefined;
    return messages(path);
  });
}

// The in-thread button; the rail has its own (CSS shows one per breakpoint).
function threadNewButton() {
  return within(screen.getByRole("main")).queryByRole("button", {
    name: CITIZEN_HISTORY.newConversation,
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
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: CITIZEN_HISTORY.loading,
      }),
    ).toBeInTheDocument();
    release();
    expect(await screen.findByText(USER.content, { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Phải báo trước theo loại hợp đồng.")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.queryByText(CITIZEN_HISTORY.loading)).toBeNull();
    expect(threadNewButton()).toBeInTheDocument();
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
    expect(await screen.findByText(USER.content, { selector: "span" })).toBeInTheDocument();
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
    await screen.findByText(USER.content, { selector: "span" });
    await waitFor(() => expect(window.location.search).toBe(`?c=${CONVERSATION}`));
    await userEvent.click(threadNewButton()!);
    expect(screen.queryByText(USER.content, { selector: "span" })).toBeNull();
    expect(window.location.search).toBe("");
    expect(screen.getByLabelText(CITIZEN_COMPOSER.label)).toHaveFocus();
    expect(threadNewButton()).toBeNull();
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

const OTHER = "00000000-0000-4000-8000-0000000000c2";
const OTHER_USER = message({
  message_id: "00000000-0000-4000-8000-0000000000b1",
  role: "user",
  content: "Đăng ký kết hôn cần giấy tờ gì?",
});

function summary(id: string, title: string, over: Partial<ConversationSummary> = {}) {
  return {
    conversation_id: id,
    title,
    created_at: "2026-11-02T10:00:00Z",
    updated_at: "2026-11-02T10:00:10Z",
    last_answer_status: null,
    ...over,
  } as ConversationSummary;
}

const LIST = {
  items: [
    summary(CONVERSATION, "Nghỉ việc cần báo trước", { last_answer_status: "fully" }),
    summary(OTHER, "Đăng ký kết hôn", { last_answer_status: "partial" }),
  ],
};

function bothConversations(path: string) {
  return path.includes(OTHER)
    ? { items: [OTHER_USER], has_more: false, next_cursor: null }
    : { items: [USER, ANSWER], has_more: false, next_cursor: null };
}

function rail() {
  return screen.getAllByRole("navigation", { name: CITIZEN_HISTORY.railLabel })[0];
}

describe("history rail", () => {
  it("lists conversations in API order with date, label and the active item marked", async () => {
    stubApi(bothConversations, LIST);
    renderHome();
    const links = await within(rail()).findAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      expect.stringContaining("Nghỉ việc cần báo trước"),
      expect.stringContaining("Đăng ký kết hôn"),
    ]);
    expect(links[0]).toHaveTextContent("02/11/2026");
    expect(links[0]).toHaveTextContent("Đủ căn cứ");
    expect(links[1]).toHaveTextContent("Một phần");
    expect(links[0]).toHaveAttribute("aria-current", "page");
    expect(links[1]).not.toHaveAttribute("aria-current");
    expect(links[1]).toHaveAttribute("href", `/?c=${OTHER}`);
    expect(within(rail()).getByText(ACCOUNT.privacy)).toBeInTheDocument();
  });

  it("shows loading, then the invitation to start the first conversation", async () => {
    stubApi(bothConversations);
    renderHome();
    expect(within(rail()).getByText(ACCOUNT.loading)).toBeInTheDocument();
    expect(await within(rail()).findByText(CITIZEN_HISTORY.empty)).toBeInTheDocument();
  });

  it("shows an error with a retry that reloads the list", async () => {
    let fail = true;
    apiFetch.mockImplementation(async (path: string) => {
      if (path.startsWith("/v1/domains")) return DOMAINS;
      if (path === "/v1/conversations") {
        if (fail) throw new ApiNetworkError();
        return LIST;
      }
      return bothConversations(path);
    });
    renderHome();
    expect(await within(rail()).findByRole("alert")).toHaveTextContent(ACCOUNT.loadFailed);
    fail = false;
    await userEvent.click(within(rail()).getByRole("button", { name: ACCOUNT.retry }));
    expect(await within(rail()).findAllByRole("link")).toHaveLength(2);
  });

  it("pages 20 at a time", async () => {
    const many = Array.from({ length: 25 }, (_, index) =>
      summary(`00000000-0000-4000-8000-${String(index + 100).padStart(12, "0")}`, `Câu hỏi ${index}`),
    );
    stubApi(bothConversations, { items: many });
    renderHome();
    expect(await within(rail()).findAllByRole("link")).toHaveLength(20);
    const search = within(rail()).getByRole("searchbox", { name: CITIZEN_HISTORY.searchTitles });
    await userEvent.type(search, "cau hoi 24");
    // Rows leave with a short exit animation.
    await waitFor(() => expect(within(rail()).getAllByRole("link")).toHaveLength(1));
    expect(within(rail()).getByRole("link", { name: /Câu hỏi 24/ })).toBeVisible();
    await userEvent.type(search, "x");
    expect(within(rail()).getByRole("status")).toHaveTextContent(CITIZEN_HISTORY.matchCount(0));
    await userEvent.click(
      within(rail()).getByRole("button", { name: CITIZEN_HISTORY.clearSearch }),
    );
    expect(search).toHaveValue("");
    expect(within(rail()).getAllByRole("link")).toHaveLength(20);
    await userEvent.click(
      within(rail()).getByRole("button", { name: CITIZEN_HISTORY.loadMore }),
    );
    expect(within(rail()).getAllByRole("link")).toHaveLength(25);
    expect(within(rail()).queryByRole("button", { name: CITIZEN_HISTORY.loadMore })).toBeNull();
  });

  it("shows search only when there are at least 8 conversations", async () => {
    const few = Array.from({ length: 7 }, (_, index) =>
      summary(
        `00000000-0000-4000-8000-${String(index + 200).padStart(12, "0")}`,
        `Câu hỏi ${index}`,
      ),
    );
    stubApi(bothConversations, { items: few });
    renderHome();
    expect(await within(rail()).findAllByRole("link")).toHaveLength(7);
    expect(within(rail()).queryByRole("searchbox")).toBeNull();
  });

  it("sends an expired session to login with the current URL as next", async () => {
    apiFetch.mockImplementation(async (path: string) => {
      if (path.startsWith("/v1/domains")) return DOMAINS;
      if (path === "/v1/conversations") {
        throw new ApiEnvelopeError(401, "unauthorized", "Hết hạn.");
      }
      return { items: [USER, ANSWER], has_more: false, next_cursor: null };
    });
    renderHome();
    await waitFor(() =>
      expect(push).toHaveBeenCalledWith(
        `/auth/login?reason=expired&next=${encodeURIComponent(
          `/?c=${CONVERSATION}`,
        )}`,
      ),
    );
  });

  it("opens another conversation from stored messages without asking, and updates the URL", async () => {
    stubApi(bothConversations, LIST);
    renderHome();
    await screen.findByText(USER.content, { selector: "span" });
    await userEvent.click(await within(rail()).findByRole("link", { name: /Đăng ký kết hôn/ }));
    expect(await screen.findByText(OTHER_USER.content, { selector: "span" })).toBeInTheDocument();
    expect(screen.queryByText(USER.content, { selector: "span" })).toBeNull();
    expect(window.location.search).toBe(`?c=${OTHER}`);
    expect(
      within(rail()).getByRole("link", { name: /Đăng ký kết hôn/ }),
    ).toHaveAttribute("aria-current", "page");
    expect(
      apiFetch.mock.calls.some(([path]) => String(path).includes("/v1/ask")),
    ).toBe(false);
    await waitFor(() =>
      expect(screen.getByRole("heading", { level: 1 })).toHaveFocus(),
    );
  });

  it("follows the browser back button to the earlier conversation", async () => {
    stubApi(bothConversations, LIST);
    renderHome();
    await screen.findByText(USER.content, { selector: "span" });
    await userEvent.click(await within(rail()).findByRole("link", { name: /Đăng ký kết hôn/ }));
    await screen.findByText(OTHER_USER.content, { selector: "span" });
    window.history.replaceState(null, "", `/?c=${CONVERSATION}`);
    act(() => {
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByText(USER.content, { selector: "span" })).toBeInTheDocument();
    expect(screen.queryByText(OTHER_USER.content, { selector: "span" })).toBeNull();
  });

  it("deletes through the menu and confirm, and leaves the deleted open conversation", async () => {
    stubApi(bothConversations, LIST);
    renderHome();
    await screen.findByText(USER.content, { selector: "span" });
    await userEvent.click(
      await within(rail()).findByRole("button", {
        name: CITIZEN_HISTORY.itemMenu("Nghỉ việc cần báo trước"),
      }),
    );
    await userEvent.click(
      await screen.findByRole("menuitem", { name: CITIZEN_HISTORY.deleteItem }),
    );
    const dialog = await screen.findByRole("alertdialog", {
      name: ACCOUNT.deleteOneTitle(),
    });
    await userEvent.click(
      within(dialog).getByRole("button", { name: ACCOUNT.deleteOneConfirm }),
    );
    await waitFor(() =>
      expect(
        apiFetch.mock.calls.some(
          ([path, init]) =>
            path === `/v1/conversations/${CONVERSATION}` && init?.method === "DELETE",
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(within(rail()).queryByRole("link", { name: /Nghỉ việc/ })).toBeNull(),
    );
    expect(screen.queryByText(USER.content, { selector: "span" })).toBeNull();
    expect(window.location.search).toBe("");
  });

  it("is absent for a guest", async () => {
    apiFetch.mockResolvedValue(DOMAINS);
    render(<CitizenHome signedIn={false} forbidden={false} />);
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    expect(screen.queryByRole("navigation", { name: CITIZEN_HISTORY.railLabel })).toBeNull();
  });
});

describe("busy history", () => {
  it("blocks switching and exposes the reason while an answer streams", async () => {
    const onSelect = vi.fn();
    const onNew = vi.fn();
    render(
      <HistoryNav
        list={{ status: "ready", items: LIST.items }}
        activeId={CONVERSATION}
        onSelect={onSelect}
        onNew={onNew}
        onRetry={() => {}}
        onDelete={async () => {}}
        onDeleted={() => {}}
        busy
      />,
    );

    const newButton = screen.getByRole("button", {
      name: CITIZEN_HISTORY.newConversation,
    });
    expect(newButton).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(newButton);
    expect(onNew).not.toHaveBeenCalled();

    const link = screen.getByRole("link", { name: /Đăng ký kết hôn/ });
    expect(link).toHaveAttribute("aria-disabled", "true");
    expect(link).toHaveAccessibleDescription(CITIZEN_ASK.busy);
    await userEvent.click(link);
    expect(onSelect).not.toHaveBeenCalled();
  });
});
