import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

import { ROUTES } from "@/lib/auth/strings";

// Verifies the token_hash from the email link, then lands on G3.
export async function GET(request: NextRequest) {
  const redirectTo = (query: string) =>
    NextResponse.redirect(new URL(`${ROUTES.login}?${query}`, request.url));
  const failure = () => redirectTo("error=confirm_link");

  const tokenHash = request.nextUrl.searchParams.get("token_hash");
  const type = request.nextUrl.searchParams.get("type");
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (type !== "email" || !tokenHash || !url || !anonKey) return failure();

  // The session cookies verifyOtp sets must ride on the redirect we return.
  const response = redirectTo("notice=confirmed");
  const supabase = createServerClient(url, anonKey, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(list, headers) {
        for (const { name, value, options } of list) response.cookies.set(name, value, options);
        for (const [key, value] of Object.entries(headers)) response.headers.set(key, value);
      },
    },
  });
  try {
    const { error } = await supabase.auth.verifyOtp({ type: "email", token_hash: tokenHash });
    return error ? failure() : response;
  } catch {
    return failure();
  }
}
