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
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DocumentsTable } from "@/components/admin/documents-table";
import {
  deleteBlockedReason,
  domainLabel,
  domainLabelMap,
  effectiveBadge,
  formatDateICT,
  processingBadge,
  processingJobHref,
  searchCheckBadge,
} from "@/lib/admin/documents";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import type { DocumentSummary, DomainsResponse } from "@/lib/api-types";
import { markLandingFocus } from "@/lib/auth/focus";
import { ADMIN_DOCUMENTS } from "@/lib/strings";

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
const { toastSuccess } = vi.hoisted(() => ({ toastSuccess: vi.fn() }));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch };
});

vi.mock("sonner", () => ({ toast: { success: toastSuccess } }));

const READY_DOC: DocumentSummary = {
  doc_id: "10000000-0000-4000-8000-000000000001",
  law_id: "45/2019/QH14",
  title_vi: "Bộ luật Lao động",
  domain: "lao_dong",
  effective_date: "2020-01-01",
  expiry_date: null,
  effective_status: "in_force",
  status: "ready",
  uploaded_by: "admin@example.test",
  uploaded_at: "2026-10-27T18:30:00Z",
  pages_unindexed: 2,
  latest_job_id: null,
  latest_job_status: null,
  search_check: {
    summary_hits: 2,
    summary_total: 2,
    status: "stable",
    checked_at: "2026-10-27T19:00:00Z",
  },
};

const PROCESSING_DOC: DocumentSummary = {
  ...READY_DOC,
  doc_id: "10000000-0000-4000-8000-000000000002",
  law_id: "22/2026/QH15",
  title_vi: "Luật Trọng tài",
  domain: "trong_tai",
  effective_date: "2026-12-01",
  effective_status: "not_yet_in_force",
  status: "processing",
  uploaded_by: null,
  pages_unindexed: 0,
  latest_job_id: "20000000-0000-4000-8000-000000000009",
  latest_job_status: "running",
  search_check: null,
};

const PROCESSING_NO_JOB: DocumentSummary = {
  ...PROCESSING_DOC,
  doc_id: "10000000-0000-4000-8000-000000000004",
  latest_job_id: null,
  latest_job_status: null,
};

const QUEUED_DOC: DocumentSummary = {
  ...PROCESSING_DOC,
  doc_id: "10000000-0000-4000-8000-000000000005",
  title_vi: "Luật Đất đai",
  latest_job_status: "queued",
};

const FAILED_DOC: DocumentSummary = {
  ...PROCESSING_DOC,
  doc_id: "10000000-0000-4000-8000-000000000006",
  title_vi: "Luật Nhà ở",
  latest_job_status: "failed",
};

const REPLACED_DOC: DocumentSummary = {
  ...READY_DOC,
  doc_id: "10000000-0000-4000-8000-000000000003",
  law_id: "100/2015/QH13",
  title_vi: "Bộ luật Hình sự",
  domain: "hinh_su",
  effective_date: "2018-01-01",
  expiry_date: "2025-01-01",
  effective_status: "replaced_repealed",
  status: "replaced",
  uploaded_by: "editor@example.test",
  pages_unindexed: 0,
  search_check: {
    summary_hits: 0,
    summary_total: 2,
    status: "warn",
    checked_at: "2026-10-27T19:00:00Z",
  },
};

const DOMAINS: DomainsResponse = {
  domains: [
    { value: "lao_dong", label: "Lao động" },
    { value: "hinh_su", label: "Hình sự" },
  ],
  corpus_as_of: "2026-10-01",
};

type ServeOptions = {
  documents?: DocumentSummary[];
  domains?: DomainsResponse | Error;
  onDelete?: (path: string, init?: RequestInit) => Promise<unknown>;
};

function serve({
  documents = [READY_DOC],
  domains = DOMAINS,
  onDelete,
}: ServeOptions = {}) {
  apiFetch.mockImplementation((path: string, init?: RequestInit) => {
    if (path === "/v1/documents") return Promise.resolve({ documents });
    if (path === "/v1/domains") {
      return domains instanceof Error
        ? Promise.reject(domains)
        : Promise.resolve(domains);
    }
    if (path.startsWith("/v1/documents/") && init?.method === "DELETE") {
      return onDelete ? onDelete(path, init) : Promise.resolve(undefined);
    }
    return Promise.reject(new Error(`unexpected API call ${path}`));
  });
}

const deleteCalls = () =>
  apiFetch.mock.calls.filter(
    ([, init]) => (init as RequestInit | undefined)?.method === "DELETE",
  );

const rowMenuTrigger = (scope: HTMLElement, title: string) =>
  within(scope).getByRole("button", {
    name: ADMIN_DOCUMENTS.rowActions(title),
  });

// Opens the row overflow menu and returns its delete item.
async function openRowMenu(
  user: ReturnType<typeof userEvent.setup>,
  scope: HTMLElement,
  title: string,
) {
  const trigger = rowMenuTrigger(scope, title);
  await user.click(trigger);
  const item = await screen.findByRole("menuitem", {
    name: ADMIN_DOCUMENTS.menuDelete,
  });
  return { trigger, item };
}

async function openDeleteDialog(title: string) {
  const user = userEvent.setup();
  const table = await screen.findByRole("table");
  const { trigger, item } = await openRowMenu(user, table, title);
  await user.click(item);
  const dialog = await screen.findByRole("alertdialog");
  return { user, dialog, trigger };
}

beforeEach(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  apiFetch.mockReset();
  toastSuccess.mockReset();
  window.sessionStorage.clear();
});

describe("document helpers", () => {
  it.each([
    ["in_force", ADMIN_DOCUMENTS.effective.inForce, "known"],
    ["replaced_repealed", ADMIN_DOCUMENTS.effective.expired, "expired"],
    ["not_yet_in_force", ADMIN_DOCUMENTS.effective.notYet, "not-yet"],
  ] as const)("maps effective status %s", (status, label, tone) => {
    expect(effectiveBadge(status)).toEqual({ label, tone });
  });

  it("maps the latest job state before the document status", () => {
    expect(processingBadge("processing", null)).toEqual({
      label: ADMIN_DOCUMENTS.processing,
      tone: "processing",
    });
    expect(processingBadge("ready", null)).toEqual({
      label: ADMIN_DOCUMENTS.ready,
      tone: "ready",
    });
    expect(processingBadge("processing", "queued")).toEqual({
      label: ADMIN_DOCUMENTS.processingQueued,
      tone: "processing",
    });
    expect(processingBadge("processing", "running")).toEqual({
      label: ADMIN_DOCUMENTS.processing,
      tone: "processing",
    });
    expect(processingBadge("processing", "failed")).toEqual({
      label: ADMIN_DOCUMENTS.processingFailed,
      tone: "failed",
    });
    expect(processingBadge("replaced", null)).toBeNull();
    expect(processingBadge("unknown", null)).toBeNull();
  });

  it("maps stable and warn search checks, and blanks absent ones", () => {
    expect(
      searchCheckBadge({
        summary_hits: 2,
        summary_total: 2,
        status: "stable",
        checked_at: "2026-10-27T19:00:00Z",
      }),
    ).toEqual({
      label: ADMIN_DOCUMENTS.searchCheck.stable(2, 2),
      tone: "stable",
    });
    expect(
      searchCheckBadge({
        summary_hits: 0,
        summary_total: 2,
        status: "warn",
        checked_at: "2026-10-27T19:00:00Z",
      }),
    ).toEqual({
      label: ADMIN_DOCUMENTS.searchCheck.warn(0, 2),
      tone: "warn",
    });
    expect(searchCheckBadge(null)).toBeNull();
  });

  it("formats dates as dd/mm/yyyy in Asia/Ho_Chi_Minh", () => {
    expect(formatDateICT("2026-10-01")).toBe("01/10/2026");
    expect(formatDateICT("2026-10-27T16:59:59Z")).toBe("27/10/2026");
    expect(formatDateICT("2026-10-27T18:30:00Z")).toBe("28/10/2026");
    expect(formatDateICT("not-a-date")).toBe("");
  });

  it("maps domain labels and falls back to the raw value", () => {
    const labels = domainLabelMap([
      { value: "lao_dong", label: "Lao động" },
    ]);
    expect(domainLabel(labels, "lao_dong")).toBe("Lao động");
    expect(domainLabel(labels, "khac")).toBe("khac");
    expect(domainLabel(new Map(), "lao_dong")).toBe("lao_dong");
  });

  it("builds the processing job link and blocks delete only for a live job", () => {
    expect(processingJobHref("job-1")).toBe("/admin/upload?job=job-1");
    expect(deleteBlockedReason(PROCESSING_DOC, false)).toBe(
      ADMIN_DOCUMENTS.deleteDisabled,
    );
    expect(deleteBlockedReason(QUEUED_DOC, false)).toBe(
      ADMIN_DOCUMENTS.deleteDisabled,
    );
    expect(deleteBlockedReason(READY_DOC, true)).toBe(
      ADMIN_DOCUMENTS.deleteDisabled,
    );
    // A failed job keeps its document deletable instead of wedging it.
    expect(deleteBlockedReason(FAILED_DOC, false)).toBeNull();
    expect(deleteBlockedReason(READY_DOC, false)).toBeNull();
  });
});

describe("DocumentsTable states", () => {
  it("shows a busy skeleton and the hidden loading text while in flight", () => {
    apiFetch.mockImplementation(() => new Promise(() => {}));
    const { container } = render(<DocumentsTable />);

    expect(container.querySelector('[aria-busy="true"]')).not.toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent(ADMIN_DOCUMENTS.loading);
    expect(screen.getByText(ADMIN_DOCUMENTS.loading)).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 1, name: ADMIN_DOCUMENTS.title }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: ADMIN_DOCUMENTS.uploadAction }),
    ).toHaveAttribute("href", "/admin/upload");
  });

  it("shows the empty state with an upload action", async () => {
    serve({ documents: [] });
    render(<DocumentsTable />);

    expect(await screen.findByText(ADMIN_DOCUMENTS.empty)).toBeInTheDocument();
    const links = screen.getAllByRole("link", {
      name: ADMIN_DOCUMENTS.emptyAction,
    });
    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute("href", "/admin/upload");
    expect(links[1]).toHaveAttribute("href", "/admin/upload");
  });

  it("pins the list error, then retries on demand", async () => {
    let documentCalls = 0;
    apiFetch.mockImplementation((path: string) => {
      if (path === "/v1/documents") {
        documentCalls += 1;
        return documentCalls === 1
          ? Promise.reject(new ApiNetworkError())
          : Promise.resolve({ documents: [READY_DOC] });
      }
      if (path === "/v1/domains") return Promise.resolve(DOMAINS);
      return Promise.reject(new Error(`unexpected API call ${path}`));
    });
    const user = userEvent.setup();
    render(<DocumentsTable />);

    expect(
      await screen.findByText(ADMIN_DOCUMENTS.loadError),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: ADMIN_DOCUMENTS.retry }),
    );

    const table = await screen.findByRole("table");
    expect(within(table).getByText(READY_DOC.title_vi)).toBeInTheDocument();
    expect(documentCalls).toBe(2);
  });

  it("falls back to raw domain values and the plain subline when domains fail", async () => {
    serve({ domains: new ApiNetworkError() });
    render(<DocumentsTable />);

    const table = await screen.findByRole("table");
    expect(within(table).getByText("lao_dong")).toBeInTheDocument();
    expect(
      screen.getByText(ADMIN_DOCUMENTS.subline(null)),
    ).toHaveTextContent("Kho sản phẩm");
  });
});

describe("DocumentsTable content", () => {
  it("renders the caption, scoped headers, hidden actions, row ids and delete names", async () => {
    serve();
    render(<DocumentsTable />);

    const table = await screen.findByRole("table");
    expect(table.querySelector("caption")).toHaveTextContent(
      ADMIN_DOCUMENTS.caption,
    );

    const headers = within(table).getAllByRole("columnheader");
    expect(
      headers.slice(0, 5).map((header) => header.textContent),
    ).toEqual([
      ADMIN_DOCUMENTS.columns.document,
      ADMIN_DOCUMENTS.columns.effectiveStatus,
      ADMIN_DOCUMENTS.columns.processing,
      ADMIN_DOCUMENTS.columns.domain,
      ADMIN_DOCUMENTS.columns.uploader,
    ]);
    expect(headers[5]).toHaveTextContent(ADMIN_DOCUMENTS.columns.actions);
    for (const header of headers) {
      expect(header).toHaveAttribute("scope", "col");
    }

    const readyRow = document.getElementById(
      `doc-${READY_DOC.doc_id}`,
    ) as HTMLElement;
    expect(readyRow).not.toBeNull();
    expect(within(readyRow).getByText("Lao động")).toBeInTheDocument();
    expect(within(readyRow).queryByText("lao_dong")).toBeNull();
    // The title carries the law number on its own, smaller line beneath it.
    expect(within(readyRow).getByText(READY_DOC.law_id)).toBeInTheDocument();
    expect(within(readyRow).getByText(READY_DOC.title_vi)).toHaveAttribute(
      "title",
      READY_DOC.title_vi,
    );
    expect(
      rowMenuTrigger(table, READY_DOC.title_vi),
    ).toBeInTheDocument();

    const regions = screen.getAllByRole("region", {
      name: ADMIN_DOCUMENTS.regionLabel,
    });
    expect(regions.length).toBe(2);
    expect(regions[0]).toHaveAttribute("tabindex", "0");
  });

  it("renders effective, processing and search-check badges from server data", async () => {
    serve({ documents: [READY_DOC, PROCESSING_DOC, REPLACED_DOC] });
    render(<DocumentsTable />);

    const table = await screen.findByRole("table");
    expect(
      screen.getByText(ADMIN_DOCUMENTS.subline("01/10/2026")),
    ).toBeInTheDocument();

    for (const label of [
      ADMIN_DOCUMENTS.effective.inForce,
      ADMIN_DOCUMENTS.effective.expired,
      ADMIN_DOCUMENTS.effective.notYet,
    ]) {
      expect(within(table).getByText(label)).toBeInTheDocument();
    }

    const processingLink = within(table).getByRole("link", {
      name: ADMIN_DOCUMENTS.processingLink(PROCESSING_DOC.title_vi, ADMIN_DOCUMENTS.processing),
    });
    expect(processingLink).toHaveAttribute(
      "href",
      `/admin/upload?job=${PROCESSING_DOC.latest_job_id}`,
    );
    expect(within(table).getByText(ADMIN_DOCUMENTS.ready)).toBeInTheDocument();

    const replacedRow = document.getElementById(
      `doc-${REPLACED_DOC.doc_id}`,
    );
    expect(replacedRow).not.toBeNull();
    const replacedCells = within(replacedRow as HTMLElement).getAllByRole(
      "cell",
    );
    // A status with no processing badge shows a dash, not an empty cell.
    expect(replacedCells[2]).toHaveTextContent(
      `${ADMIN_DOCUMENTS.missing}${ADMIN_DOCUMENTS.missingSr}`,
    );

    const replacedMenu = userEvent.setup();
    const { item: replacedDelete } = await openRowMenu(
      replacedMenu,
      replacedRow as HTMLElement,
      REPLACED_DOC.title_vi,
    );
    expect(replacedDelete).not.toHaveAttribute("aria-disabled", "true");

    const processingRow = document.getElementById(
      `doc-${PROCESSING_DOC.doc_id}`,
    );
    expect(processingRow).not.toBeNull();
    expect(
      within(processingRow as HTMLElement).queryByText(/Kiểm tra tìm kiếm:/),
    ).toBeNull();
    expect(
      within(processingRow as HTMLElement).queryByText(
        ADMIN_DOCUMENTS.unindexed(0),
      ),
    ).toBeNull();

    expect(
      within(table).getByText(ADMIN_DOCUMENTS.searchCheck.stable(2, 2)),
    ).toBeInTheDocument();
    expect(
      within(table).getByText(ADMIN_DOCUMENTS.searchCheck.warn(0, 2)),
    ).toBeInTheDocument();
    expect(
      within(table).getByText(ADMIN_DOCUMENTS.unindexed(2)),
    ).toBeInTheDocument();
    expect(
      within(table).getByText(READY_DOC.uploaded_by as string),
    ).toBeInTheDocument();
    expect(within(table).getAllByText("28/10/2026").length).toBeGreaterThan(0);
    expect(
      within(table).queryByText(/Xử lý lỗi/),
    ).toBeNull();
  });

  it("renders a plain processing badge when latest_job_id is null", async () => {
    serve({ documents: [PROCESSING_NO_JOB] });
    render(<DocumentsTable />);

    const table = await screen.findByRole("table");
    expect(
      within(table).getByText(ADMIN_DOCUMENTS.processing),
    ).toBeInTheDocument();
    expect(
      within(table).queryByRole("link", {
        name: ADMIN_DOCUMENTS.processingLink(PROCESSING_NO_JOB.title_vi, ADMIN_DOCUMENTS.processing),
      }),
    ).toBeNull();
  });

  it("shows queued and failed job states and keeps a failed row deletable", async () => {
    serve({ documents: [QUEUED_DOC, FAILED_DOC] });
    render(<DocumentsTable />);

    const table = await screen.findByRole("table");
    expect(
      within(table).getByText(ADMIN_DOCUMENTS.processingQueued),
    ).toBeInTheDocument();
    expect(
      within(table).getByText(ADMIN_DOCUMENTS.processingFailed),
    ).toBeInTheDocument();
    expect(
      within(table).getByRole("link", {
        name: ADMIN_DOCUMENTS.processingLink(QUEUED_DOC.title_vi, ADMIN_DOCUMENTS.processingQueued),
      }),
    ).toHaveAttribute(
      "href",
      `/admin/upload?job=${QUEUED_DOC.latest_job_id}`,
    );

    const queuedRow = document.getElementById(
      `doc-${QUEUED_DOC.doc_id}`,
    ) as HTMLElement;
    const user = userEvent.setup();
    const queuedItem = (
      await openRowMenu(user, queuedRow, QUEUED_DOC.title_vi)
    ).item;
    expect(queuedItem).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByText(ADMIN_DOCUMENTS.deleteDisabled)).toBeInTheDocument();
    await user.keyboard("{Escape}");

    const failedRow = document.getElementById(
      `doc-${FAILED_DOC.doc_id}`,
    ) as HTMLElement;
    const failedItem = (
      await openRowMenu(user, failedRow, FAILED_DOC.title_vi)
    ).item;
    expect(failedItem).not.toHaveAttribute("aria-disabled", "true");
  });

  it("labels the search, counts matches and recovers from no results", async () => {
    serve();
    const user = userEvent.setup();
    render(<DocumentsTable />);
    await screen.findByRole("table");

    expect(
      screen.getByText(ADMIN_DOCUMENTS.searchLabel),
    ).toBeInTheDocument();
    const search = screen.getByRole("searchbox", {
      name: ADMIN_DOCUMENTS.searchLabel,
    });
    await user.type(search, "lao dong");
    expect(screen.getByRole("status")).toHaveTextContent(
      ADMIN_DOCUMENTS.matchCount(1),
    );

    await user.clear(search);
    await user.type(search, "khong co van ban");
    const noResults = await screen.findByRole("status");
    expect(noResults).toHaveTextContent(
      ADMIN_DOCUMENTS.noResults("khong co van ban"),
    );
    expect(screen.queryByRole("table")).toBeNull();

    await user.click(
      within(noResults).getByRole("button", {
        name: ADMIN_DOCUMENTS.clearSearch,
      }),
    );
    expect(search).toHaveValue("");
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(search).toHaveFocus();
  });
});

describe("DocumentsTable filters and menu", () => {
  it("filters client-side by legal effect, processing state and domain, and clears", async () => {
    serve({ documents: [READY_DOC, PROCESSING_DOC, REPLACED_DOC] });
    const user = userEvent.setup();
    render(<DocumentsTable />);
    const table = await screen.findByRole("table");

    await user.selectOptions(
      screen.getByLabelText(ADMIN_DOCUMENTS.filterEffective),
      "in_force",
    );
    expect(within(table).getByText(READY_DOC.title_vi)).toBeInTheDocument();
    expect(within(table).queryByText(PROCESSING_DOC.title_vi)).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent(
      ADMIN_DOCUMENTS.matchCount(1),
    );

    await user.selectOptions(
      screen.getByLabelText(ADMIN_DOCUMENTS.filterProcessing),
      "failed",
    );
    expect(screen.getByText(ADMIN_DOCUMENTS.noResultsFiltered)).toBeInTheDocument();
    await user.click(
      screen.getAllByRole("button", { name: ADMIN_DOCUMENTS.clearFilters })[0],
    );
    expect(screen.getAllByText(PROCESSING_DOC.title_vi).length).toBeGreaterThan(0);

    await user.selectOptions(
      screen.getByLabelText(ADMIN_DOCUMENTS.filterDomain),
      "hinh_su",
    );
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows).toHaveLength(2); // header + one match
    expect(
      within(screen.getByLabelText(ADMIN_DOCUMENTS.filterDomain)).getAllByRole(
        "option",
      ).map((option) => option.textContent),
    ).toEqual([ADMIN_DOCUMENTS.filterAll, "Hình sự", "Lao động", "trong_tai"]);
  });

  it("opens the row menu with the keyboard and returns focus to its trigger", async () => {
    serve();
    const user = userEvent.setup();
    render(<DocumentsTable />);
    const table = await screen.findByRole("table");
    const trigger = rowMenuTrigger(table, READY_DOC.title_vi);

    trigger.focus();
    await user.keyboard("{Enter}");
    expect(
      await screen.findByRole("menuitem", { name: ADMIN_DOCUMENTS.menuDelete }),
    ).toBeInTheDocument();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());
    expect(trigger).toHaveFocus();
  });

  it("offers a progress link in the menu for a live job", async () => {
    serve({ documents: [PROCESSING_DOC] });
    const user = userEvent.setup();
    render(<DocumentsTable />);
    const table = await screen.findByRole("table");
    await user.click(rowMenuTrigger(table, PROCESSING_DOC.title_vi));
    expect(
      await screen.findByRole("menuitem", {
        name: ADMIN_DOCUMENTS.menuViewProgress,
      }),
    ).toHaveAttribute("href", `/admin/upload?job=${PROCESSING_DOC.latest_job_id}`);
  });

  it("shows a dash with screen-reader text for a missing uploader", async () => {
    serve({ documents: [PROCESSING_DOC] });
    render(<DocumentsTable />);
    const row = (await screen.findByRole("table")).querySelector(
      `#doc-${PROCESSING_DOC.doc_id}`,
    ) as HTMLElement;
    expect(within(row).getAllByText(ADMIN_DOCUMENTS.missingSr).length).toBeGreaterThan(0);
  });

  it("keeps the secondary fields behind a disclosure on narrow screens", async () => {
    serve();
    const user = userEvent.setup();
    render(<DocumentsTable />);
    await screen.findByRole("table");
    const toggle = screen.getByRole("button", { name: ADMIN_DOCUMENTS.details });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(
      screen.getByRole("button", { name: ADMIN_DOCUMENTS.hideDetails }),
    ).toHaveAttribute("aria-expanded", "true");
  });
});

describe("DocumentsTable landing focus", () => {
  it("takes the post-login flag and focuses the documents heading", async () => {
    markLandingFocus();
    serve();
    render(<DocumentsTable />);

    const heading = screen.getByRole("heading", {
      level: 1,
      name: ADMIN_DOCUMENTS.title,
    });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(window.sessionStorage.getItem("auth.focusLanding")).toBeNull();
  });
});

describe("DocumentsTable delete", () => {
  it("opens the dialog on Hủy, contains Không thể hoàn tác and cancels with no request", async () => {
    serve();
    render(<DocumentsTable />);

    const { user, dialog, trigger } = await openDeleteDialog(
      READY_DOC.title_vi,
    );
    expect(dialog).toHaveAccessibleName(ADMIN_DOCUMENTS.deleteTitle);
    expect(within(dialog).getByText(READY_DOC.title_vi)).toBeInTheDocument();
    expect(dialog).toHaveTextContent("Không thể hoàn tác");

    const cancel = within(dialog).getByRole("button", {
      name: ADMIN_DOCUMENTS.cancel,
    });
    expect(
      within(dialog).getByRole("button", {
        name: ADMIN_DOCUMENTS.confirmDelete,
      }),
    ).toHaveClass("bg-destructive");
    await waitFor(() => expect(cancel).toHaveFocus());

    await user.click(cancel);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(trigger).toHaveFocus());
    expect(deleteCalls()).toHaveLength(0);
  });

  it("cancels on Escape and returns focus to the row trigger", async () => {
    serve();
    render(<DocumentsTable />);

    const { user, trigger } = await openDeleteDialog(READY_DOC.title_vi);
    await user.keyboard("{Escape}");
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).toBeNull(),
    );
    await waitFor(() => expect(trigger).toHaveFocus());

    expect(deleteCalls()).toHaveLength(0);
  });

  it("sends one DELETE per confirmation, removes the last row and toasts", async () => {
    const calls: string[] = [];
    serve({
      onDelete: async (path) => {
        calls.push(path);
        return undefined;
      },
    });
    render(<DocumentsTable />);

    const { dialog } = await openDeleteDialog(READY_DOC.title_vi);
    const confirm = within(dialog).getByRole("button", {
      name: ADMIN_DOCUMENTS.confirmDelete,
    });
    fireEvent.click(confirm);
    fireEvent.click(confirm);

    await waitFor(() =>
      expect(screen.queryAllByText(READY_DOC.title_vi)).toHaveLength(0),
    );
    expect(screen.getByText(ADMIN_DOCUMENTS.empty)).toBeInTheDocument();
    await waitFor(() =>
      expect(document.getElementById("admin-documents-empty")).toHaveFocus(),
    );
    expect(calls).toEqual([`/v1/documents/${READY_DOC.doc_id}`]);
    expect(deleteCalls()).toHaveLength(1);
    expect(toastSuccess).toHaveBeenCalledWith(ADMIN_DOCUMENTS.deleted);
  });

  it("disables delete in the row menu with a stated reason while a job runs", async () => {
    serve({ documents: [PROCESSING_DOC] });
    render(<DocumentsTable />);

    const table = await screen.findByRole("table");
    const user = userEvent.setup();
    const { item } = await openRowMenu(user, table, PROCESSING_DOC.title_vi);
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByText(ADMIN_DOCUMENTS.deleteDisabled)).toBeInTheDocument();

    await user.click(item);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(deleteCalls()).toHaveLength(0);
  });

  it("releases the local block when the refreshed latest job is failed", async () => {
    const documents = [READY_DOC];
    serve({
      documents,
      onDelete: async () => {
        documents[0] = {
          ...READY_DOC,
          status: "processing",
          latest_job_id: "20000000-0000-4000-8000-000000000009",
          latest_job_status: "failed",
        };
        throw new ApiEnvelopeError(
          409,
          "job_running",
          ADMIN_DOCUMENTS.deleteDisabled,
          false,
        );
      },
    });
    render(<DocumentsTable />);

    const { user, dialog } = await openDeleteDialog(READY_DOC.title_vi);
    await user.click(
      within(dialog).getByRole("button", {
        name: ADMIN_DOCUMENTS.confirmDelete,
      }),
    );

    const table = await screen.findByRole("table");
    const row = document.getElementById(
      `doc-${READY_DOC.doc_id}`,
    ) as HTMLElement;
    expect(await within(row).findByRole("alert")).toHaveTextContent(
      ADMIN_DOCUMENTS.deleteDisabled,
    );
    const user2 = userEvent.setup();
    const { item: button } = await openRowMenu(
      user2,
      table,
      READY_DOC.title_vi,
    );
    expect(button).not.toHaveAttribute("aria-disabled", "true");
    expect(within(row).getByText(ADMIN_DOCUMENTS.processingFailed)).toBeInTheDocument();
  });

  it("keeps the row blocked when the 409 refresh fails", async () => {
    let documentCalls = 0;
    apiFetch.mockImplementation((path: string, init?: RequestInit) => {
      if (path === "/v1/documents") {
        documentCalls += 1;
        return documentCalls === 1
          ? Promise.resolve({ documents: [READY_DOC] })
          : Promise.reject(new ApiNetworkError());
      }
      if (path === "/v1/domains") return Promise.resolve(DOMAINS);
      if (path.startsWith("/v1/documents/") && init?.method === "DELETE") {
        return Promise.reject(
          new ApiEnvelopeError(
            409,
            "job_running",
            ADMIN_DOCUMENTS.deleteDisabled,
            false,
          ),
        );
      }
      return Promise.reject(new Error(`unexpected API call ${path}`));
    });
    render(<DocumentsTable />);

    const { user, dialog } = await openDeleteDialog(READY_DOC.title_vi);
    await user.click(
      within(dialog).getByRole("button", {
        name: ADMIN_DOCUMENTS.confirmDelete,
      }),
    );

    await waitFor(() => expect(documentCalls).toBe(2));
    const table = screen.getByRole("table");
    const row = document.getElementById(
      `doc-${READY_DOC.doc_id}`,
    ) as HTMLElement;
    expect(within(row).getByRole("alert")).toHaveTextContent(
      ADMIN_DOCUMENTS.deleteDisabled,
    );
    const { item: button } = await openRowMenu(
      userEvent.setup(),
      table,
      READY_DOC.title_vi,
    );
    expect(button).toHaveAttribute("aria-disabled", "true");
    await userEvent.keyboard("{Escape}");
    expect(within(table).getByText(READY_DOC.title_vi)).toBeInTheDocument();
    expect(deleteCalls()).toHaveLength(1);
    expect(toastSuccess).not.toHaveBeenCalled();
  });

  it("refreshes, re-disables the row and alerts on 409 job_running", async () => {
    const documents = [READY_DOC];
    serve({
      documents,
      onDelete: async () => {
        documents[0] = {
          ...READY_DOC,
          status: "processing",
          latest_job_id: "20000000-0000-4000-8000-000000000009",
          latest_job_status: "running",
        };
        throw new ApiEnvelopeError(
          409,
          "job_running",
          ADMIN_DOCUMENTS.deleteDisabled,
          false,
        );
      },
    });
    render(<DocumentsTable />);

    const { user, dialog } = await openDeleteDialog(READY_DOC.title_vi);
    await user.click(
      within(dialog).getByRole("button", {
        name: ADMIN_DOCUMENTS.confirmDelete,
      }),
    );

    const table = screen.getByRole("table");
    const row = document.getElementById(
      `doc-${READY_DOC.doc_id}`,
    ) as HTMLElement;
    expect(await within(row).findByRole("alert")).toHaveTextContent(
      ADMIN_DOCUMENTS.deleteDisabled,
    );
    expect(toastSuccess).not.toHaveBeenCalled();

    await waitFor(() =>
      expect(
        within(table).getByRole("link", {
          name: ADMIN_DOCUMENTS.processingLink(READY_DOC.title_vi, ADMIN_DOCUMENTS.processing),
        }),
      ).toBeInTheDocument(),
    );
    const { item: deleteButton } = await openRowMenu(
      userEvent.setup(),
      table,
      READY_DOC.title_vi,
    );
    expect(deleteButton).toHaveAttribute("aria-disabled", "true");
    expect(
      screen.getAllByText(ADMIN_DOCUMENTS.deleteDisabled).length,
    ).toBeGreaterThan(0);
    expect(deleteCalls()).toHaveLength(1);
    expect(
      apiFetch.mock.calls.filter(([path]) => path === "/v1/documents"),
    ).toHaveLength(2);
  });

  it.each([
    [
      "envelope",
      () =>
        new ApiEnvelopeError(
          500,
          "internal",
          "Không xóa được văn bản do lỗi máy chủ.",
          true,
        ),
      "Không xóa được văn bản do lỗi máy chủ.",
    ],
    ["network", () => new ApiNetworkError(), ADMIN_DOCUMENTS.deleteError],
  ])("keeps the row and alerts on a %s failure", async (_name, makeError, message) => {
    serve({ onDelete: async () => Promise.reject(makeError()) });
    render(<DocumentsTable />);

    const { user, dialog } = await openDeleteDialog(READY_DOC.title_vi);
    await user.click(
      within(dialog).getByRole("button", {
        name: ADMIN_DOCUMENTS.confirmDelete,
      }),
    );

    const row = document.getElementById(
      `doc-${READY_DOC.doc_id}`,
    ) as HTMLElement;
    const alert = await within(row).findByRole("alert");
    expect(alert).toHaveTextContent(message);
    expect(screen.getAllByText(READY_DOC.title_vi).length).toBeGreaterThan(0);
    expect(deleteCalls()).toHaveLength(1);
  });

  it("keeps the dialog open with a pending action until the DELETE settles", async () => {
    let release: () => void = () => {};
    serve({
      onDelete: () =>
        new Promise<void>((resolve) => {
          release = resolve;
        }),
    });
    render(<DocumentsTable />);

    const { user, dialog } = await openDeleteDialog(READY_DOC.title_vi);
    const confirm = within(dialog).getByRole("button", {
      name: ADMIN_DOCUMENTS.confirmDelete,
    });
    await user.click(confirm);

    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(confirm).toBeDisabled();

    await act(async () => {
      release();
    });
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).toBeNull(),
    );
    await waitFor(() =>
      expect(screen.queryAllByText(READY_DOC.title_vi)).toHaveLength(0),
    );
    expect(toastSuccess).toHaveBeenCalledWith(ADMIN_DOCUMENTS.deleted);
  });
});
