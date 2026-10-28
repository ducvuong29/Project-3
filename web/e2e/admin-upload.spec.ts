import AxeBuilder from "@axe-core/playwright";
import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";

const STAGES = [
  "Tải và kiểm tra tệp",
  "Phân tích và chia đoạn",
  "Tạo chỉ mục",
  "Kiểm tra và hoàn tất",
];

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

async function choosePdf(page: Page) {
  await page.locator('input[type="file"]').setInputFiles({
    name: "bo-luat-lao-dong.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4\n%%EOF\n"),
  });
}

async function fillMetadata(page: Page) {
  await page.getByLabel("Tên văn bản").fill("Bộ luật Lao động");
  await page.getByLabel("Số hiệu", { exact: true }).fill("45/2019/QH14");
  await page.getByLabel("Loại văn bản").selectOption("luat");
  await expect(page.getByLabel("Lĩnh vực")).toBeEnabled();
  await page.getByLabel("Lĩnh vực").selectOption("lao_dong");
  await page.getByLabel("Ngày ban hành").fill("2019-11-20");
  await page.getByLabel("Ngày có hiệu lực").fill("2020-01-01");
}

test("the admin dashboard shows only the empty state and passes axe", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");

  const documentCalls: string[] = [];
  page.on("request", (req) => {
    if (req.url().startsWith(`${BACKEND_ORIGIN}/v1/documents`)) {
      documentCalls.push(`${req.method()} ${req.url()}`);
    }
  });

  await page.goto("/admin");

  await expect(
    page.getByRole("heading", { level: 1, name: "Văn bản trong kho" }),
  ).toBeVisible();
  await expect(page.getByText("Chưa có dữ liệu để hiển thị.")).toBeVisible();
  await expect(
    page
      .getByRole("main")
      .getByRole("link", { name: "Tải văn bản lên" }),
  ).toHaveAttribute("href", "/admin/upload");
  await expect(page.locator("table")).toHaveCount(0);
  await expectNoSeriousAxe(page);
  // Story 2.8 owns the document list; this screen must not call the API.
  expect(documentCalls).toEqual([]);
});

test("the shell and form stack with no horizontal scroll below 1024", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");
  await page.setViewportSize({ width: 900, height: 900 });
  await page.goto("/admin/upload");
  await choosePdf(page);

  for (const width of [900, 720, 360]) {
    await page.setViewportSize({ width, height: 900 });
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    expect(overflow, `upload page overflow at ${width}px`).toBeLessThanOrEqual(
      0,
    );
  }

  await page.goto("/admin");
  for (const width of [900, 720, 360]) {
    await page.setViewportSize({ width, height: 900 });
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    expect(
      overflow,
      `dashboard overflow at ${width}px`,
    ).toBeLessThanOrEqual(0);
  }
});

test("the dropzone opens the picker from the keyboard", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");
  await page.goto("/admin/upload");

  const dropzone = page.getByRole("button", {
    name: "Kéo thả PDF vào đây hoặc chọn tệp",
  });
  const enterChooser = page.waitForEvent("filechooser");
  await dropzone.press("Enter");
  await (await enterChooser).setFiles({
    name: "bo-luat-lao-dong.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4\n%%EOF\n"),
  });
  await expect(page.getByText("bo-luat-lao-dong.pdf")).toBeVisible();

  await page.getByRole("button", { name: "Bỏ chọn tệp" }).press("Space");
  await expect(page.getByText("bo-luat-lao-dong.pdf")).toHaveCount(0);

  const spaceChooser = page.waitForEvent("filechooser");
  await dropzone.press("Space");
  await (await spaceChooser).setFiles({
    name: "bo-luat-lao-dong.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4\n%%EOF\n"),
  });
  await expect(page.getByText("bo-luat-lao-dong.pdf")).toBeVisible();
});

test("one PDF upload runs the pinned sequence and polls to Sẵn sàng", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "admin");

  const apiCalls: string[] = [];
  page.on("request", (req) => {
    if (req.method() === "OPTIONS") return;
    if (req.url().startsWith(BACKEND_ORIGIN)) {
      apiCalls.push(`${req.method()} ${new URL(req.url()).pathname}`);
    }
  });

  await page.goto("/admin/upload");
  await expect(
    page.getByRole("heading", { level: 1, name: "Tải văn bản lên" }),
  ).toBeVisible();
  await expectNoSeriousAxe(page);

  await choosePdf(page);
  await fillMetadata(page);

  const createRequest = page.waitForRequest(
    (req) =>
      req.method() === "POST" &&
      req.url() === `${BACKEND_ORIGIN}/v1/documents`,
  );
  await page.getByRole("button", { name: "Lưu và xử lý" }).click();
  const create = await createRequest;
  const body = create.postDataJSON() as Record<string, unknown>;
  expect(body).not.toHaveProperty("effective_status");
  expect(body).not.toHaveProperty("replaces_doc_id");
  expect(body).toMatchObject({
    title_vi: "Bộ luật Lao động",
    law_id: "45/2019/QH14",
    doc_type: "luat",
    domain: "lao_dong",
    issued_date: "2019-11-20",
    effective_date: "2020-01-01",
  });

  const indexOf = (match: (call: string) => boolean) =>
    apiCalls.findIndex(match);
  const check = indexOf((call) =>
    call.startsWith("GET /v1/documents/check"),
  );
  const uploadUrl = indexOf(
    (call) => call === "POST /v1/documents/upload-url",
  );
  const put = indexOf((call) =>
    call.startsWith("PUT /storage/v1/object/upload/"),
  );
  const createIndex = indexOf((call) => call === "POST /v1/documents");
  expect(check).toBeGreaterThanOrEqual(0);
  expect(uploadUrl).toBeGreaterThan(check);
  expect(put).toBeGreaterThan(uploadUrl);
  expect(createIndex).toBeGreaterThan(put);
  expect(
    apiCalls.filter((call) => call === "POST /v1/documents"),
  ).toHaveLength(1);

  const bar = page.getByRole("progressbar", { name: "Tiến trình xử lý" });
  await expect(bar).toBeVisible();
  for (const stage of STAGES) {
    await expect(page.getByText(stage, { exact: true })).toBeVisible();
  }
  await expect(bar).toHaveAttribute(
    "aria-valuetext",
    new RegExp(STAGES.join("|")),
  );

  await expect(page.getByText("Sẵn sàng", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await expect(bar).toHaveAttribute("aria-valuenow", "100");
  await expect(
    page.getByText("2 trang của tài liệu này chưa được lập chỉ mục"),
  ).toBeVisible();
  await expect(page).toHaveURL(/\/admin\/upload\?job=/);

  // A reload must resume the finished job from ?job=, not lose the result.
  await page.reload();
  await expect(page.getByText("Sẵn sàng", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await expect(bar).toHaveAttribute("aria-valuenow", "100");
});

test("a storage-full answer stops before creating a document", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "storage-full");
  await signInAs(context, "admin");

  let createCalls = 0;
  page.on("request", (req) => {
    if (
      req.method() === "POST" &&
      req.url() === `${BACKEND_ORIGIN}/v1/documents`
    ) {
      createCalls += 1;
    }
  });

  await page.goto("/admin/upload");
  await choosePdf(page);
  await fillMetadata(page);
  await page.getByRole("button", { name: "Lưu và xử lý" }).click();

  await expect(
    page.getByText(
      "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.",
    ),
  ).toBeVisible();
  await expect(page.getByRole("progressbar")).toHaveCount(0);
  expect(createCalls).toBe(0);
});

test("a same-number document asks before replacing and Escape sends nothing", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "duplicate-number");
  await signInAs(context, "admin");

  const uploadUrlCalls: string[] = [];
  page.on("request", (req) => {
    if (
      req.method() === "POST" &&
      req.url() === `${BACKEND_ORIGIN}/v1/documents/upload-url`
    ) {
      uploadUrlCalls.push(req.url());
    }
  });

  await page.goto("/admin/upload");
  await choosePdf(page);
  await fillMetadata(page);
  await page.getByRole("button", { name: "Lưu và xử lý" }).click();

  const dialog = page.locator("dialog:modal");
  await expect(dialog).toBeVisible();
  await expect(dialog).toHaveAccessibleName("Thay thế văn bản cũ?");
  await expect(
    dialog.getByText("Bộ luật Lao động (bản cũ)", { exact: false }),
  ).toBeVisible();

  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  expect(uploadUrlCalls).toHaveLength(0);
});

test("a signed-in user is redirected to the forbidden notice", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await context.clearCookies();
  await signInAs(context, "user");

  await page.goto("/admin");

  await expect(page).toHaveURL(/\?notice=forbidden$/);
  await expect(
    page
      .getByRole("alert")
      .filter({ hasText: "Bạn không có quyền truy cập trang này." }),
  ).toHaveText("Bạn không có quyền truy cập trang này.");
  await expect(page.locator("h1")).toBeFocused();
  await expect(
    page.getByRole("heading", { name: "Văn bản trong kho" }),
  ).toHaveCount(0);
});
