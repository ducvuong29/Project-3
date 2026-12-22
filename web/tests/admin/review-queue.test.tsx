// @vitest-environment jsdom
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ReviewQueue } from "@/components/admin/review-queue";
import { ApiNetworkError } from "@/lib/api";
import type { CrawlCandidateSummary } from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

const { apiFetch, push, replace, search } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  push: vi.fn(),
  replace: vi.fn(),
  search: { value: "" },
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});
vi.mock("next/navigation", () => ({
  usePathname: () => "/admin/review",
  useRouter: () => ({ push, replace }),
  useSearchParams: () => new URLSearchParams(search.value),
}));

const ID_1 = "10000000-0000-4000-8000-000000000001";
const ID_2 = "10000000-0000-4000-8000-000000000002";

function candidate(id: string, lawId: string, title: string): CrawlCandidateSummary {
  return {
    candidate_id: id,
    portal_id: `p-${lawId}`,
    law_id: lawId,
    title,
    doc_type_name: "Luật",
    agency_name: "Quốc hội",
    issue_date: "2024-06-01",
    effective_date: "2025-01-01",
    expiry_date: null,
    eff_status: "Còn hiệu lực",
    suggested_domain: "lao_dong",
    status: "pending",
    already_in_corpus: lawId === "02/2024/QH15",
    n_articles: 10,
    created_at: "2026-12-01T00:00:00Z",
  } as CrawlCandidateSummary;
}

const ITEMS = [
  candidate(ID_1, "01/2024/QH15", "Luật Một"),
  candidate(ID_2, "02/2024/QH15", "Luật Hai"),
];

let batchResults: unknown = { results: [] };
let listFails = false;
let listItems: CrawlCandidateSummary[] = ITEMS;
let listTotal = 2;

beforeEach(() => {
  apiFetch.mockReset();
  push.mockReset();
  replace.mockReset();
  search.value = "";
  listFails = false;
  listItems = ITEMS;
  listTotal = 2;
  batchResults = { results: [] };
  apiFetch.mockImplementation(async (path: string) => {
    if (path.startsWith("/v1/admin/crawl-candidates/approve")) return batchResults;
    if (path.startsWith("/v1/admin/crawl-candidates/reject")) return batchResults;
    if (path.startsWith("/v1/admin/crawl-candidates/facets"))
      return {
        status: [],
        suggested_domain: [{ value: "lao_dong", count: 2 }],
        doc_type_name: [{ value: "Luật", count: 2 }],
        agency_name: [],
      };
    if (path.startsWith("/v1/domains"))
      return { domains: [{ value: "lao_dong", label: "Lao động" }], corpus_as_of: null };
    if (path.startsWith("/v1/admin/crawl-candidates?")) {
      if (listFails) throw new ApiNetworkError();
      return { items: listItems, total: listTotal, limit: 25, offset: 0 };
    }
    throw new Error(`unexpected ${path}`);
  });
});

const posts = () =>
  apiFetch.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST");

describe("ReviewQueue", () => {
  it("lists candidates with the 'Đã có' badge and domain label", async () => {
    render(<ReviewQueue />);
    expect(await screen.findByText("Luật Một")).toBeInTheDocument();
    expect(screen.getAllByText(ADMIN_REVIEW.inCorpus)).toHaveLength(1);
    expect(screen.getAllByText("Lao động").length).toBeGreaterThan(0);
    const firstList = apiFetch.mock.calls.find(([p]) =>
      String(p).startsWith("/v1/admin/crawl-candidates?"),
    );
    expect(String(firstList?.[0])).toContain("status=pending");
  });

  it("requests the page from the URL query string", async () => {
    search.value = "status=all&domain=lao_dong&page=2";
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    const path = String(
      apiFetch.mock.calls.find(([p]) => String(p).startsWith("/v1/admin/crawl-candidates?"))?.[0],
    );
    expect(path).toContain("status=all");
    expect(path).toContain("domain=lao_dong");
    expect(path).toContain("offset=25");
  });

  it("pushes a filter change to the URL and resets the page", async () => {
    search.value = "page=2";
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    await userEvent.selectOptions(
      screen.getByLabelText(ADMIN_REVIEW.filterDomain),
      "lao_dong",
    );
    expect(push).toHaveBeenLastCalledWith("/admin/review?domain=lao_dong");
  });

  it("debounces typing into a replace of the URL", async () => {
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    await userEvent.type(screen.getByLabelText(ADMIN_REVIEW.searchLabel), "lao");
    expect(replace).not.toHaveBeenCalled();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/admin/review?q=lao"));
    expect(replace).toHaveBeenCalledTimes(1);
  });

  it("shows an error state and retries", async () => {
    listFails = true;
    render(<ReviewQueue />);
    expect(await screen.findByText(ADMIN_REVIEW.loadError)).toBeInTheDocument();
    listFails = false;
    await userEvent.click(screen.getByRole("button", { name: ADMIN_REVIEW.retry }));
    expect(await screen.findByText("Luật Một")).toBeInTheDocument();
  });

  it("approves the selection after confirmation and shows per-item failures", async () => {
    batchResults = {
      results: [
        { candidate_id: ID_1, ok: true, doc_id: "d", job_id: "j" },
        { candidate_id: ID_2, ok: false, error_code: "document_exists" },
      ],
    };
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    await userEvent.click(screen.getByRole("checkbox", { name: ADMIN_REVIEW.selectAll }));
    expect(screen.getByText(ADMIN_REVIEW.bulk.selected(2))).toBeInTheDocument();

    await userEvent.selectOptions(
      screen.getByLabelText(ADMIN_REVIEW.bulk.domainLabel),
      "lao_dong",
    );
    await userEvent.click(screen.getByRole("button", { name: ADMIN_REVIEW.bulk.approve }));
    expect(posts()).toHaveLength(0);

    const dialog = await screen.findByRole("alertdialog");
    await userEvent.click(
      within(dialog).getByRole("button", { name: ADMIN_REVIEW.bulk.approve }),
    );

    const region = await screen.findByRole("status", { name: ADMIN_REVIEW.result.region });
    expect(within(region).getByText(ADMIN_REVIEW.result.approved(1))).toBeInTheDocument();
    expect(within(region).getByText(ADMIN_REVIEW.itemErrors.document_exists, { exact: false })).toBeInTheDocument();

    const [path, init] = posts()[0];
    expect(path).toBe("/v1/admin/crawl-candidates/approve");
    expect(JSON.parse((init as RequestInit).body as string)).toEqual({
      candidate_ids: [ID_1, ID_2],
      domain: "lao_dong",
      replace: false,
    });
    // List and facets were refreshed; only the failed item stays selected.
    await waitFor(() =>
      expect(
        apiFetch.mock.calls.filter(([p]) => String(p).startsWith("/v1/admin/crawl-candidates?")),
      ).toHaveLength(2),
    );
    expect(screen.getByText(ADMIN_REVIEW.bulk.selected(1))).toBeInTheDocument();
  });

  it("rejects with a reason", async () => {
    batchResults = { results: [{ candidate_id: ID_1, ok: true }] };
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    await userEvent.click(screen.getByRole("checkbox", { name: ADMIN_REVIEW.selectRow("01/2024/QH15") }));
    await userEvent.type(screen.getByLabelText(ADMIN_REVIEW.bulk.reasonLabel), "Trùng lặp");
    await userEvent.click(screen.getByRole("button", { name: ADMIN_REVIEW.bulk.reject }));
    const dialog = await screen.findByRole("alertdialog");
    await userEvent.click(within(dialog).getByRole("button", { name: ADMIN_REVIEW.bulk.reject }));
    await screen.findByText(ADMIN_REVIEW.result.rejected(1));
    expect(JSON.parse((posts()[0][1] as RequestInit).body as string)).toEqual({
      candidate_ids: [ID_1],
      reason: "Trùng lặp",
    });
  });

  it("reports a failed request without clearing the selection", async () => {
    apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
      if (init?.method === "POST") throw new ApiNetworkError();
      if (path.startsWith("/v1/admin/crawl-candidates?"))
        return { items: ITEMS, total: 2, limit: 25, offset: 0 };
      return { domains: [], status: [], suggested_domain: [], doc_type_name: [], agency_name: [] };
    });
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    await userEvent.click(screen.getByRole("checkbox", { name: ADMIN_REVIEW.selectAll }));
    await userEvent.click(screen.getByRole("button", { name: ADMIN_REVIEW.bulk.approve }));
    const dialog = await screen.findByRole("alertdialog");
    await userEvent.click(within(dialog).getByRole("button", { name: ADMIN_REVIEW.bulk.approve }));
    expect(await screen.findByText(ADMIN_REVIEW.bulk.requestFailed)).toBeInTheDocument();
    expect(screen.getByText(ADMIN_REVIEW.bulk.selected(2))).toBeInTheDocument();
  });

  it("opens the side panel with preview and a safe external link", async () => {
    apiFetch.mockImplementation(async (path: string) => {
      if (path === `/v1/admin/crawl-candidates/${ID_1}`)
        return {
          ...ITEMS[0],
          portal_fields: [],
          preview_available: true,
          preview_lines: ["Điều 1. Phạm vi điều chỉnh"],
          preview_total_lines: 40,
          relations: { outgoing: [], incoming: [{ code: "3", count: 1, items: [{ name: "Luật Cũ" }] }] },
          source_url: "https://phapluat.gov.vn/legal-documents/p-1",
          created_at: "2026-12-01T00:00:00Z",
        };
      if (path.startsWith("/v1/admin/crawl-candidates?"))
        return { items: ITEMS, total: 2, limit: 25, offset: 0 };
      return { domains: [], status: [], suggested_domain: [], doc_type_name: [], agency_name: [] };
    });
    render(<ReviewQueue />);
    await userEvent.click(await screen.findByRole("button", { name: /Luật Một/ }));
    expect(await screen.findByText("Điều 1. Phạm vi điều chỉnh")).toBeInTheDocument();
    expect(screen.getByText(ADMIN_REVIEW.panel.previewMore(1, 40))).toBeInTheDocument();
    expect(screen.getByText("Luật Cũ")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: ADMIN_REVIEW.panel.source });
    expect(link).toHaveAttribute("href", "https://phapluat.gov.vn/legal-documents/p-1");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(link).toHaveAttribute("target", "_blank");
  });

  it("offers the replace checkbox only for in-corpus candidates and sends replace: true", async () => {
    batchResults = { results: [{ candidate_id: ID_2, ok: true }] };
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");

    await userEvent.click(screen.getByRole("checkbox", { name: ADMIN_REVIEW.selectRow("01/2024/QH15") }));
    await userEvent.click(screen.getByRole("button", { name: ADMIN_REVIEW.bulk.approve }));
    let dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).queryByRole("checkbox")).toBeNull();
    await userEvent.click(within(dialog).getByRole("button", { name: ADMIN_REVIEW.bulk.cancel }));

    await userEvent.click(screen.getByRole("checkbox", { name: ADMIN_REVIEW.selectRow("02/2024/QH15") }));
    await userEvent.click(screen.getByRole("button", { name: ADMIN_REVIEW.bulk.approve }));
    dialog = await screen.findByRole("alertdialog");
    const box = within(dialog).getByRole("checkbox", { name: ADMIN_REVIEW.bulk.replaceLabel });
    expect(box).not.toBeChecked();
    expect(within(dialog).getByText(ADMIN_REVIEW.bulk.replaceHelp)).toBeInTheDocument();
    await userEvent.click(box);
    await userEvent.click(within(dialog).getByRole("button", { name: ADMIN_REVIEW.bulk.approve }));
    await screen.findByRole("status", { name: ADMIN_REVIEW.result.region });
    expect(JSON.parse((posts()[0][1] as RequestInit).body as string)).toMatchObject({
      candidate_ids: expect.arrayContaining([ID_2]),
      replace: true,
    });
  });

  it("shows the failure code of a failed candidate", async () => {
    listItems = [
      { ...candidate(ID_1, "01/2024/QH15", "Luật Một"), status: "failed", failure_code: "parse_error" } as CrawlCandidateSummary,
    ];
    listTotal = 1;
    render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    expect(screen.getByText(ADMIN_REVIEW.failureCode("parse_error"))).toBeInTheDocument();
  });

  it("lets a failed candidate be approved again from the panel but not rejected", async () => {
    const failed = { ...candidate(ID_1, "01/2024/QH15", "Luật Một"), status: "failed", failure_code: "parse_error" } as CrawlCandidateSummary;
    listItems = [failed];
    listTotal = 1;
    const base = apiFetch.getMockImplementation()!;
    apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
      if (path === `/v1/admin/crawl-candidates/${ID_1}`)
        return {
          ...failed,
          portal_fields: [],
          preview_available: false,
          preview_lines: [],
          preview_total_lines: 0,
          relations: { outgoing: [], incoming: [] },
          source_url: "https://phapluat.gov.vn/legal-documents/p-1",
        };
      return base(path, init);
    });
    render(<ReviewQueue />);
    await userEvent.click(await screen.findByRole("button", { name: /Luật Một/ }));
    const panel = await screen.findByRole("dialog");
    expect(await within(panel).findByRole("button", { name: ADMIN_REVIEW.bulk.approve })).toBeEnabled();
    expect(within(panel).getByText(ADMIN_REVIEW.failureCode("parse_error"))).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: ADMIN_REVIEW.bulk.reject })).toBeNull();
  });

  it("moves to the last valid page when the total shrinks below the current page", async () => {
    search.value = "page=3";
    listItems = [];
    listTotal = 30;
    render(<ReviewQueue />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/admin/review?page=2"));
  });

  it("clears the selection when the filters change in the URL (Back/Forward)", async () => {
    const { rerender } = render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    await userEvent.click(screen.getByRole("checkbox", { name: ADMIN_REVIEW.selectAll }));
    expect(screen.getByText(ADMIN_REVIEW.bulk.selected(2))).toBeInTheDocument();
    search.value = "status=all";
    rerender(<ReviewQueue />);
    await waitFor(() =>
      expect(screen.queryByText(ADMIN_REVIEW.bulk.selected(2))).toBeNull(),
    );
  });

  it("aborts in-flight list requests on filter change and unmount", async () => {
    const signals: AbortSignal[] = [];
    const base = apiFetch.getMockImplementation()!;
    apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
      if (String(path).startsWith("/v1/admin/crawl-candidates?") && init?.signal)
        signals.push(init.signal);
      return base(path, init);
    });
    const { rerender, unmount } = render(<ReviewQueue />);
    await screen.findByText("Luật Một");
    expect(signals).toHaveLength(1);
    search.value = "status=all";
    rerender(<ReviewQueue />);
    await waitFor(() => expect(signals).toHaveLength(2));
    expect(signals[0].aborted).toBe(true);
    expect(signals[1].aborted).toBe(false);
    unmount();
    expect(signals[1].aborted).toBe(true);
  });
});
