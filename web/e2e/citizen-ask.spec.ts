import AxeBuilder from "@axe-core/playwright";
import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";

// Story 3.10b surface A: a signed-in question streams through the wait block
// into the answer card, and failures and non-Vietnamese turns stay neutral, at the
// 320px reflow floor and desktop.

const QUESTION =
  "Tôi muốn đơn phương chấm dứt hợp đồng lao động thì cần báo trước bao lâu?";
const FINAL_TEXT = "Mọi ý dưới đây đều có trong điều luật được trích.";
const ANNOUNCEMENT = "Đã có câu trả lời. Nhãn: Đủ căn cứ.";

async function reset(request: APIRequestContext, scenario = "success") {
  const response = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario },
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
  test(`signed-in ask streams to an answer card at ${width}px`, async ({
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

for (const width of [320, 1280]) {
  test(`partial answer card renders parts, exception, gap and note at ${width}px`, async ({
    context,
    page,
    request,
  }) => {
    await reset(request, "ask-partial");
    await signInAs(context, "user");
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");

    const textarea = page.getByLabel("Câu hỏi của bạn");
    await textarea.fill(QUESTION);
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

    const card = page.getByRole("article");
    await expect(
      card.getByRole("heading", { level: 2, name: "Một phần" }),
    ).toBeVisible();
    await expect(
      card.getByRole("heading", { level: 3, name: "Báo trước khi chấm dứt hợp đồng" }),
    ).toBeVisible();
    await expect(
      card.getByRole("heading", { level: 3, name: "Ngoại lệ cần lưu ý" }),
    ).toBeVisible();
    await expect(
      card.getByRole("heading", { level: 3, name: "Chưa tìm thấy căn cứ" }),
    ).toBeVisible();
    await expect(card.getByText("Hiểu câu hỏi là:")).toBeVisible();
    await expect(
      card.getByText("Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn."),
    ).toBeVisible();
    await expect(
      page.getByText("Đã tra 2 điều luật · Đã kiểm tra căn cứ 3 ý"),
    ).toBeVisible();
    await expect(textarea).toBeFocused();

    // Real Esc closes the shared help dialog and returns focus to the card "?".
    const help = card.getByRole("button", { name: "Nhãn này nghĩa là gì?" });
    await help.click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText("Nhãn này không có nghĩa là câu trả lời đúng");
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(help).toBeFocused();

    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);
  });
}

for (const width of [320, 1280]) {
  test(`failure turn retries into the same slot at ${width}px`, async ({
    context,
    page,
    request,
  }) => {
    await reset(request, "ask-error-then-ok");
    await signInAs(context, "user");
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");

    const textarea = page.getByLabel("Câu hỏi của bạn");
    await textarea.fill(QUESTION);
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

    const failure = page.getByRole("main").getByRole("alert");
    await expect(
      failure.getByRole("heading", { level: 2, name: "Chưa trả lời được, thử lại" }),
    ).toBeVisible();
    await expect(
      failure.getByText("Chưa kiểm tra được căn cứ của câu trả lời."),
    ).toBeVisible();
    await expect(page.getByText("Thông báo lỗi từ máy chủ")).toHaveCount(0);
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);

    await textarea.fill("Bản nháp giữ nguyên");
    await failure.getByRole("button", { name: "Thử lại" }).click();

    await expect(page.getByText(FINAL_TEXT)).toBeVisible();
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
    await expect(page.getByText(QUESTION, { exact: true })).toHaveCount(1);
    await expect(textarea).toHaveValue("Bản nháp giữ nguyên");
    await expect(textarea).toBeFocused();
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);
  });

  test(`non-Vietnamese turn shows the message as plain text at ${width}px`, async ({
    context,
    page,
    request,
  }) => {
    await reset(request, "ask-non-vi");
    await signInAs(context, "user");
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");

    await page.getByLabel("Câu hỏi của bạn").fill("How do I divorce?");
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

    await expect(
      page
        .getByRole("main")
        .getByText("Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt."),
    ).toBeVisible();
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
    await expect(page.getByRole("article")).toHaveCount(0);
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);
  });
}
