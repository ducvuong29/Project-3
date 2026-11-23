import { CitizenHome } from "@/components/citizen/citizen-home";
import { getServerSupabase } from "@/lib/supabase/server";
import { ADMIN_PAGES } from "@/lib/strings";

type HomePageProps = {
  searchParams: Promise<{ notice?: string | string[]; c?: string | string[] }>;
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

async function signedIn(): Promise<boolean> {
  try {
    const supabase = await getServerSupabase();
    if (!supabase) return false;
    const { data } = await supabase.auth.getClaims();
    return Boolean(data?.claims);
  } catch {
    // Missing env or an unreadable session: render the guest home.
    return false;
  }
}

export default async function HomePage({ searchParams }: HomePageProps) {
  const params = await searchParams;
  const notice = Array.isArray(params.notice) ? params.notice[0] : params.notice;
  const forbidden = notice === ADMIN_PAGES.noticeForbidden;
  const requested = Array.isArray(params.c) ? params.c[0] : params.c;
  // A malformed id is ignored (plain home) rather than sent to the API.
  const conversationId = requested && UUID.test(requested) ? requested : null;
  const authenticated = await signedIn();

  return (
    <CitizenHome
      signedIn={authenticated}
      forbidden={forbidden}
      initialConversationId={conversationId}
    />
  );
}
