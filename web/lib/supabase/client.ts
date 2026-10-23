import { createBrowserClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";

export class MissingSupabaseEnvError extends Error {
  constructor() {
    super("NEXT_PUBLIC_SUPABASE_URL or NEXT_PUBLIC_SUPABASE_ANON_KEY is not set");
    this.name = "MissingSupabaseEnvError";
  }
}

let client: SupabaseClient | undefined;

// Call inside a try: it throws when the env is missing. The env vars must be
// referenced statically so Next inlines them into the browser bundle. The
// session lives in cookies so proxy.ts and server components can read it.
export function getSupabase(): SupabaseClient {
  if (client) return client;
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !anonKey) throw new MissingSupabaseEnvError();
  client = createBrowserClient(url, anonKey);
  return client;
}
