// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { FollowUpQuestions } from "@/components/citizen/follow-up-questions";
import { ANSWER_CARD } from "@/lib/strings";

describe("follow-up questions", () => {
  it("renders nothing without questions", () => {
    const { container } = render(<FollowUpQuestions questions={[]} onAsk={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("lists each question in a named group and sends the one pressed", async () => {
    const onAsk = vi.fn();
    render(
      <FollowUpQuestions
        questions={["Thời hạn nộp hồ sơ là bao lâu?", "Ai được miễn?"]}
        onAsk={onAsk}
      />,
    );
    const group = screen.getByRole("group", { name: ANSWER_CARD.followUpsLabel });
    expect(group).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ai được miễn?" }));
    expect(onAsk).toHaveBeenCalledTimes(1);
    expect(onAsk).toHaveBeenCalledWith("Ai được miễn?");
  });
});
