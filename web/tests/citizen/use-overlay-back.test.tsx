// @vitest-environment jsdom
import { act, renderHook, waitFor } from "@testing-library/react";
import { StrictMode, type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { useOverlayBack } from "@/lib/citizen/use-overlay-back";

const strict = ({ children }: { children: ReactNode }) => (
  <StrictMode>{children}</StrictMode>
);

// history.back() is asynchronous in jsdom; wait for its popstate to settle.
const settle = () => act(() => new Promise((resolve) => setTimeout(resolve, 20)));

describe("useOverlayBack", () => {
  it("pushes exactly one entry when opened under Strict Mode", () => {
    const push = vi.spyOn(window.history, "pushState");
    const { unmount } = renderHook(() => useOverlayBack(true, vi.fn()), {
      wrapper: strict,
    });
    expect(push).toHaveBeenCalledTimes(1);
    push.mockRestore();
    unmount();
  });

  it("closes the overlay on popstate and does not pop again", async () => {
    const onBack = vi.fn();
    const back = vi.spyOn(window.history, "back");
    const { rerender } = renderHook(
      ({ open }) => useOverlayBack(open, onBack),
      { wrapper: strict, initialProps: { open: true } },
    );
    act(() => window.dispatchEvent(new PopStateEvent("popstate")));
    expect(onBack).toHaveBeenCalledTimes(1);
    // The owner reacts to onBack by closing; that must not pop a second entry.
    rerender({ open: false });
    await settle();
    expect(back).not.toHaveBeenCalled();
    act(() => window.dispatchEvent(new PopStateEvent("popstate")));
    expect(onBack).toHaveBeenCalledTimes(1);
    back.mockRestore();
  });

  it("pops its entry when closed by another path and ignores its own popstate", async () => {
    const onBack = vi.fn();
    const { rerender } = renderHook(
      ({ open }) => useOverlayBack(open, onBack),
      { wrapper: strict, initialProps: { open: true } },
    );
    const back = vi.spyOn(window.history, "back");
    rerender({ open: false });
    expect(back).toHaveBeenCalledTimes(1);
    await settle();
    expect(onBack).not.toHaveBeenCalled();
    // A later, real back is not swallowed and does not reach a closed overlay.
    act(() => window.dispatchEvent(new PopStateEvent("popstate")));
    expect(onBack).not.toHaveBeenCalled();
    back.mockRestore();
  });

  it("reopened before its own pop lands: keeps one entry and a later back still closes it", async () => {
    const onBack = vi.fn();
    const { rerender } = renderHook(
      ({ open }) => useOverlayBack(open, onBack),
      { wrapper: strict, initialProps: { open: true } },
    );
    const depth = window.history.length;
    rerender({ open: false });
    rerender({ open: true });
    await settle();
    expect(onBack).not.toHaveBeenCalled();
    expect(window.history.state).toEqual({ overlayBack: true });
    expect(window.history.length).toBeLessThanOrEqual(depth);
    act(() => window.history.back());
    await waitFor(() => expect(onBack).toHaveBeenCalledTimes(1));
  });

  it("round-trips a real back through jsdom history", async () => {
    const onBack = vi.fn();
    renderHook(() => useOverlayBack(true, onBack));
    act(() => window.history.back());
    await waitFor(() => expect(onBack).toHaveBeenCalledTimes(1));
  });
});
