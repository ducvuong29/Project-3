// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { DomainFilter } from "@/components/citizen/domain-filter";
import { CITIZEN_DOMAINS } from "@/lib/strings";
import type { DomainsState } from "@/lib/citizen/domains";

import { DOMAINS } from "./fixtures";

const STATE: DomainsState = {
  status: "ready",
  domains: DOMAINS.domains,
  corpusAsOf: DOMAINS.corpus_as_of,
  retry: vi.fn(),
};

describe("domain filter", () => {
  it("is a labelled group with Tất cả pressed by default", () => {
    render(
      <DomainFilter domains={STATE} selected={null} onChange={vi.fn()} />,
    );

    expect(screen.getByText(CITIZEN_DOMAINS.overline)).toBeInTheDocument();
    expect(
      screen.getByRole("group", { name: CITIZEN_DOMAINS.groupLabel }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: CITIZEN_DOMAINS.all }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Lao động" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("tracks selection through aria-pressed", async () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <DomainFilter domains={STATE} selected={null} onChange={onChange} />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Lao động" }));
    expect(onChange).toHaveBeenCalledWith("lao_dong");

    rerender(
      <DomainFilter domains={STATE} selected="lao_dong" onChange={onChange} />,
    );
    expect(
      screen.getByRole("button", { name: CITIZEN_DOMAINS.all }),
    ).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "Lao động" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("moves focus with the arrow, Home and End keys without selecting", async () => {
    const onChange = vi.fn();
    render(<DomainFilter domains={STATE} selected={null} onChange={onChange} />);

    const all = screen.getByRole("button", { name: CITIZEN_DOMAINS.all });
    all.focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getByRole("button", { name: "Hôn nhân và gia đình" })).toHaveFocus();
    await userEvent.keyboard("{End}");
    expect(screen.getByRole("button", { name: "Đất đai" })).toHaveFocus();
    await userEvent.keyboard("{Home}");
    expect(all).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(screen.getByRole("button", { name: "Đất đai" })).toHaveFocus();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("wraps its chips", () => {
    render(<DomainFilter domains={STATE} selected={null} onChange={vi.fn()} />);
    expect(
      screen.getByRole("group", { name: CITIZEN_DOMAINS.groupLabel }).className,
    ).toContain("flex-wrap");
  });
});
