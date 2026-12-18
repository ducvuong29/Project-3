import {
  expect,
  test,
  type APIRequestContext,
  type BrowserContext,
  type Page,
} from "@playwright/test";

import { BACKEND_ORIGIN, signInAs } from "./admin-fixtures";
import { expectNoSeriousAxe } from "./axe";

// Story 3.14b: browser-level responsive, keyboard and accessibility checks for
// the citizen surfaces, against the fake backend. citizen-ask.spec.ts already
// proves the ask flow, the source viewer and the dialog contract; this file
// adds the viewport matrix, keyboard, back, focus, landmark, live-region,
// touch-target and reduced-motion checks.

const QUESTION =
  "Tôi muốn đơn phương chấm dứt hợp đồng lao động thì cần báo trước bao lâu?";
const CHIP = /Mở nguồn\.$/;
const WIDTHS = [320, 360, 768, 1024, 1280, 1366, 1440];

async function reset(request: APIRequestContext, scenario = "success") {
  const response = await request.post(`${BACKEND_ORIGIN}/__reset`, {
    data: { scenario },
  });
  expect(response.ok()).toBe(true);
}

type Setup = {
  context: BrowserContext;
  page: Page;
  request: APIRequestContext;
};

// Signed-in home with one answered turn; resolves once the answer card shows.
async function openAnswered(
  { context, page, request }: Setup,
  width: number,
  scenario = "success",
  height = 900,
) {
  await reset(request, scenario);
  await signInAs(context, "user");
  await page.setViewportSize({ width, height });
  await page.goto("/");
  await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  const chip = page.getByRole("button", { name: CHIP }).first();
  await expect(chip).toBeVisible();
  return chip;
}

async function horizontalOverflow(page: Page) {
  return page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
}

async function tokenColor(page: Page, token: string) {
  return page.evaluate((name) => {
    const probe = document.createElement("div");
    probe.style.color = `var(${name})`;
    document.body.append(probe);
    const color = getComputedStyle(probe).color;
    probe.remove();
    return color;
  }, token);
}

// Elements that stick out of the viewport or clip their own content. Content
// inside an inline scroll container is allowed to be wider.
async function overflowing(page: Page) {
  return page.evaluate(() => {
    const out: string[] = [];
    const width = window.innerWidth;
    for (const el of document.querySelectorAll("body *")) {
      const rect = el.getBoundingClientRect();
      if (rect.width <= 1 || rect.height <= 1) continue;
      const style = getComputedStyle(el);
      let inScroller = false;
      for (let p = el.parentElement; p; p = p.parentElement) {
        const overflow = getComputedStyle(p).overflowX;
        if (overflow === "auto" || overflow === "scroll") {
          inScroller = true;
          break;
        }
      }
      const label = `${el.tagName.toLowerCase()}.${String(el.getAttribute("class") ?? "").slice(0, 40)}`;
      if (!inScroller && (rect.right > width + 1 || rect.left < -1)) {
        out.push(`beyond viewport: ${label}`);
      }
      const clips = style.overflowX === "hidden" || style.overflowX === "clip";
      // An ellipsis is a deliberate truncation (the conversation title keeps
      // its full text in the title attribute), not a silent clip.
      const ellipsis = style.textOverflow === "ellipsis";
      if (clips && !ellipsis && el.scrollWidth > el.clientWidth + 1) {
        out.push(`clipped: ${label}`);
      }
    }
    return out;
  });
}

type Zone =
  | "skip"
  | "header"
  | "filters"
  | "rail"
  | "conversation"
  | "composer"
  | "source"
  | "other";

async function focusedZone(page: Page): Promise<Zone> {
  return page.evaluate((): Zone => {
    const el = document.activeElement;
    if (!el || el === document.body) return "other";
    if (el.getAttribute("href") === "#main") return "skip";
    if (el.closest("aside")) return "source";
    if (
      el.id === "citizen-question" ||
      el.getAttribute("aria-label") === "Gửi câu hỏi"
    ) {
      return "composer";
    }
    if (el.closest('[role="group"]')) return "filters";
    if (el.closest("header")) return "header";
    if (el.closest("nav")) return "rail";
    if (el.closest("main")) return "conversation";
    return "other";
  });
}

// ---------------------------------------------------------------- responsive

for (const width of WIDTHS) {
  test(`layout bands hold at ${width}px on guest home and an answered turn`, async ({
    context,
    page,
    request,
  }) => {
    await reset(request);
    await page.setViewportSize({ width, height: 700 });
    await page.goto("/");
    await expect(
      page.getByRole("group", { name: "Lĩnh vực pháp luật" }),
    ).toBeVisible();
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);

    if (width === 320) {
      // The filter row (in the composer toolbar) is one scrollable line, not
      // a clipped or wrapped block.
      const header = await page.evaluate(() => {
        const group = document.querySelector('[role="group"]')!;
        const node = group.closest<HTMLElement>("div.sticky")!;
        const tops = new Set(
          Array.from(group.children).map((child) =>
            Math.round(child.getBoundingClientRect().top),
          ),
        );
        // The chip row scrolls inside its own container on mobile; nothing
        // else may leave the viewport.
        const outside = Array.from(node.querySelectorAll("*")).filter((el) => {
          if (group.contains(el) && el !== group) return false;
          const r = el.getBoundingClientRect();
          return r.width > 0 && (r.left < -0.5 || r.right > innerWidth + 0.5);
        });
        return {
          outside: outside.length,
          rows: tops.size,
          groupScrolls: getComputedStyle(group).overflowX === "auto",
          scrolls: node.scrollWidth - node.clientWidth,
        };
      });
      expect(header.outside).toBe(0);
      expect(header.scrolls).toBeLessThanOrEqual(1);
      expect(header.rows).toBe(1);
      expect(header.groupScrolls).toBe(true);
    }

    await signInAs(context, "user");
    await page.goto("/");
    await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
    const chip = page.getByRole("button", { name: CHIP }).first();
    await expect(chip).toBeVisible();
    await chip.click();

    const viewportHeight = 700;
    if (width < 1024) {
      const sheet = page.getByRole("dialog", { name: /Điều 36/ });
      await expect(sheet).toBeVisible();
      const box = (await sheet.boundingBox())!;
      expect(box.height).toBeLessThanOrEqual(viewportHeight * 0.9 + 1);
      expect(box.width).toBeLessThanOrEqual(width + 1);
    } else if (width < 1280) {
      const panel = page.getByRole("dialog", { name: /Điều 36/ });
      await expect(panel).toBeVisible();
      const box = (await panel.boundingBox())!;
      expect(box.width).toBeGreaterThanOrEqual(379);
      expect(box.width).toBeLessThanOrEqual(521);
      expect(box.height).toBeGreaterThanOrEqual(viewportHeight - 1);
      await expect(page.locator("aside")).toHaveCount(0);
    } else {
      const aside = page.getByRole("complementary", {
        name: "Nguồn được trích",
      });
      await expect(aside).toBeVisible();
      await expect(page.getByRole("dialog")).toHaveCount(0);
      const asideBox = (await aside.boundingBox())!;
      expect(asideBox.width).toBeGreaterThanOrEqual(379);
      expect(asideBox.width).toBeLessThanOrEqual(521);
      const mainBox = (await page.locator("main").boundingBox())!;
      expect(mainBox.width).toBeLessThanOrEqual(721);
      expect(mainBox.width).toBeGreaterThanOrEqual(512);
    }
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);
  });
}

test("a long document name and a long question do not scroll or clip at 320px", async ({
  context,
  page,
  request,
}) => {
  const longName = `Luật ${"Siêu".repeat(30)} ${"về việc sửa đổi bổ sung nhiều điều ".repeat(4)}`;
  await page.route("**/v1/articles/**", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({
      response,
      json: { ...body, title_vi: longName, article_title: longName },
    });
  });
  await reset(request, "ask-partial");
  await signInAs(context, "user");
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/");
  const longQuestion = `${"Tôi muốn hỏi về hợp đồng lao động ".repeat(10)}${"x".repeat(120)}`;
  await page.getByLabel("Câu hỏi của bạn").fill(longQuestion);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  const chip = page.getByRole("button", { name: CHIP }).first();
  await expect(chip).toBeVisible();
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);
  expect(await overflowing(page)).toEqual([]);

  await chip.click();
  const sheet = page.getByRole("dialog", { name: /Siêu/ });
  await expect(sheet).toBeVisible();
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);
  expect(await overflowing(page)).toEqual([]);
});

// ---------------------------------------------------------------------- axe

test("axe: guest home", async ({ page, request }) => {
  await reset(request);
  await page.goto("/");
  await expect(
    page.getByRole("group", { name: "Lĩnh vực pháp luật" }),
  ).toBeVisible();
  await expectNoSeriousAxe(page);
});

test("axe: auth sign-in", async ({ page, request }) => {
  await reset(request);
  await page.goto("/auth/login");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expectNoSeriousAxe(page);
});

test("axe: signed-in answered turn", async ({ context, page, request }) => {
  await openAnswered({ context, page, request }, 360, "ask-partial");
  await expectNoSeriousAxe(page);
});

test("axe: source open as a sheet", async ({ context, page, request }) => {
  const chip = await openAnswered({ context, page, request }, 390);
  await chip.click();
  await expect(page.getByRole("dialog", { name: /Điều 36/ })).toBeVisible();
  await expectNoSeriousAxe(page);
});

test("axe: source open as a panel", async ({ context, page, request }) => {
  const chip = await openAnswered({ context, page, request }, 1100);
  await chip.click();
  await expect(page.getByRole("dialog", { name: /Điều 36/ })).toBeVisible();
  await expectNoSeriousAxe(page);
});

test("axe: source open in the column", async ({ context, page, request }) => {
  const chip = await openAnswered({ context, page, request }, 1300);
  await chip.click();
  await expect(
    page.getByRole("region", { name: "Nội dung điều luật" }),
  ).toBeVisible();
  await expectNoSeriousAxe(page);
});

test("axe: account page", async ({ context, page, request }) => {
  await reset(request);
  await signInAs(context, "user");
  await page.goto("/account");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expectNoSeriousAxe(page);
});

// ---------------------------------------------------------------- semantics

test("landmarks, headings and language on the citizen surfaces", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "vi");
  await expect(page.getByRole("banner")).toHaveCount(1);
  await expect(page.getByRole("main")).toHaveCount(1);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);

  await page.goto("/auth/login");
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);

  const chip = await openAnswered({ context, page, request }, 1300, "ask-partial");
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(page.getByRole("banner")).toHaveCount(1);
  await expect(page.getByRole("main")).toHaveCount(1);
  await chip.click();
  await expect(
    page.getByRole("complementary", { name: "Nguồn được trích" }),
  ).toBeVisible();

  const card = page.getByRole("article");
  const labelledby = await card.getAttribute("aria-labelledby");
  expect(labelledby).toBeTruthy();
  const label = card.locator(`[id="${labelledby}"]`);
  await expect(label).toHaveText("Một phần");
  expect(await label.evaluate((node) => node.tagName)).toBe("H2");
  await expect(card.getByRole("heading", { level: 3 }).first()).toBeVisible();

  await page.goto("/account");
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
});

test("stream status holds only the phases and focus stays in the composer", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  const textarea = page.getByLabel("Câu hỏi của bạn");
  await textarea.fill(QUESTION);
  const send = page.getByRole("button", { name: "Gửi câu hỏi" });
  await send.click();

  const wait = page.locator('[data-slot="step-progress"]');
  await expect(wait).toBeVisible();
  await expect(wait).toContainText("Đang tra cứu");
  await expect(wait).toContainText("Đang soạn câu trả lời");
  // The polite status carries only the current phase; the visible block is
  // aria-live="off" so each phase is announced once.
  await expect(
    page.getByRole("status").filter({ hasText: "Đang tra cứu" }),
  ).toHaveText("Đang tra cứu");
  await expect(textarea).toBeFocused();
  // Busy keeps focus: aria-disabled, never the disabled attribute.
  await expect(send).toHaveAttribute("aria-disabled", "true");
  expect(await send.getAttribute("disabled")).toBeNull();

  await expect(page.getByRole("article")).toBeVisible();
  await expect(page.locator('div[role="status"].sr-only')).toHaveText(
    "Đã có câu trả lời. Nhãn: Đủ căn cứ.",
  );
  await expect(send).not.toHaveAttribute("aria-disabled", "true");
  await expect(textarea).toBeFocused();
});

test("a failed ask renders role alert and announces the failure", async ({
  context,
  page,
  request,
}) => {
  await reset(request, "ask-error-then-ok");
  await signInAs(context, "user");
  await page.goto("/");
  await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toBeVisible();
  await expect(page.locator('div[role="status"].sr-only')).toHaveText(
    "Chưa trả lời được, thử lại",
  );
});

// ---------------------------------------------------------------- keyboard

test("skip link is the first stop and moves focus to main", async ({
  page,
  request,
}) => {
  await reset(request);
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  const skip = page.getByRole("link", { name: "Bỏ qua điều hướng" });
  const hidden = (await skip.boundingBox())!;
  expect(hidden.width).toBeLessThanOrEqual(1);

  await page.keyboard.press("Tab");
  await expect(skip).toBeFocused();
  const ring = await skip.evaluate((el) => {
    const style = getComputedStyle(el);
    return {
      width: style.outlineWidth,
      offset: style.outlineOffset,
      color: style.outlineColor,
    };
  });
  expect(ring).toEqual({
    width: "2px",
    offset: "2px",
    color: await tokenColor(page, "--cc-color-primary"),
  });
  const shown = (await skip.boundingBox())!;
  expect(shown.width).toBeGreaterThan(44);
  expect(shown.height).toBeGreaterThanOrEqual(44);

  await page.keyboard.press("Enter");
  const main = page.locator("main");
  await expect(main).toBeFocused();
  await expect(main).toHaveAttribute("tabindex", "-1");
});

test("tab order runs skip link, rail, header, conversation, composer field, filters, send, source", async ({
  context,
  page,
  request,
}) => {
  const chip = await openAnswered({ context, page, request }, 1280);
  await chip.click();
  await expect(
    page.getByRole("region", { name: "Nội dung điều luật" }),
  ).toBeVisible();

  await page.getByRole("link", { name: "Bỏ qua điều hướng" }).focus();
  const zones: Zone[] = ["skip"];
  for (let i = 0; i < 60 && zones.at(-1) !== "source"; i += 1) {
    await page.keyboard.press("Tab");
    const zone = await focusedZone(page);
    if (zone !== zones.at(-1)) zones.push(zone);
  }
  expect(zones).toEqual([
    "skip",
    "rail",
    "header",
    "conversation",
    "filters",
    "composer",
    "source",
  ]);
});

test("Enter submits, Shift+Enter inserts a newline, IME Enter never submits", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.goto("/");
  const textarea = page.getByLabel("Câu hỏi của bạn");
  await textarea.fill(QUESTION);
  await textarea.press("Shift+Enter");
  await expect(textarea).toHaveValue(`${QUESTION}\n`);
  await expect(page.locator('[data-slot="step-progress"]')).toHaveCount(0);
  await expect(page.getByRole("article")).toHaveCount(0);

  // An Enter that confirms an IME composition is not a send.
  await textarea.evaluate((node) => {
    node.dispatchEvent(
      new KeyboardEvent("keydown", {
        key: "Enter",
        isComposing: true,
        bubbles: true,
        cancelable: true,
      }),
    );
  });
  await expect(page.getByRole("article")).toHaveCount(0);

  await textarea.press("Enter");
  await expect(page.locator('[data-slot="step-progress"]')).toBeVisible();
  await expect(textarea).toHaveValue("");
  await expect(page.getByRole("article")).toBeVisible();
});

test("arrow keys move focus within the domain group", async ({
  page,
  request,
}) => {
  await reset(request);
  await page.goto("/");
  const group = page.getByRole("group", { name: "Lĩnh vực pháp luật" });
  const buttons = group.getByRole("button");
  await expect(buttons.first()).toBeVisible();
  await buttons.first().focus();
  await page.keyboard.press("ArrowRight");
  await expect(buttons.nth(1)).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(buttons.nth(2)).toBeFocused();
  await page.keyboard.press("ArrowLeft");
  await expect(buttons.nth(1)).toBeFocused();
  await page.keyboard.press("ArrowLeft");
  await expect(buttons.first()).toBeFocused();
});

// -------------------------------------------------------------------- focus

test("focused controls show a 2px primary outline with a 2px offset", async ({
  context,
  page,
  request,
}) => {
  const chip = await openAnswered({ context, page, request }, 1280);
  await chip.click();
  await expect(
    page.getByRole("region", { name: "Nội dung điều luật" }),
  ).toBeVisible();
  const primary = await tokenColor(page, "--cc-color-primary");

  // Tab once so the keyboard modality (focus-visible) is in effect.
  await page.getByRole("link", { name: "Bỏ qua điều hướng" }).focus();
  await page.keyboard.press("Tab");
  const seen = new Set<string>();
  for (let i = 0; i < 40; i += 1) {
    // The Tab cycle ends on the browser UI, where body is the active element.
    if ((await focusedZone(page)) === "other") break;
    const ring = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement;
      const style = getComputedStyle(el);
      return {
        zone: `${el.tagName}:${el.getAttribute("aria-label") ?? el.id ?? ""}`,
        focusVisible: el.matches(":focus-visible"),
        width: style.outlineWidth,
        offset: style.outlineOffset,
        style: style.outlineStyle,
        color: style.outlineColor,
      };
    });
    expect(ring.focusVisible, ring.zone).toBe(true);
    expect(ring, ring.zone).toMatchObject({
      width: "2px",
      offset: "2px",
      style: "solid",
      color: primary,
    });
    seen.add(await focusedZone(page));
    await page.keyboard.press("Tab");
  }
  for (const zone of ["header", "filters", "conversation", "composer"]) {
    expect(seen.has(zone), zone).toBe(true);
  }
});

// -------------------------------------------------------------- touch/links

test("interactive controls are at least 44x44 and chips at least 24x24", async ({
  context,
  page,
  request,
}) => {
  const chip = await openAnswered({ context, page, request }, 360, "ask-partial");
  const measure = () =>
    page.evaluate(() => {
      const small: string[] = [];
      const selector =
        'a[href], button, input:not([type="hidden"]), textarea, select, summary, [role="button"], [tabindex]:not([tabindex="-1"])';
      for (const el of document.querySelectorAll<HTMLElement>(selector)) {
        const rect = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        if (style.visibility === "hidden" || style.display === "none") continue;
        // The hidden skip link is clipped to 1px until it takes focus.
        if (rect.width <= 1 && rect.height <= 1) continue;
        const isChip = (el.getAttribute("aria-label") ?? "").endsWith(
          "Mở nguồn.",
        );
        const min = isChip ? 24 : 44;
        if (rect.width < min - 0.5 || rect.height < min - 0.5) {
          small.push(
            `${el.tagName} "${(el.getAttribute("aria-label") ?? el.textContent ?? "").slice(0, 40)}" ${Math.round(rect.width)}x${Math.round(rect.height)}`,
          );
        }
      }
      return small;
    });
  expect(await measure()).toEqual([]);

  await chip.click();
  await expect(page.getByRole("dialog", { name: /Điều 36/ })).toBeVisible();
  expect(await measure()).toEqual([]);
});

test("inline links are underlined and chips keep a 1px border and a non-color selected cue", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await page.goto("/auth/login");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const links = await page.evaluate(() =>
    Array.from(document.querySelectorAll<HTMLElement>("main a[href]")).map(
      (el) => ({
        text: el.textContent,
        decoration: getComputedStyle(el).textDecorationLine,
      }),
    ),
  );
  expect(links.length).toBeGreaterThan(0);
  for (const link of links) {
    expect(link.decoration, link.text ?? "").toContain("underline");
  }

  const chip = await openAnswered({ context, page, request }, 360);
  // The citation chip carries the strong border token in its rest state
  // (DESIGN Components/Citation chip), so the boundary is not color-only.
  const hairline = await tokenColor(page, "--cc-color-border-strong");
  const border = await chip.evaluate((el) => {
    const style = getComputedStyle(el);
    return {
      width: style.borderTopWidth,
      style: style.borderTopStyle,
      color: style.borderTopColor,
    };
  });
  expect(border).toEqual({ width: "1px", style: "solid", color: hairline });

  // Selected state is more than color: the pressed chip gains a check icon.
  await page.setViewportSize({ width: 1440, height: 900 });
  const column = page.getByRole("button", { name: CHIP }).first();
  await column.click();
  await expect(column).toHaveAttribute("aria-pressed", "true");
  await expect(column.locator("svg")).toHaveCount(1);
});

// ------------------------------------------------------------------- motion

test("reduced motion leaves no infinite animation and no transition over 200ms", async ({
  context,
  page,
  request,
}) => {
  await reset(request);
  await signInAs(context, "user");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");

  const audit = () =>
    page.evaluate(() => {
      const looping = document
        .getAnimations()
        .filter(
          (animation) =>
            animation.playState === "running" &&
            animation.effect?.getComputedTiming().iterations === Infinity,
        )
        .map((animation) => animation.id || "animation");
      const slow: string[] = [];
      for (const el of document.querySelectorAll("*")) {
        const durations = getComputedStyle(el)
          .transitionDuration.split(",")
          .map((value) => {
            const n = parseFloat(value);
            return value.trim().endsWith("ms") ? n : n * 1000;
          });
        if (durations.some((ms) => ms >= 200)) {
          slow.push(el.tagName.toLowerCase());
        }
      }
      return { looping, slow };
    });

  await page.getByLabel("Câu hỏi của bạn").fill(QUESTION);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(page.locator('[data-slot="step-progress"]')).toBeVisible();
  expect(await audit()).toEqual({ looping: [], slow: [] });

  const chip = page.getByRole("button", { name: CHIP }).first();
  await expect(chip).toBeVisible();
  await chip.click();
  await expect(
    page.getByRole("region", { name: "Nội dung điều luật" }),
  ).toBeVisible();
  expect(await audit()).toEqual({ looping: [], slow: [] });
});

// --------------------------------------------------------------------- back

async function overlayEntry(page: Page) {
  return page.evaluate(() => Boolean(history.state?.overlayBack));
}

test("back closes the source sheet first and focus returns to the chip", async ({
  context,
  page,
  request,
}) => {
  const chip = await openAnswered({ context, page, request }, 390);
  const url = page.url();
  await chip.click();
  const sheet = page.getByRole("dialog", { name: /Điều 36/ });
  await expect(sheet).toBeVisible();
  expect(await overlayEntry(page)).toBe(true);

  await page.goBack();
  await expect(sheet).toBeHidden();
  await expect(chip).toBeFocused();
  expect(page.url()).toBe(url);
  // Answer state survived the popstate.
  await expect(page.getByRole("article")).toBeVisible();

  await page.goBack();
  await expect.poll(() => page.url()).not.toBe(url);
});

test("closing with Escape or the close button leaves no phantom history entry", async ({
  context,
  page,
  request,
}) => {
  const chip = await openAnswered({ context, page, request }, 390);
  const url = page.url();
  const sheet = page.getByRole("dialog", { name: /Điều 36/ });

  await chip.click();
  await expect(sheet).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
  await expect(chip).toBeFocused();
  await expect.poll(() => overlayEntry(page)).toBe(false);

  await chip.click();
  await expect(sheet).toBeVisible();
  await sheet.getByRole("button", { name: /Đóng/ }).click();
  await expect(sheet).toBeHidden();
  await expect.poll(() => overlayEntry(page)).toBe(false);

  await page.goBack();
  await expect.poll(() => page.url()).not.toBe(url);
});

test("back closes the legend dialog and returns focus to the help button", async ({
  page,
  request,
}) => {
  await reset(request);
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/");
  const url = page.url();
  const help = page.getByRole("button", {
    name: "Giải thích các nhãn tin cậy",
  });
  await help.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();

  await page.goBack();
  await expect(dialog).toBeHidden();
  await expect(help).toBeFocused();
  expect(page.url()).toBe(url);

  await help.click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect.poll(() => overlayEntry(page)).toBe(false);
});

test("a band change closes the panel and removes its history entry", async ({
  context,
  page,
  request,
}) => {
  const chip = await openAnswered({ context, page, request }, 1100);
  const url = page.url();
  await chip.click();
  const panel = page.getByRole("dialog", { name: /Điều 36/ });
  await expect(panel).toBeVisible();
  expect(await overlayEntry(page)).toBe(true);

  await page.setViewportSize({ width: 1300, height: 900 });
  await expect(panel).toBeHidden();
  await expect(
    page.getByRole("complementary", { name: "Nguồn được trích" }),
  ).toBeVisible();
  await expect.poll(() => overlayEntry(page)).toBe(false);

  await page.goBack();
  await expect.poll(() => page.url()).not.toBe(url);
});
