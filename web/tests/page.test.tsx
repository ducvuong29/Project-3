import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import HomePage from "@/app/page";
import { ADMIN_PAGES, CITIZEN_COMPOSER, CITIZEN_HOME } from "@/lib/strings";

const { getServerSupabase } = vi.hoisted(() => ({
  getServerSupabase: vi.fn(),
}));

vi.mock("@/lib/supabase/server", () => ({ getServerSupabase }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

beforeEach(() => {
  getServerSupabase.mockReset();
  getServerSupabase.mockResolvedValue(null);
});

function renderHome(searchParams: { notice?: string } = {}) {
  return HomePage({ searchParams: Promise.resolve(searchParams) }).then(
    renderToStaticMarkup,
  );
}

describe("home page", () => {
  it("renders the citizen home heading", async () => {
    const html = await renderHome();
    expect(html).toContain(`>${CITIZEN_HOME.heading}</h1>`);
  });

  it("renders the signed-in shell when claims are present", async () => {
    getServerSupabase.mockResolvedValue({
      auth: {
        getClaims: async () => ({ data: { claims: { sub: "user-1" } } }),
      },
    });
    const html = await renderHome();
    expect(html).toContain('id="citizen-question"');
    expect(html).not.toContain(CITIZEN_COMPOSER.guestEntry);
  });

  it("falls back to the guest shell when the auth check throws", async () => {
    getServerSupabase.mockRejectedValue(new Error("offline"));
    const html = await renderHome();
    expect(html).toContain(CITIZEN_COMPOSER.guestEntry);
    expect(html).not.toContain('id="citizen-question"');
  });

  it("without notice there is no alert or focus target", async () => {
    const html = await renderHome();
    expect(html).not.toContain('role="alert"');
    // main is the skip-link target; only the h1 would be a focus target.
    expect(html).not.toMatch(/<h1[^>]*tabindex/);
  });

  it("notice=forbidden renders the alert and focuses the h1", async () => {
    const html = await renderHome({ notice: ADMIN_PAGES.noticeForbidden });
    expect(html).toContain(ADMIN_PAGES.forbidden);
    expect(html).toContain('role="alert"');
    expect(html).toContain('tabindex="-1"');
  });
});
