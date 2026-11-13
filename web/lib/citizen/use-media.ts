"use client";

import { useEffect, useState } from "react";

// How a chip behaves: select the persistent column, or open a dialog.
export type SourceMode = "column" | "dialog";

// Layout bands: >= 1280 column, 1024-1279 right panel, < 1024 bottom sheet.
export type SourceLayout = "column" | "panel" | "sheet";

export function modeOf(layout: SourceLayout | null): SourceMode | null {
  if (layout === null) return null;
  return layout === "column" ? "column" : "dialog";
}

// null = unknown (SSR and first paint): callers render a neutral state.
export function useSourceLayout(): SourceLayout | null {
  const [layout, setLayout] = useState<SourceLayout | null>(null);
  useEffect(() => {
    const wide = window.matchMedia("(min-width: 1280px)");
    const mid = window.matchMedia("(min-width: 1024px)");
    const update = () =>
      setLayout(wide.matches ? "column" : mid.matches ? "panel" : "sheet");
    update();
    wide.addEventListener("change", update);
    mid.addEventListener("change", update);
    return () => {
      wide.removeEventListener("change", update);
      mid.removeEventListener("change", update);
    };
  }, []);
  return layout;
}
