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

import { CitizenHome } from "@/components/citizen/citizen-home";
import { CITIZEN_ASK, CITIZEN_COMPOSER } from "@/lib/strings";

import { DOMAIN_TRIGGER, pickDomain } from "./domain-helpers";
import { DOMAINS, DRAFT_KEY, homeApi } from "./fixtures";

const { apiFetch, accessToken, push, replace, refresh } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  accessToken: vi.fn(),
  push: vi.fn(),
  replace: vi.fn(),
  refresh: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    apiFetch,
    accessToken,
    apiBase: () => "http://api.test",
  };
});
// Next returns a stable router; a fresh object each render would re-create the
// history loader's callbacks and loop the signed-in tree.
vi.mock("next/navigation", () => {
  const router = { push, replace, refresh };
  return { useRouter: () => router };
});

const REQUEST_ID = "11111111-1111-4111-8111-111111111111";
const QUESTION = "Tôi muốn ly hôn thì cần làm gì?";
const BACKEND_TEXT = "Văn bản lỗi từ máy chủ";
const encoder = new TextEncoder();
const fetchMock = vi.fn();

const FINAL = {
  answer_status: "fully",
  trust_summary: {
    emoji: "✅",
    label: "Đủ căn cứ",
    text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
  },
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

function frame(type: string, seq: number, body: Record<string, unknown> = {}) {
  return `event: ${type}\ndata: ${JSON.stringify({
    type,
    schema_version: 6,
    request_id: REQUEST_ID,
    seq,
    ...body,
  })}\n\n`;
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

function errorStream(code: string): Response {
  return streamResponse(
    frame("meta", 1) +
      frame("error", 2, { code, message_vi: BACKEND_TEXT, retryable: true }),
  );
}

function finalStream(body: Record<string, unknown> = FINAL): Response {
  return streamResponse(frame("meta", 1) + frame("final", 2, body));
}

function envelope(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function announcer(): HTMLElement {
  const node = document.querySelector<HTMLElement>(
    'div.sr-only[role="status"]',
  );
  if (!node) throw new Error("announcer not found");
  return node;
}

function sentBody(call: number): Record<string, unknown> {
  const init = fetchMock.mock.calls[call]?.[1] as RequestInit;
  return JSON.parse(String(init.body)) as Record<string, unknown>;
}

async function renderSignedIn() {
  render(<CitizenHome signedIn forbidden={false} />);
  return (await screen.findByLabelText(
    CITIZEN_COMPOSER.label,
  )) as HTMLTextAreaElement;
}

function send(textarea: HTMLTextAreaElement, text = QUESTION) {
  fireEvent.change(textarea, { target: { value: text } });
  fireEvent.keyDown(textarea, { key: "Enter", ctrlKey: true });
}

async function failureHeading() {
  return screen.findByRole("heading", {
    level: 2,
    name: CITIZEN_ASK.failureHeading,
  });
}

function retryButton() {
  return screen.getByRole("button", { name: CITIZEN_ASK.retry });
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
  window.sessionStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("plain text turn", () => {
  it("renders backend text as literal text, announces it and has no card", async () => {
    const xss = "<img src=x onerror=alert(1)>";
    fetchMock.mockResolvedValue(
      finalStream({ ...FINAL, answer_status: null, message_vi: xss }),
    );
    const textarea = await renderSignedIn();
    send(textarea);

    expect(
      await within(screen.getByRole("main")).findByText(xss),
    ).toBeInTheDocument();
    expect(document.querySelectorAll("main img")).toHaveLength(0);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("article")).toBeNull();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    await waitFor(() => expect(announcer().textContent).toBe(xss));
  });
});

describe("failure turn", () => {
  it.each([
    ["grounding_unavailable", CITIZEN_ASK.causes.grounding_unavailable],
    ["generation_failed", CITIZEN_ASK.causes.generation_failed],
    ["corpus_mismatch", CITIZEN_ASK.causes.corpus_mismatch],
  ])("maps %s to its registry cause line", async (code, line) => {
    fetchMock.mockResolvedValue(errorStream(code));
    const textarea = await renderSignedIn();
    send(textarea);

    const heading = await failureHeading();
    const alert = screen.getByRole("alert");
    expect(alert).toContainElement(heading);
    expect(alert).toHaveTextContent(line);
    expect(screen.queryByText(BACKEND_TEXT)).toBeNull();
    expect(alert.textContent).not.toContain("❌");
    expect(alert.className).not.toMatch(/destructive|(?:text|bg|border)-red/);
    for (const el of alert.querySelectorAll("[class]")) {
      expect(el.getAttribute("class")).not.toMatch(
        /(?:^|\s)(?:bg|text|border)-destructive/,
      );
    }
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    await waitFor(() =>
      expect(announcer().textContent).toBe(CITIZEN_ASK.failureHeading),
    );
  });

  it.each(["internal", "layout_unavailable", "totally_unknown"])(
    "shows heading and button only for %s",
    async (code) => {
      fetchMock.mockResolvedValue(errorStream(code));
      const textarea = await renderSignedIn();
      send(textarea);

      await failureHeading();
      const alert = screen.getByRole("alert");
      expect(alert.querySelectorAll("p")).toHaveLength(0);
      expect(retryButton()).toBeInTheDocument();
      expect(screen.queryByText(BACKEND_TEXT)).toBeNull();
    },
  );

  it("treats a null-status final without text as a failure and logs a contract error", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    fetchMock.mockResolvedValue(
      finalStream({ ...FINAL, answer_status: null, message_vi: null }),
    );
    const textarea = await renderSignedIn();
    send(textarea);

    await failureHeading();
    expect(screen.getByRole("alert").querySelectorAll("p")).toHaveLength(0);
    expect(retryButton()).toBeInTheDocument();
    expect(spy).toHaveBeenCalled();
  });

  it("treats a whitespace-only message_vi as missing", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    fetchMock.mockResolvedValue(
      finalStream({ ...FINAL, answer_status: null, message_vi: "   " }),
    );
    const textarea = await renderSignedIn();
    send(textarea);

    await failureHeading();
    expect(retryButton()).toBeInTheDocument();
    expect(spy).toHaveBeenCalled();
  });

  it("gives the retry button a 44px hit area", async () => {
    fetchMock.mockResolvedValue(errorStream("internal"));
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();
    expect(retryButton()).toHaveClass(
      "min-h-touch-target",
      "min-w-touch-target",
    );
  });
});

describe("retry", () => {
  it("re-asks into the same slot with one user bubble, keeps the draft and moves focus", async () => {
    fetchMock
      .mockResolvedValueOnce(errorStream("grounding_unavailable"))
      .mockResolvedValueOnce(finalStream());
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    await pickDomain(user, "Lao động");
    send(textarea);
    await failureHeading();

    fireEvent.change(textarea, { target: { value: "Bản nháp mới" } });
    await user.click(retryButton());

    expect(
      await screen.findByRole("heading", { level: 2, name: "Đủ căn cứ" }),
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(sentBody(1)).toMatchObject({ question: QUESTION, domain: "lao_dong" });
    expect(screen.getAllByText(QUESTION, { selector: "span" })).toHaveLength(1);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText(CITIZEN_ASK.failureHeading)).toBeNull();
    expect(textarea).toHaveValue("Bản nháp mới");
    expect(textarea).toHaveFocus();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });

  it("stays retryable after a second failure", async () => {
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockResolvedValueOnce(errorStream("generation_failed"))
      .mockResolvedValueOnce(finalStream());
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();

    await user.click(retryButton());
    await screen.findByText(CITIZEN_ASK.causes.generation_failed);
    expect(screen.getAllByRole("alert")).toHaveLength(1);

    await user.click(retryButton());
    await screen.findByRole("heading", { level: 2, name: "Đủ căn cứ" });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(screen.getAllByText(QUESTION, { selector: "span" })).toHaveLength(1);
  });

  it("offers the button only on the last turn", async () => {
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockResolvedValueOnce(finalStream());
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();
    expect(screen.getAllByRole("button", { name: CITIZEN_ASK.retry })).toHaveLength(
      1,
    );

    send(textarea, "Câu hỏi mới");
    await screen.findByRole("heading", { level: 2, name: "Đủ căn cứ" });

    expect(screen.queryByRole("button", { name: CITIZEN_ASK.retry })).toBeNull();
    expect(
      screen.getByRole("heading", { level: 2, name: CITIZEN_ASK.failureHeading }),
    ).toBeInTheDocument();
  });

  it("only re-announces busy while another ask is in flight", async () => {
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockReturnValueOnce(new Promise<Response>(() => {}));
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();

    send(textarea, "Câu hỏi tiếp theo");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    const button = retryButton();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).not.toBeDisabled();
    await user.click(button);

    expect(fetchMock).toHaveBeenCalledTimes(2);
    await waitFor(() => expect(announcer().textContent).toBe(CITIZEN_ASK.busy));
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("keeps the failure turn and shows the status line when the retry fails before opening", async () => {
    const message = "Câu hỏi này đang được xử lý.";
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockResolvedValueOnce(
        envelope(409, {
          code: "conversation_busy",
          message_vi: message,
          retryable: true,
        }),
      );
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();

    await user.click(retryButton());

    expect(await screen.findByText(message)).toHaveAttribute("role", "status");
    expect(retryButton()).toBeInTheDocument();
    expect(screen.getAllByText(QUESTION, { selector: "span" })).toHaveLength(1);
  });

  it("saves the retried question on a 401 when the composer is empty", async () => {
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockResolvedValueOnce(
        envelope(401, {
          code: "unauthorized",
          message_vi: "Hết phiên.",
          retryable: false,
        }),
      );
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();
    expect(textarea).toHaveValue("");

    await user.click(retryButton());

    await waitFor(() =>
      expect(push).toHaveBeenCalledWith("/auth/login?reason=expired"),
    );
    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toMatchObject({ question: QUESTION, returnTo: "/" });
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("saves the composer draft on a 401 when it is not empty", async () => {
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockResolvedValueOnce(
        envelope(401, {
          code: "unauthorized",
          message_vi: "Hết phiên.",
          retryable: false,
        }),
      );
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();
    fireEvent.change(textarea, { target: { value: "Đang gõ dở" } });
    await pickDomain(user, "Lao động");

    await user.click(retryButton());

    await waitFor(() => expect(push).toHaveBeenCalled());
    expect(
      JSON.parse(window.sessionStorage.getItem(DRAFT_KEY) ?? "null"),
    ).toMatchObject({ question: "Đang gõ dở", domain: "lao_dong" });
  });

  it("does not move focus at retry open when focus is on another control", async () => {
    let open!: (response: Response) => void;
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockReturnValueOnce(
        new Promise<Response>((resolve) => {
          open = resolve;
        }),
      );
    const user = userEvent.setup();
    const textarea = await renderSignedIn();
    send(textarea);
    await failureHeading();

    await user.click(retryButton());
    const chip = screen.getByRole("button", { name: DOMAIN_TRIGGER });
    chip.focus();
    await act(async () => {
      open(finalStream());
      await new Promise((done) => setTimeout(done, 0));
    });

    await screen.findByRole("heading", { level: 2, name: "Đủ căn cứ" });
    expect(chip).toHaveFocus();
    expect(textarea).not.toHaveFocus();
  });

  it("does not update state or log when the page unmounts before the retry opens", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    fetchMock
      .mockResolvedValueOnce(errorStream("internal"))
      .mockReturnValueOnce(new Promise<Response>(() => {}));
    const user = userEvent.setup();
    const { unmount } = render(<CitizenHome signedIn forbidden={false} />);
    const textarea = (await screen.findByLabelText(
      CITIZEN_COMPOSER.label,
    )) as HTMLTextAreaElement;
    send(textarea);
    await failureHeading();
    await user.click(retryButton());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    const init = fetchMock.mock.calls[1]?.[1] as RequestInit;
    unmount();
    expect(init.signal?.aborted).toBe(true);
    await act(async () => {
      await new Promise((done) => setTimeout(done, 0));
    });
    expect(spy).not.toHaveBeenCalled();
  });
});
