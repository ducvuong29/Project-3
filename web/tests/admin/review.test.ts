import { describe, expect, it } from "vitest";

import {
  DEFAULT_FILTERS,
  PAGE_SIZE,
  anyInCorpus,
  apiQuery,
  canApprove,
  clampPage,
  filtersToParams,
  hasNarrowing,
  itemErrorMessage,
  parseFilters,
  summarizeResults,
  toggleAll,
  toggleId,
  withFilter,
} from "@/lib/admin/review";
import type { CandidateResult } from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

const parse = (query: string) => parseFilters(new URLSearchParams(query));

describe("URL state to filters", () => {
  it("falls back to defaults for an empty query", () => {
    expect(parse("")).toEqual(DEFAULT_FILTERS);
    expect(DEFAULT_FILTERS.status).toBe("pending");
  });

  it("reads every filter", () => {
    expect(
      parse(
        "q=lao+dong&status=all&domain=lao_dong&doc_type=Luật&agency=Quốc+hội" +
          "&issued_from=2024-01-01&issued_to=2024-12-31&in_corpus=1" +
          "&sort=title_asc&page=3",
      ),
    ).toEqual({
      q: "lao dong",
      status: "all",
      domain: "lao_dong",
      docType: "Luật",
      agency: "Quốc hội",
      issuedFrom: "2024-01-01",
      issuedTo: "2024-12-31",
      inCorpus: true,
      sort: "title_asc",
      page: 3,
    });
  });

  it("ignores invalid values instead of throwing", () => {
    const filters = parse(
      "status=bogus&sort=nope&issued_from=hôm+qua&page=-2&in_corpus=maybe",
    );
    expect(filters).toEqual(DEFAULT_FILTERS);
    expect(parse("page=abc").page).toBe(1);
  });
});

describe("filters to URL state", () => {
  it("omits defaults so the default view has a clean URL", () => {
    expect(filtersToParams(DEFAULT_FILTERS).toString()).toBe("");
  });

  it("round-trips through parse", () => {
    const filters = {
      ...DEFAULT_FILTERS,
      q: "đất đai",
      status: "rejected" as const,
      domain: "dat_dai",
      inCorpus: true,
      sort: "created_desc" as const,
      page: 2,
    };
    expect(parse(filtersToParams(filters).toString())).toEqual(filters);
  });

  it("resets to page 1 whenever a filter changes", () => {
    const onPage3 = { ...DEFAULT_FILTERS, page: 3 };
    expect(withFilter(onPage3, { domain: "lao_dong" }).page).toBe(1);
    expect(withFilter(onPage3, { page: 4 }).page).toBe(4);
  });

  it("reports narrowing only for non-default filters", () => {
    expect(hasNarrowing(DEFAULT_FILTERS)).toBe(false);
    expect(hasNarrowing({ ...DEFAULT_FILTERS, sort: "title_asc", page: 2 })).toBe(false);
    expect(hasNarrowing({ ...DEFAULT_FILTERS, q: "x" })).toBe(true);
    expect(hasNarrowing({ ...DEFAULT_FILTERS, status: "all" })).toBe(true);
    expect(hasNarrowing({ ...DEFAULT_FILTERS, inCorpus: true })).toBe(true);
  });
});

describe("API query", () => {
  it("maps filters and page to the list endpoint parameters", () => {
    const query = new URLSearchParams(
      apiQuery({ ...DEFAULT_FILTERS, domain: "lao_dong", inCorpus: true, page: 3 }),
    );
    expect(query.get("status")).toBe("pending");
    expect(query.get("domain")).toBe("lao_dong");
    expect(query.get("already_in_corpus")).toBe("true");
    expect(query.get("limit")).toBe(String(PAGE_SIZE));
    expect(query.get("offset")).toBe(String(PAGE_SIZE * 2));
    expect(query.has("q")).toBe(false);
  });
});

describe("selection", () => {
  it("toggles one id without mutating the previous set", () => {
    const first = new Set<string>();
    const second = toggleId(first, "a");
    expect([...first]).toEqual([]);
    expect([...second]).toEqual(["a"]);
    expect(toggleId(second, "a").size).toBe(0);
  });

  it("selects and clears the whole page", () => {
    const ids = ["a", "b", "c"];
    const all = toggleAll(new Set(["z"]), ids);
    expect([...all].sort()).toEqual(["a", "b", "c", "z"]);
    expect([...toggleAll(all, ids)]).toEqual(["z"]);
  });
});

describe("approve and paging rules", () => {
  it("allows approving pending and failed candidates only", () => {
    expect(canApprove("pending")).toBe(true);
    expect(canApprove("failed")).toBe(true);
    expect(canApprove("approved")).toBe(false);
    expect(canApprove("rejected")).toBe(false);
    expect(canApprove("ingested")).toBe(false);
  });

  it("offers replace only when a chosen candidate is already in the corpus", () => {
    const flags = new Map([
      ["a", false],
      ["b", true],
    ]);
    expect(anyInCorpus(["a"], flags)).toBe(false);
    expect(anyInCorpus(["a", "b"], flags)).toBe(true);
    expect(anyInCorpus(["zzz"], flags)).toBe(false);
  });

  it("clamps the page to the last valid page", () => {
    expect(clampPage(3, 30)).toBe(2);
    expect(clampPage(2, 30)).toBe(2);
    expect(clampPage(5, 0)).toBe(1);
    expect(clampPage(1, 0)).toBe(1);
  });
});

describe("bulk result handling", () => {
  const results: CandidateResult[] = [
    { candidate_id: "1", ok: true, doc_id: "d1", job_id: "j1" },
    { candidate_id: "2", ok: false, error_code: "document_exists" },
    { candidate_id: "3", ok: false, error_code: null },
  ];
  const titles = new Map([
    ["1", "Luật A"],
    ["2", "Luật B"],
  ]);

  it("counts successes and lists failures with Vietnamese messages", () => {
    const summary = summarizeResults(results, titles);
    expect(summary.succeeded).toEqual(["1"]);
    expect(summary.failed).toEqual([
      {
        id: "2",
        title: "Luật B",
        message: ADMIN_REVIEW.itemErrors.document_exists,
      },
      { id: "3", title: "3", message: ADMIN_REVIEW.itemErrors.unknown },
    ]);
  });

  it("maps every API error code to its own message", () => {
    for (const code of [
      "not_found",
      "not_pending",
      "invalid_domain",
      "invalid_dates",
      "missing_content",
      "content_hash_mismatch",
      "document_exists",
      "duplicate_content",
      "requires_replace",
      "file_too_large",
      "storage_unavailable",
      "internal",
    ] as const) {
      expect(itemErrorMessage(code)).toBe(ADMIN_REVIEW.itemErrors[code]);
    }
    expect(itemErrorMessage("brand_new_code")).toBe(ADMIN_REVIEW.itemErrors.unknown);
  });
});
