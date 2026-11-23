import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const layout = readFileSync(fileURLToPath(new URL("../app/layout.tsx", import.meta.url)), "utf8");

function fontCall(fn: string): string {
  const match = layout.match(new RegExp(`${fn}\\(\\{([^}]*)\\}\\)`));
  expect(match, `${fn}({...}) call`).not.toBeNull();
  return match![1].replace(/\s+/g, " ");
}

describe("layout font wiring", () => {
  it.each([
    ["Be_Vietnam_Pro", '["400", "500", "600"]', "--font-be-vietnam-pro"],
    ["Noto_Serif", '["400", "600"]', "--font-noto-serif"],
  ])("%s is configured per DESIGN.md", (fn, weights, variable) => {
    const call = fontCall(fn);
    expect(call).toContain('subsets: ["latin", "vietnamese"]');
    expect(call).toContain('display: "swap"');
    expect(call).toContain("preload: true");
    expect(call).toContain(`weight: ${weights}`);
    expect(call).toContain(`variable: "${variable}"`);
  });

  it("puts both variable classes on <body>", () => {
    const body = layout.match(/<body className=\{`([^`]*)`\}/);
    expect(body, "<body className={...}>").not.toBeNull();
    expect(body![1]).toContain("beVietnamPro.variable");
    expect(body![1]).toContain("notoSerif.variable");
  });
});
