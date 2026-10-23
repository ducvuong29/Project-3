import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const GLOBALS_CSS = readFileSync(
  fileURLToPath(new URL("../../app/globals.css", import.meta.url)),
  "utf8",
);

const withoutComments = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");

/** Declarations of every top-level `<header> { ... }` block (no nested braces expected). */
export function blocks(css: string, header: RegExp): Record<string, string>[] {
  const source = withoutComments(css);
  const re = new RegExp(`(?:^|\\n)\\s*${header.source}\\s*\\{([^{}]*)\\}`, "g");
  return [...source.matchAll(re)].map((match) => {
    const declarations: Record<string, string> = {};
    for (const decl of match[1].matchAll(/(--[\w*-]+)\s*:\s*([^;]+);/g)) {
      declarations[decl[1]] = decl[2].trim();
    }
    return declarations;
  });
}

export const root = blocks(GLOBALS_CSS, /:root/)[0];
export const theme = blocks(GLOBALS_CSS, /@theme/)[0];
export const themeInline = blocks(GLOBALS_CSS, /@theme inline/)[0];

/** Resolve `var(--x)` chains inside :root down to a literal. */
export function resolve(name: string, scope: Record<string, string> = root): string {
  const value = scope[name];
  if (value === undefined) throw new Error(`${name} is not defined in :root`);
  const ref = value.match(/^var\((--[\w-]+)\)$/);
  return ref ? resolve(ref[1], scope) : value;
}
