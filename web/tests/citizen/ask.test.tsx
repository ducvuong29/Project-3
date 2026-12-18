// @vitest-environment jsdom
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  afterEach,
  beforeAll,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { AskAnnouncer } from "@/components/citizen/ask-announcer";
import { CitizenHome } from "@/components/citizen/citizen-home";
import {
  CITIZEN_ASK,
  CITIZEN_COMPOSER,
  CITIZEN_DOMAINS,
  CITIZEN_HISTORY,
  CITIZEN_HOME,
  UPLOAD_ALERTS,
} from "@/lib/strings";

import { DOMAINS, DRAFT_KEY, homeApi } from "./fixtures";

const { apiFetch, accessToken, push, replace, refresh, router } = vi.hoisted(
  () => {
    const router = { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() };
    return {
      apiFetch: vi.fn(),
      accessToken: vi.fn(),
      push: router.push,
      replace: router.replace,
      refresh: router.refresh,
      router,
    };
  },
);

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    apiFetch,
    accessToken,
    apiBase: () => "http://api.test",
  };
});
// One stable router object: a fresh one per render would re-run effects that
// depend on it (src: use-conversation-list's load callback).
vi.mock("next/navigation", () => ({ useRouter: () => router }));

const REQUEST_ID = "11111111-1111-4111-8111-111111111111";
const OFFLINE = CITIZEN_ASK.offline;

const FINAL_TRUST = {
  emoji: "✅",
  label: "Đủ căn cứ",
  text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
};

const FINAL = {
  answer_status: "fully",
  trust_summary: FINAL_TRUST,
  suggestions: [],
  corpus_as_of: "2026-10-01T00:00:00Z",
  degraded: false,
  usage: { timings_ms: {} },
  status_counts: null,
  stopped_after: null,
  documents_searched: null,
  eval: null,
  interpretation: null,
  message_vi: null,
};

function claimBody(text: string) {
  return {
    claim_id: "c1",
    part_id: "part-1",
    kind: "answer",
    text,
    verdict: "grounded",
    citations: [],
  };
}

const ERROR_MESSAGE = "Chưa tạo được câu trả lời. Thử lại sau.";
const LABOR_QUESTION =
  "Tôi muốn đơn phương chấm dứt hợp đồng lao động thì cần báo trước bao lâu?";
const CLARIFY_QUESTION = "Bạn muốn hỏi về ly hôn hay về đất đai?";
const RETRIEVED = {
  article_id: "article-1",
  chunk_id: "22222222-2222-4222-8222-222222222222",
  doc_number: "52/2014/QH13",
  law_id: "luat-hon-nhan-2014",
  title: "Điều 15. Quyền yêu cầu ly hôn",
};

const encoder = new TextEncoder();
const fetchMock = vi.fn();

interface ControlledStream {
  response: Response;
  push: (text: string) => Promise<void>;
  close: () => Promise<void>;
  fail: (error: unknown) => Promise<void>;
}

function frame(
  type: string,
  seq: number,
  body: Record<string, unknown> = {},
): string {
  return `event: ${type}\ndata: ${JSON.stringify({
    type,
    schema_version: 5,
    request_id: REQUEST_ID,
    seq,
    ...body,
  })}\n\n`;
}

function controlledStream(): ControlledStream {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const response = new Response(
    new ReadableStream<Uint8Array>({
      start(started) {
        controller = started;
      },
    }),
    { status: 200 },
  );
  const flush = () => new Promise((resolve) => setTimeout(resolve, 0));
  return {
    response,
    async push(text) {
      await act(async () => {
        controller.enqueue(encoder.encode(text));
        await flush();
      });
    },
    async close() {
      await act(async () => {
        controller.close();
        await flush();
      });
    },
    async fail(error) {
      await act(async () => {
        controller.error(error);
        await flush();
      });
    },
  };
}

function streamResponse(text: string): Response {
  return new Response(
    new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode(text));
        controller.close();
      },
    }),
    { status: 200 },
  );
}

function envelope(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function deferredFetch() {
  let resolve!: (response: Response) => void;
  fetchMock.mockReturnValue(
    new Promise<Response>((settle) => {
      resolve = settle;
    }),
  );
  return async (response: Response) => {
    resolve(response);
    await act(async () => {
      await new Promise((done) => setTimeout(done, 0));
    });
  };
}

async function renderSignedIn() {
  render(<CitizenHome signedIn forbidden={false} />);
  const textarea = (await screen.findByLabelText(
    CITIZEN_COMPOSER.label,
  )) as HTMLTextAreaElement;
  return { textarea };
}

function announcer(): HTMLElement {
  const node = document.querySelector<HTMLElement>(
    'div.sr-only[role="status"]',
  );
  if (!node) throw new Error("announcer not found");
  return node;
}

// The wait block holds the visible steps; its own sr-only live region repeats
// the active phase for screen readers, so queries target the visible spans.
function waitStatus(): HTMLElement {
  const node = screen
    .getByText(CITIZEN_ASK.phases.research, { selector: "span" })
    .closest('[data-slot="step-progress"]');
  if (!(node instanceof HTMLElement)) throw new Error("wait block not found");
  return node;
}

function phaseState(label: string): string | null {
  return (
    screen
      .getByText(label, { selector: "span" })
      .closest("li")
      ?.getAttribute("data-state") ?? null
  );
}

function lastRequestBody(): Record<string, unknown> {
  const init = fetchMock.mock.calls.at(-1)?.[1] as RequestInit;
  return JSON.parse(String(init.body)) as Record<string, unknown>;
}

function submitWithKeyboard(textarea: HTMLTextAreaElement) {
  fireEvent.keyDown(textarea, { key: "Enter", ctrlKey: true });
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
  Element.prototype.hasPointerCapture = () => false;
  Element.prototype.setPointerCapture = () => {};
  Element.prototype.releasePointerCapture = () => {};
  HTMLElement.prototype.scrollIntoView = () => {};
});

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(homeApi);
  accessToken.mockReset();
  accessToken.mockResolvedValue("test-token");
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  push.mockReset();
  replace.mockReset();
  refresh.mockReset();
  window.sessionStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("signed-in ask", () => {
  it("sends the trimmed question once the stream opens and runs both phases", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const user = userEvent.setup();
    const { textarea } = await renderSignedIn();
    await user.click(screen.getByRole("button", { name: "Lao động" }));
    textarea.focus();
    fireEvent.change(textarea, {
      target: { value: `  ${LABOR_QUESTION}  ` },
    });

    submitWithKeyboard(textarea);

    // Before the response opens the composer is untouched and no turn exists.
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(lastRequestBody()).toEqual({
      question: LABOR_QUESTION,
      domain: "lao_dong",
      history: [],
    });
    expect(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.sendLabel }),
    ).toHaveAttribute("aria-disabled", "true");
    expect(textarea).toHaveValue(`  ${LABOR_QUESTION}  `);
    expect(
      screen.queryByText(LABOR_QUESTION, { selector: "span" }),
    ).toBeNull();

    await open(stream.response);
    await waitFor(() =>
      expect(
        screen.getByText(LABOR_QUESTION, { selector: "span" }),
      ).toBeInTheDocument(),
    );
    expect(textarea).toHaveValue("");
    expect(textarea).toHaveFocus();

    const status = waitStatus();
    // Both steps are visible; the block's own live region announces only the
    // active phase, and the persistent announcer lives outside the block.
    expect(status).toHaveTextContent(CITIZEN_ASK.phases.research);
    expect(status).toHaveTextContent(CITIZEN_ASK.phases.check);
    const persistent = announcer();
    expect(status.contains(persistent)).toBe(false);
    expect(status.parentElement?.parentElement?.contains(persistent)).toBe(
      false,
    );
    expect(phaseState(CITIZEN_ASK.phases.research)).toBe("active");
    expect(phaseState(CITIZEN_ASK.phases.check)).toBe("pending");

    await stream.push(frame("status", 2, { step: "generate" }));
    expect(phaseState(CITIZEN_ASK.phases.research)).toBe("done");
    expect(phaseState(CITIZEN_ASK.phases.check)).toBe("active");

    await stream.push(
      frame("retrieved", 3, { articles: [RETRIEVED] }),
    );
    expect(screen.getByText(CITIZEN_ASK.retrievedHeading)).toBeInTheDocument();
    const chip = screen.getByText(RETRIEVED.title);
    expect(chip.tagName).toBe("LI");
    expect(chip).toHaveClass("bg-primary-tint");
    expect(chip.closest('[aria-live="off"]')).not.toBeNull();

    // Parts, claim and gap content is buffered and never rendered before the
    // final; debug is validated and ignored.
    await stream.push(
      frame("parts", 4, {
        parts: [{ part_id: "part-1", text: "SENTINEL_PART" }],
      }),
    );
    await stream.push(frame("claim", 5, claimBody("SENTINEL_CLAIM")));
    await stream.push(
      frame("gap", 6, {
        kind: "domain_limited",
        text: "SENTINEL_GAP",
        part_id: null,
      }),
    );
    await stream.push(frame("debug", 7, { chunks: [] }));
    expect(screen.queryByText("SENTINEL_PART")).toBeNull();
    expect(screen.queryByText(/SENTINEL_CLAIM/)).toBeNull();
    expect(screen.queryByText("SENTINEL_GAP")).toBeNull();

    await stream.push(frame("final", 8, FINAL));
    await stream.close();

    const heading = await screen.findByRole("heading", {
      level: 2,
      name: FINAL_TRUST.label,
    });
    const article = heading.closest("article") as HTMLElement;
    expect(article).toHaveAttribute("aria-labelledby", heading.id);
    expect(within(article).getByText(FINAL_TRUST.text)).toBeInTheDocument();
    expect(within(article).getByText(/SENTINEL_CLAIM/)).toBeInTheDocument();
    expect(within(article).getByText("SENTINEL_GAP")).toBeInTheDocument();
    expect(screen.queryByText(CITIZEN_ASK.phases.research)).toBeNull();
    expect(textarea).toHaveFocus();
    await waitFor(() =>
      expect(announcer().textContent).toBe(
        CITIZEN_ASK.announceReady(FINAL_TRUST.label),
      ),
    );
    expect(announcer()).toBe(persistent);
    expect(
      screen.getByRole("button", { name: CITIZEN_COMPOSER.sendLabel }),
    ).not.toHaveAttribute("aria-disabled", "true");
  });

  it("keeps newer composer text when the sent text changed before the stream opened", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();

    fireEvent.change(textarea, { target: { value: "Câu hỏi ban đầu" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));

    fireEvent.change(textarea, { target: { value: "Câu hỏi mới" } });
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi ban đầu", { selector: "span" })).toBeInTheDocument(),
    );
    expect(textarea).toHaveValue("Câu hỏi mới");
  });

  it("sends on plain Enter but not on Shift+Enter or an IME-confirming Enter", async () => {
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: true });
    fireEvent.keyDown(textarea, { key: "Enter", isComposing: true });
    fireEvent.keyDown(textarea, { key: "Enter", keyCode: 229 });
    expect(fetchMock).not.toHaveBeenCalled();

    fireEvent.keyDown(textarea, { key: "Enter" });
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  });

  it("does not send empty, whitespace-only or IME-confirmed Enter", async () => {
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "   " } });
    submitWithKeyboard(textarea);
    expect(fetchMock).not.toHaveBeenCalled();

    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    fireEvent.keyDown(textarea, {
      key: "Enter",
      ctrlKey: true,
      isComposing: true,
    });
    fireEvent.keyDown(textarea, { key: "Enter", ctrlKey: true, keyCode: 229 });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(
      screen.getByRole("heading", { level: 1, name: CITIZEN_HOME.heading }),
    ).toBeInTheDocument();
  });

  it("renders an error terminal as the failure turn with a cause line, not backend text", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    textarea.focus();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );

    await stream.push(
      frame("error", 2, {
        code: "grounding_unavailable",
        message_vi: ERROR_MESSAGE,
        retryable: true,
      }),
    );
    await stream.close();

    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: CITIZEN_ASK.failureHeading,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(CITIZEN_ASK.causes.grounding_unavailable),
    ).toBeInTheDocument();
    expect(screen.queryByText(ERROR_MESSAGE)).toBeNull();
    expect(screen.queryByText(CITIZEN_ASK.phases.research)).toBeNull();
    expect(textarea).toHaveFocus();
    await waitFor(() =>
      expect(announcer().textContent).toBe(CITIZEN_ASK.announceFailure),
    );
  });

  it("renders a clarify terminal without an announcement", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    textarea.focus();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );

    await stream.push(frame("clarify", 2, { question_vi: CLARIFY_QUESTION }));
    await stream.close();

    expect(await screen.findByText(CLARIFY_QUESTION)).toBeInTheDocument();
    expect(screen.queryByText(CITIZEN_ASK.phases.research)).toBeNull();
    expect(textarea).toHaveFocus();
    await waitFor(() => expect(announcer().textContent).toBe(""));
  });

  it("re-announces an identical message by clearing the persistent region", async () => {
    const { rerender } = render(
      <AskAnnouncer announcement={{ id: 1, text: CITIZEN_ASK.busy }} />,
    );
    const node = announcer();
    await waitFor(() => expect(node.textContent).toBe(CITIZEN_ASK.busy));

    const seen: string[] = [];
    const observer = new MutationObserver(() => {
      seen.push(node.textContent ?? "");
    });
    observer.observe(node, {
      childList: true,
      characterData: true,
      subtree: true,
    });

    rerender(<AskAnnouncer announcement={{ id: 2, text: CITIZEN_ASK.busy }} />);

    await waitFor(() => expect(seen).toContain(""));
    await waitFor(() => expect(node.textContent).toBe(CITIZEN_ASK.busy));
    observer.disconnect();
  });

  it("re-announces busy on every press, including with an empty composer", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    const send = screen.getByRole("button", {
      name: CITIZEN_COMPOSER.sendLabel,
    });
    fireEvent.change(textarea, { target: { value: LABOR_QUESTION } });
    await userEvent.click(send);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(send).toHaveAttribute("aria-disabled", "true");
    expect(textarea).toHaveFocus();

    // First busy press moves the announcer from empty to the busy message.
    await userEvent.click(send);
    await waitFor(() => expect(announcer().textContent).toBe(CITIZEN_ASK.busy));

    const messages: string[] = [];
    const observer = new MutationObserver(() => {
      messages.push(announcer().textContent ?? "");
    });
    observer.observe(announcer(), {
      childList: true,
      characterData: true,
      subtree: true,
    });

    // A second busy press must clear the region before re-setting the same
    // message, otherwise a repeated announcement would be silent.
    await userEvent.click(send);
    await waitFor(() => expect(messages).toContain(""));
    await waitFor(() => expect(messages).toContain(CITIZEN_ASK.busy));
    expect(messages.indexOf("")).toBeLessThan(
      messages.indexOf(CITIZEN_ASK.busy),
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(textarea).not.toBeDisabled();
    expect(send).toHaveAttribute("aria-disabled", "true");

    // Opening clears the composer; pressing send with no text is still a busy
    // press and must re-announce without firing a request.
    await open(stream.response);
    await waitFor(() => expect(textarea).toHaveValue(""));
    const before = messages.length;
    await userEvent.click(send);
    await waitFor(() => expect(messages.slice(before)).toContain(""));
    await waitFor(() =>
      expect(messages.slice(before)).toContain(CITIZEN_ASK.busy),
    );
    expect(messages.slice(before).indexOf("")).toBeLessThan(
      messages.slice(before).indexOf(CITIZEN_ASK.busy),
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
    observer.disconnect();

    await stream.push(frame("final", 2, FINAL));
    await stream.close();
    await screen.findByText(FINAL_TRUST.text);
  });

  it("shows a 409 envelope in the status line and clears it on the next submit", async () => {
    let resolveSecond!: (response: Response) => void;
    fetchMock
      .mockResolvedValueOnce(
        envelope(409, {
          code: "conversation_busy",
          message_vi: CITIZEN_ASK.busy,
          retryable: false,
        }),
      )
      .mockReturnValueOnce(
        new Promise<Response>((resolve) => {
          resolveSecond = resolve;
        }),
      );
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);

    expect(await screen.findByText(CITIZEN_ASK.busy)).toHaveAttribute(
      "role",
      "status",
    );
    expect(textarea).toHaveValue("Câu hỏi");
    expect(screen.queryByText("Câu hỏi", { selector: "span" })).toBeNull();
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: CITIZEN_COMPOSER.sendLabel }),
      ).not.toHaveAttribute("aria-disabled", "true"),
    );

    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(screen.queryByText(CITIZEN_ASK.busy)).toBeNull();

    await act(async () => {
      resolveSecond(streamResponse(frame("final", 1, FINAL)));
      await new Promise((done) => setTimeout(done, 0));
    });
    await screen.findByText(FINAL_TRUST.text);
  });

  it("uses the ask fallback for a FastAPI {detail} error", async () => {
    fetchMock.mockResolvedValue(
      envelope(422, { detail: [{ msg: "invalid" }] }),
    );
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);

    expect(await screen.findByText(CITIZEN_ASK.sendFailed)).toHaveAttribute(
      "role",
      "status",
    );
    expect(screen.queryByText(UPLOAD_ALERTS.generic)).toBeNull();
  });

  it("shows a 500 envelope message in the status line", async () => {
    const message = "Hệ thống đang bận. Thử lại sau.";
    fetchMock.mockResolvedValue(
      envelope(500, {
        code: "internal_error",
        message_vi: message,
        retryable: true,
      }),
    );
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);

    expect(await screen.findByText(message)).toHaveAttribute(
      "role",
      "status",
    );
    expect(textarea).toHaveValue("Câu hỏi");
    expect(screen.queryByText("Câu hỏi", { selector: "span" })).toBeNull();
    expect(screen.queryByText(UPLOAD_ALERTS.generic)).toBeNull();
  });

  it("shows the offline status before the response opens", async () => {
    fetchMock.mockRejectedValue(new TypeError("failed to fetch"));
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);

    expect(await screen.findByText(OFFLINE)).toHaveAttribute(
      "role",
      "status",
    );
    expect(textarea).toHaveValue("Câu hỏi");
    // The error sits beside the composer and is part of the field's description.
    expect(textarea.getAttribute("aria-describedby")).toContain(
      "citizen-question-error",
    );
    expect(document.getElementById("citizen-question-error")).toBe(screen.getByText(OFFLINE));
  });

  it("replaces the wait block with a failure turn when the stream drops mid-turn", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    textarea.focus();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );
    await stream.push(frame("meta", 1));

    await stream.fail(new Error("connection reset"));

    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: CITIZEN_ASK.failureHeading,
      }),
    ).toBeInTheDocument();
    expect(screen.queryByText(OFFLINE)).toBeNull();
    expect(screen.queryByText(CITIZEN_ASK.phases.research)).toBeNull();
    expect(textarea).toHaveFocus();
    await waitFor(() =>
      expect(announcer().textContent).toBe(CITIZEN_ASK.announceFailure),
    );
  });

  it("aborts the open stream when the shell unmounts", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { unmount } = render(<CitizenHome signedIn forbidden={false} />);
    const textarea = (await screen.findByLabelText(
      CITIZEN_COMPOSER.label,
    )) as HTMLTextAreaElement;
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.signal?.aborted).toBe(false);

    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );

    unmount();
    expect(init.signal?.aborted).toBe(true);
  });

  it("saves the draft and redirects when the response is 401", async () => {
    fetchMock.mockResolvedValue(
      envelope(401, {
        code: "unauthorized",
        message_vi: "Phiên đăng nhập đã hết hạn.",
        retryable: false,
      }),
    );
    const user = userEvent.setup();
    const { textarea } = await renderSignedIn();
    await user.click(screen.getByRole("button", { name: "Lao động" }));
    fireEvent.change(textarea, { target: { value: "Câu hỏi được giữ" } });
    submitWithKeyboard(textarea);

    await waitFor(() =>
      expect(push).toHaveBeenCalledWith("/auth/login?reason=expired"),
    );
    expect(JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null")).toEqual(
      { question: "Câu hỏi được giữ", domain: "lao_dong", returnTo: "/" },
    );
    expect(screen.queryByText("Câu hỏi được giữ", { selector: "span" })).toBeNull();
  });

  it("turns a contract break into the neutral failure turn", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );

    await stream.push(
      `${frame("status", 1, { step: "split" })}event: status\ndata: not-json\n\n`,
    );
    await stream.close();

    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: CITIZEN_ASK.failureHeading,
      }),
    ).toBeInTheDocument();
    expect(screen.queryByText(CITIZEN_ASK.phases.research)).toBeNull();
    expect(spy).toHaveBeenCalledWith(
      expect.stringContaining("contract error"),
    );
  });

  it("keeps a shown turn when the domain changes and sends the new domain next", async () => {
    const first = controlledStream();
    const second = controlledStream();
    fetchMock
      .mockReturnValueOnce(Promise.resolve(first.response))
      .mockReturnValueOnce(Promise.resolve(second.response));
    const user = userEvent.setup();
    const { textarea } = await renderSignedIn();
    await user.click(screen.getByRole("button", { name: "Lao động" }));
    fireEvent.change(textarea, { target: { value: "Câu hỏi một" } });
    submitWithKeyboard(textarea);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi một", { selector: "span" })).toBeInTheDocument(),
    );
    await first.push(frame("status", 1, { step: "check" }));
    await first.push(frame("retrieved", 2, { articles: [RETRIEVED] }));
    expect(phaseState(CITIZEN_ASK.phases.check)).toBe("active");
    expect(screen.getByText(CITIZEN_ASK.retrievedHeading)).toBeInTheDocument();
    await first.push(frame("final", 3, FINAL));
    await first.close();
    await screen.findByText(FINAL_TRUST.text);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Đất đai" }));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Câu hỏi một", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText(FINAL_TRUST.text)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Đất đai" }),
    ).toHaveAttribute("aria-pressed", "true");

    fireEvent.change(textarea, { target: { value: "Câu hỏi hai" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(lastRequestBody()).toEqual({
      question: "Câu hỏi hai",
      domain: "dat_dai",
      history: [],
    });
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi hai")).toBeInTheDocument(),
    );

    // The new attempt starts a fresh wait state: research active, check
    // pending, and the previous attempt's retrieved articles gone.
    await waitFor(() => expect(waitStatus()).toBeInTheDocument());
    expect(phaseState(CITIZEN_ASK.phases.research)).toBe("active");
    expect(phaseState(CITIZEN_ASK.phases.check)).toBe("pending");
    expect(screen.queryByText(CITIZEN_ASK.retrievedHeading)).toBeNull();

    await second.push(frame("final", 1, FINAL));
    await second.close();
  });

  it("sends null and re-selects the all-options chip for an unknown domain", async () => {
    window.sessionStorage.setItem(
      DRAFT_KEY,
      JSON.stringify({
        question: "Câu hỏi được giữ lại",
        domain: "khong_ton_tai",
        returnTo: "/",
      }),
    );
    fetchMock.mockResolvedValue(
      streamResponse(frame("final", 1, FINAL)),
    );
    const { textarea } = await renderSignedIn();
    await waitFor(() =>
      expect(textarea).toHaveValue("Câu hỏi được giữ lại"),
    );

    submitWithKeyboard(textarea);

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(lastRequestBody()).toEqual({
      question: "Câu hỏi được giữ lại",
      domain: null,
      history: [],
    });
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: CITIZEN_DOMAINS.all }),
      ).toHaveAttribute("aria-pressed", "true"),
    );
  });

  it("scrolls the new user bubble and the wait block into view on submit", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const scroll = vi.spyOn(HTMLElement.prototype, "scrollIntoView");
    const { textarea } = await renderSignedIn();

    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(
        screen.getByText("Câu hỏi", { selector: "span" }),
      ).toBeInTheDocument(),
    );

    await waitFor(() =>
      expect(scroll).toHaveBeenCalledWith({
        block: "start",
        behavior: "smooth",
      }),
    );

    await stream.push(frame("final", 2, FINAL));
    await stream.close();
  });

  it("jumps instead of scrolling when reduced motion is requested", async () => {
    vi.spyOn(window, "matchMedia").mockImplementation(
      ((query: string) => ({
        matches: query.includes("prefers-reduced-motion"),
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
      })) as unknown as typeof window.matchMedia,
    );
    const stream = controlledStream();
    const open = deferredFetch();
    const scroll = vi.spyOn(HTMLElement.prototype, "scrollIntoView");
    const { textarea } = await renderSignedIn();

    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(scroll).toHaveBeenCalledWith({
        block: "start",
        behavior: "auto",
      }),
    );

    await stream.push(frame("final", 2, FINAL));
    await stream.close();
  });

  it("announces busy instead of resetting an in-flight conversation", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(
        screen.getByText("Câu hỏi", { selector: "span" }),
      ).toBeInTheDocument(),
    );

    fireEvent.click(
      within(screen.getByRole("main")).getByRole("button", {
        name: CITIZEN_HISTORY.newConversation,
      }),
    );

    // The thread and the stream stay put; the announcement explains why.
    expect(
      screen.getByText("Câu hỏi", { selector: "span" }),
    ).toBeInTheDocument();
    await waitFor(() => expect(announcer().textContent).toBe(CITIZEN_ASK.busy));
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await stream.push(frame("final", 2, FINAL));
    await stream.close();
    await screen.findByText(FINAL_TRUST.text);
  });

  it("matches the bubble and waiting-state design, including reduced motion", async () => {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );
    await stream.push(frame("retrieved", 2, { articles: [RETRIEVED] }));

    const bubble = screen.getByText("Câu hỏi", { selector: "span" }).closest("p");
    expect(bubble?.parentElement).toHaveClass("justify-end");
    expect(bubble).toHaveClass(
      "max-w-[85%]",
      "rounded-2xl",
      "rounded-br-xs",
      "bg-primary",
    );
    expect(
      within(bubble as HTMLElement).getByText(CITIZEN_ASK.userBubbleLabel),
    ).toHaveClass("sr-only");

    const spinner = document.querySelector("svg.animate-spin");
    expect(spinner).not.toBeNull();
    expect(spinner).toHaveClass("motion-reduce:hidden");
    const staticGlyph = document.querySelector("svg.motion-reduce\\:block");
    expect(staticGlyph).toHaveClass("hidden");

    const chip = screen.getByText(RETRIEVED.title);
    expect(chip).toHaveClass("rounded-sm", "bg-primary-tint", "text-primary");

    await stream.push(frame("final", 3, FINAL));
    await stream.close();
  });

  it("keeps the first meta conversation_id for follow-ups and clears it on conversation_not_found", async () => {
    const CONVERSATION_ID = "33333333-3333-4333-8333-333333333333";
    fetchMock
      .mockResolvedValueOnce(
        streamResponse(
          frame("meta", 1, { conversation_id: CONVERSATION_ID }) +
            frame("final", 2, FINAL),
        ),
      )
      .mockResolvedValueOnce(
        envelope(404, {
          code: "conversation_not_found",
          message_vi: "Cuộc trò chuyện không còn.",
          retryable: false,
        }),
      )
      .mockResolvedValueOnce(streamResponse(frame("final", 1, FINAL)));
    const { textarea } = await renderSignedIn();
    const send = async (text: string, calls: number) => {
      textarea.focus();
      fireEvent.change(textarea, { target: { value: text } });
      submitWithKeyboard(textarea);
      await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(calls));
    };

    await send("Câu một", 1);
    expect(lastRequestBody()).not.toHaveProperty("conversation_id");
    await screen.findByRole("heading", { level: 2, name: "Đủ căn cứ" });

    await send("Câu hai", 2);
    expect(lastRequestBody()).toMatchObject({
      conversation_id: CONVERSATION_ID,
      history: [],
    });
    expect(
      await screen.findByText("Cuộc trò chuyện không còn."),
    ).toBeInTheDocument();

    await send("Câu hai", 3);
    expect(lastRequestBody()).not.toHaveProperty("conversation_id");
  });
});

describe("answer card terminal", () => {
  async function runToFinal(finalBody: Record<string, unknown>) {
    const stream = controlledStream();
    const open = deferredFetch();
    const { textarea } = await renderSignedIn();
    textarea.focus();
    fireEvent.change(textarea, { target: { value: "Câu hỏi" } });
    submitWithKeyboard(textarea);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await open(stream.response);
    await waitFor(() =>
      expect(screen.getByText("Câu hỏi", { selector: "span" })).toBeInTheDocument(),
    );
    await stream.push(frame("claim", 2, claimBody("Ý một.")));
    await stream.push(frame("final", 3, finalBody));
    await stream.close();
    return { textarea };
  }

  it("keeps one h1, leaves focus alone and announces the registry label for an NBSP label", async () => {
    const { textarea } = await runToFinal({
      ...FINAL,
      trust_summary: { ...FINAL_TRUST, label: "Đủ căn cứ " },
    });
    const heading = await screen.findByRole("heading", {
      level: 2,
      name: "Đủ căn cứ",
    });
    expect(heading.closest("article")).not.toBeNull();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(textarea).toHaveFocus();
    await waitFor(() =>
      expect(announcer().textContent).toBe(
        CITIZEN_ASK.announceReady("Đủ căn cứ"),
      ),
    );
  });

  it("renders a null-status final as a plain text turn without logging", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    await runToFinal({
      ...FINAL,
      answer_status: null,
      message_vi: "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.",
      trust_summary: { emoji: "ℹ️", label: "Chưa hỗ trợ", text: "Tóm tắt" },
    });
    expect(
      await within(screen.getByRole("main")).findByText(
        "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("Tóm tắt")).toBeNull();
    expect(screen.queryByRole("article")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(spy).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(announcer().textContent).toBe(
        "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.",
      ),
    );
  });

  it("renders a failure turn and logs a contract error for an unknown label", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    await runToFinal({
      ...FINAL,
      trust_summary: { emoji: "?", label: "Nhãn lạ", text: "Văn bản lạ" },
    });
    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: CITIZEN_ASK.failureHeading,
      }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Văn bản lạ")).toBeNull();
    expect(screen.queryByRole("article")).toBeNull();
    expect(spy).toHaveBeenCalled();
  });

  it("resets the parts, claim and gap buffers between asks", async () => {
    const first = controlledStream();
    const second = controlledStream();
    const { textarea } = await renderSignedIn();
    fetchMock
      .mockResolvedValueOnce(first.response)
      .mockResolvedValueOnce(second.response);

    fireEvent.change(textarea, { target: { value: "Câu một" } });
    submitWithKeyboard(textarea);
    await screen.findByText("Câu một");
    await first.push(
      frame("parts", 2, {
        parts: [
          { part_id: "p1", text: "PART_ONE" },
          { part_id: "p2", text: "PART_TWO" },
        ],
      }),
    );
    await first.push(frame("claim", 3, claimBody("CLAIM_ONE")));
    await first.push(
      frame("gap", 4, { kind: "domain_limited", text: "GAP_ONE", part_id: null }),
    );
    await first.push(frame("final", 5, FINAL));
    await first.close();
    await screen.findByText(/CLAIM_ONE/);

    fireEvent.change(textarea, { target: { value: "Câu hai" } });
    submitWithKeyboard(textarea);
    await screen.findByText("Câu hai");
    await second.push(
      frame("claim", 2, { ...claimBody("CLAIM_TWO"), claim_id: "c2" }),
    );
    await second.push(frame("final", 3, FINAL));
    await second.close();
    await screen.findByText(/CLAIM_TWO/);

    const cards = screen.getAllByRole("article");
    expect(cards).toHaveLength(2);
    const text = cards[1].textContent ?? "";
    expect(text).toContain("CLAIM_TWO");
    for (const stale of ["CLAIM_ONE", "GAP_ONE", "PART_ONE", "PART_TWO"]) {
      expect(text).not.toContain(stale);
    }
  });
});
