import AxeBuilder from "@axe-core/playwright";
import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";

// Story 3.10b surface A: a signed-in question streams through the wait block
// into the neutral terminal placeholder at the 320px reflow floor and desktop.

const QUESTION =
  "Tôi muốn đơn phương chấm dứt hợp đồng lao động thì cần báo trước bao lâu?";
const FINAL_TEXT = "Mọi ý dưới đây đều có trong điều luật được trích.";
const ANNOUNCEMENT = "Đã có câu trả lời. Nhãn: Đủ căn cứ.";

async function reset(request: APIRequestContext) {
  const response = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario: "success" },
  });
  expect(response.ok()).toBe(true);
}

async function expectNoSeriousAxe(page: Page) {
  const results = await new AxeBuilder({ page }).analyze();
  const serious = results.violations.filter(
    (violation) =>
      violation.impact === "serious" || violation.impact === "critical",
  );
  const summary = serious.map(({ id, impact, nodes }) => ({
    id,
    impact,
    targets: nodes.map((node) => node.target),
  }));
  expect(summary, JSON.stringify(summary, null, 2)).toEqual([]);
}

async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

test("reduced motion swaps the spinner for the static glyph", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");

  const textarea = page.getByLabel("Câu hỏi của bạn");
  await textarea.fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

  const wait = page.getByRole("status").filter({ hasText: "Đang tra cứu" });
  await expect(wait).toBeVisible();
  await expect(wait.locator('svg[class*="animate-spin"]')).toBeHidden();
  await expect(wait.locator('svg[class*="motion-reduce:block"]')).toBeVisible();
});

for (const width of [320, 1280]) {
  test(`signed-in ask streams to a grounded placeholder at ${width}px`, async ({
    context,
    page,
    request,
  }) => {
    await reset(request);
    await signInAs(context, "user");
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");

    const textarea = page.getByLabel("Câu hỏi của bạn");
    await expect(textarea).toBeVisible();
    await textarea.fill(QUESTION);
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

    // The turn opens, the composer clears and keeps focus, and the wait block
    // shows only the two phase strings.
    await expect(page.getByText(QUESTION, { exact: true })).toBeVisible();
    await expect(textarea).toHaveValue("");
    await expect(textarea).toBeFocused();
    const wait = page.getByRole("status").filter({ hasText: "Đang tra cứu" });
    await expect(wait).toBeVisible();
    await expect(wait).toContainText("Đang tra cứu");
    await expect(wait).toContainText("Đang kiểm tra căn cứ");

    await expect(
      page.getByText("Điều luật đang được xem xét"),
    ).toBeVisible();
    await expect(page.getByText(FINAL_TEXT)).toBeVisible();
    await expect(
      page.getByRole("main").getByText("Đủ căn cứ", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Đang tra cứu")).toHaveCount(0);
    await expect(page.locator('div[role="status"].sr-only')).toHaveText(
      ANNOUNCEMENT,
    );
    await expect(textarea).toBeFocused();

    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);
  });
}
