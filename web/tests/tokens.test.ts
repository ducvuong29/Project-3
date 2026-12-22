import { describe, expect, it } from "vitest";

import { GLOBALS_CSS, resolve, root, theme, themeInline } from "./helpers/css";

// Expected values are DESIGN.md front matter, in px.
const COLORS: Record<string, string> = {
  background: "#F4F5F2",
  foreground: "#1B1F1D",
  primary: "#1F4E79",
  "primary-foreground": "#FFFFFF",
  ok: "#1E6B50",
  "ok-tint": "#E7F2EC",
  warn: "#8A5300",
  "warn-tint": "#FBF1DC",
  refuse: "#3D424A",
  "refuse-tint": "#ECEDEF",
  surface: "#FFFFFF",
  "surface-muted": "#F7F8F6",
  border: "#E2E5E1",
  "border-strong": "#767F7B",
  divider: "#C9CFCB",
  "muted-foreground": "#4A534F",
  "subtle-foreground": "#59625E",
  "primary-tint": "#EAF0F6",
  "primary-tint-strong": "#DCE7F2",
  highlight: "#FFF4CF",
  "highlight-rule": "#8A6508",
  "gap-border": "#7B8581",
  destructive: "#B3261E",
  "destructive-tint": "#FCEBEA",
};

const SPACING: Record<string, number> = {
  unit: 4,
  "1": 4,
  "2": 8,
  "3": 12,
  "4": 16,
  "5": 20,
  "6": 24,
  "8": 32,
  "10": 40,
  "12": 48,
  "16": 64,
  "gutter-mobile": 16,
  "gutter-tablet": 20,
  "gutter-desktop": 24,
  "min-viewport": 320,
  "design-target": 360,
  "content-max": 1360,
  "reading-max": 720,
  "admin-max": 1200,
  "history-rail": 280,
  "qa-min": 512,
  "source-panel-min": 380,
  "source-panel-max": 520,
  "touch-target": 44,
  "composer-min": 52,
};

const RADIUS: Record<string, number> = {
  xs: 4,
  sm: 8,
  md: 10,
  lg: 12,
  xl: 14,
  "2xl": 16,
  sheet: 20,
  full: 9999,
};

type Level = { size: number; line: string; weight: number; tracking?: string; family: "sans" | "law" };
// UI scale 12 / 14 / 16 / 20 / 24, hero steps (32 / 48), heading 28, reading 17
// and overline 12, weights 400-600.
const TYPE: Record<string, Level> = {
  hero: { size: 48, line: "1.2", weight: 600, tracking: "-0.02em", family: "sans" },
  "hero-sm": { size: 32, line: "1.25", weight: 600, tracking: "-0.01em", family: "sans" },
  heading: { size: 28, line: "1.3", weight: 600, tracking: "-0.01em", family: "sans" },
  display: { size: 24, line: "1.35", weight: 600, tracking: "-0.01em", family: "sans" },
  title: { size: 20, line: "1.4", weight: 600, family: "sans" },
  body: { size: 16, line: "1.6", weight: 400, family: "sans" },
  reading: { size: 17, line: "1.65", weight: 400, family: "sans" },
  "body-sm": { size: 14, line: "1.55", weight: 400, family: "sans" },
  label: { size: 14, line: "1.45", weight: 500, family: "sans" },
  caption: { size: 12, line: "1.5", weight: 400, family: "sans" },
  overline: { size: 12, line: "1.4", weight: 600, tracking: "0.04em", family: "sans" },
  "legal-title": { size: 16, line: "1.5", weight: 600, family: "law" },
  "legal-body": { size: 15, line: "1.75", weight: 400, family: "law" },
};
const SHADCN: Record<string, string> = {
  "--background": "background",
  "--foreground": "foreground",
  "--card": "surface",
  "--card-foreground": "foreground",
  "--popover": "surface",
  "--popover-foreground": "foreground",
  "--primary": "primary",
  "--primary-foreground": "primary-foreground",
  "--secondary": "surface-muted",
  "--secondary-foreground": "foreground",
  "--muted": "surface-muted",
  "--muted-foreground": "muted-foreground",
  "--accent": "primary-tint",
  "--accent-foreground": "primary",
  "--border": "border",
  "--input": "border-strong",
  "--ring": "primary",
  "--destructive": "destructive",
  "--destructive-foreground": "primary-foreground",
};

describe("colors", () => {
  it.each(Object.entries(COLORS))("--cc-color-%s is %s and is exposed as --color-%s", (key, hex) => {
    expect(root[`--cc-color-${key}`]?.toUpperCase(), `--cc-color-${key}`).toBe(hex);
    expect(themeInline[`--color-${key}`], `--color-${key}`).toBe(`var(--cc-color-${key})`);
  });

  it("defines scrim and the overlay shadow", () => {
    expect(root["--cc-color-scrim"]).toBe("rgba(20, 24, 22, 0.45)");
    expect(root["--cc-shadow-overlay"]).toBe("0 -8px 32px rgba(20, 24, 22, 0.16)");
    expect(themeInline["--color-scrim"]).toBe("var(--cc-color-scrim)");
    expect(themeInline["--shadow-overlay"]).toBe("var(--cc-shadow-overlay)");
  });

  it("resets Tailwind's default palette and keeps transparent/current", () => {
    expect(theme["--color-*"]).toBe("initial");
    expect(theme["--color-transparent"]).toBe("transparent");
    expect(theme["--color-current"]).toBe("currentColor");
  });
});

describe("spacing and radius", () => {
  it.each(Object.entries(SPACING))("--cc-space-%s is %ipx", (key, px) => {
    expect(root[`--cc-space-${key}`], `--cc-space-${key}`).toBe(`${px}px`);
    expect(themeInline[`--spacing-${key}`], `--spacing-${key}`).toBe(`var(--cc-space-${key})`);
  });

  it("keeps source-panel-min and source-panel-max as two keys", () => {
    expect(root["--cc-space-source-panel-min"]).toBe("380px");
    expect(root["--cc-space-source-panel-max"]).toBe("520px");
  });

  it("exposes the content, reading and admin containers", () => {
    expect(themeInline["--container-content"]).toBe("var(--cc-space-content-max)");
    expect(themeInline["--container-reading"]).toBe("var(--cc-space-reading-max)");
    expect(themeInline["--container-admin"]).toBe("var(--cc-space-admin-max)");
  });

  it("pins the 480px compact-header breakpoint", () => {
    expect(theme["--breakpoint-compact-header-max"]).toBe("480px");
  });

  it.each(Object.entries(RADIUS))("--cc-radius-%s is %ipx", (key, px) => {
    expect(root[`--cc-radius-${key}`], `--cc-radius-${key}`).toBe(`${px}px`);
    expect(themeInline[`--radius-${key}`], `--radius-${key}`).toBe(`var(--cc-radius-${key})`);
  });
});

describe("typography", () => {
  const sansLevels = Object.entries(TYPE).filter(([, level]) => level.family === "sans");
  const lawLevels = Object.entries(TYPE).filter(([, level]) => level.family === "law");

  it("has 11 Be Vietnam Pro levels and 2 legal levels", () => {
    expect(sansLevels).toHaveLength(11);
    expect(lawLevels).toHaveLength(2);
  });

  it("uses the documented sizes and never a weight above 600", () => {
    const sizes = new Set<number>();
    for (const [key, level] of Object.entries(TYPE)) {
      sizes.add(level.size);
      expect(level.weight, key).toBeLessThanOrEqual(600);
      const tracked = ["display", "heading", "hero", "hero-sm", "overline"].includes(key);
      if (!tracked) expect(level.tracking, key).toBeUndefined();
    }
    expect([...sizes].sort((x, y) => x - y)).toEqual([12, 14, 15, 16, 17, 20, 24, 28, 32, 48]);
  });

  it.each(sansLevels)("--text-%s matches DESIGN.md", (key, level) => {
    expect(theme[`--text-${key}`]).toBe(`${level.size}px`);
    expect(theme[`--text-${key}--line-height`]).toBe(level.line);
    expect(theme[`--text-${key}--font-weight`]).toBe(String(level.weight));
    expect(theme[`--text-${key}--letter-spacing`]).toBe(level.tracking);
  });

  it.each(lawLevels)("@utility %s sets the Noto Serif family and DESIGN.md metrics", (key, level) => {
    const match = GLOBALS_CSS.match(new RegExp(`@utility ${key}\\s*\\{([^}]*)\\}`));
    expect(match, `@utility ${key}`).not.toBeNull();
    const body = match![1];
    expect(body).toMatch(/@apply font-law;/);
    expect(body).toContain(`font-size: ${level.size}px;`);
    expect(body).toContain(`line-height: ${level.line};`);
    expect(body).toContain(`font-weight: ${level.weight};`);
  });

  it("maps the families to the next/font variables", () => {
    expect(themeInline["--font-sans"]).toMatch(/^var\(--font-be-vietnam-pro\), system-ui, Roboto/);
    expect(themeInline["--font-law"]).toMatch(/^var\(--font-noto-serif\), Georgia/);
  });

  it("keeps floors: body >= 16px, caption >= 12px, only fixed px sizes", () => {
    expect(parseInt(theme["--text-body"])).toBeGreaterThanOrEqual(16);
    expect(parseInt(theme["--text-caption"])).toBeGreaterThanOrEqual(12);
    for (const [name, value] of Object.entries(theme)) {
      if (/^--text-[a-z]+(-[a-z]+)*$/.test(name)) expect(value, name).toMatch(/^\d+px$/);
    }
    expect(GLOBALS_CSS).not.toMatch(/\b\d*\.?\d+(vw|vh|vmin|vmax)\b|clamp\(/);
  });

  it("keeps heading line-heights >= 1.2 so Vietnamese diacritics do not clip", () => {
    for (const key of ["hero", "hero-sm", "heading", "display", "title"]) {
      expect(Number(theme[`--text-${key}--line-height`]), key).toBeGreaterThanOrEqual(1.2);
    }
    expect(Number(theme["--text-reading--line-height"])).toBeGreaterThanOrEqual(1.6);
  });

  it("defines the legal-quote utility in Noto Serif with a primary rule", () => {
    const body = GLOBALS_CSS.match(/@utility legal-quote\s*\{([^}]*)\}/)?.[1] ?? "";
    expect(body).toMatch(/@apply font-law;/);
    expect(body).toContain("border-left: 3px solid var(--cc-color-primary);");
  });

  it("styles body with the body level, sans family and brand colors", () => {
    expect(GLOBALS_CSS).toMatch(/body\s*\{\s*@apply bg-background text-foreground font-sans text-body;/);
  });
});

describe("layout widths", () => {
  it("has the 48px field and the 384px auth form", () => {
    expect(root["--cc-space-field"]).toBe("48px");
    expect(themeInline["--spacing-field"]).toBe("var(--cc-space-field)");
    expect(root["--cc-space-auth-form"]).toBe("384px");
    expect(themeInline["--container-auth-form"]).toBe("var(--cc-space-auth-form)");
  });
});

describe("motion", () => {
  it.each([
    ["fast", "120ms"],
    ["base", "200ms"],
    ["panel", "240ms"],
    ["dialog", "160ms"],
  ])("--cc-duration-%s is %s", (key, value) => {
    expect(root[`--cc-duration-${key}`]).toBe(value);
  });

  it("has one easing set that Tailwind's ease-* and transition defaults use", () => {
    expect(root["--cc-ease-out"]).toBe("cubic-bezier(0.23, 1, 0.32, 1)");
    expect(root["--cc-ease-in-out"]).toBeDefined();
    expect(theme["--ease-out"]).toBe("var(--cc-ease-out)");
    expect(theme["--default-transition-duration"]).toBe("var(--cc-duration-fast)");
    expect(theme["--default-transition-timing-function"]).toBe("var(--cc-ease-out)");
  });

  it.each(["enter", "panel-in", "sheet-in", "dialog-in", "cite-pulse"])("defines animate-%s", (name) => {
    expect(GLOBALS_CSS).toMatch(new RegExp(`@utility animate-${name}\\s*\\{`));
  });

  it("animates only opacity and transform, plus the highlight tint", () => {
    const frames = [...GLOBALS_CSS.matchAll(/@keyframes cc-[\w-]+\s*\{([\s\S]*?)\n\}/g)].map((m) => m[1]);
    expect(frames.length).toBeGreaterThanOrEqual(6);
    const props = new Set(frames.flatMap((f) => [...f.matchAll(/^\s*([a-z-]+)\s*:/gm)].map((m) => m[1])));
    expect([...props].sort()).toEqual(["background-color", "opacity", "transform"]);
  });

  it("drops translate, scale and smooth scrolling under prefers-reduced-motion", () => {
    const block = GLOBALS_CSS.match(/@media \(prefers-reduced-motion: reduce\)\s*\{[\s\S]*$/)?.[0] ?? "";
    expect(block).toContain("scroll-behavior: auto !important;");
    expect(block).toContain("animation-name: cc-fade;");
    expect(block).toContain("scale: none;");
  });
});

describe("shadcn mapping", () => {
  it.each(Object.entries(SHADCN))("%s resolves to the %s token", (variable, token) => {
    expect(resolve(variable)).toBe(resolve(`--cc-color-${token}`));
  });

  it("uses a 10px base radius and one control radius", () => {
    expect(root["--radius"]).toBe("10px");
    expect(resolve("--cc-radius-control")).toBe("10px");
    expect(themeInline["--radius-control"]).toBe("var(--cc-radius-control)");
  });

  it("exposes shadcn color keys that have no brand twin", () => {
    for (const key of ["card", "popover", "secondary", "muted", "accent", "input", "ring"]) {
      expect(themeInline[`--color-${key}`], `--color-${key}`).toBe(`var(--${key})`);
    }
  });
});

describe("focus ring", () => {
  // Owner decision 2026-12-20: no focus ring on any control (a known WCAG 2.4.7 trade-off).
  it("draws no outline or ring on :focus-visible; the colour tokens stay for later", () => {
    expect(GLOBALS_CSS).toMatch(/:focus-visible\s*\{[^}]*outline: none;[^}]*box-shadow: none;/);
    expect(GLOBALS_CSS).not.toMatch(/outline: 2px solid var\(--cc-focus-ring\)/);
    expect(resolve("--cc-focus-ring")).toBe(resolve("--cc-color-primary"));
    expect(GLOBALS_CSS).toMatch(/\.bg-primary[^{]*\) :focus-visible\s*\{[^}]*--cc-focus-ring: var\(--cc-color-primary-foreground\);[^}]*--cc-focus-gap: var\(--cc-color-primary\);/);
  });
});

describe("light only", () => {
  it("has no dark mode", () => {
    expect(GLOBALS_CSS).not.toMatch(/\.dark\b|prefers-color-scheme|@custom-variant dark/);
  });
});
