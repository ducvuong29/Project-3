// @vitest-environment jsdom
import { act, render, screen, waitFor, within } from "@testing-library/react";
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
  // Next.js returns one stable router instance. A fresh object per render made
  // any effect that depends on useRouter callbacks re-run forever.
  router: { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() },
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/lib/citizen/use-ask", () => ({ useAsk: () => ask.current }));

const CITATION = {
  article_id: "a",
  chunk_id: "00000000-0000-4000-8000-000000000001",
  clause: null,
  display: "Điều 81 k2 · Luật HNGĐ 2014",
  display_accessible: null,
  expiry_date: null,
} as Citation;

const ARTICLE = {
  article_ids: ["a"],
  article_title: "Điều 81. Tiêu đề",
  chunk_id: CITATION.chunk_id,
  clause_span: null,
  doc_number: "52/2014/QH13",
  effective_date: "2015-01-01",
  effective_status: "in_force",
  pdf_url: "https://s.test/a.pdf#page=1",
  text: "Nội dung",
  title_vi: "Luật",
} as ArticleResponse;

beforeEach(() => {
  apiFetch.mockReset();
  router.push.mockReset();
  router.replace.mockReset();
  router.refresh.mockReset();
  apiFetch.mockImplementation(async (path: string) =>
    path.startsWith("/v1/articles/") ? ARTICLE : homeApi(path),
  );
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
          citations: [CITATION],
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

async function openAt(width: number) {
  const viewport = mockViewport(width);
  const user = userEvent.setup();
  const { container } = render(<CitizenHome signedIn forbidden={false} />);
  const chip = await screen.findByRole("button", { name: /Mở nguồn\.$/ });
  await user.click(chip);
  const dialog = container.querySelectorAll("dialog")[1] as HTMLDialogElement;
  await waitFor(() => expect(dialog).toHaveAttribute("open"));
  return { viewport, chip, dialog, container };
}

describe("dialog and breakpoint changes", () => {
  it("keeps the dialog open when crossing 1024 (panel to sheet)", async () => {
    const { viewport, chip, dialog } = await openAt(1100);
    await screen.findByRole("region", { name: SOURCE_VIEWER.viewport });
    act(() => viewport.resize(900));
    expect(dialog).toHaveAttribute("open");
    expect(
      within(dialog).getByRole("region", { name: SOURCE_VIEWER.viewport }),
    ).toBeInTheDocument();
    expect(document.activeElement).not.toBe(chip);
  });

  it("closes without moving focus when crossing 1280 and shows the selection in the column", async () => {
    const { viewport, chip, dialog } = await openAt(1100);
    act(() => viewport.resize(1300));
    await waitFor(() => expect(dialog).not.toHaveAttribute("open"));
    expect(document.activeElement).not.toBe(chip);
    const aside = await screen.findByRole("complementary", {
      name: SOURCE_VIEWER.regionLabel,
    });
    expect(
      await screen.findByRole("heading", { name: "Điều 81. Tiêu đề" }),
    ).toBeInTheDocument();
    expect(aside).toContainElement(
      screen.getByRole("heading", { name: "Điều 81. Tiêu đề" }),
    );
    expect(chip).toHaveAttribute("aria-pressed", "true");
  });

  it("reopens the dialog when crossing back below 1280 with the source still open", async () => {
    const viewport = mockViewport(1300);
    const user = userEvent.setup();
    const { container } = render(<CitizenHome signedIn forbidden={false} />);
    const chip = await screen.findByRole("button", { name: /Mở nguồn\.$/ });
    await user.click(chip);
    await screen.findByRole("complementary", {
      name: SOURCE_VIEWER.regionLabel,
    });
    const dialog = container.querySelectorAll("dialog")[1] as HTMLDialogElement;
    expect(dialog).not.toHaveAttribute("open");

    act(() => viewport.resize(1100));
    await waitFor(() => expect(dialog).toHaveAttribute("open"));
    expect(
      screen.queryByRole("complementary", {
        name: SOURCE_VIEWER.regionLabel,
      }),
    ).toBeNull();
    expect(
      within(dialog).getByRole("region", { name: SOURCE_VIEWER.viewport }),
    ).toBeInTheDocument();
  });

  it("returns focus to the chip on a user dismissal", async () => {
    const { chip, dialog } = await openAt(1100);
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: SOURCE_VIEWER.close }),
    );
    await waitFor(() => expect(dialog).not.toHaveAttribute("open"));
    expect(document.activeElement).toBe(chip);
  });
});

describe("source column on demand", () => {
  it("is absent until a citation is chosen, then closes back to full width", async () => {
    mockViewport(1300);
    const user = userEvent.setup();
    render(<CitizenHome signedIn forbidden={false} />);
    const chip = await screen.findByRole("button", { name: /Mở nguồn\.$/ });
    expect(
      screen.queryByRole("complementary", { name: SOURCE_VIEWER.regionLabel }),
    ).toBeNull();
    expect(chip).not.toHaveAttribute("aria-pressed", "true");

    await user.click(chip);
    const aside = await screen.findByRole("complementary", {
      name: SOURCE_VIEWER.regionLabel,
    });
    expect(chip).toHaveAttribute("aria-pressed", "true");

    await user.click(
      within(aside).getByRole("button", { name: SOURCE_VIEWER.close }),
    );
    expect(
      screen.queryByRole("complementary", { name: SOURCE_VIEWER.regionLabel }),
    ).toBeNull();
    expect(chip).toHaveFocus();
    expect(chip).not.toHaveAttribute("aria-pressed", "true");
  });

  it("re-selecting the same chip scrolls the cited passage back into view", async () => {
    const scrollTo = vi.fn();
    const original = Object.getOwnPropertyDescriptor(
      HTMLElement.prototype,
      "scrollTo",
    );
    Object.defineProperty(HTMLElement.prototype, "scrollTo", {
      configurable: true,
      writable: true,
      value: scrollTo,
    });
    try {
      mockViewport(1300);
      const user = userEvent.setup();
      render(<CitizenHome signedIn forbidden={false} />);
      const chip = await screen.findByRole("button", { name: /Mở nguồn\.$/ });
      await user.click(chip);
      await screen.findByRole("region", { name: SOURCE_VIEWER.viewport });
      await waitFor(() => expect(scrollTo).toHaveBeenCalled());
      scrollTo.mockClear();
      await user.click(chip);
      await waitFor(() => expect(scrollTo).toHaveBeenCalled());
    } finally {
      if (original) {
        Object.defineProperty(HTMLElement.prototype, "scrollTo", original);
      } else {
        delete (HTMLElement.prototype as { scrollTo?: unknown }).scrollTo;
      }
    }
  });
});
