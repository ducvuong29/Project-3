// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Citation } from "@/lib/api-types";
import {
  chipAccessibleName,
  isExpiredToday,
  normalizeClause,
  openPdf,
  splitClause,
} from "@/lib/citizen/source";
import { useSourceLayout } from "@/lib/citizen/use-media";

import spanFixtures from "../../../api/tests/fixtures/clause-span.json";
import { mockViewport } from "../helpers/match-media";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("normalizeClause", () => {
  it("ports the backend rule", () => {
    expect(normalizeClause("khoản 2")).toBe("k2");
    expect(normalizeClause("Khoản2")).toBe("k2");
    expect(normalizeClause(" k12 ")).toBe("k12");
    expect(normalizeClause("k0")).toBeNull();
    expect(normalizeClause("điểm a")).toBeNull();
    expect(normalizeClause(null)).toBeNull();
  });
});

describe("splitClause", () => {
  beforeEach(() => {
    vi.spyOn(console, "error").mockImplementation(() => {});
  });

  for (const row of spanFixtures) {
    it(`fixture row ${row.name}`, () => {
      const parts = splitClause(
        row.text,
        {
          clause_id: row.clause_id,
          start_char: row.start_char,
          end_char: row.end_char,
        },
        row.clause_id,
      );
      if (row.valid) {
        const chars = Array.from(row.text);
        expect(parts.mark).toBe(
          chars.slice(row.start_char, row.end_char).join(""),
        );
        expect(parts.before + parts.mark + parts.after).toBe(row.text);
        expect(console.error).not.toHaveBeenCalled();
      } else {
        expect(parts).toEqual({ before: row.text, mark: null, after: "" });
        expect(console.error).toHaveBeenCalled();
      }
    });
  }

  it("slices by code points, not UTF-16 units", () => {
    const text = "😀😀 khoản 2 nội dung";
    const start = Array.from("😀😀 ").length;
    const end = Array.from(text).length;
    const parts = splitClause(
      text,
      { clause_id: "k2", start_char: start, end_char: end },
      "khoản 2",
    );
    expect(parts.before).toBe("😀😀 ");
    expect(parts.mark).toBe("khoản 2 nội dung");
  });

  it("does not highlight when the clause id differs, logging a contract error", () => {
    const parts = splitClause(
      "abc def",
      { clause_id: "k3", start_char: 0, end_char: 3 },
      "khoản 2",
    );
    expect(parts.mark).toBeNull();
    expect(console.error).toHaveBeenCalled();
  });

  it("is silent without a span or without a citation clause", () => {
    const span = { clause_id: "k2", start_char: 0, end_char: 3 };
    expect(splitClause("abc def", null, "k2").mark).toBeNull();
    expect(splitClause("abc def", span, null).mark).toBeNull();
    expect(console.error).not.toHaveBeenCalled();
  });
});

describe("isExpiredToday", () => {
  const now = new Date("2026-11-13T17:30:00Z"); // already 14 Nov in ICT
  it("compares with today in Asia/Ho_Chi_Minh", () => {
    expect(isExpiredToday("2026-11-13", now)).toBe(true);
    expect(isExpiredToday("2026-11-14", now)).toBe(false);
    expect(isExpiredToday(null, now)).toBe(false);
    expect(isExpiredToday(undefined, now)).toBe(false);
  });
});

describe("chipAccessibleName", () => {
  const base = { display: "Điều 81 k2 · Luật HNGĐ 2014" } as Citation;
  it("uses display_accessible as-is without duplicating the suffix", () => {
    const name = "Điều 81 k2, Luật. Mở nguồn.";
    const result = chipAccessibleName(
      { ...base, display_accessible: name },
      false,
    );
    expect(result).toBe(name);
    expect(result.match(/Mở nguồn/g)).toHaveLength(1);
  });
  it("falls back to display plus the suffix", () => {
    expect(
      chipAccessibleName({ ...base, display_accessible: null }, false),
    ).toBe("Điều 81 k2 · Luật HNGĐ 2014. Mở nguồn.");
  });
  it("puts the expired badge before the suffix", () => {
    const result = chipAccessibleName(
      { ...base, display_accessible: "Điều 81 k2, Luật. Mở nguồn." },
      true,
    );
    expect(result).toBe("Điều 81 k2, Luật. Hết hiệu lực. Mở nguồn.");
  });
  it("puts the expired badge before the suffix in the display fallback", () => {
    expect(
      chipAccessibleName({ ...base, display_accessible: null }, true),
    ).toBe("Điều 81 k2 · Luật HNGĐ 2014. Hết hiệu lực. Mở nguồn.");
  });
});

describe("useSourceLayout", () => {
  it("follows 1023/1024/1279/1280", () => {
    for (const [width, expected] of [
      [1023, "sheet"],
      [1024, "panel"],
      [1279, "panel"],
      [1280, "column"],
    ] as const) {
      mockViewport(width);
      const { result, unmount } = renderHook(() => useSourceLayout());
      expect(result.current).toBe(expected);
      unmount();
    }
  });
  it("reacts to resize and removes its listener", () => {
    const viewport = mockViewport(1100);
    const { result, unmount } = renderHook(() => useSourceLayout());
    expect(result.current).toBe("panel");
    act(() => viewport.resize(1400));
    expect(result.current).toBe("column");
    unmount();
    expect(viewport.listenerCount()).toBe(0);
  });
});

describe("openPdf", () => {
  const URL_A = "https://s.test/a.pdf?token=old#page=3";
  const URL_B = "https://s.test/a.pdf?token=new#page=3";

  function fakeWin() {
    return {
      opener: "x",
      location: { href: "about:blank" },
      close: vi.fn(),
    } as unknown as Window & { location: { href: string } };
  }
  function stubFetch(...statuses: (number | "reject")[]) {
    const fetchMock = vi.fn();
    for (const status of statuses) {
      if (status === "reject") {
        fetchMock.mockRejectedValueOnce(new TypeError("cors"));
      } else {
        fetchMock.mockResolvedValueOnce({ ok: status < 300, status });
      }
    }
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
  }

  it("probes with a Range request without the fragment, then navigates", async () => {
    const fetchMock = stubFetch(206);
    const win = fakeWin();
    const refetch = vi.fn();
    const outcome = await openPdf(win, URL_A, refetch);
    expect(fetchMock).toHaveBeenCalledWith("https://s.test/a.pdf?token=old", {
      headers: { Range: "bytes=0-0" },
    });
    expect(outcome.result).toBe("opened");
    expect(win.location.href).toBe(URL_A);
    expect(win.opener).toBeNull();
    expect(refetch).not.toHaveBeenCalled();
  });

  it("refetches exactly once on a 4xx and navigates to the fresh url", async () => {
    stubFetch(403, 206);
    const win = fakeWin();
    const refetch = vi.fn().mockResolvedValue(URL_B);
    const outcome = await openPdf(win, URL_A, refetch);
    expect(refetch).toHaveBeenCalledTimes(1);
    expect(win.location.href).toBe(URL_B);
    expect(outcome).toEqual({ result: "opened", url: URL_B });
  });

  it("closes the tab when both probes are denied", async () => {
    stubFetch(400, 403);
    const win = fakeWin();
    const refetch = vi.fn().mockResolvedValue(URL_B);
    const outcome = await openPdf(win, URL_A, refetch);
    expect(outcome.result).toBe("failed");
    expect(win.close).toHaveBeenCalled();
    expect(refetch).toHaveBeenCalledTimes(1);
  });

  it("navigates anyway when the probe cannot answer", async () => {
    stubFetch("reject");
    const win = fakeWin();
    const refetch = vi.fn();
    const outcome = await openPdf(win, URL_A, refetch);
    expect(outcome.result).toBe("opened");
    expect(win.location.href).toBe(URL_A);
    expect(refetch).not.toHaveBeenCalled();
  });

  it("falls back to window.open when the tab was blocked", async () => {
    stubFetch(206);
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    const outcome = await openPdf(null, URL_A, vi.fn());
    expect(open).toHaveBeenCalledWith(URL_A, "_blank", "noopener");
    expect(outcome).toEqual({ result: "blocked", url: URL_A });
  });
});
