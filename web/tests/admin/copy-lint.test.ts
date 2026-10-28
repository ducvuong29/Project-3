import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

// Any Latin letter carrying a Vietnamese diacritic, or a detached combining
// mark. The copy registry (lib/strings.ts) is the only place allowed to hold
// Vietnamese text; admin source files must reference it instead.
const VIETNAMESE = /[À-ưẠ-ỹ̀-ͯ]/;

const WEB_ROOT = fileURLToPath(new URL("../../", import.meta.url));
const SOURCE_DIRS = ["app/admin", "components/admin"];

function sourceFiles(dir: string): string[] {
  const entries = readdirSync(dir, { withFileTypes: true });
  const files: string[] = [];
  for (const entry of entries) {
    const path = join(dir, entry.name);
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

describe("admin copy lint", () => {
  it("keeps every Vietnamese literal out of app/admin and components/admin", () => {
    expect(violations()).toEqual([]);
  });
});
