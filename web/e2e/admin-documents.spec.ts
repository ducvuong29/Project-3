import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";
import { expectNoSeriousAxe } from "./axe";

const DOC_1 = "10000000-0000-4000-8000-000000000001";
const DOC_2 = "10000000-0000-4000-8000-000000000002";

const MENU_DOC_1 = "Thao tác với Bộ luật Lao động";
const DELETE_TITLE = "Xóa văn bản?";

async function reset(request: APIRequestContext, scenario = "success") {
  const response = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario },
  });
  expect(response.ok()).toBe(true);
}

test("the table renders its semantics, badges and header copy", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");
  await page.goto("/admin");

  await expect(
    page.getByRole("heading", { level: 1, name: "Văn bản trong kho" }),
  ).toBeVisible();
  await expect(
    page.getByText("Kho sản phẩm · dữ liệu pháp luật tính đến 01/10/2026."),
  ).toBeVisible();
  await expect(
    page.getByRole("main").getByRole("link", { name: "Tải văn bản lên" }),
  ).toHaveAttribute("href", "/admin/upload");

  const table = page.getByRole("table");
  await expect(table).toBeVisible();
  await expect(table.locator("caption")).toHaveText("Văn bản trong kho");

  const headers = table.locator('th[scope="col"]');
  await expect(headers).toHaveCount(6);
  await expect(headers.nth(0)).toHaveText("Văn bản");
  await expect(headers.nth(1)).toHaveText("Hiệu lực pháp lý");
  await expect(headers.nth(2)).toHaveText("Trạng thái xử lý");
  await expect(headers.nth(5)).toHaveText("Thao tác");

  const region = page.getByRole("region", { name: "Bảng văn bản" });
  await expect(region).toHaveAttribute("tabindex", "0");
  await region.focus();
  await expect(region).toBeFocused();

  await expect(page.locator(`tr#doc-${DOC_1}`)).toBeVisible();

  await expect(table.getByText("Còn hiệu lực")).toHaveCount(2);
  await expect(table.getByText("Hết hiệu lực")).toBeVisible();
  await expect(table.getByText("Chưa có hiệu lực")).toBeVisible();
  await expect(table.getByText("Sẵn sàng")).toHaveCount(2);
  const search = page.getByRole("searchbox", { name: "Tìm văn bản" });
  await search.fill("45/2019/qh14");
  await expect(table.locator("tbody tr")).toHaveCount(1);
  await search.fill("van ban khong khop");
  await expect(page.getByRole("status").filter({ hasText: "Chưa thấy văn bản phù hợp" })).toBeVisible();
  await page.getByRole("button", { name: "Xóa từ khóa" }).click();
  await expect(search).toHaveValue("");

  const processing = table.getByRole("link", {
    name: "Xem tiến trình xử lý của Luật Trọng tài",
  });
  await expect(processing).toHaveAttribute(
    "href",
    "/admin/upload?job=20000000-0000-4000-8000-000000000900",
  );

  const replacedRow = page.locator(`tr#doc-${DOC_2}`);
  await expect(replacedRow.locator("td").nth(2)).toHaveText("—Chưa có dữ liệu");

  await expect(
    table.getByText("Kiểm tra tìm kiếm: 2/2 đạt"),
  ).toBeVisible();
  await expect(
    table.getByText("Kiểm tra tìm kiếm: 0/2 cần kiểm tra"),
  ).toBeVisible();
  await expect(table.getByText(/Kiểm tra tìm kiếm:/)).toHaveCount(2);

  await expect(
    table.getByText("2 trang của tài liệu này chưa được lập chỉ mục"),
  ).toBeVisible();
  await expect(table.getByText("admin@example.test").first()).toBeVisible();
  await expect(table.getByText("28/10/2026").first()).toBeVisible();
  await expect(table.getByText("Từ 01/01/2020")).toBeVisible();
  await expect(page.getByText("Xử lý lỗi")).toHaveCount(0);

  await expectNoSeriousAxe(page);
});

test("the empty state offers the upload action and passes axe", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "documents-empty");
  await signInAs(context, "admin");
  await page.goto("/admin");

  await expect(page.getByText("Chưa có văn bản nào trong kho.")).toBeVisible();
  const uploadLinks = page
    .getByRole("main")
    .getByRole("link", { name: "Tải văn bản lên" });
  await expect(uploadLinks).toHaveCount(2);
  await expect(uploadLinks.nth(1)).toHaveAttribute("href", "/admin/upload");
  await expect(page.locator("table")).toHaveCount(0);
  await expectNoSeriousAxe(page);
});

test("delete cancels without a request, then removes the row and toasts", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");
  await page.goto("/admin");
  await expect(page.getByRole("table")).toBeVisible();

  const deleteRequests: string[] = [];
  page.on("request", (req) => {
    if (req.method() === "DELETE") deleteRequests.push(req.url());
  });

  const dialog = page.getByRole("alertdialog");
  await page.getByRole("button", { name: MENU_DOC_1 }).click();
  await page.getByRole("menuitem", { name: "Xóa văn bản" }).click();
  await expect(dialog).toBeVisible();
  await expect(dialog).toHaveAccessibleName(DELETE_TITLE);
  await expect(dialog).toContainText("Không thể hoàn tác");
  await expect(dialog.getByRole("button", { name: "Hủy" })).toBeFocused();
  await expectNoSeriousAxe(page);

  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(
    page.getByRole("button", { name: MENU_DOC_1 }),
  ).toBeFocused();
  expect(deleteRequests).toHaveLength(0);

  await page.getByRole("button", { name: MENU_DOC_1 }).click();
  await page.getByRole("menuitem", { name: "Xóa văn bản" }).click();
  await expect(dialog).toBeVisible();
  const deleted = page.waitForResponse(
    (response) =>
      response.request().method() === "DELETE" &&
      response.status() === 204,
  );
  await dialog.getByRole("button", { name: "Xóa văn bản" }).click();
  await deleted;

  await expect(page.locator(`tr#doc-${DOC_1}`)).toHaveCount(0);
  await expect(page.locator("tbody tr")).toHaveCount(3);
  await expect(page.getByText("Đã xóa văn bản.")).toBeVisible();
  expect(deleteRequests).toHaveLength(1);
});

test("a 409 job_running refreshes, re-disables the row and alerts", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "job-running");
  await signInAs(context, "admin");
  await page.goto("/admin");
  await expect(page.getByRole("table")).toBeVisible();

  let deleteCalls = 0;
  page.on("request", (req) => {
    if (req.method() === "DELETE") deleteCalls += 1;
  });

  const dialog = page.getByRole("alertdialog");
  await page.getByRole("button", { name: MENU_DOC_1 }).click();
  await page.getByRole("menuitem", { name: "Xóa văn bản" }).click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Xóa văn bản" }).click();

  const row = page.locator(`tr#doc-${DOC_1}`);
  await expect(
    row.getByRole("alert").filter({
      hasText: "Văn bản đang được xử lý, chưa thể xóa.",
    }),
  ).toBeVisible();
  await expect(
    row.getByRole("link", {
      name: "Xem tiến trình xử lý của Bộ luật Lao động",
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: MENU_DOC_1 }).click();
  await expect(page.getByRole("menuitem", { name: "Xóa văn bản" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  await page.keyboard.press("Escape");
  await expect(row).toBeVisible();
  expect(deleteCalls).toBe(1);
});

test("below 1024 the cards keep content, badges, the 44x44 target and the region", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");
  await page.goto("/admin");
  await expect(page.getByRole("table")).toBeVisible();

  for (const width of [900, 720, 360]) {
    await page.setViewportSize({ width, height: 900 });
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    expect(
      overflow,
      `documents page overflow at ${width}px`,
    ).toBeLessThanOrEqual(0);

    await expect(page.locator("table")).toBeHidden();
    const region = page.getByRole("region", { name: "Bảng văn bản" });
    await expect(region).toBeVisible();
    await expect(region).toHaveAttribute("tabindex", "0");

    const button = page.getByRole("button", { name: MENU_DOC_1 });
    await expect(button).toBeVisible();
    const box = await button.boundingBox();
    expect(box?.width ?? 0).toBeGreaterThanOrEqual(44);
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(44);

    await expect(region.getByText("Còn hiệu lực").first()).toBeVisible();
    await expect(
      region.getByText("Kiểm tra tìm kiếm: 2/2 đạt"),
    ).toBeVisible();

    await expect(
      region.getByRole("link", {
        name: "Xem tiến trình xử lý của Luật Trọng tài",
      }),
    ).toHaveAttribute(
      "href",
      "/admin/upload?job=20000000-0000-4000-8000-000000000900",
    );
    await expect(region.getByText("22/2026/QH15").first()).toBeVisible();
    // Secondary fields sit behind the per-card disclosure.
    await region
      .getByRole("button", { name: "Xem chi tiết" })
      .evaluateAll((nodes) => nodes.forEach((node) => (node as HTMLElement).click()));
    await expect(region.getByText("01/12/2026").first()).toBeVisible();
    await region
      .getByRole("button", { name: "Thao tác với Luật Trọng tài" })
      .click();
    await expect(
      page.getByRole("menuitem", { name: "Xóa văn bản" }),
    ).toHaveAttribute("aria-disabled", "true");
    await page.keyboard.press("Escape");
  }

  await expectNoSeriousAxe(page);

  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(page.getByRole("table")).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Bảng văn bản" }),
  ).toHaveAttribute("tabindex", "0");
});
