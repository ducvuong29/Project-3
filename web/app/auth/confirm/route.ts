import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

import { ROUTES } from "@/lib/auth/strings";

// Verifies the token_hash from the email link. type=email lands on G3,
// type=recovery on G5; each type has its own failure code on G3.
export async function GET(request: NextRequest) {
  const redirectTo = (path: string) => NextResponse.redirect(new URL(path, request.url));

  const tokenHash = request.nextUrl.searchParams.get("token_hash");
  const type = request.nextUrl.searchParams.get("type");
  const flow =
    type === "recovery"
      ? ({ type, ok: ROUTES.resetPassword, failed: `${ROUTES.login}?error=reset_link` } as const)
      : ({
          type: "email",
          ok: `${ROUTES.login}?notice=confirmed`,
          failed: `${ROUTES.login}?error=confirm_link`,
        } as const);
  const failure = () => redirectTo(flow.failed);

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if ((type !== "email" && type !== "recovery") || !tokenHash || !url || !anonKey) {
    return failure();
  }

  // The session cookies verifyOtp sets must ride on the redirect we return.
  const response = redirectTo(flow.ok);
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
    const { error } = await supabase.auth.verifyOtp({ type: flow.type, token_hash: tokenHash });
    return error ? failure() : response;
  } catch {
    return failure();
  }
}
