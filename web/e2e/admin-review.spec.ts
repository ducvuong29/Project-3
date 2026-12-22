import { expect, test } from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";
import { expectNoSeriousAxe } from "./axe";

test("an admin approves a batch and sees the per-item failure", async ({
  context,
  page,
  request,
}) => {
  const reset = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario: "success" },
  });
  expect(reset.ok()).toBe(true);
  await signInAs(context, "admin");
  await page.goto("/admin/review");

  await expect(page.getByRole("heading", { level: 1, name: "Văn bản mới" })).toBeVisible();
  await expect(page.getByText("Luật Thử nghiệm Một")).toBeVisible();
  await expect(page.getByText("Đã có", { exact: true })).toBeVisible();
  await expectNoSeriousAxe(page);

  await page.getByRole("checkbox", { name: "Chọn tất cả văn bản trên trang này" }).check();
  await page.getByRole("button", { name: "Duyệt", exact: true }).click();
  await page
    .getByRole("alertdialog")
    .getByRole("button", { name: "Duyệt", exact: true })
    .click();

  const result = page.getByRole("status", { name: "Kết quả xử lý" });
  await expect(result).toContainText("Đã duyệt 1 văn bản.");
  await expect(result).toContainText("Chọn “Thay thế” để duyệt bản mới.");
});

test("approving an in-corpus document needs the replace checkbox", async ({
  context,
  page,
  request,
}) => {
  await request.post(`${BACKEND_ORIGIN}/__reset`, { data: { scenario: "success" } });
  await signInAs(context, "admin");
  await page.goto("/admin/review");

  await page
    .getByRole("checkbox", { name: "Chọn văn bản 82/2024/QH15" })
    .check();
  await page.getByRole("button", { name: "Duyệt", exact: true }).click();
  const dialog = page.getByRole("alertdialog");
  const replace = dialog.getByRole("checkbox", {
    name: "Thay thế văn bản đang có trong hệ thống",
  });
  await expect(replace).not.toBeChecked();
  await replace.check();

  const approve = page.waitForRequest(
    (req) => req.url().endsWith("/crawl-candidates/approve") && req.method() === "POST",
  );
  await dialog.getByRole("button", { name: "Duyệt", exact: true }).click();
  expect(JSON.parse((await approve).postData() ?? "{}")).toMatchObject({ replace: true });
  await expect(page.getByRole("status", { name: "Kết quả xử lý" })).toContainText(
    "Đã duyệt 1 văn bản.",
  );
});

test("a filter lands in the URL and the row opens a preview panel", async ({
  context,
  page,
  request,
}) => {
  await request.post(`${BACKEND_ORIGIN}/__reset`, { data: { scenario: "success" } });
  await signInAs(context, "admin");
  await page.goto("/admin/review");

  await page.getByLabel("Lĩnh vực gợi ý").selectOption("lao_dong");
  await expect(page).toHaveURL(/domain=lao_dong/);

  await page.getByRole("button", { name: /Luật Thử nghiệm Một/ }).click();
  await expect(page.getByText("Điều 1. Phạm vi điều chỉnh")).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Xem toàn văn trên Cổng Pháp luật quốc gia" }),
  ).toHaveAttribute("rel", "noopener noreferrer");
});
