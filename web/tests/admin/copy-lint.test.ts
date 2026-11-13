import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

// Any Latin letter carrying a Vietnamese diacritic, or a detached combining
// mark. The copy registry (lib/strings.ts) is the only place allowed to hold
// Vietnamese text; admin and citizen source files must reference it instead.
const VIETNAMESE = /[À-ưẠ-ỹ̀-ͯ]/;

const WEB_ROOT = fileURLToPath(new URL("../../", import.meta.url));
const SOURCE_DIRS = [
  "app/page.tsx",
  "app/admin",
  "components/admin",
  "components/citizen",
  "app/account",
  "components/account",
];

function sourceFiles(target: string): string[] {
  if (!statSync(target).isDirectory()) return [target];
  const entries = readdirSync(target, { withFileTypes: true });
  const files: string[] = [];
  for (const entry of entries) {
    const path = join(target, entry.name);
    if (entry.isDirectory()) files.push(...sourceFiles(path));
    else if (/\.tsx?$/.test(entry.name)) files.push(path);
  }
  return files;
}

function violations(): string[] {
  const found: string[] = [];
  for (const relative of SOURCE_DIRS) {
    for (const file of sourceFiles(join(WEB_ROOT, relative))) {
      const lines = readFileSync(file, "utf8").split(/\r?\n/);
      lines.forEach((line, index) => {
        if (VIETNAMESE.test(line)) {
          found.push(
            `${file.slice(WEB_ROOT.length)}:${index + 1}: ${line.trim()}`,
          );
        }
      });
    }
  }
  return found;
}

describe("copy lint", () => {
  it("keeps every Vietnamese literal out of admin and citizen source", () => {
    expect(violations()).toEqual([]);
  });
});
