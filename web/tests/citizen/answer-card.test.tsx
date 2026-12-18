// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AnswerCard } from "@/components/citizen/answer-card";
import { StepProgress } from "@/components/citizen/step-progress";
import type {
  AskEventClaim,
  AskEventFinal,
  AskEventGap,
  Citation,
  RetrievedArticle,
} from "@/lib/api-types";
import type { AnswerData } from "@/lib/citizen/use-ask";
import { ANSWER_CARD, CITIZEN_ASK, CITIZEN_COMPOSER } from "@/lib/strings";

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

function data(
  over: Partial<Omit<AnswerData, "final">> & {
    final?: Partial<AskEventFinal>;
  },
): AnswerData {
  const { final, ...rest } = over;
  return {
    variant: "fully",
    label: "Đủ căn cứ",
    text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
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

const SOURCE = {
  mode: "dialog" as const,
  selectedKey: null,
  onOpenSource: vi.fn(),
};

function renderCard(d: AnswerData, onHelp = vi.fn()) {
  const view = render(
    <AnswerCard turnId={7} data={d} onHelp={onHelp} source={SOURCE} />,
  );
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
      ANSWER_CARD.statusLine(2, 1),
    );
    // The status line is tone-aware and keeps a glyph beside its text.
    const status = article.previousElementSibling as HTMLElement;
    expect(status).toHaveAttribute("data-tone", "ok");
    expect(status.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    expect(within(article).getAllByText(CITATION.display)).toHaveLength(2);
    expect(article.querySelector("ol")).toBeNull();
    expect(article.querySelector("h3")).toBeNull();
    expect(
      within(article).getByText(CITIZEN_COMPOSER.disclaimer),
    ).toBeInTheDocument();
    // One-line footer: the reminders moved into the label help dialog.
    for (const reminder of ANSWER_CARD.reminders) {
      expect(within(article).queryByText(reminder)).toBeNull();
    }
    expect(article.querySelector("footer li")).toBeNull();
    // The scope note sits beside the label; icons are line SVGs, never emoji.
    expect(
      within(article).getByText(ANSWER_CARD.scopeNote),
    ).toBeInTheDocument();
    expect(article.textContent).not.toMatch(/[✅⚠❌]/u);
    expect(container.textContent).not.toContain("%");
    expect(container.querySelector("[role=alert]")).toBeNull();
    for (const glyph of container.querySelectorAll("[aria-hidden=true]")) {
      if (glyph.hasAttribute("focusable")) {
        expect(glyph.getAttribute("focusable")).toBe("false");
      }
    }
    expect(
      container.querySelector('svg[aria-hidden="true"][focusable="false"]'),
    ).not.toBeNull();
  });

  it("names the chip button with the accessible form and keeps display visible", () => {
    const accessible =
      "Điều 81 khoản 2, Luật Hôn nhân và gia đình 2014. Mở nguồn.";
    const { article } = renderCard(
      data({
        claims: [
          claim("c1", "Ý.", {
            citations: [{ ...CITATION, display_accessible: accessible }],
          }),
        ],
      }),
    );
    const chip = within(article).getByRole("button", { name: accessible });
    expect(chip).toHaveTextContent(CITATION.display);
    expect(chip.getAttribute("aria-label")).toBe(accessible);
    // Dedicated citation variant, 28px tall; long backend text wraps inside
    // the chip so it never crosses the 320px viewport edge.
    expect(chip).toHaveAttribute("data-variant", "citation");
    expect(chip).toHaveClass("min-h-7", "whitespace-normal", "flex-wrap");
    expect(chip).not.toHaveClass("m-1");
    const row = chip.parentElement!.parentElement as HTMLElement;
    expect(row).toHaveClass("flex", "flex-wrap", "gap-2");
  });

  it("does not count exception claims in the status line", () => {
    const exceptionCitation = {
      ...CITATION,
      law_id: "L2",
      article_id: "9",
    } as Citation;
    const { article } = renderCard(
      data({
        claims: [
          claim("c1", "Chính."),
          claim("c2", "Ngoại lệ.", {
            kind: "exception",
            citations: [exceptionCitation],
          }),
        ],
        final: { status_counts: COUNTS },
      }),
    );
    expect(article.previousElementSibling?.textContent).toBe(
      ANSWER_CARD.statusLine(2, 1),
    );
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

  it("renders a citation without a chunk_id as plain text and logs a contract error", () => {
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    const { article } = renderCard(
      data({
        claims: [
          claim("c1", "Ý một.", {
            citations: [{ ...CITATION, chunk_id: "" }],
          }),
        ],
      }),
    );
    expect(within(article).getByText(CITATION.display)).toBeInTheDocument();
    expect(within(article).queryByRole("button", { name: /Mở nguồn/ })).toBeNull();
    expect(log).toHaveBeenCalled();
    log.mockRestore();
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
    const block = heading.closest("section") as HTMLElement;
    const texts = Array.from(block.querySelectorAll("li")).map(
      (item) => item.textContent,
    );
    expect(texts).toEqual(["Gap một", "Gap hai", "Nên hỏi: luật sư"]);
    expect(block.textContent).not.toContain("Ghi chú");
    const note = within(article).getByText("Ghi chú lĩnh vực");
    expect(block.contains(note)).toBe(false);
    expect(within(article).getByText("Ghi chú trang")).toBeInTheDocument();
    // The scope note belongs to a fully grounded label only.
    expect(within(article).queryByText(ANSWER_CARD.scopeNote)).toBeNull();
    expect(article.previousElementSibling).toHaveAttribute(
      "data-tone",
      "warn",
    );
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
    expect(article.previousElementSibling).toHaveAttribute(
      "data-tone",
      "refuse",
    );
    expect(within(article).queryByText(ANSWER_CARD.scopeNote)).toBeNull();
    expect(
      within(article).queryByRole("heading", { name: ANSWER_CARD.gapHeading }),
    ).toBeNull();
    expect(within(article).getByText("Không có căn cứ")).toBeInTheDocument();
    expect(within(article).getByText("Nên hỏi: cơ quan")).toBeInTheDocument();
    const details = article.querySelector("details") as HTMLDetailsElement;
    expect(details.open).toBe(false);
    expect(
      within(details).getByText(ANSWER_CARD.corpusSummary),
    ).toBeInTheDocument();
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

describe("citation chip states", () => {
  function renderMode(
    mode: "column" | "dialog" | null,
    selectedKey: string | null,
    citation: Citation = CITATION,
  ) {
    const onOpenSource = vi.fn();
    render(
      <AnswerCard
        turnId={1}
        data={data({
          claims: [
            claim("c1", "Ý một.", { citations: [citation] }),
            claim("c2", "Ý hai.", { citations: [citation] }),
          ],
        })}
        onHelp={vi.fn()}
        source={{ mode, selectedKey, onOpenSource }}
      />,
    );
    return {
      onOpenSource,
      chips: screen.getAllByRole("button", { name: /Mở nguồn/ }),
    };
  }

  it("marks only the selected chip pressed at the column width", () => {
    const { chips } = renderMode("column", "1:c2:0");
    expect(chips[0]).toHaveAttribute("aria-pressed", "false");
    expect(chips[1]).toHaveAttribute("aria-pressed", "true");
    expect(chips[0]).not.toHaveAttribute("aria-haspopup");
    expect(chips[0]).not.toHaveAttribute("aria-controls");
  });

  it("uses aria-haspopup, targets the dialog and has no pressed state below the column width", () => {
    const { chips } = renderMode("dialog", "1:c2:0");
    expect(chips[1]).toHaveAttribute("aria-haspopup", "dialog");
    expect(chips[1]).toHaveAttribute("aria-controls", "source-dialog");
    expect(chips[1]).not.toHaveAttribute("aria-pressed");
  });

  it("renders a plain button while the breakpoint is unknown", () => {
    const { chips } = renderMode(null, null);
    expect(chips[0]).not.toHaveAttribute("aria-pressed");
    expect(chips[0]).not.toHaveAttribute("aria-haspopup");
    expect(chips[0]).not.toHaveAttribute("aria-controls");
  });

  it("opens with the citation, a claim-scoped key and the trigger", async () => {
    const { onOpenSource, chips } = renderMode("dialog", null);
    chips[1].click();
    expect(onOpenSource).toHaveBeenCalledWith(CITATION, "1:c2:0", chips[1]);
  });

  it("shows the expired badge in the chip and its accessible name", () => {
    renderMode("dialog", null, {
      ...CITATION,
      expiry_date: "2020-01-01",
      display_accessible: "Điều 81, Luật. Mở nguồn.",
    });
    const chip = screen.getAllByRole("button", {
      name: "Điều 81, Luật. Hết hiệu lực. Mở nguồn.",
    })[0];
    expect(chip).toHaveTextContent("Hết hiệu lực");
  });

  it("scopes the selection key to the answer turn", () => {
    const cards = [1, 2].map((turnId) => (
      <AnswerCard
        key={turnId}
        turnId={turnId}
        data={data({ claims: [claim("c1", `Ý ${turnId}.`)] })}
        onHelp={vi.fn()}
        source={{
          mode: "column",
          selectedKey: "1:c1:0",
          onOpenSource: vi.fn(),
        }}
      />
    ));
    render(<>{cards}</>);
    const chips = screen.getAllByRole("button", { name: /Mở nguồn/ });
    expect(chips[0]).toHaveAttribute("aria-pressed", "true");
    expect(chips[1]).toHaveAttribute("aria-pressed", "false");
  });
});

describe("step progress", () => {
  const ARTICLE = {
    article_id: "36",
    chunk_id: "00000000-0000-4000-8000-000000000036",
    doc_number: "45/2019/QH14",
    law_id: "45/2019/QH14",
    title: "Điều 36",
  } as RetrievedArticle;

  it("announces one phase at a time and never the terminal status", () => {
    const { rerender } = render(<StepProgress phase={0} retrieved={[]} />);
    const live = screen.getByRole("status");
    expect(live).toHaveTextContent(CITIZEN_ASK.phases.research);
    expect(live).not.toHaveTextContent(CITIZEN_ASK.phases.check);
    expect(live).not.toHaveTextContent("Đã có câu trả lời");
    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      CITIZEN_ASK.phases.research,
      CITIZEN_ASK.phases.check,
    ]);
    expect(items[0]).toHaveAttribute("aria-current", "step");

    rerender(<StepProgress phase={1} retrieved={[ARTICLE]} />);
    expect(screen.getByRole("status")).toHaveTextContent(
      CITIZEN_ASK.phases.check,
    );
    expect(screen.getByRole("status")).not.toHaveTextContent(
      CITIZEN_ASK.phases.research,
    );
    expect(screen.getAllByRole("listitem")[1]).toHaveAttribute(
      "aria-current",
      "step",
    );
    expect(screen.getByText(ARTICLE.title)).toBeInTheDocument();
  });
});
