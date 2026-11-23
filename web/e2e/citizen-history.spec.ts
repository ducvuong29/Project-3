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
  await expect(
    page.getByText("Tôi muốn nghỉ việc thì cần báo trước bao lâu?"),
  ).toBeVisible();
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
    // No thread yet, so no new-conversation action.
    await expect(page.getByRole("button", { name: NEW_CONVERSATION })).toHaveCount(0);
    await ask(page);
    await expect(page).toHaveURL(new RegExp(`/\\?c=${ASKED}$`));

    await page.reload();
    await expect(page.getByText(QUESTION, { exact: true })).toBeVisible();
    await expect(page.getByRole("article")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);

    await page.getByRole("button", { name: NEW_CONVERSATION }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByText(QUESTION, { exact: true })).toHaveCount(0);
    await expect(page.getByRole("article")).toHaveCount(0);
    await expect(page.getByLabel("Câu hỏi của bạn")).toBeFocused();
    await expect(page.getByRole("button", { name: NEW_CONVERSATION })).toHaveCount(0);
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
