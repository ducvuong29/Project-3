import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import HomePage from "@/app/page";
import { ROUTES } from "@/lib/auth/strings";
import {
  ADMIN_PAGES,
  CITIZEN_COMPOSER,
  CITIZEN_HEADER,
  CITIZEN_HOME,
} from "@/lib/strings";

const { getServerSupabase, router } = vi.hoisted(() => ({
  getServerSupabase: vi.fn(),
  router: { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() },
}));

vi.mock("@/lib/supabase/server", () => ({ getServerSupabase }));

// One stable router object: a fresh one per render would re-run effects that
// depend on it (src: use-conversation-list's load callback).
vi.mock("next/navigation", () => ({ useRouter: () => router }));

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
    // The account menu replaces the guest sign-in link.
    expect(html).not.toContain(`href="${ROUTES.login}"`);
    expect(html).not.toContain(CITIZEN_COMPOSER.guestHint);
  });

  it("falls back to the guest shell when the auth check throws", async () => {
    getServerSupabase.mockRejectedValue(new Error("offline"));
    const html = await renderHome();
    // Guests get the real composer and the deferred-auth send control.
    expect(html).toContain('id="citizen-question"');
    expect(html).toContain(CITIZEN_COMPOSER.sendGuestLabel);
    expect(html).toContain(CITIZEN_COMPOSER.guestHint);
    expect(html).toContain(`href="${ROUTES.login}"`);
    expect(html).toContain(CITIZEN_HEADER.signIn);
  });

  it("without notice there is no alert; the heading is a focus target", async () => {
    const html = await renderHome();
    expect(html).not.toContain('role="alert"');
    // The empty-state h1 takes focus after the post-login landing.
    expect(html).toMatch(/<h1[^>]*tabindex="-1"/);
  });

  it("notice=forbidden renders the alert and focuses the h1", async () => {
    const html = await renderHome({ notice: ADMIN_PAGES.noticeForbidden });
    expect(html).toContain(ADMIN_PAGES.forbidden);
    expect(html).toContain('role="alert"');
    expect(html).toContain('tabindex="-1"');
  });
});
