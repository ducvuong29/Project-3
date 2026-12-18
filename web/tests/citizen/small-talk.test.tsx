// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
import { detectSmallTalk } from "@/lib/citizen/small-talk";
import { CITIZEN_ASK, CITIZEN_COMPOSER, SMALL_TALK } from "@/lib/strings";

import { DOMAINS, homeApi } from "./fixtures";
import { DOMAIN_TRIGGER } from "./domain-helpers";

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
  return { ...actual, apiFetch, accessToken, apiBase: () => "http://api.test" };
});
// One stable router object: a fresh one per render would re-run effects that
// depend on it (src: use-conversation-list's load callback).
vi.mock("next/navigation", () => ({ useRouter: () => router }));

describe("detectSmallTalk", () => {
  it.each([
    ["Xin chào", "greeting"],
    ["hello bạn", "greeting"],
    ["Cảm ơn bạn nhiều", "thanks"],
    ["Bạn là ai?", "identity"],
    ["ban la ai", "identity"],
    ["Ai tạo ra bạn?", "identity"],
    ["Thế bạn giúp được gì cho tôi?", "capabilities"],
    ["Bạn giúp được gì?", "capabilities"],
    ["Bạn có thể làm gì?", "capabilities"],
    ["Bạn hiểu biết về những lĩnh vực nào?", "domains"],
    ["Bạn tra cứu được những luật nào?", "domains"],
    ["Bạn có phải luật sư không?", "advice"],
    ["Câu trả lời có tin được không?", "advice"],
    ["Nên hỏi như thế nào?", "howto"],
    ["Cho tôi ví dụ câu hỏi", "howto"],
  ] as const)("%s -> %s", (text, intent) => {
    expect(detectSmallTalk(text)).toBe(intent);
  });

  it.each([
    "Người bắt được gia súc bị thất lạc phải làm gì?",
    "Ly hôn thì con 5 tuổi ở với ai?",
    "Cho bạn vay tiền không có giấy tờ thì có đòi được không?",
    "Bạn ơi, đi xe máy không đội mũ bảo hiểm bị phạt bao nhiêu?",
    "Bạn biết luật về ly hôn không?",
    "Tôi bị sa thải thì phải làm gì?",
    "Bạn giúp tôi đòi nợ được không?",
    "Điều 15 nói gì?",
    "",
    "Xin chào, tôi muốn hỏi về thủ tục đăng ký kết hôn với người nước ngoài khi một bên đang ở nước ngoài thì cần những giấy tờ gì",
  ])("leaves a legal or long question to the search: %s", (text) => {
    expect(detectSmallTalk(text)).toBeNull();
  });
});

const fetchMock = vi.fn();

beforeAll(() => {
  HTMLElement.prototype.scrollIntoView = () => {};
});

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(homeApi);
  accessToken.mockReset();
  accessToken.mockResolvedValue("test-token");
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  window.sessionStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function renderSignedIn() {
  render(<CitizenHome signedIn forbidden={false} />);
  return (await screen.findByLabelText(
    CITIZEN_COMPOSER.label,
  )) as HTMLTextAreaElement;
}

function send(textarea: HTMLTextAreaElement, value: string) {
  fireEvent.change(textarea, { target: { value } });
  fireEvent.keyDown(textarea, { key: "Enter", ctrlKey: true });
}

describe("small talk in the thread", () => {
  it("answers in the browser without calling the API and clears the composer", async () => {
    const textarea = await renderSignedIn();

    send(textarea, "Bạn là ai?");

    expect(await screen.findByText(SMALL_TALK.identity)).toBeInTheDocument();
    expect(screen.getByText("Bạn là ai?", { selector: "span" })).toBeInTheDocument();
    expect(textarea.value).toBe("");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("lists the loaded domains", async () => {
    const textarea = await renderSignedIn();
    await screen.findByRole("button", { name: DOMAIN_TRIGGER });

    send(textarea, "Bạn hiểu biết về những lĩnh vực nào?");

    const labels = DOMAINS.domains.map((option) => option.label);
    expect(await screen.findByText(SMALL_TALK.domains(labels))).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("keeps the composer and announces busy while an answer is in flight", async () => {
    fetchMock.mockReturnValue(new Promise<Response>(() => {}));
    const textarea = await renderSignedIn();
    send(textarea, "Ly hôn thì con 5 tuổi ở với ai?");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));

    send(textarea, "Xin chào");

    expect(screen.queryByText(SMALL_TALK.greeting)).not.toBeInTheDocument();
    expect(textarea.value).toBe("Xin chào");
    await waitFor(() =>
      expect(
        document.querySelector('div.sr-only[role="status"]')?.textContent,
      ).toBe(CITIZEN_ASK.busy),
    );
  });
});
