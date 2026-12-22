import { CitizenHome } from "@/components/citizen/citizen-home";
import { parseConversationId } from "@/lib/citizen/conversation-id";
import { getServerSupabase } from "@/lib/supabase/server";
import { roleFromClaims } from "@/lib/auth/landing";
import { ADMIN_PAGES } from "@/lib/strings";

type HomePageProps = {
  searchParams: Promise<{ notice?: string | string[]; c?: string | string[] }>;
};

type Viewer = { initial: string; isStaff: boolean };

// First letter of the display name, else of the email; "?" if neither is readable.
function initialFrom(claims: Record<string, unknown>): string {
  const meta = claims.user_metadata as { full_name?: unknown; name?: unknown } | undefined;
  const source = [meta?.full_name, meta?.name, claims.email].find(
    (value): value is string => typeof value === "string" && value.trim() !== "",
  );
  return source ? Array.from(source.trim())[0].toLocaleUpperCase("vi") : "?";
}

async function getViewer(): Promise<Viewer | null> {
  try {
    const supabase = await getServerSupabase();
    if (!supabase) return null;
    const { data } = await supabase.auth.getClaims();
    const claims = data?.claims;
    if (!claims) return null;
    return {
      initial: initialFrom(claims as Record<string, unknown>),
      // Display hint only; /admin re-checks the role itself (admin/layout.tsx).
      isStaff: roleFromClaims(claims) !== "user",
    };
  } catch {
    // Missing env or an unreadable session: render the guest home.
    return null;
  }
}

export default async function HomePage({ searchParams }: HomePageProps) {
  const params = await searchParams;
  const notice = Array.isArray(params.notice) ? params.notice[0] : params.notice;
  const forbidden = notice === ADMIN_PAGES.noticeForbidden;
  const requested = Array.isArray(params.c) ? params.c[0] : params.c;
  const conversationId = parseConversationId(requested);
  const viewer = await getViewer();

  return (
    <CitizenHome
      signedIn={viewer !== null}
      viewer={viewer}
      forbidden={forbidden}
      initialConversationId={conversationId}
    />
  );
}
