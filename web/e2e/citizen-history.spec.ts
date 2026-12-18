import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";
import { expectNoSeriousAxe } from "./axe";

// Phase 3 of the UX pass: a stored conversation reopens from /account or from
// `/?c=<id>`, a reload keeps the active conversation, and "Cuộc trò chuyện mới"
// starts over.

const STORED = "50000000-0000-4000-8000-000000000001";
const ASKED = "50000000-0000-4000-8000-000000000002";
const QUESTION =
  "Tôi muốn đơn phương chấm dứt hợp đồng lao động thì cần báo trước bao lâu?";
const NEW_CONVERSATION = "Cuộc trò chuyện mới";

async function reset(request: APIRequestContext, scenario = "success") {
  const response = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario },
  });
  expect(response.ok()).toBe(true);
}

async function ask(page: Page) {
  await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(page.getByRole("article")).toBeVisible();
}

test("a history row on /account reopens its conversation", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.goto("/account");
  const link = page.getByRole("link", { name: /Nghỉ việc cần báo trước/ });
  await expect(link).toHaveAttribute("href", `/?c=${STORED}`);
  await expectNoSeriousAxe(page);

  await link.click();
  await expect(page).toHaveURL(new RegExp(`/\\?c=${STORED}$`));
  const storedQuestion = "Tôi muốn nghỉ việc thì cần báo trước bao lâu?";
  // The h1 is the title in the slim top bar; the content has no second copy
  // of it besides the user bubble.
  const title = page.locator("header").getByRole("heading", {
    level: 1,
    name: storedQuestion,
  });
  await expect(title).toBeVisible();
  await expect(title).toHaveAttribute("title", storedQuestion);
  await expect(page.locator("main").getByRole("heading", { level: 1 })).toHaveCount(0);
  await expect(page.locator("main").getByText(storedQuestion)).toHaveCount(1);
  await expect(page).toHaveTitle(`${storedQuestion} · Căn Cứ`);
  const card = page.getByRole("article");
  await expect(card.getByText("Đủ căn cứ", { exact: true })).toBeVisible();
  await expect(
    card.getByText("Người lao động phải báo trước theo loại hợp đồng."),
  ).toBeVisible();
  await expect(page.getByText("Chưa trả lời được, thử lại")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(page.getByRole("button", { name: NEW_CONVERSATION })).toBeVisible();
  await expectNoSeriousAxe(page);
});

test("a failed turn in a stored conversation can be retried", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.goto(`/?c=${STORED}`);
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByRole("article")).toHaveCount(2);
  await expect(page.getByText("Chưa trả lời được, thử lại")).toHaveCount(0);
});

for (const width of [1440, 390]) {
  test(`reload keeps the conversation and new conversation clears it at ${width}px`, async ({
    context,
    page,
    request,
  }) => {
    await reset(request);
    await signInAs(context, "user");
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    // From 1024px the rail always offers it; below, only a thread does.
    const newButtons = width >= 1024 ? 1 : 0;
    await expect(page.getByRole("button", { name: NEW_CONVERSATION })).toHaveCount(
      newButtons,
    );
    await ask(page);
    await expect(page).toHaveURL(new RegExp(`/\\?c=${ASKED}$`));

    await page.reload();
    const thread = page.locator("main");
    await expect(thread.locator("p").getByText(QUESTION, { exact: true })).toBeVisible();
    await expect(page.getByRole("article")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);

    await page.getByRole("button", { name: NEW_CONVERSATION }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(thread.locator("p").getByText(QUESTION, { exact: true })).toHaveCount(0);
    await expect(page.getByRole("article")).toHaveCount(0);
    await expect(page.getByLabel("Câu hỏi của bạn")).toBeFocused();
    await expect(page.getByRole("button", { name: NEW_CONVERSATION })).toHaveCount(
      newButtons,
    );
    await expect(page.locator('div[role="status"].sr-only')).toHaveText(
      "Đã bắt đầu cuộc trò chuyện mới.",
    );

    await page.reload();
    await expect(page.getByRole("article")).toHaveCount(0);
  });
}

test("a conversation that is gone explains itself and recovers", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "conversation-missing");
  await signInAs(context, "user");
  await page.goto(`/?c=${STORED}`);
  await expect(page.getByText("Không mở được cuộc trò chuyện này")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expectNoSeriousAxe(page);
  await expect(
    page.getByRole("link", { name: "Xem lịch sử trò chuyện" }),
  ).toHaveAttribute("href", "/account");

  await page.getByRole("button", { name: NEW_CONVERSATION }).first().click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Không mở được cuộc trò chuyện này")).toHaveCount(0);
});

test("a network or server error offers retry", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "conversation-error-once");
  await signInAs(context, "user");
  await page.goto(`/?c=${STORED}`);
  await expect(page.getByText("Chưa mở được cuộc trò chuyện")).toBeVisible();
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByRole("article")).toBeVisible();
});

test("opening shows a loading state and leaves focus alone", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "conversation-slow");
  await signInAs(context, "user");
  await page.goto(`/?c=${STORED}`);
  await expect(
    page.getByRole("status").filter({ hasText: "Đang mở cuộc trò chuyện" }),
  ).toBeVisible();
  await expect(page.getByRole("article")).toBeVisible();
  await expect(page.getByLabel("Câu hỏi của bạn")).not.toBeFocused();
  await expect(page.locator('div[role="status"].sr-only')).toHaveText(
    "Đã mở lại cuộc trò chuyện.",
  );
});

test("a malformed id is ignored", async ({ context, page, request }) => {
  await reset(request);
  await signInAs(context, "user");
  await page.goto("/?c=not-a-uuid");
  await expect(page.getByLabel("Câu hỏi của bạn")).toBeVisible();
  await expect(page.getByText("Không mở được cuộc trò chuyện này")).toHaveCount(0);
});

// Story 3.15: the history rail (>= 1024px) and drawer (< 1024px).

test("the rail opens an older conversation without asking, and back returns", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "history-many");
  await signInAs(context, "user");
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`/?c=${STORED}`);
  const nav = page.getByRole("navigation", { name: "Lịch sử trò chuyện" });
  await expect(nav.getByRole("link", { name: /Nghỉ việc cần báo trước/ })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(page.getByRole("complementary", { name: "Nguồn được trích" })).toHaveCount(0);
  await expectNoSeriousAxe(page);

  const asked: string[] = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/v1/ask")) asked.push(r.url());
  });
  await nav.getByRole("link", { name: /Đăng ký kết hôn/ }).click();
  await expect(page).toHaveURL(/\/\?c=50000000-0000-4000-8000-000000000003$/);
  await expect(page.getByText("Cần tờ khai đăng ký kết hôn")).toBeVisible();
  await expect(page.locator("main p").getByText("Tôi muốn nghỉ việc thì cần báo trước bao lâu?")).toHaveCount(0);
  await expect(nav.getByRole("link", { name: /Đăng ký kết hôn/ })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  // The h1 and the tab title follow the open conversation.
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Đăng ký kết hôn cần giấy tờ gì?",
  );
  await expect(page).toHaveTitle("Đăng ký kết hôn cần giấy tờ gì? · Căn Cứ");
  // The stored answer matches its rail label (both "Đủ căn cứ").
  await expect(nav.getByRole("link", { name: /Đăng ký kết hôn/ })).toContainText(
    "Đủ căn cứ",
  );
  expect(asked).toEqual([]);
  await expectNoSeriousAxe(page);

  await page.goBack();
  await expect(page).toHaveURL(new RegExp(`/\?c=${STORED}$`));
  await expect(page.locator("main p").getByText("Tôi muốn nghỉ việc thì cần báo trước bao lâu?")).toBeVisible();
  await expect(page.getByText("Cần tờ khai đăng ký kết hôn")).toHaveCount(0);
  await page.goForward();
  await expect(page.getByText("Cần tờ khai đăng ký kết hôn")).toBeVisible();
});

test("a new conversation appears at the top of the rail after its first answer", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Lịch sử trò chuyện" });
  await expect(nav.getByRole("link")).toHaveCount(1);
  await ask(page);
  await expect(nav.getByRole("link")).toHaveCount(2);
  await expect(nav.getByRole("link").first()).toHaveAttribute("aria-current", "page");
});

test("deleting the open conversation from the rail leaves it", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "history-many");
  await signInAs(context, "user");
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`/?c=${STORED}`);
  await expect(page.getByRole("article")).toBeVisible();
  const nav = page.getByRole("navigation", { name: "Lịch sử trò chuyện" });
  await nav.getByRole("button", { name: /Tùy chọn cho cuộc trò chuyện Nghỉ việc/ }).click();
  await page.getByRole("menuitem", { name: "Xóa cuộc trò chuyện" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Xóa cuộc trò chuyện" }).click();
  await expect(nav.getByRole("link")).toHaveCount(1);
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("article")).toHaveCount(0);
});

test("below 1024px the history is a drawer that closes on selection", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "history-many");
  await signInAs(context, "user");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Lịch sử trò chuyện" })).toHaveCount(0);

  const open = page.getByRole("button", { name: "Mở lịch sử trò chuyện" });
  await open.click();
  const drawer = page.getByRole("dialog", { name: "Lịch sử trò chuyện" });
  await expect(drawer).toBeVisible();
  await expectNoSeriousAxe(page);
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
  await expect(open).toBeFocused();

  await open.click();
  await drawer.getByRole("link", { name: /Đăng ký kết hôn/ }).click();
  await expect(drawer).toBeHidden();
  await expect(page.getByText("Cần tờ khai đăng ký kết hôn")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await expect(page).toHaveURL(/\?c=50000000-0000-4000-8000-000000000003$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
});

test("a stored answer shows its replay line; a newer corpus offers a re-ask that keeps the old answer", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "corpus-newer");
  await signInAs(context, "user");
  await page.goto(`/?c=${STORED}`);
  const replayLine = page.getByText("Trả lời ngày 02/11/2026 · dữ liệu đến 01/10/2026");
  await expect(replayLine).toBeVisible();
  // The line and the re-ask button sit in the answer card's footer.
  const footer = page.getByRole("article").locator("footer");
  await expect(footer.getByText("Trả lời ngày 02/11/2026 · dữ liệu đến 01/10/2026")).toBeVisible();
  await expect(footer.getByRole("button", { name: "Hỏi lại với dữ liệu mới" })).toBeVisible();
  await expect(footer.getByText("không phải tư vấn pháp lý")).toBeVisible();
  await expectNoSeriousAxe(page);

  const asked: string[] = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/v1/ask")) asked.push(r.postData() ?? "");
  });
  await page.getByRole("button", { name: "Hỏi lại với dữ liệu mới" }).click();
  await expect(page.getByRole("article")).toHaveCount(2);
  expect(asked).toHaveLength(1);
  expect(JSON.parse(asked[0]!)).toMatchObject({
    question: "Tôi muốn nghỉ việc thì cần báo trước bao lâu?",
    domain: null,
    conversation_id: STORED,
  });
  // Both the old answer and the new one are on screen.
  await expect(
    page.getByText("Người lao động phải báo trước theo loại hợp đồng."),
  ).toBeVisible();
});

test("the current corpus offers no re-ask", async ({ context, page, request }) => {
  await reset(request);
  await signInAs(context, "user");
  await page.goto(`/?c=${STORED}`);
  await expect(
    page.getByText("Trả lời ngày 02/11/2026 · dữ liệu đến 01/10/2026"),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Hỏi lại với dữ liệu mới" }),
  ).toHaveCount(0);
});
