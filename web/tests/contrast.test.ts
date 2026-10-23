import { describe, expect, it } from "vitest";

import { root } from "./helpers/css";

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function ratio(foreground: string, background: string): number {
  const [light, dark] = [luminance(foreground), luminance(background)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

const color = (key: string): string => {
  const value = root[`--cc-color-${key}`];
  if (!value) throw new Error(`--cc-color-${key} missing`);
  return value;
};

// DESIGN.md "Accessibility tokens" table: [foreground, background, documented ratio, floor].
// Text pairs need 4.5; non-text boundaries need 3; divider/border are decorative.
const PAIRS: [string, string, string, number | "decorative"][] = [
  ["border-strong", "surface", "4.12", 3],
  ["border-strong", "surface-muted", "3.87", 3],
  ["border-strong", "background", "3.77", 3],
  ["gap-border", "surface", "3.81", 3],
  ["gap-border", "surface-muted", "3.57", 3],
  ["highlight-rule", "surface", "5.32", 3],
  ["highlight-rule", "highlight", "4.84", 3],
  ["foreground", "background", "15.23", 4.5],
  ["foreground", "surface", "16.66", 4.5],
  ["primary-foreground", "primary", "8.66", 4.5],
  ["primary", "surface", "8.66", 4.5],
  ["primary", "primary-tint", "7.55", 4.5],
  ["primary", "primary-tint-strong", "6.91", 4.5],
  ["ok", "ok-tint", "5.59", 4.5],
  ["warn", "warn-tint", "5.64", 4.5],
  ["refuse", "refuse-tint", "8.63", 4.5],
  ["muted-foreground", "surface", "7.95", 4.5],
  ["muted-foreground", "background", "7.27", 4.5],
  ["muted-foreground", "surface-muted", "7.46", 4.5],
  ["subtle-foreground", "surface", "6.30", 4.5],
  ["subtle-foreground", "background", "5.76", 4.5],
  ["subtle-foreground", "surface-muted", "5.91", 4.5],
  ["gap-border", "background", "3.48", 3],
  ["destructive", "destructive-tint", "5.67", 4.5],
  ["divider", "surface", "1.58", "decorative"],
  ["border", "surface", "1.27", "decorative"],
];

describe("WCAG contrast baseline", () => {
  it("covers the 26 documented pairs", () => {
    expect(PAIRS).toHaveLength(26);
  });

  it.each(PAIRS)("%s on %s is %s:1", (fg, bg, documented, floor) => {
    const actual = ratio(color(fg), color(bg));
    expect(actual.toFixed(2), `${fg} on ${bg}: expected ${documented}, got ${actual.toFixed(2)}`).toBe(documented);
    if (floor === "decorative") {
      expect(actual, `${fg} on ${bg} must stay decorative (< 3:1)`).toBeLessThan(3);
    } else {
      expect(actual, `${fg} on ${bg} below its ${floor}:1 floor`).toBeGreaterThanOrEqual(floor);
    }
  });
});

describe("pairings added outside the DESIGN.md table", () => {
  it("destructive-foreground (white) on destructive meets 4.5:1", () => {
    expect(ratio(color("primary-foreground"), color("destructive"))).toBeGreaterThanOrEqual(4.5);
  });
});
