import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import HomePage from "@/app/page";
import { APP_NAME } from "@/lib/app";
import { ADMIN_PAGES } from "@/lib/strings";

function renderHome(searchParams: { notice?: string } = {}) {
  return HomePage({ searchParams: Promise.resolve(searchParams) }).then(
    renderToStaticMarkup,
  );
}

describe("home page", () => {
  it("renders the product-name heading", async () => {
    const html = await renderHome();
    expect(html).toContain(`>${APP_NAME}</h1>`);
  });

  it("without notice there is no alert or focus target", async () => {
    const html = await renderHome();
    expect(html).not.toContain('role="alert"');
    expect(html).not.toContain('tabindex="-1"');
  });

  it("notice=forbidden renders the alert and focuses the h1", async () => {
    const html = await renderHome({ notice: ADMIN_PAGES.noticeForbidden });
    expect(html).toContain(ADMIN_PAGES.forbidden);
    expect(html).toContain('role="alert"');
    expect(html).toContain('tabindex="-1"');
  });
});
