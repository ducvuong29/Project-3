import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { BACKEND_ORIGIN } from "./admin-fixtures";
import { crossOriginRequests, googleFontRequests } from "./requests";

// UX-DR17 platform constraints, proven at runtime against `next start`.

const ROUTES = [
  "/",
  "/auth/register",
  "/auth/verify-email",
  "/auth/login",
  "/auth/forgot-password",
  "/auth/reset-password",
];

async function collectRequests(page: Page, route = "/"): Promise<string[]> {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  await page.goto(route, { waitUntil: "networkidle" });
  return urls;
}

test("auth entry pages keep their content inside accessible landmarks", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  for (const route of ["/auth/login", "/auth/register", "/auth/forgot-password"]) {
    await page.goto(route);
    // The auth brand link's name states its destination ("Căn Cứ, về trang hỏi đáp").
    await expect(page.getByRole("banner").getByRole("link", { name: /^Căn Cứ/ })).toBeVisible();
    const result = await new AxeBuilder({ page }).withRules(["region"]).analyze();
    expect(result.violations.map((issue) => issue.id), route).toEqual([]);
  }
});

test("no request reaches Google Fonts", async ({ page }) => {
  const urls = await collectRequests(page);
  const offenders = googleFontRequests(urls);
  expect(offenders, `Google Fonts requests: ${offenders.join(", ")}`).toEqual([]);
});

for (const route of ROUTES) {
  test(`every non-API request is same-origin on ${route}`, async ({
    page,
    baseURL,
  }) => {
    const urls = await collectRequests(page, route);
    const origin = new URL(baseURL!).origin;
    // The FastAPI service is a first-party origin by architecture (AD-3); this
    // guard is about fonts, assets and third-party hosts.
    const offenders = crossOriginRequests(urls, origin).filter(
      (url) => new URL(url).origin !== BACKEND_ORIGIN,
    );
    expect(offenders, `cross-origin requests: ${offenders.join(", ")}`).toEqual([]);
  });
}

test("every loaded font source is same-origin", async ({ page }) => {
  await collectRequests(page);
  const sources = await page.evaluate(async () => {
    await document.fonts.ready;
    const found: string[] = [];
    const walk = (rules: CSSRuleList) => {
      for (const rule of Array.from(rules)) {
        if (rule instanceof CSSFontFaceRule) {
          const src = rule.style.getPropertyValue("src");
          for (const match of src.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)) {
            found.push(new URL(match[1], document.baseURI).href);
          }
        } else if ("cssRules" in rule) {
          walk((rule as CSSGroupingRule).cssRules);
        }
      }
    };
    for (const sheet of Array.from(document.styleSheets)) walk(sheet.cssRules);
    return { found, faces: document.fonts.size };
  });
  expect(sources.faces, "no FontFace registered").toBeGreaterThan(0);
  expect(sources.found.length, "no @font-face source found").toBeGreaterThan(0);
  const origin = new URL(page.url()).origin;
  const offenders = crossOriginRequests(sources.found, origin);
  expect(offenders, `cross-origin font sources: ${offenders.join(", ")}`).toEqual([]);
});

test("no service worker and no web manifest", async ({ page }) => {
  await collectRequests(page);
  const registrations = await page.evaluate(async () =>
    (await navigator.serviceWorker.getRegistrations()).length,
  );
  expect(registrations).toBe(0);
  await expect(page.locator('link[rel="manifest"]')).toHaveCount(0);
});

for (const route of ROUTES) {
  test(`body font-size is 16px at 360x800 on ${route}`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await page.goto(route, { waitUntil: "networkidle" });
    const size = await page.evaluate(
      () => getComputedStyle(document.body).fontSize,
    );
    expect(size).toBe("16px");
  });
}
