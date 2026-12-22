// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { DomainFilter } from "@/components/citizen/domain-filter";
import { CITIZEN_DOMAINS, CITIZEN_HEADER } from "@/lib/strings";
import type { DomainsState } from "@/lib/citizen/domains";

import { DOMAINS } from "./fixtures";

const STATE: DomainsState = {
  status: "ready",
  domains: DOMAINS.domains,
  corpusAsOf: DOMAINS.corpus_as_of,
  retry: vi.fn(),
};

const trigger = (label: string) => ({ name: CITIZEN_DOMAINS.trigger(label) });

describe("domain filter", () => {
  it("is one button that shows the current choice", () => {
    const { rerender } = render(
      <DomainFilter domains={STATE} selected={null} onChange={vi.fn()} />,
    );
    expect(
      screen.getByRole("button", trigger(CITIZEN_DOMAINS.all)),
    ).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("group")).toBeNull();

    rerender(
      <DomainFilter domains={STATE} selected="lao_dong" onChange={vi.fn()} />,
    );
    expect(screen.getByRole("button", trigger("Lao động"))).toBeInTheDocument();
  });

  it("expands the choices inline with Tất cả pressed and reports a pick", async () => {
    const onChange = vi.fn();
    render(<DomainFilter domains={STATE} selected={null} onChange={onChange} />);

    await userEvent.click(screen.getByRole("button", trigger(CITIZEN_DOMAINS.all)));
    expect(screen.getByRole("group", { name: CITIZEN_DOMAINS.groupLabel })).toBeInTheDocument();
    expect(screen.queryByRole("menu")).toBeNull();
    expect(
      screen.getByRole("button", { name: CITIZEN_DOMAINS.all, pressed: true }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Lao động", pressed: false }),
    ).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Lao động" }));
    expect(onChange).toHaveBeenCalledWith("lao_dong");
    expect(screen.queryByRole("group")).toBeNull();
  });

  it("reports null for Tất cả", async () => {
    const onChange = vi.fn();
    render(<DomainFilter domains={STATE} selected="lao_dong" onChange={onChange} />);
    await userEvent.click(screen.getByRole("button", trigger("Lao động")));
    expect(
      screen.getByRole("button", { name: "Lao động", pressed: true }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: CITIZEN_DOMAINS.all }));
    expect(onChange).toHaveBeenCalledWith(null);
  });

  it("works from the keyboard and returns focus to the trigger", async () => {
    const onChange = vi.fn();
    render(<DomainFilter domains={STATE} selected={null} onChange={onChange} />);

    const button = screen.getByRole("button", trigger(CITIZEN_DOMAINS.all));
    button.focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("group")).toBeInTheDocument();
    await userEvent.keyboard("{Tab}{Tab}{Enter}");
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0]![0]).not.toBeNull();
    expect(button).toHaveFocus();

    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("group")).toBeNull();
    expect(button).toHaveFocus();
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("offers a retry when the list failed", async () => {
    const retry = vi.fn();
    render(
      <DomainFilter
        domains={{ ...STATE, status: "error", domains: [], retry }}
        selected={null}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByText(CITIZEN_HEADER.domainsError)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: CITIZEN_HEADER.retry }));
    expect(retry).toHaveBeenCalled();
  });
});
