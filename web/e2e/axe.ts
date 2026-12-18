import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

// One WCAG 2.2 AA axe pass shared by every e2e spec. An allowlist entry needs
// an owner-approved reason; it is empty on purpose.
export const AXE_TAGS = [
  "wcag2a",
  "wcag2aa",
  "wcag21a",
  "wcag21aa",
  "wcag22aa",
];

export type AxeAllow = { rule: string; reason: string };
export const AXE_ALLOWLIST: readonly AxeAllow[] = [];

// Entry animations (fade/blur-in stagger) are mid-opacity for a moment, which
// axe reads as low contrast. Measure the settled page.
async function settle(page: Page) {
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((a) => Number.isFinite(a.effect?.getComputedTiming().endTime ?? 0))
        .map((a) => a.finished.catch(() => undefined)),
    ),
  );
  await page.waitForTimeout(600);
}

export async function expectNoSeriousAxe(page: Page) {
  await settle(page);
  const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  const allowed = new Set(AXE_ALLOWLIST.map((entry) => entry.rule));
  const serious = results.violations.filter(
    (violation) =>
      (violation.impact === "serious" || violation.impact === "critical") &&
      !allowed.has(violation.id),
  );
  const summary = serious.map(({ id, impact, nodes }) => ({
    id,
    impact,
    targets: nodes.map((node) => node.target),
  }));
  expect(summary, JSON.stringify(summary, null, 2)).toEqual([]);
}
