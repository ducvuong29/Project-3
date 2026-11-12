// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AnswerCard } from "@/components/citizen/answer-card";
import type {
  AskEventClaim,
  AskEventFinal,
  AskEventGap,
  Citation,
} from "@/lib/api-types";
import type { AnswerData } from "@/lib/citizen/use-ask";
import { ANSWER_CARD, CITIZEN_COMPOSER } from "@/lib/strings";

const CITATION = {
  article_id: "a",
  chunk_id: "00000000-0000-4000-8000-000000000001",
  display: "Điều 81 k2 · Luật HNGĐ 2014",
  display_accessible: null,
} as Citation;

function claim(
  id: string,
  text: string,
  extra: Partial<AskEventClaim> = {},
): AskEventClaim {
  return {
    type: "claim",
    claim_id: id,
    part_id: "p1",
    kind: "answer",
    text,
    verdict: "grounded",
    citations: [CITATION],
    ...extra,
  } as AskEventClaim;
}

function gap(kind: AskEventGap["kind"], text: string): AskEventGap {
  return { type: "gap", kind, text, part_id: null } as AskEventGap;
}

function data(over: Partial<Omit<AnswerData, "final">> & {
  final?: Partial<AskEventFinal>;
}): AnswerData {
  const { final, ...rest } = over;
  return {
    variant: "fully",
    label: "Đủ căn cứ",
    text: "Mọi ý dưới đây đều có trong điều luật được trích.",
    claims: [],
    gaps: [],
    parts: [],
    final: {
      suggestions: [],
      status_counts: null,
      interpretation: null,
      documents_searched: null,
      ...final,
    } as AskEventFinal,
    ...rest,
  };
}

function renderCard(d: AnswerData, onHelp = vi.fn()) {
  const view = render(<AnswerCard turnId={7} data={d} onHelp={onHelp} />);
  return { ...view, article: screen.getByRole("article") };
}

const COUNTS = {
  articles_checked: 2,
  claims_checked: 3,
  docs_retrieved: 4,
  segments_retrieved: 8,
};

describe("answer card", () => {
  it("renders a fully grounded answer with chips, status line and footer", () => {
    const { article, container } = renderCard(
      data({
        claims: [claim("c1", "Ý một."), claim("c2", "Ý hai.")],
        final: { status_counts: COUNTS },
      }),
    );
    const heading = within(article).getByRole("heading", {
      level: 2,
      name: "Đủ căn cứ",
    });
    expect(article).toHaveAttribute("aria-labelledby", heading.id);
    expect(article.previousElementSibling?.textContent).toBe(
      ANSWER_CARD.statusLine(2, 3),
    );
    expect(within(article).getAllByText(CITATION.display)).toHaveLength(2);
    expect(article.querySelector("ol")).toBeNull();
    expect(article.querySelector("h3")).toBeNull();
    expect(
      within(article).getByText(CITIZEN_COMPOSER.disclaimer),
    ).toBeInTheDocument();
    for (const reminder of ANSWER_CARD.reminders) {
      expect(within(article).getByText(reminder)).toBeInTheDocument();
    }
    expect(container.textContent).not.toContain("%");
    expect(container.querySelector("[role=alert]")).toBeNull();
    for (const glyph of container.querySelectorAll("[aria-hidden=true]")) {
      if (glyph.hasAttribute("focusable")) {
        expect(glyph.getAttribute("focusable")).toBe("false");
      }
    }
    expect(
      container.querySelector('span[aria-hidden="true"][focusable="false"]'),
    ).not.toBeNull();
  });

  it("hides display behind the accessible name when supplied", () => {
    const accessible = "Điều 81 khoản 2, Luật Hôn nhân và gia đình 2014.";
    const { article } = renderCard(
      data({
        claims: [
          claim("c1", "Ý.", {
            citations: [{ ...CITATION, display_accessible: accessible }],
          }),
        ],
      }),
    );
    expect(within(article).getByText(CITATION.display)).toHaveAttribute(
      "aria-hidden",
      "true",
    );
    expect(within(article).getByText(accessible)).toHaveClass("sr-only");
  });

  it("groups two or more parts into an ordered list with part titles", () => {
    const { article } = renderCard(
      data({
        parts: [
          { part_id: "p1", text: "Phần một" },
          { part_id: "p2", text: "Phần hai" },
        ],
        claims: [claim("c1", "A"), claim("c2", "B", { part_id: "p2" })],
      }),
    );
    const list = article.querySelector("ol") as HTMLElement;
    expect(list.querySelectorAll(":scope > li")).toHaveLength(2);
    expect(
      within(article).getByRole("heading", { level: 3, name: "Phần một" }),
    ).toBeInTheDocument();
    expect(
      within(article).getByRole("heading", { level: 3, name: "Phần hai" }),
    ).toBeInTheDocument();
  });

  it("renders one exception callout and the extended disclaimer", () => {
    const { article } = renderCard(
      data({
        claims: [
          claim("c1", "Chính."),
          claim("c2", "Ngoại lệ một.", { kind: "exception" }),
          claim("c3", "Ngoại lệ hai.", { kind: "exception" }),
        ],
      }),
    );
    const heading = within(article).getByRole("heading", {
      level: 3,
      name: ANSWER_CARD.exceptionHeading,
    });
    const callout = heading.parentElement as HTMLElement;
    expect(within(callout).getByText(/Ngoại lệ một\./)).toBeInTheDocument();
    expect(within(callout).getByText(/Ngoại lệ hai\./)).toBeInTheDocument();
    expect(callout.textContent).not.toContain("✅");
    expect(callout.className).not.toContain("dashed");
    expect(
      within(article).getByText(ANSWER_CARD.disclaimerExtended),
    ).toBeInTheDocument();
    expect(within(callout).queryByText(/^Chính\./)).toBeNull();
  });

  it("omits the callout without exceptions", () => {
    const { article } = renderCard(data({ claims: [claim("c1", "Chính.")] }));
    expect(
      within(article).queryByText(ANSWER_CARD.exceptionHeading),
    ).toBeNull();
  });

  it("renders partial with interpretation, titled dashed gap-block and notes", () => {
    const { article } = renderCard(
      data({
        variant: "partial",
        label: "Một phần",
        claims: [claim("c1", "Ý.")],
        gaps: [
          gap("part_not_found", "Gap một"),
          gap("claim_dropped", "Gap hai"),
          gap("domain_limited", "Ghi chú lĩnh vực"),
          gap("pages_unindexed", "Ghi chú trang"),
        ],
        final: {
          status_counts: COUNTS,
          suggestions: ["Nên hỏi: luật sư"],
          interpretation: {
            intro: "Hiểu câu hỏi là:",
            items: ["mục một", "mục hai"],
          },
        },
      }),
    );
    expect(within(article).getByText("Hiểu câu hỏi là:")).toBeInTheDocument();
    expect(within(article).getByText("mục hai").closest("ol")).not.toBeNull();
    const heading = within(article).getByRole("heading", {
      level: 3,
      name: ANSWER_CARD.gapHeading,
    });
    const block = heading.closest("div.border-dashed") as HTMLElement;
    const texts = Array.from(block.querySelectorAll("p")).map(
      (p) => p.textContent,
    );
    expect(texts).toEqual(["Gap một", "Gap hai", "Nên hỏi: luật sư"]);
    expect(block.textContent).not.toContain("Ghi chú");
    const note = within(article).getByText("Ghi chú lĩnh vực");
    expect(block.contains(note)).toBe(false);
    expect(within(article).getByText("Ghi chú trang")).toBeInTheDocument();
    expect(article.textContent).not.toContain("❌");
  });

  it("drops suggestions on fully, leaving no gap-block", () => {
    const { article } = renderCard(
      data({
        claims: [claim("c1", "Ý.")],
        final: { suggestions: ["Nên hỏi: không hiện"] },
      }),
    );
    expect(within(article).queryByText("Nên hỏi: không hiện")).toBeNull();
    expect(article.querySelector(".border-dashed")).toBeNull();
  });

  it("shows interpretation only on partial", () => {
    const { article } = renderCard(
      data({
        final: {
          interpretation: { intro: "Hiểu câu hỏi là:", items: ["x"] },
        },
      }),
    );
    expect(within(article).queryByText("Hiểu câu hỏi là:")).toBeNull();
  });

  it("renders refused with an untitled gap-block, collapsed disclosure and no alert", () => {
    const { article, container } = renderCard(
      data({
        variant: "refused",
        label: "Không đủ căn cứ",
        text: "Không tìm thấy quy định trong các văn bản đã tra cứu",
        gaps: [gap("part_not_found", "Không có căn cứ")],
        final: {
          status_counts: COUNTS,
          suggestions: ["Nên hỏi: cơ quan"],
          documents_searched: ["Luật A", "Luật B"],
        },
      }),
    );
    expect(article.previousElementSibling?.textContent).toBe(
      ANSWER_CARD.statusLineRefused(8, 4),
    );
    expect(
      within(article).queryByRole("heading", { name: ANSWER_CARD.gapHeading }),
    ).toBeNull();
    expect(within(article).getByText("Không có căn cứ")).toBeInTheDocument();
    expect(within(article).getByText("Nên hỏi: cơ quan")).toBeInTheDocument();
    const details = article.querySelector("details") as HTMLDetailsElement;
    expect(details.open).toBe(false);
    expect(within(details).getByText(ANSWER_CARD.corpusSummary)).toBeInTheDocument();
    expect(details.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("[role=alert]")).toBeNull();
  });

  it("omits disclosure when documents are empty, and the gap-block when empty", () => {
    const { article } = renderCard(
      data({
        variant: "refused",
        label: "Không đủ căn cứ",
        final: { documents_searched: [] },
      }),
    );
    expect(article.querySelector("details")).toBeNull();
    expect(article.querySelector(".border-dashed")).toBeNull();
  });

  it("uses the zero-retrieval line and omits the line without counts", () => {
    const zero = renderCard(
      data({
        variant: "refused",
        label: "Không đủ căn cứ",
        final: { status_counts: { ...COUNTS, segments_retrieved: 0 } },
      }),
    );
    expect(zero.article.previousElementSibling?.textContent).toBe(
      ANSWER_CARD.statusLineEmpty,
    );
    zero.unmount();
    const none = renderCard(data({}));
    expect(none.article.previousElementSibling).toBeNull();
  });

  it("renders hostile backend text as literal text", () => {
    const hostile = "<img src=x onerror=alert(1)>";
    const { container } = renderCard(
      data({
        text: hostile,
        claims: [claim("c1", hostile)],
        gaps: [gap("part_not_found", hostile)],
      }),
    );
    expect(container.querySelectorAll("img")).toHaveLength(0);
    expect(container.textContent).toContain(hostile);
  });

  it("calls onHelp with the card question-mark trigger", () => {
    const onHelp = vi.fn();
    renderCard(data({}), onHelp);
    const button = screen.getByRole("button", { name: ANSWER_CARD.helpLabel });
    button.click();
    expect(onHelp).toHaveBeenCalledWith(button);
  });
});
