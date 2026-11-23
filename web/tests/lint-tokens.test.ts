import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { afterEach, describe, expect, it } from "vitest";

const SCRIPT = fileURLToPath(new URL("../scripts/lint-tokens.mjs", import.meta.url));
const WEB_ROOT = fileURLToPath(new URL("..", import.meta.url));

const GLOBALS = ":root { --cc-color-ok: #1E6B50; }\n@theme inline { --color-ok: var(--cc-color-ok); }\n";
const LAYOUT = 'const f = { variable: "--font-be-vietnam-pro" };\n';

const dirs: string[] = [];
afterEach(() => {
  while (dirs.length) rmSync(dirs.pop()!, { recursive: true, force: true });
});

function lint(files: Record<string, string>, args: string[] = []) {
  const root = mkdtempSync(path.join(tmpdir(), "lint-tokens-"));
  dirs.push(root);
  const all = { "app/globals.css": GLOBALS, "app/layout.tsx": LAYOUT, ...files };
  for (const [rel, content] of Object.entries(all)) {
    mkdirSync(path.dirname(path.join(root, rel)), { recursive: true });
    writeFileSync(path.join(root, rel), content);
  }
  const result = spawnSync(process.execPath, [SCRIPT, "--root", root, ...args], { encoding: "utf8" });
  return { status: result.status, output: result.stderr + result.stdout };
}

describe("lint:tokens", () => {
  it("passes on the real tree with zero design-debt warnings (strict)", () => {
    const result = spawnSync(process.execPath, [SCRIPT, "--root", WEB_ROOT, "--strict"], { encoding: "utf8" });
    expect(result.stderr + result.stdout).toContain("lint:tokens OK");
    expect(result.status).toBe(0);
  });

  it("passes on token-only sources", () => {
    const { status } = lint({
      "components/a.tsx":
        'export const A = () => <p className="bg-ok text-foreground" style={{ color: "var(--cc-color-ok)" }} />;\n',
      "app/x.css": "a { font-family: var(--font-be-vietnam-pro); transform: translate(var(--tw-x)); }\n",
    });
    expect(status).toBe(0);
  });

  it("flags a Tailwind arbitrary hex value with file:line", () => {
    const { status, output } = lint({
      "components/a.tsx": '// ok\nexport const A = () => <p className="bg-[#fff]" />;\n',
    });
    expect(status).toBe(1);
    expect(output).toContain("components/a.tsx:2");
  });

  it("flags an inline style hex literal", () => {
    const { status, output } = lint({
      "components/b.tsx": 'export const B = () => <p style={{ color: "#000" }} />;\n',
    });
    expect(status).toBe(1);
    expect(output).toContain("components/b.tsx:1");
  });

  it.each(["RGB(1 2 3)", "rgb(1 2 3)", "color-mix(in srgb, red, blue)", "lab(50 1 1)", "lch(50 1 1)", "oklab(0.5 0 0)", "hwb(1 2% 3%)", "color(srgb 1 0 0)", "rgba(0,0,0,.5)", "hsl(10 10% 10%)", "hsla(10,10%,10%,.5)", "oklch(0.5 0.1 200)"])(
    "flags %s outside globals.css",
    (literal) => {
      const { status, output } = lint({ "lib/c.ts": `export const c = "text-[${literal}]";\n` });
      expect(status).toBe(1);
      expect(output).toContain("lib/c.ts:1");
    },
  );

  it("allows color literals inside app/globals.css", () => {
    expect(lint({}).status).toBe(0);
  });

  it("flags an undefined var(--token) naming it", () => {
    const { status, output } = lint({
      "components/d.tsx": 'export const D = () => <p style={{ color: "var(--colour-ok)" }} />;\n',
    });
    expect(status).toBe(1);
    expect(output).toContain("components/d.tsx:1");
    expect(output).toContain("--colour-ok");
  });

  it("flags an undefined var(--token) inside css", () => {
    const { status, output } = lint({ "app/y.css": "a { color: var(--nope); }\n" });
    expect(status).toBe(1);
    expect(output).toContain("app/y.css:1");
  });

  it("scans hooks/ and .mjs files", () => {
    const hook = lint({ "hooks/use-x.ts": 'export const c = "#fff";\n' });
    expect(hook.status).toBe(1);
    expect(hook.output).toContain("hooks/use-x.ts:1");
    const mjs = lint({ "lib/x.mjs": 'export const c = "#fff";\n' });
    expect(mjs.status).toBe(1);
    expect(mjs.output).toContain("lib/x.mjs:1");
  });

  it("allows runtime var(--radix-*) variables", () => {
    expect(lint({ "components/r.tsx": 'const s = "w-[var(--radix-popover-trigger-width)]";\n' }).status).toBe(0);
  });

  it("does not count a definition that only appears in a comment", () => {
    const { status, output } = lint({
      "app/globals.css": GLOBALS + "/* --ghost: 1px; */\n",
      "components/g.tsx": 'const s = "var(--ghost)";\n',
    });
    expect(status).toBe(1);
    expect(output).toContain("--ghost");
  });

  it("runs strict from the npm script (CI calls `npm run lint:tokens`)", () => {
    const pkg = JSON.parse(readFileSync(path.join(WEB_ROOT, "package.json"), "utf8"));
    expect(pkg.scripts["lint:tokens"]).toContain("--strict");
  });

  describe("design debt", () => {
    const debt = {
      "components/h.tsx":
        'export const H = () => <p className="font-bold transition-all shadow-sm mt-[18px] animate-spin" />;\n',
    };

    it("warns without failing by default", () => {
      const { status, output } = lint(debt);
      expect(status).toBe(0);
      for (const text of ["font weight above 600", "transition-all", "shadow utility", "off the 4px grid", "looping animation"]) {
        expect(output).toContain(text);
      }
      expect(output).toContain("components/h.tsx:1");
    });

    it("fails with --strict", () => {
      expect(lint(debt, ["--strict"]).status).toBe(1);
    });

    it("accepts on-grid arbitrary values, named transitions and motion-reduce spinners", () => {
      const { status, output } = lint({
        "components/ok.tsx":
          'export const O = () => <p className="max-w-[420px] transition-colors font-semibold animate-spin motion-reduce:animate-none" />;\n',
      }, ["--strict"]);
      expect(output).not.toContain("warning");
      expect(status).toBe(0);
    });
  });
});
