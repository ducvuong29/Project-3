import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

// Any Latin letter carrying a Vietnamese diacritic, or a detached combining
// mark. The copy registries are the only places allowed to hold Vietnamese
// text; JSX files must reference them instead.
const VIETNAMESE = /[À-ưẠ-ỹ̀-ͯ]/;

const WEB_ROOT = fileURLToPath(new URL("../../", import.meta.url));
const REPO_ROOT = join(WEB_ROOT, "..");

// Rule 1 scope: every .ts/.tsx under app and components (tests, e2e and
// lib logic files are not scanned).
const JSX_DIRS = ["app", "components"];

const REGISTRIES = [
  join(WEB_ROOT, "lib/strings.ts"),
  join(WEB_ROOT, "lib/auth/strings.ts"),
  join(REPO_ROOT, "api/rag/messages_vi.py"),
];

// Rule 2: wording the product must never use (Voice and Tone, EXPERIENCE.md).
const FORBIDDEN_TERMS: readonly RegExp[] = [
  /luật không quy định/i,
  /chính xác/i,
  /độ tin cậy/i,
  /%/,
  /mới nhất/i,
];

// Rule 3: the trust glyphs plus an explicit owner-approved allowlist.
const TRUST_GLYPHS = new Set(["✅", "⚠", "❌"]);
const GLYPH_ALLOWLIST: ReadonlyArray<{
  file: string;
  glyph: string;
  reason: string;
}> = [
  {
    file: "api/rag/messages_vi.py",
    glyph: "ℹ",
    reason:
      "Owner 2026-11-13: neutral trust_summary.emoji, payload-only, never rendered by the web.",
  },
];

// Rule 4: locale formatters must use vi-VN or be allowlisted per file.
const FORMATTER = /toLocale(Date|Time)?String|Intl\.(DateTimeFormat|NumberFormat|RelativeTimeFormat)/;
const FORMATTER_DIRS = ["app", "components", "lib"];
const FORMATTER_ALLOWLIST: Readonly<Record<string, string>> = {
  "lib/format.ts": "formatDateICT itself: the one sanctioned date formatter",
  "lib/citizen/source.ts": "en-CA yields ISO dates for comparison, not display",
};

function sourceFiles(target: string): string[] {
  if (!statSync(target).isDirectory()) return [target];
  const files: string[] = [];
  for (const entry of readdirSync(target, { withFileTypes: true })) {
    const path = join(target, entry.name);
    if (entry.isDirectory()) files.push(...sourceFiles(path));
    else if (/\.tsx?$/.test(entry.name)) files.push(path);
  }
  return files;
}

function rel(file: string): string {
  return file.slice(REPO_ROOT.length + 1).replaceAll("\\", "/");
}

function scan(
  files: string[],
  test: (line: string) => string | null,
): string[] {
  const found: string[] = [];
  for (const file of files) {
    readFileSync(file, "utf8")
      .split(/\r?\n/)
      .forEach((line, index) => {
        const hit = test(line);
        if (hit) found.push(`${rel(file)}:${index + 1}: ${hit}`);
      });
  }
  return found;
}

const jsxFiles = () =>
  JSX_DIRS.flatMap((dir) => sourceFiles(join(WEB_ROOT, dir)));

function pictographs(line: string): string[] {
  return [...line.matchAll(/\p{Extended_Pictographic}/gu)].map((m) => m[0]);
}

describe("copy lint", () => {
  it("keeps every Vietnamese literal out of JSX source", () => {
    expect(
      scan(jsxFiles(), (line) => (VIETNAMESE.test(line) ? line.trim() : null)),
    ).toEqual([]);
  });

  it("keeps forbidden terms out of the registries", () => {
    expect(
      scan(REGISTRIES, (line) =>
        FORBIDDEN_TERMS.some((term) => term.test(line.normalize("NFC"))) ? line.trim() : null,
      ),
    ).toEqual([]);
  });

  it("allows only the trust glyphs and approved exceptions", () => {
    const found: string[] = [];
    for (const file of [...REGISTRIES, ...jsxFiles()]) {
      const allowed = GLYPH_ALLOWLIST.filter(
        (entry) => entry.file === rel(file) && entry.reason.length > 0,
      ).map((entry) => entry.glyph);
      readFileSync(file, "utf8")
        .split(/\r?\n/)
        .forEach((line, index) => {
          const bad = pictographs(line).filter(
            (glyph) => !TRUST_GLYPHS.has(glyph) && !allowed.includes(glyph),
          );
          if (bad.length) {
            found.push(`${rel(file)}:${index + 1}: ${bad.join(" ")} :: ${line.trim()}`);
          }
        });
    }
    expect(found).toEqual([]);
  });

  it("formats display dates and numbers only through vi-VN or allowlisted files", () => {
    const files = FORMATTER_DIRS.flatMap((dir) =>
      sourceFiles(join(WEB_ROOT, dir)),
    ).filter((file) => !(rel(file).slice(4) in FORMATTER_ALLOWLIST));
    expect(
      scan(files, (line) =>
        FORMATTER.test(line) && !line.includes('"vi-VN"') ? line.trim() : null,
      ),
    ).toEqual([]);
  });

  it("keeps exactly four untruncated sample questions", async () => {
    const { SAMPLE_QUESTIONS } = await import("@/lib/strings");
    expect(SAMPLE_QUESTIONS).toHaveLength(4);
    const sampleFiles = [
      "components/citizen/sample-question-button.tsx",
      "components/citizen/citizen-home.tsx",
      "app/page.tsx",
    ].map((file) => join(WEB_ROOT, file));
    expect(
      scan(sampleFiles, (line) =>
        /\btruncate\b|line-clamp|text-ellipsis/.test(line) ? line.trim() : null,
      ),
    ).toEqual([]);
  });

  it("documents a reason for every allowlist entry", () => {
    for (const entry of GLYPH_ALLOWLIST) expect(entry.reason).not.toBe("");
    for (const reason of Object.values(FORMATTER_ALLOWLIST))
      expect(reason).not.toBe("");
  });
});
