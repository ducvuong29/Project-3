import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const eslint = new ESLint({ cwd: process.cwd() });

async function violations(code: string): Promise<number> {
  const [result] = await eslint.lintText(code, { filePath: "components/sample.ts" });
  return result.messages.filter((m) => m.ruleId === "no-restricted-syntax").length;
}

describe("contract names stay in lib/api-types", () => {
  it.each([
    ["interface", "interface AskRequest { question: string }"],
    ["type alias", "type Citation = { id: string };"],
    ["class", "class Usage {}"],
    ["enum", "enum Part { A }"],
    ["exported event type", "export type AskEventFinal = {};"],
    ["import from elsewhere", 'import { Part } from "./types";'],
    ["import type from elsewhere", 'import type { AskEvent } from "../shared";'],
    ["inline type import", 'import { type Usage } from "@/lib/other";'],
    ["aliased import", 'import { Foo as Citation } from "./foo";'],
    ["default import", 'import Part from "./part";'],
    ["re-export from elsewhere", 'export { Citation } from "./citation";'],
    ["type re-export from elsewhere", 'export type { AskRequest } from "./req";'],
    ["export star from elsewhere", 'export * from "./contracts";'],
  ])("rejects %s", async (_label, code) => {
    expect(await violations(code)).toBeGreaterThan(0);
  });

  it.each([
    ["alias import", 'import type { AskRequest, Citation } from "@/lib/api-types";'],
    ["relative import", 'import type { Usage } from "../lib/api-types";'],
    ["re-export from api-types", 'export type { AskEvent } from "@/lib/api-types";'],
    ["export star from api-types", 'export * from "@/lib/api-types";'],
    ["unrelated names", "interface Partial2 {} type Parts = string; class Usages {}"],
    ["other import", 'import { Partition } from "./partition";'],
  ])("allows %s", async (_label, code) => {
    expect(await violations(code)).toBe(0);
  });

  it("does not lint the generated file", async () => {
    expect(await eslint.isPathIgnored("lib/api-types.ts")).toBe(true);
  });
});
