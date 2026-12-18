// @vitest-environment jsdom
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CitizenHome } from "@/components/citizen/citizen-home";
import type { AskController, AskTurn } from "@/lib/citizen/use-ask";
import type {
  ArticleResponse,
  AskEventClaim,
  AskEventFinal,
  Citation,
} from "@/lib/api-types";
import { SOURCE_VIEWER } from "@/lib/strings";

import { homeApi } from "./fixtures";
import { mockViewport } from "../helpers/match-media";

const { apiFetch, ask, router } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  ask: { current: null as unknown },
  router: { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() },
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/lib/citizen/use-ask", () => ({ useAsk: () => ask.current }));

function citation(n: number): Citation {
  return {
    article_id: `a${n}`,
    chunk_id: `00000000-0000-4000-8000-00000000000${n}`,
    clause: "k2",
    display: `Điều ${n} k2 · Luật mẫu`,
    display_accessible: null,
    expiry_date: null,
  } as Citation;
}

function article(n: number): ArticleResponse {
  return {
    article_ids: [`a${n}`],
    article_title: `Điều ${n}. Tiêu đề ${n}`,
    chunk_id: citation(n).chunk_id,
    clause_span: null,
    doc_number: "52/2014/QH13",
    effective_date: "2015-01-01",
    effective_status: "in_force",
    pdf_url: "https://s.test/a.pdf#page=1",
    text: `Nội dung điều ${n}`,
    title_vi: "Luật mẫu",
  } as ArticleResponse;
}

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(async (path: string) => {
    const hit = /\/v1\/articles\/00000000-0000-4000-8000-00000000000(\d)/.exec(
      path,
    );
    return hit ? article(Number(hit[1])) : homeApi(path);
  });
  const turns: AskTurn[] = [
    { id: 1, kind: "user", text: "Câu hỏi" },
    {
      id: 2,
      kind: "answer",
      variant: "fully",
      label: "Đủ căn cứ",
      text: "Mọi ý đều có căn cứ.",
      claims: [
        {
          type: "claim",
          claim_id: "c1",
          part_id: "p1",
          kind: "answer",
          text: "Ý một.",
          verdict: "grounded",
          citations: [citation(1), citation(2)],
        } as AskEventClaim,
      ],
      gaps: [],
      parts: [],
      final: {
        suggestions: [],
        status_counts: null,
        interpretation: null,
        documents_searched: null,
      } as unknown as AskEventFinal,
    },
  ];
  ask.current = {
    turns,
    busy: false,
    phase: 0,
    retrieved: [],
    status: null,
    announcement: null,
    announceBusy: vi.fn(),
    submit: vi.fn(),
    retry: vi.fn(),
  } as unknown as AskController;
});

async function chips() {
  return [
    await screen.findByRole("button", { name: /Điều 1 .*Mở nguồn\.$/ }),
    await screen.findByRole("button", { name: /Điều 2 .*Mở nguồn\.$/ }),
  ];
}

describe("citation to source panel", () => {
  it("opens the column beside the answer, then updates it in place for another citation", async () => {
    mockViewport(1300);
    const user = userEvent.setup();
    render(<CitizenHome signedIn forbidden={false} />);
    const [first, second] = await chips();

    await user.click(first);
    const aside = await screen.findByRole("complementary", {
      name: SOURCE_VIEWER.regionLabel,
    });
    await within(aside).findByRole("heading", { name: "Điều 1. Tiêu đề 1" });
    expect(first).toHaveAttribute("aria-pressed", "true");
    expect(first.querySelector("svg")).not.toBeNull();

    await user.click(second);
    await within(aside).findByRole("heading", { name: "Điều 2. Tiêu đề 2" });
    // Same panel element, still open; the chip keeps focus (no focus steal).
    expect(
      screen.getByRole("complementary", { name: SOURCE_VIEWER.regionLabel }),
    ).toBe(aside);
    expect(second).toHaveFocus();
    expect(second).toHaveAttribute("aria-pressed", "true");
    expect(first).toHaveAttribute("aria-pressed", "false");
  });

  it.each([
    [1100, "right panel"],
    [600, "bottom sheet"],
  ])("opens a drawer at %i px (%s) with the cited article", async (width) => {
    mockViewport(width);
    const user = userEvent.setup();
    render(<CitizenHome signedIn forbidden={false} />);
    const [first, second] = await chips();
    await user.click(first);
    const dialog = await screen.findByRole("dialog", {
      name: new RegExp(SOURCE_VIEWER.regionLabel),
    });
    await within(dialog).findByRole("heading", { name: "Điều 1. Tiêu đề 1" });
    expect(screen.queryByRole("complementary")).toBeNull();
    expect(first.querySelector("svg")).not.toBeNull();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(first).toHaveFocus();
    expect(second).not.toHaveFocus();
  });

  it("scrolls without smooth behaviour when reduced motion is requested", async () => {
    const scrollTo = vi.fn();
    Object.defineProperty(HTMLElement.prototype, "scrollTo", {
      configurable: true,
      writable: true,
      value: scrollTo,
    });
    try {
      const viewport = mockViewport(1300);
      const base = window.matchMedia;
      window.matchMedia = ((query: string) =>
        /reduce/.test(query)
          ? ({ matches: true, media: query, addEventListener() {}, removeEventListener() {} } as unknown as MediaQueryList)
          : base(query)) as typeof window.matchMedia;
      expect(viewport).toBeDefined();
      const user = userEvent.setup();
      render(<CitizenHome signedIn forbidden={false} />);
      const [first] = await chips();
      await user.click(first);
      await waitFor(() =>
        expect(scrollTo).toHaveBeenCalledWith(
          expect.objectContaining({ behavior: "auto" }),
        ),
      );
    } finally {
      delete (HTMLElement.prototype as { scrollTo?: unknown }).scrollTo;
    }
  });
});
