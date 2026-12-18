// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import ErrorBoundary from "@/app/error";
import NotFound from "@/app/not-found";
import { APP_ERROR, APP_NOT_FOUND } from "@/lib/strings";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("root route boundaries", () => {
  it("not-found is Vietnamese and offers the way home", async () => {
    render(<NotFound />);
    expect(
      screen.getByRole("heading", { name: APP_NOT_FOUND.title }),
    ).toBeInTheDocument();
    const home = screen.getByRole("link", { name: APP_NOT_FOUND.action });
    expect(home).toHaveAttribute("href", "/");
  });

  it("error boundary retries through the Next 16 retry prop", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const retry = vi.fn();
    const user = userEvent.setup();
    render(<ErrorBoundary error={new Error("boom")} retry={retry} />);

    expect(
      screen.getByRole("heading", { name: APP_ERROR.title }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: APP_ERROR.retry }));
    expect(retry).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("link", { name: APP_ERROR.home })).toHaveAttribute(
      "href",
      "/",
    );
  });
});
