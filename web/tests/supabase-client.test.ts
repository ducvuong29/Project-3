import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { createBrowserClient } = vi.hoisted(() => ({
  createBrowserClient: vi.fn(() => ({ marker: Symbol("client") })),
}));

vi.mock("@supabase/ssr", () => ({ createBrowserClient }));

async function load() {
  vi.resetModules();
  return import("@/lib/supabase/client");
}

beforeEach(() => createBrowserClient.mockClear());
afterEach(() => vi.unstubAllEnvs());

describe("getSupabase", () => {
  it.each([
    ["url", "", "anon"],
    ["anon key", "http://supabase.test", ""],
  ])("throws MissingSupabaseEnvError when the %s is empty", async (_name, url, key) => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", url);
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", key);
    const { getSupabase, MissingSupabaseEnvError } = await load();
    expect(() => getSupabase()).toThrow(MissingSupabaseEnvError);
    expect(createBrowserClient).not.toHaveBeenCalled();
  });

  it("builds the browser client once and reuses it", async () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://supabase.test");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon");
    const { getSupabase } = await load();
    const first = getSupabase();
    expect(getSupabase()).toBe(first);
    expect(createBrowserClient).toHaveBeenCalledTimes(1);
    expect(createBrowserClient).toHaveBeenCalledWith("http://supabase.test", "anon");
  });
});
