// Token lint: fails on color literals outside app/globals.css and on var(--x)
// references that nothing defines. Standalone (no ESLint). Usage:
//   node scripts/lint-tokens.mjs [--root <web dir>]
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SCAN_DIRS = ["app", "components", "hooks", "lib"];
const SCAN_EXT = /\.(m?js|jsx|ts|tsx|css)$/;
const GLOBALS = "app/globals.css";

// Hex colors (3/4/6/8 digits, not part of an identifier or an &#123; entity),
// and color functions; the function check also catches Tailwind arbitrary values.
const HEX = /(?<![\w&])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w])/g;
const COLOR_FN = /\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\(/gi;
const VAR_REF = /var\(\s*(--[\w-]+)/g;

function walk(dir, out = []) {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (SCAN_EXT.test(name)) out.push(full);
  }
  return out;
}

const stripComments = (text) => text.replace(/\/\*[\s\S]*?\*\//g, "");

function definedTokens(root) {
  const defined = new Set();
  const globals = path.join(root, GLOBALS);
  if (existsSync(globals)) {
    for (const m of stripComments(readFileSync(globals, "utf8")).matchAll(/(--[\w-]+)\s*:/g)) defined.add(m[1]);
  }
  const layout = path.join(root, "app/layout.tsx");
  if (existsSync(layout)) {
    for (const m of stripComments(readFileSync(layout, "utf8")).replace(/^\s*\/\/.*$/gm, "").matchAll(/variable\s*:\s*["'](--[\w-]+)["']/g)) {
      defined.add(m[1]);
    }
  }
  return defined;
}

export function lintTokens(root) {
  const defined = definedTokens(root);
  const problems = [];
  for (const dir of SCAN_DIRS) {
    for (const file of walk(path.join(root, dir))) {
      const rel = path.relative(root, file).split(path.sep).join("/");
      const isGlobals = rel === GLOBALS;
      readFileSync(file, "utf8")
        .split(/\r?\n/)
        .forEach((line, index) => {
          const at = `${rel}:${index + 1}`;
          if (!isGlobals) {
            for (const m of line.matchAll(HEX)) problems.push(`${at}: color literal ${m[0]}`);
            for (const m of line.matchAll(COLOR_FN)) problems.push(`${at}: color literal ${m[0]}`);
          }
          for (const m of line.matchAll(VAR_REF)) {
            if (!defined.has(m[1]) && !/^--(?:tw|radix)-/.test(m[1])) {
              problems.push(`${at}: undefined token var(${m[1]})`);
            }
          }
        });
    }
  }
  return problems;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const flag = process.argv.indexOf("--root");
  const root =
    flag >= 0
      ? path.resolve(process.argv[flag + 1])
      : path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const problems = lintTokens(root);
  if (problems.length > 0) {
    console.error(problems.join("\n"));
    console.error(`lint:tokens failed with ${problems.length} problem(s)`);
    process.exit(1);
  }
  console.log("lint:tokens OK");
}
