import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { INVENTORY } from "./component-inventory";

const WEB_ROOT = fileURLToPath(new URL("../", import.meta.url));
const DIR = join(
  WEB_ROOT,
  "../_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19",
);

// Rows of a Markdown table under `heading`: first cell (bold name) -> full row.
function rows(file: string, heading: string): Map<string, string> {
  const text = readFileSync(join(DIR, file), "utf8");
  const start = text.indexOf(heading);
  const end = text.indexOf("\n## ", start + heading.length);
  const section = text.slice(start, end < 0 ? undefined : end);
  const map = new Map<string, string>();
  for (const match of section.matchAll(/^\| \*\*([a-z-]+)\*\* \|(.*)$/gm)) {
    map.set(match[1], match[2]);
  }
  return map;
}

const design = rows("DESIGN.md", "## Components");
const experience = rows("EXPERIENCE.md", "## Component Patterns");

// Token names are [a-z-] only, so they need no regex escaping.
function hasTokenUtility(source: string, token: string): boolean {
  // One utility-prefix segment at a class boundary, so `foreground` is not
  // satisfied by `text-muted-foreground`.
  return new RegExp("(?<![A-Za-z0-9_-])[a-z]+-" + token + "(?![A-Za-z0-9_-])").test(source);
}

describe("component inventory", () => {
  it("names the same 32 components in DESIGN.md and EXPERIENCE.md", () => {
    expect([...design.keys()].sort()).toEqual([...experience.keys()].sort());
    expect(design.size).toBe(32);
  });

  it("maps every component and nothing else", () => {
    expect(Object.keys(INVENTORY).sort()).toEqual([...design.keys()].sort());
  });

  it("reports 32/32 accounted for, with every built file present", () => {
    const missing: string[] = [];
    let accounted = 0;
    for (const [name, entry] of Object.entries(INVENTORY)) {
      if ("notBuilt" in entry) {
        expect(entry.notBuilt, name).not.toBe("");
        accounted += 1;
        continue;
      }
      expect(entry.files.length, name).toBeGreaterThan(0);
      for (const file of entry.files) {
        if (!existsSync(join(WEB_ROOT, file))) missing.push(`${name}: ${file}`);
      }
      accounted += 1;
    }
    expect(missing).toEqual([]);
    expect(accounted).toBe(32);
  });

  it("uses every {colors.X} token of a built citizen component as a Tailwind utility", () => {
    const problems: string[] = [];
    for (const [name, entry] of Object.entries(INVENTORY)) {
      if ("notBuilt" in entry) continue;
      if (!entry.files.every((file) => file.startsWith("components/citizen/"))) {
        continue;
      }
      const source = entry.files
        .map((file) => readFileSync(join(WEB_ROOT, file), "utf8"))
        .join("\n");
      const exceptions = entry.exceptions ?? {};
      const tokens = new Set(
        [...(design.get(name) ?? "").matchAll(/\{colors\.([a-z-]+)\}/g)].map(
          (match) => match[1],
        ),
      );
      for (const token of tokens) {
        if (token in exceptions) {
          expect(exceptions[token], `${name}.${token}`).not.toBe("");
        } else if (!hasTokenUtility(source, token)) {
          problems.push(`${name}: {colors.${token}} has no -${token} utility`);
        }
      }
      for (const token of Object.keys(exceptions)) {
        if (!tokens.has(token)) {
          problems.push(`${name}: exception for unknown token ${token}`);
        }
      }
    }
    expect(problems).toEqual([]);
  });
});
