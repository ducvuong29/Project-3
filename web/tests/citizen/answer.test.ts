import { describe, expect, it } from "vitest";

import type { AskEventClaim } from "@/lib/api-types";
import {
  citedArticleCount,
  groupRuns,
  statusLine,
  trustVariant,
} from "@/lib/citizen/answer";
import { ANSWER_CARD } from "@/lib/strings";

const COUNTS = {
  articles_checked: 3,
  claims_checked: 5,
  docs_retrieved: 2,
  segments_retrieved: 9,
};

function claim(id: string, partId: string): AskEventClaim {
  return { claim_id: id, part_id: partId, text: id } as AskEventClaim;
}

function cited(id: string, ...articles: [string, string][]): AskEventClaim {
  return {
    ...claim(id, "p1"),
    citations: articles.map(([law_id, article_id]) => ({ law_id, article_id })),
  } as AskEventClaim;
}

const CLAIMS = [cited("c1", ["L1", "1"]), cited("c2", ["L1", "1"], ["L2", "1"])];

describe("trustVariant", () => {
  it("maps the three registry labels and tolerates NBSP, NFD and spacing", () => {
    expect(trustVariant("Đủ căn cứ")?.variant).toBe("fully");
    expect(trustVariant("Một phần")?.variant).toBe("partial");
    expect(trustVariant("Không đủ căn cứ")?.variant).toBe("refused");
    expect(trustVariant("Đủ căn cứ ")?.label).toBe("Đủ căn cứ");
    expect(trustVariant(" Một  phần ")?.variant).toBe("partial");
    expect(trustVariant("Đủ căn cứ".normalize("NFD"))?.variant).toBe("fully");
  });

  it("never guesses", () => {
    expect(trustVariant("ℹ️ Chưa hỗ trợ")).toBeNull();
    expect(trustVariant("")).toBeNull();
  });
});

describe("statusLine", () => {
  it("builds the fully/partial and refused lines from counts only", () => {
    expect(statusLine(COUNTS, "fully", CLAIMS)).toBe(ANSWER_CARD.statusLine(3, 2));
    expect(statusLine(COUNTS, "partial", CLAIMS)).toBe(
      ANSWER_CARD.statusLine(3, 2),
    );
    expect(statusLine(COUNTS, "refused", [])).toBe(
      ANSWER_CARD.statusLineRefused(9, 2),
    );
  });

  it("handles zero retrieval and missing counts", () => {
    expect(
      statusLine({ ...COUNTS, segments_retrieved: 0 }, "refused", []),
    ).toBe(ANSWER_CARD.statusLineEmpty);
    expect(statusLine(null, "fully", [])).toBeNull();
  });

  it("counts distinct cited Articles per law, not claims", () => {
    expect(citedArticleCount(CLAIMS)).toBe(2);
    expect(citedArticleCount([])).toBe(0);
    expect(statusLine(COUNTS, "fully", CLAIMS)).toContain(
      "Dựa trên 2 điều luật được trích",
    );
  });

  it("excludes exception claims from the cited total", () => {
    const exception = {
      ...cited("c3", ["L3", "9"]),
      kind: "exception",
    } as AskEventClaim;
    expect(citedArticleCount([...CLAIMS, exception])).toBe(3);
    expect(statusLine(COUNTS, "fully", [...CLAIMS, exception])).toBe(
      ANSWER_CARD.statusLine(3, 2),
    );
    expect(statusLine(COUNTS, "partial", [...CLAIMS, exception])).toBe(
      ANSWER_CARD.statusLine(3, 2),
    );
  });
});

describe("groupRuns", () => {
  const parts = [
    { part_id: "a", text: "Phần A" },
    { part_id: "b", text: "Phần B" },
  ];

  it("returns null for fewer than two distinct parts", () => {
    expect(groupRuns([claim("1", "a"), claim("2", "a")], parts)).toBeNull();
    expect(groupRuns([], parts)).toBeNull();
  });

  it("keeps consecutive runs in stream order and titles known parts", () => {
    const runs = groupRuns(
      [claim("1", "a"), claim("2", "b"), claim("3", "a"), claim("4", "z")],
      parts,
    );
    expect(
      runs?.map((run) => [run.partId, run.title, run.claims.length]),
    ).toEqual([
      ["a", "Phần A", 1],
      ["b", "Phần B", 1],
      ["a", "Phần A", 1],
      ["z", null, 1],
    ]);
  });
});
