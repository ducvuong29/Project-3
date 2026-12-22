import { expect, test, type Page } from "@playwright/test";
import { signInAs } from "./admin-fixtures";
import { expectNoSeriousAxe } from "./axe";

// Story 3.10a surface A: the guest home must work at the 320px reflow floor
// and at desktop width without horizontal page scroll.

async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

async function gotoGuestHome(page: Page) {
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: /^Lĩnh vực · / }),
  ).toBeVisible();
}

for (const width of [320, 1280]) {
  test(`guest home is complete, axe-clean and unscrolled at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 900 });
    await gotoGuestHome(page);

    await expect(
      page.getByText("Căn Cứ", { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "Bạn muốn tra cứu điều gì?",
      }),
    ).toBeVisible();
    await expect(
      page.getByText("Dữ liệu pháp luật cập nhật đến 01/10/2026"),
    ).toBeVisible();
    for (const question of [
      "Ly hôn thì con 5 tuổi ở với ai?",
      "Nhà mua trước khi cưới có phải chia khi ly hôn không?",
      "Cho bạn vay tiền không có giấy tờ thì có đòi được không?",
      "Bố mất không để lại di chúc thì tài sản chia thế nào?",
    ]) {
      await expect(page.getByRole("button", { name: question })).toBeVisible();
    }
    await expect(
      page.getByRole("region", { name: "Cách đọc nhãn ở đầu mỗi câu trả lời" }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Lĩnh vực · Tất cả" }),
    ).toBeVisible();
    // Deferred auth: the real composer with one send control plus the header
    // sign-in link; no login control inside the input.
    await expect(
      page.getByRole("textbox", { name: "Câu hỏi của bạn" }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Đăng nhập để gửi câu hỏi" }),
    ).toBeVisible();
    await expect(page.getByRole("link", { name: "Đăng nhập" })).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Gửi câu hỏi", exact: true }),
    ).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: "Tài khoản" }),
    ).toHaveCount(0);
    await expect(page.getByText("☰")).toHaveCount(0);

    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxe(page);
  });
}

test("a guest send holds the question and domain; login returns prefilled without auto-send", async ({
  context,
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await gotoGuestHome(page);

  const question = "Tôi muốn ly hôn thì cần làm gì?";
  await page.getByLabel("Câu hỏi của bạn").fill(question);
  await page.getByRole("button", { name: /^Lĩnh vực · / }).click();
  await page.getByRole("button", { name: "Lao động", exact: true }).click();
  await page.getByRole("button", { name: "Đăng nhập để gửi câu hỏi" }).click();

  // G3 shows the held question, the chosen domain and the return note.
  await expect(page).toHaveURL(/\/auth\/login$/);
  await expect(
    page.getByRole("heading", { name: "Câu hỏi đang giữ" }),
  ).toBeVisible();
  await expect(page.getByText(question)).toBeVisible();
  await expect(page.getByText("Lĩnh vực: Lao động")).toBeVisible();

  const draft = await page.evaluate(() =>
    JSON.parse(window.sessionStorage.getItem("auth.draft") ?? "null"),
  );
  expect(draft).toMatchObject({ question, domain: "lao_dong", returnTo: "/" });

  // The fake backend has no password endpoint, so the session cookie lands
  // the way it would right after a real sign-in; loading G3 then routes the
  // visitor back to the held question.
  await signInAs(context, "user");
  await page.goto("/auth/login");

  const textarea = page.getByLabel("Câu hỏi của bạn");
  await expect(page).toHaveURL(`http://localhost:${process.env.E2E_PORT ?? "3000"}/`);
  await expect(textarea).toHaveValue(question);
  await expect(
    page.getByRole("button", { name: "Lĩnh vực · Lao động" }),
  ).toBeVisible();
  await expect(textarea).toBeFocused();
  // The held question is never auto-sent.
  await expect(page.getByRole("article")).toHaveCount(0);
  // And the draft is consumed exactly once.
  expect(
    await page.evaluate(() => window.sessionStorage.getItem("auth.draft")),
  ).toBeNull();
});

test("the help button opens the legend dialog; Escape and Đóng close it", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await gotoGuestHome(page);

  const help = page.getByRole("button", {
    name: "Giải thích các nhãn tin cậy",
  });
  const dialog = page.getByRole("dialog");

  await help.click();
  await expect(dialog).toBeVisible();
  await expect(
    dialog.getByRole("heading", {
      name: "Cách đọc nhãn ở đầu mỗi câu trả lời",
    }),
  ).toBeVisible();
  for (const label of ["Đủ căn cứ", "Một phần", "Không đủ căn cứ"]) {
    await expect(dialog.getByText(label, { exact: true })).toBeVisible();
  }

  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();

  await help.click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Đóng" }).click();
  await expect(dialog).toBeHidden();
});

test("the guest header keeps brand, date and sign-in on one row without a tagline", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 900 });
  await gotoGuestHome(page);
  const tagline = page.getByText("Hỏi luật, biết rõ phần nào có căn cứ");
  await expect(tagline).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Giải thích các nhãn tin cậy" }),
  ).toBeVisible();

  await page.setViewportSize({ width: 1280, height: 900 });
  await expect(tagline).toHaveCount(0);
  const brand = await page.getByText("Căn Cứ", { exact: true }).boundingBox();
  const date = await page
    .getByText("Dữ liệu pháp luật cập nhật đến 01/10/2026")
    .boundingBox();
  expect(brand).not.toBeNull();
  expect(date).not.toBeNull();
  const brandCenter = brand!.y + brand!.height / 2;
  const dateCenter = date!.y + date!.height / 2;
  expect(Math.abs(brandCenter - dateCenter)).toBeLessThan(10);
});
