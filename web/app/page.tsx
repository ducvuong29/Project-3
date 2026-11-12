import { CitizenHome } from "@/components/citizen/citizen-home";
import { getServerSupabase } from "@/lib/supabase/server";
import { ADMIN_PAGES } from "@/lib/strings";

type HomePageProps = {
  searchParams: Promise<{ notice?: string | string[] }>;
};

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
  const authenticated = await signedIn();

  return <CitizenHome signedIn={authenticated} forbidden={forbidden} />;
}
