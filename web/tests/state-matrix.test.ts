import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const WEB_ROOT = fileURLToPath(new URL("../", import.meta.url));
const EXPERIENCE = join(
  WEB_ROOT,
  "../_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md",
);

// An out-of-scope row must cite its owner decision.
const OUT_REASON = /2026-10-22|2026-11-13|Epic 4|Story 3\.14b/;

function specStates(): string[] {
  const text = readFileSync(EXPERIENCE, "utf8");
  const start = text.indexOf("## State Patterns");
  const end = text.indexOf("\n## ", start + 5);
  const section = text.slice(start, end < 0 ? undefined : end);
  return [...section.matchAll(/^\| \*\*(.+?)\*\* \|/gm)].map((m) => m[1]);
}

// The name must be the title of a live it()/test() call: .skip and .todo are
// rejected, and so are comments or strings elsewhere in the file. A title that
// sits in an it.each table does not count (cite a plain it instead).
function hasLiveTest(source: string, name: string): boolean {
  return source.split(/\r?\n/).some((line) => {
    const code = line.trimStart();
    if (!/^(it|test)\(/.test(code)) return false;
    return code.slice(code.indexOf("(") + 1).trimStart().startsWith(JSON.stringify(name));
  });
}

type Row = { state: string; scope: string; injection: string; check: string };

function matrixRows(): Row[] {
  return readFileSync(join(WEB_ROOT, "tests/state-matrix.md"), "utf8")
    .split(/\r?\n/)
    .filter((line) => line.startsWith("|"))
    .slice(2) // header + separator
    .map((line) => {
      const [state, scope, injection, check] = line
        .slice(1, -1)
        .split(" | ")
        .map((cell) => cell.trim());
      return { state, scope, injection, check };
    });
}

describe("state matrix", () => {
  const rows = matrixRows();

  it("has exactly one row per State Patterns state", () => {
    const expected = specStates();
    expect(expected.length).toBeGreaterThan(30);
    const names = rows.map((row) => row.state);
    expect(names.filter((n, i) => names.indexOf(n) !== i)).toEqual([]);
    expect(expected.filter((n) => !names.includes(n))).toEqual([]);
    expect(names.filter((n) => !expected.includes(n))).toEqual([]);
  });

  it("fills Injection and Check and states a valid scope on every row", () => {
    for (const row of rows) {
      expect(row.injection, `${row.state}: injection`).toBeTruthy();
      expect(row.check, `${row.state}: check`).toBeTruthy();
      if (row.scope === "in") {
        expect(row.injection, `${row.state}: injection`).not.toBe("n/a");
        expect(row.check, `${row.state}: check`).not.toBe("n/a");
      }
      if (row.scope !== "in") {
        expect(row.scope, `${row.state}: scope`).toMatch(/^out: /);
        expect(row.scope, `${row.state}: owner decision`).toMatch(OUT_REASON);
      }
    }
  });

  it("cites an existing test for every in-scope state", () => {
    const problems: string[] = [];
    for (const row of rows.filter((r) => r.scope === "in")) {
      for (const cite of row.check.split("<br>")) {
        const [path, name] = cite.split(" :: ").map((part) => part.trim());
        const file = join(WEB_ROOT, path ?? "");
        if (!path || !name || !existsSync(file)) {
          problems.push(`${row.state}: missing file or name in "${cite}"`);
        } else if (!hasLiveTest(readFileSync(file, "utf8"), name)) {
          problems.push(`${row.state}: no live it()/test() titled "${name}" in ${path}`);
        }
      }
    }
    expect(problems).toEqual([]);
  });
});
