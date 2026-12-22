import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";
import { expectNoSeriousAxe } from "./axe";

// Story 3.10b surface A: a signed-in question streams through the wait block
// into the answer card, and failures and non-Vietnamese turns stay neutral, at the
// 320px reflow floor and desktop.

const QUESTION =
  "Tôi muốn đơn phương chấm dứt hợp đồng lao động thì cần báo trước bao lâu?";
const FINAL_TEXT = "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.";
const ANNOUNCEMENT = "Đã có câu trả lời. Nhãn: Đủ căn cứ.";

async function reset(request: APIRequestContext, scenario = "success") {
  const response = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario },
  });
  expect(response.ok()).toBe(true);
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

  const wait = page.locator('[data-slot="step-progress"]');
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
    await expect(
      page.locator("main p").getByText(QUESTION, { exact: true }),
    ).toBeVisible();
    await expect(textarea).toHaveValue("");
    await expect(textarea).toBeFocused();
    const wait = page.locator('[data-slot="step-progress"]');
    await expect(wait).toBeVisible();
    await expect(wait).toContainText("Đang tra cứu");
    await expect(wait).toContainText("Đang soạn câu trả lời");

    await expect(page.getByText("Điều luật đang được xem xét")).toBeVisible();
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
      card.getByRole("heading", {
        level: 3,
        name: "Báo trước khi chấm dứt hợp đồng",
      }),
    ).toBeVisible();
    await expect(
      card.getByRole("heading", { level: 3, name: "Ngoại lệ cần lưu ý" }),
    ).toBeVisible();
    await expect(
      card.getByRole("heading", { level: 3, name: "Chưa tìm thấy căn cứ" }),
    ).toBeVisible();
    await expect(card.getByText("Hiểu câu hỏi là:")).toBeVisible();
    await expect(
      card.getByText(
        "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn.",
      ),
    ).toBeVisible();
    await expect(
      page.getByText("Đã tra 2 điều luật · Dựa trên 1 điều luật được trích"),
    ).toBeVisible();
    await expect(textarea).toBeFocused();

    // Real Esc closes the shared help dialog and returns focus to the header "?"
    // (the card no longer carries its own help button).
    const help = page.getByRole("button", { name: "Giải thích các nhãn tin cậy" });
    await help.click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText(
      "Nhãn này không có nghĩa là câu trả lời đúng",
    );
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
      failure.getByRole("heading", {
        level: 2,
        name: "Chưa trả lời được, thử lại",
      }),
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
    // The h1 (top bar) repeats the first question; the bubble is the <p>.
    await expect(page.locator("main p").getByText(QUESTION, { exact: true })).toHaveCount(1);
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

// Story 3.12b: citation chips and the source viewer.

async function askAndGetChip(
  page: Page,
  context: Parameters<typeof signInAs>[0],
  request: APIRequestContext,
  width: number,
  scenario = "success",
) {
  await reset(request, scenario);
  await signInAs(context, "user");
  await page.setViewportSize({ width, height: 900 });
  await page.goto("/");
  await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  const chip = page.getByRole("button", { name: /Mở nguồn\.$/ }).first();
  await expect(chip).toBeVisible();
  return chip;
}

test("opens a late cited clause inside the reading pane", async ({ context, page, request }) => {
  const chip = await askAndGetChip(page, context, request, 1280);
  await page.route("**/v1/articles/**", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    const prefix = "Đoạn minh họa trước phần được trích.\n".repeat(100);
    await route.fulfill({ response, json: {
      ...body,
      text: prefix + body.text,
      clause_span: {
        ...body.clause_span,
        start_char: body.clause_span.start_char + prefix.length,
        end_char: body.clause_span.end_char + prefix.length,
      },
    } });
  });
  await chip.click();
  const pane = page.getByRole("region", { name: "Nội dung điều luật" });
  await expect(pane.locator("[data-cited-clause]")).toBeInViewport();
  // Opening moves focus to the panel heading; closing returns it to the chip.
  await expect(
    page
      .getByRole("complementary", { name: "Nguồn được trích" })
      .locator("[data-source-heading]"),
  ).toBeFocused();
});

for (const width of [360, 1024, 1280]) {
  test(`citation chip opens the source viewer at ${width}px`, async ({
    context,
    page,
    request,
  }) => {
    const chip = await askAndGetChip(page, context, request, width);
    const box = await chip.boundingBox();
    expect(box!.width).toBeGreaterThanOrEqual(24);
    expect(box!.height).toBeGreaterThanOrEqual(24);
    await chip.focus();
    await chip.click();
    // Opening moves focus to the panel heading (column and drawer alike).
    if (width >= 1280) {
      await expect(
        page
          .getByRole("complementary", { name: "Nguồn được trích" })
          .locator("[data-source-heading]"),
      ).toBeFocused();
    } else {
      const opened = page.getByRole("dialog", { name: /Điều 36/ });
      await expect(opened.locator("[data-source-heading]")).toBeFocused();
    }
    const region = page.getByRole("region", { name: "Nội dung điều luật" });
    await expect(region).toBeVisible();
    await expect(region.locator("[data-cited-clause]")).toHaveCount(1);
    await expect(page.getByText("Còn hiệu lực")).toBeVisible();

    // Keyboard scrolling of the focusable region.
    await region.focus();
    await page.keyboard.press("PageDown");
    await expect
      .poll(() => region.evaluate((node) => node.scrollTop))
      .toBeGreaterThan(0);

    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);

    if (width >= 1280) {
      await expect(
        page.getByRole("complementary", { name: "Nguồn được trích" }),
      ).toBeVisible();
      await expect(chip).toHaveAttribute("aria-pressed", "true");
      await expect(page.getByText("Nguồn đang xem")).toBeVisible();
      await expect
        .poll(() => region.evaluate((node) => node.scrollTop))
        .toBeGreaterThan(0);
      await chip.click();
      await expect(chip).toBeFocused();
      await expect
        .poll(() => region.evaluate((node) => node.scrollTop))
        .toBe(0);
      // Composer -> source panel in tab order.
      await page.getByRole("button", { name: "Gửi câu hỏi" }).focus();
      await page.keyboard.press("Tab");
      await expect(page.getByRole("button", { name: "Đóng" })).toBeFocused();
      await page.keyboard.press("Tab");
      await expect(region).toBeFocused();
    } else {
      const dialog = page.getByRole("dialog", { name: /Điều 36/ });
      await expect(dialog).toBeVisible();
      // The open modal hides the page from the accessibility tree: find the
      // chip by its label, not by role.
      await expect(
        page.locator('button[aria-label$="Mở nguồn."]').first(),
      ).toHaveAttribute("aria-haspopup", "dialog");
      // Tab never reaches page content behind the modal (the browser UI may
      // take focus at the end of the cycle; the document then has no active
      // element beyond body).
      for (let i = 0; i < 8; i += 1) {
        await page.keyboard.press("Tab");
        expect(
          await page.evaluate(() => {
            const el = document.activeElement;
            return !el || el === document.body || !!el.closest('dialog, [role="dialog"]');
          }),
        ).toBe(true);
      }
      await page.keyboard.press("Escape");
      await expect(dialog).toBeHidden();
      await expect(chip).toBeFocused();
    }
  });
}

test("chips keep at least 8px between each other", async ({
  context,
  page,
  request,
}) => {
  await askAndGetChip(page, context, request, 360, "ask-partial");
  const boxes = await page
    .getByRole("button", { name: /Mở nguồn\.$/ })
    .evaluateAll((nodes) =>
      nodes.map((node) => {
        const r = node.getBoundingClientRect();
        return { l: r.left, r: r.right, t: r.top, b: r.bottom };
      }),
    );
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) {
      const a = boxes[i];
      const b = boxes[j];
      const gapX = Math.max(b.l - a.r, a.l - b.r);
      const gapY = Math.max(b.t - a.b, a.t - b.b);
      expect(Math.max(gapX, gapY)).toBeGreaterThanOrEqual(8);
    }
  }
});

test("source states: deleted, error with retry, expired", async ({
  context,
  page,
  request,
}) => {
  let chip = await askAndGetChip(
    page,
    context,
    request,
    1280,
    "source-deleted",
  );
  await chip.click();
  await expect(
    page.getByRole("paragraph").filter({ hasText: "Tài liệu đã bị xóa" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Mở PDF gốc/ })).toHaveCount(0);

  chip = await askAndGetChip(page, context, request, 1280, "source-error");
  await chip.click();
  await expect(
    page
      .getByRole("paragraph")
      .filter({ hasText: "Không tải được nguồn. Thử lại." }),
  ).toBeVisible();
  await reset(request);
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(
    page.getByRole("region", { name: "Nội dung điều luật" }),
  ).toBeVisible();

  chip = await askAndGetChip(page, context, request, 1280, "source-expired");
  await chip.click();
  await expect(page.getByText("Hết hiệu lực")).toBeVisible();
  await expect(page.getByRole("link", { name: /Mở PDF gốc/ })).toBeVisible();
});

test("PDF action refetches the signed url once after a 403 probe", async ({
  context,
  page,
  request,
}) => {
  const chip = await askAndGetChip(
    page,
    context,
    request,
    1280,
    "pdf-403-once",
  );
  await chip.click();
  const link = page.getByRole("link", { name: /Mở PDF gốc/ });
  await expect(link).toBeVisible();
  // Headless Chromium downloads PDFs instead of rendering them, so assert the
  // tab's navigation request (not the Range probe) targets the fresh url.
  const navigation = context.waitForEvent(
    "request",
    (req) =>
      req.url().includes("/storage/doc.pdf?n=2") && !req.headers()["range"],
  );
  await link.click();
  await navigation;
});

test("PDF action closes the tab and reports an error after two 403 probes", async ({
  context,
  page,
  request,
}) => {
  const chip = await askAndGetChip(
    page,
    context,
    request,
    1280,
    "pdf-403-always",
  );
  await chip.click();
  const link = page.getByRole("link", { name: /Mở PDF gốc/ });
  await expect(link).toBeVisible();
  const popupPromise = context.waitForEvent("page");
  await link.click();
  const popup = await popupPromise;
  await popup.waitForEvent("close");
  await expect(
    page
      .getByRole("paragraph")
      .filter({ hasText: "Không mở được PDF gốc. Thử lại." }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Nội dung điều luật" }),
  ).toBeVisible();
});

test("crossing into the column closes the open dialog without moving focus", async ({
  context,
  page,
  request,
}) => {
  const chip = await askAndGetChip(page, context, request, 1100);
  // The open modal hides the page from the accessibility tree, so look the
  // chip up by its label rather than by role.
  const chipEl = page.locator('button[aria-label$="Mở nguồn."]').first();
  await chip.click();
  const dialog = page.getByRole("dialog", { name: /Điều 36/ });
  await expect(dialog).toBeVisible();
  // 900 and 1100 share the overlay contract: a resize keeps it open.
  await page.setViewportSize({ width: 900, height: 900 });
  await expect(dialog).toBeVisible();
  await expect(chipEl).not.toBeFocused();

  await page.setViewportSize({ width: 1300, height: 900 });
  await expect(dialog).toBeHidden();
  await expect(chipEl).not.toBeFocused();
  await expect(
    page.getByRole("complementary", { name: "Nguồn được trích" }),
  ).toBeVisible();
  await expect(chip).toHaveAttribute("aria-pressed", "true");
});

test("desktop has no source column until a citation opens, and the rail is a full-height flush column", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");

  const aside = page.getByRole("complementary", { name: "Nguồn được trích" });
  await expect(aside).toHaveCount(0);
  const nav = page.getByRole("navigation", { name: "Lịch sử trò chuyện" });
  // The brand sits at the top of the rail (its second visible-text twin is
  // hidden in the top bar); the rail is a flush 280px column, full height.
  const brand = page.getByText("Căn Cứ", { exact: true }).locator("visible=true");
  await expect(brand).toHaveCount(1);
  const rail = (await nav.locator("xpath=../..").boundingBox())!;
  expect(Math.abs(rail.width - 280)).toBeLessThanOrEqual(1);
  expect(rail.x).toBe(0);
  expect(rail.y).toBe(0);
  expect(Math.abs(rail.height - 900)).toBeLessThanOrEqual(1);
  expect(
    await nav
      .locator("xpath=../..")
      .evaluate((node) => getComputedStyle(node).borderRightWidth),
  ).toBe("1px");
  const brandBox = (await brand.boundingBox())!;
  expect(brandBox.y).toBeLessThan(rail.y + 48);
  // The slim top bar starts where the rail ends and holds no brand or filter.
  const bar = (await page.getByRole("banner").boundingBox())!;
  expect(Math.abs(bar.x - 280)).toBeLessThanOrEqual(1);
  expect(bar.height).toBeLessThan(80);

  await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("article")).toBeVisible();
  // An answer alone does not open the column; the conversation keeps its width.
  await expect(aside).toHaveCount(0);
  const wide = await page.locator("main").boundingBox();
  expect(wide!.width).toBeGreaterThanOrEqual(719);

  const chip = page.getByRole("button", { name: /Mở nguồn\.$/ }).first();
  await chip.click();
  await expect(aside).toBeVisible();
  const narrow = await page.locator("main").boundingBox();
  expect(narrow!.width).toBeGreaterThanOrEqual(511);
  expect(narrow!.width).toBeLessThan(wide!.width);
  const column = await aside.boundingBox();
  expect(column!.width).toBeGreaterThanOrEqual(379);
  expect(column!.width).toBeLessThanOrEqual(521);

  await aside.getByRole("button", { name: "Đóng" }).click();
  await expect(aside).toHaveCount(0);
  await expect(chip).toBeFocused();
  await expect(chip).not.toHaveAttribute("aria-pressed", "true");
  const restored = await page.locator("main").boundingBox();
  expect(restored!.width).toBe(wide!.width);
});

test("a new answer scrolls into view and focus stays in the composer", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const textarea = page.getByLabel("Câu hỏi của bạn");
  await textarea.fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  const article = page.getByRole("article");
  await expect(article).toBeVisible();
  await expect
    .poll(async () => {
      const box = await article.boundingBox();
      return box !== null && box.y >= -1 && box.y < 844;
    })
    .toBe(true);
  await expect(textarea).toBeFocused();
});

test("composer chrome: filter above the input, one disclaimer line, data notice only while empty", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");

  const textarea = page.getByLabel("Câu hỏi của bạn");
  const group = page.getByRole("button", { name: /^Lĩnh vực · / });
  await expect(group).toBeVisible();
  await expect(page.getByRole("banner").getByRole("button", { name: /^Lĩnh vực · / })).toHaveCount(0);
  const groupBox = (await group.boundingBox())!;
  const inputBox = (await textarea.boundingBox())!;
  // The control sits in the composer footer, below the text field.
  expect(groupBox.y).toBeGreaterThanOrEqual(inputBox.y + inputBox.height - 1);

  const notice = page.getByText(/^Câu hỏi được xử lý qua một số dịch vụ bên thứ ba/);
  const disclaimer = page.getByText("Thông tin pháp luật, không phải tư vấn pháp lý.");
  // Visible once on the empty conversation; the hint line is not on screen.
  await expect(notice.locator("visible=true")).toHaveCount(1);
  const hint = await page
    .locator("#citizen-question-hint")
    .evaluate((node) => node.getBoundingClientRect().width);
  expect(hint).toBeLessThanOrEqual(1);
  await expect(textarea).toHaveAccessibleDescription(
    "Enter để gửi, Shift+Enter để xuống dòng",
  );

  await textarea.fill(QUESTION);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("article")).toBeVisible();
  await expect(notice.locator("visible=true")).toHaveCount(0);
  await expect(disclaimer.locator("visible=true").last()).toBeVisible();
});
