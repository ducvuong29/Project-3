// @vitest-environment jsdom
import {
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SourceColumn } from "@/components/citizen/source-column";
import { SourceDialog } from "@/components/citizen/source-dialog";
import { SourceViewer } from "@/components/citizen/source-viewer";
import { useArticle } from "@/lib/citizen/source";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import type { ArticleResponse, Citation } from "@/lib/api-types";
import { SOURCE_VIEWER } from "@/lib/strings";

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});

const TEXT =
  "Điều 81. Tiêu đề 1. Khoản một. 2. Khoản hai nội dung. 3. Khoản ba.";
const START = Array.from("Điều 81. Tiêu đề 1. Khoản một. ").length;
const END = Array.from(
  "Điều 81. Tiêu đề 1. Khoản một. 2. Khoản hai nội dung. ",
).length;

function citation(id: string, extra: Partial<Citation> = {}): Citation {
  return {
    article_id: "a",
    chunk_id: id,
    clause: "khoản 2",
    display: `Hiển thị ${id}`,
    display_accessible: null,
    expiry_date: null,
    ...extra,
  } as Citation;
}

function article(extra: Partial<ArticleResponse> = {}): ArticleResponse {
  return {
    article_ids: ["a"],
    article_title: "Điều 81. Tiêu đề",
    chunk_id: "c1",
    clause_span: { clause_id: "k2", start_char: START, end_char: END },
    doc_number: "52/2014/QH13",
    effective_date: "2015-01-01",
    effective_status: "in_force",
    expiry_date: null,
    pdf_url: "https://s.test/a.pdf#page=4",
    text: TEXT,
    title_vi: "Luật Hôn nhân và gia đình",
    ...extra,
  } as ArticleResponse;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function viewer(c: Citation) {
  return (
    <SourceViewer citation={c} variant="column" headingId="source-heading" />
  );
}

beforeEach(() => {
  apiFetch.mockReset();
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("source viewer", () => {
  it("shows the citation heading and an aria-busy skeleton while loading", () => {
    apiFetch.mockReturnValue(new Promise(() => {}));
    const { container } = render(viewer(citation("c1")));
    expect(
      screen.getByRole("heading", { name: "Hiển thị c1" }),
    ).toBeInTheDocument();
    expect(container.querySelector('[aria-busy="true"]')).not.toBeNull();
    expect(screen.getByText(SOURCE_VIEWER.loading)).toBeInTheDocument();
  });

  it("requests the article with the clause and renders the ordered content", async () => {
    apiFetch.mockResolvedValue(article());
    render(viewer(citation("c1")));
    await screen.findByRole("region", { name: SOURCE_VIEWER.viewport });
    expect(apiFetch.mock.calls[0][0]).toBe(
      `/v1/articles/c1?clause=${encodeURIComponent("khoản 2")}`,
    );
    expect(
      screen.getByRole("heading", { name: "Điều 81. Tiêu đề" }),
    ).toBeInTheDocument();
    expect(screen.getByText(SOURCE_VIEWER.overline)).toBeInTheDocument();
    expect(
      screen.getByText("Số hiệu 52/2014/QH13 · Hiệu lực từ 01/01/2015"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(SOURCE_VIEWER.effective.inForce),
    ).toBeInTheDocument();

    const region = screen.getByRole("region", { name: SOURCE_VIEWER.viewport });
    expect(region).toHaveAttribute("tabindex", "0");
    const marks = region.querySelectorAll(".bg-highlight");
    expect(marks).toHaveLength(1);
    expect(marks[0]).toHaveTextContent(SOURCE_VIEWER.leadIn);
    expect(marks[0]).toHaveTextContent("2. Khoản hai nội dung.");
    const link = screen.getByRole("link", { name: SOURCE_VIEWER.pdfAction });
    expect(link).toHaveAttribute("href", "https://s.test/a.pdf#page=4");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(link).toHaveAttribute("target", "_blank");
  });

  it("falls back to the citation display when the title is empty", async () => {
    apiFetch.mockResolvedValue(article({ article_title: "" }));
    render(viewer(citation("c1")));
    await screen.findByRole("region");
    expect(
      screen.getByRole("heading", { name: "Hiển thị c1" }),
    ).toBeInTheDocument();
  });

  it("renders full text without highlight for a null span or null clause", async () => {
    apiFetch.mockResolvedValue(article({ clause_span: null }));
    const { container, rerender } = render(viewer(citation("c1")));
    await screen.findByRole("region");
    expect(container.querySelector(".bg-highlight")).toBeNull();
    expect(screen.getByRole("region")).toHaveTextContent(TEXT);

    apiFetch.mockResolvedValue(article());
    rerender(viewer(citation("c2", { clause: null })));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledTimes(2));
    await screen.findByRole("region");
    expect(container.querySelector(".bg-highlight")).toBeNull();
    expect(console.error).not.toHaveBeenCalled();
  });

  it("never highlights a merged chunk", async () => {
    apiFetch.mockResolvedValue(article({ article_ids: ["a", "b"] }));
    const { container } = render(viewer(citation("c1")));
    await screen.findByRole("region");
    expect(container.querySelector(".bg-highlight")).toBeNull();
  });

  it("logs a contract error and skips the highlight on a clause mismatch", async () => {
    apiFetch.mockResolvedValue(
      article({
        clause_span: { clause_id: "k3", start_char: START, end_char: END },
      }),
    );
    const { container } = render(viewer(citation("c1")));
    await screen.findByRole("region");
    expect(container.querySelector(".bg-highlight")).toBeNull();
    expect(console.error).toHaveBeenCalled();
  });

  it("shows a neutral expired badge and keeps the PDF action", async () => {
    apiFetch.mockResolvedValue(
      article({ effective_status: "replaced_repealed" }),
    );
    render(viewer(citation("c1")));
    await screen.findByRole("region");
    const badge = screen.getByText(SOURCE_VIEWER.effective.expired);
    expect(badge.className).toContain("text-muted-foreground");
    expect(badge.className).not.toMatch(/refuse|destructive/);
    expect(
      screen.getByRole("link", { name: SOURCE_VIEWER.pdfAction }),
    ).toBeInTheDocument();
  });

  it("shows the deleted state on 404 without a PDF action", async () => {
    apiFetch.mockRejectedValue(
      new ApiEnvelopeError(404, "article_not_found", "x", false),
    );
    render(viewer(citation("c1")));
    expect(await screen.findByText(SOURCE_VIEWER.deleted)).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("shows an error with a retry that refetches", async () => {
    apiFetch.mockRejectedValueOnce(new ApiNetworkError());
    apiFetch.mockResolvedValueOnce(article());
    const user = userEvent.setup();
    render(viewer(citation("c1")));
    expect(await screen.findByText(SOURCE_VIEWER.error)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: SOURCE_VIEWER.retry }));
    await screen.findByRole("region");
    expect(apiFetch).toHaveBeenCalledTimes(2);
  });

  it("renders only the latest selection when clicks race", async () => {
    const first = deferred<ArticleResponse>();
    const second = deferred<ArticleResponse>();
    apiFetch
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise);
    const { rerender } = render(viewer(citation("A")));
    rerender(viewer(citation("B")));
    second.resolve(article({ article_title: "Bài B" }));
    await screen.findByRole("heading", { name: "Bài B" });
    first.resolve(article({ article_title: "Bài A" }));
    await Promise.resolve();
    await Promise.resolve();
    expect(screen.queryByRole("heading", { name: "Bài A" })).toBeNull();
    expect(screen.getByRole("heading", { name: "Bài B" })).toBeInTheDocument();
  });

  it("discards an aborted failure instead of showing an error", async () => {
    const first = deferred<ArticleResponse>();
    apiFetch.mockReturnValueOnce(first.promise);
    apiFetch.mockResolvedValueOnce(article({ article_title: "Bài B" }));
    const { rerender } = render(viewer(citation("A")));
    rerender(viewer(citation("B")));
    await screen.findByRole("heading", { name: "Bài B" });
    first.reject(new ApiNetworkError());
    await Promise.resolve();
    await Promise.resolve();
    expect(screen.queryByText(SOURCE_VIEWER.error)).toBeNull();
  });

  it("renders backend text literally", async () => {
    const payload = '<img src=x onerror="alert(1)">';
    apiFetch.mockResolvedValue(
      article({ text: payload, article_title: payload, clause_span: null }),
    );
    const { container } = render(viewer(citation("c1")));
    await screen.findByRole("region");
    expect(container.querySelectorAll("img")).toHaveLength(0);
    expect(screen.getByRole("region")).toHaveTextContent(payload);
  });

  it("shows a neutral badge for a not-yet-in-force document", async () => {
    apiFetch.mockResolvedValue(
      article({ effective_status: "not_yet_in_force" }),
    );
    render(viewer(citation("c1")));
    await screen.findByRole("region");
    const badge = screen.getByText(SOURCE_VIEWER.effective.notYet);
    expect(badge.className).toContain("text-muted-foreground");
    expect(badge.className).not.toMatch(/refuse|destructive|text-ok/);
  });

  it("never paints the previous article under a new selection", async () => {
    apiFetch.mockResolvedValueOnce(article({ text: `${TEXT} VĂN BẢN CŨ` }));
    const second = deferred<ArticleResponse>();
    apiFetch.mockReturnValueOnce(second.promise);
    const { rerender } = render(viewer(citation("A")));
    await screen.findByText("VĂN BẢN CŨ", { exact: false });
    rerender(viewer(citation("B", { clause: "khoản 3" })));
    expect(screen.queryByText("VĂN BẢN CŨ", { exact: false })).toBeNull();
    expect(console.error).not.toHaveBeenCalled();
  });

  it("useArticle returns loading, never the old article, on the render after a reselection", async () => {
    apiFetch.mockResolvedValueOnce(article({ text: `${TEXT} VĂN BẢN CŨ` }));
    apiFetch.mockReturnValueOnce(new Promise(() => {}));
    const seen: { citation: string; status: string; text?: string }[] = [];
    const { rerender } = renderHook(
      ({ c }: { c: Citation }) => {
        const result = useArticle(c);
        seen.push({
          citation: c.chunk_id,
          status: result.state.status,
          text:
            result.state.status === "ready"
              ? result.state.article.text
              : undefined,
        });
        return result;
      },
      { initialProps: { c: citation("A") } },
    );
    await waitFor(() =>
      expect(seen.some((row) => row.status === "ready")).toBe(true),
    );
    rerender({ c: citation("B") });
    const afterB = seen.filter((row) => row.citation === "B");
    expect(afterB.length).toBeGreaterThan(0);
    expect(afterB.every((row) => row.status === "loading")).toBe(true);
  });
});

describe("PDF action clicks", () => {
  async function ready() {
    apiFetch.mockResolvedValue(article());
    render(viewer(citation("c1")));
    return screen.findByRole("link", { name: SOURCE_VIEWER.pdfAction });
  }

  it("leaves modified clicks to the browser", async () => {
    const link = await ready();
    const open = vi.spyOn(window, "open");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    expect(fireEvent.click(link, { ctrlKey: true })).toBe(true);
    expect(fireEvent.click(link, { metaKey: true })).toBe(true);
    expect(fireEvent.click(link, { button: 1 })).toBe(true);
    expect(open).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("opens a tab synchronously and probes on a plain click", async () => {
    const link = await ready();
    const win = { opener: "x", location: { href: "" }, close: vi.fn() };
    const open = vi
      .spyOn(window, "open")
      .mockReturnValue(win as unknown as Window);
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 206 });
    vi.stubGlobal("fetch", fetchMock);
    expect(fireEvent.click(link)).toBe(false);
    expect(open).toHaveBeenCalledWith("about:blank");
    await waitFor(() =>
      expect(win.location.href).toBe("https://s.test/a.pdf#page=4"),
    );
    expect(fetchMock.mock.calls[0][0]).toBe("https://s.test/a.pdf");
  });

  it("closes the tab and shows the error when both probes are denied", async () => {
    const link = await ready();
    const win = { opener: "x", location: { href: "" }, close: vi.fn() };
    vi.spyOn(window, "open").mockReturnValue(win as unknown as Window);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, status: 403 }),
    );
    apiFetch.mockResolvedValueOnce(
      article({ pdf_url: "https://s.test/b.pdf#page=4" }),
    );
    fireEvent.click(link);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      SOURCE_VIEWER.error,
    );
    expect(win.close).toHaveBeenCalled();
    // initial load + exactly one refetch
    expect(apiFetch).toHaveBeenCalledTimes(2);
  });

  it("ignores a second plain click while a probe is pending", async () => {
    const link = await ready();
    const win = { opener: "x", location: { href: "" }, close: vi.fn() };
    const open = vi
      .spyOn(window, "open")
      .mockReturnValue(win as unknown as Window);
    const probe = deferred<{ ok: boolean; status: number }>();
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(probe.promise));
    expect(fireEvent.click(link)).toBe(false);
    expect(fireEvent.click(link)).toBe(false);
    expect(open).toHaveBeenCalledTimes(1);
    probe.resolve({ ok: true, status: 206 });
    await waitFor(() =>
      expect(win.location.href).toBe("https://s.test/a.pdf#page=4"),
    );
    fireEvent.click(link);
    expect(open).toHaveBeenCalledTimes(2);
  });

  it("points the link at the fresh url when popups are blocked", async () => {
    const link = await ready();
    vi.spyOn(window, "open").mockReturnValue(null);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 403 })
      .mockResolvedValueOnce({ ok: true, status: 206 });
    vi.stubGlobal("fetch", fetchMock);
    apiFetch.mockResolvedValueOnce(
      article({ pdf_url: "https://s.test/b.pdf#page=4" }),
    );
    fireEvent.click(link);
    await waitFor(() =>
      expect(link).toHaveAttribute("href", "https://s.test/b.pdf#page=4"),
    );
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("source column and dialog", () => {
  it("renders a labelled aside with a close button and closes on Escape", async () => {
    apiFetch.mockReturnValue(new Promise(() => {}));
    const onClose = vi.fn();
    render(<SourceColumn citation={citation("c1")} onClose={onClose} />);
    const aside = screen.getByRole("complementary", {
      name: SOURCE_VIEWER.regionLabel,
    });
    await userEvent.click(
      within(aside).getByRole("button", { name: SOURCE_VIEWER.close }),
    );
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(aside, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  function Harness() {
    const [open, setOpen] = useState(false);
    return (
      <>
        <button type="button" onClick={() => setOpen(true)}>
          chip
        </button>
        <SourceDialog
          citation={citation("c1")}
          open={open}
          onClose={() => setOpen(false)}
        />
      </>
    );
  }

  it("opens as a labelled modal dialog, focuses the heading and closes on Esc/close", async () => {
    apiFetch.mockResolvedValue(article());
    const user = userEvent.setup();
    const { container } = render(<Harness />);
    const dialog = container.querySelector("dialog") as HTMLDialogElement;
    expect(dialog).not.toHaveAttribute("open");
    await user.click(screen.getByRole("button", { name: "chip" }));
    expect(dialog).toHaveAttribute("open");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    const heading = await screen.findByRole("heading", {
      name: "Điều 81. Tiêu đề",
    });
    expect(dialog.getAttribute("aria-labelledby")).toBe(heading.id);
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(within(dialog).queryByText(SOURCE_VIEWER.overline)).toBeNull();

    await user.click(
      within(dialog).getByRole("button", { name: SOURCE_VIEWER.close }),
    );
    expect(dialog).not.toHaveAttribute("open");
  });

  it("does not treat keyboard clicks on inner controls as a scrim click", async () => {
    apiFetch.mockRejectedValue(new ApiNetworkError());
    const onClose = vi.fn();
    render(<SourceDialog citation={citation("c1")} open onClose={onClose} />);
    const retry = await screen.findByRole("button", {
      name: SOURCE_VIEWER.retry,
    });
    fireEvent.click(retry, { clientX: 0, clientY: 0 });
    expect(onClose).not.toHaveBeenCalled();
  });
});
