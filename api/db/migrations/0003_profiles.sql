-- Story 1.5a: profiles, signup trigger, custom access-token hook, RLS deny-by-default.
-- Applied migrations are immutable: fix forward with 0004+. Never drop the hook function
-- while the hook is enabled in the Supabase dashboard.

CREATE TABLE IF NOT EXISTS public.profiles (
    id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
    role text NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'editor', 'admin')),
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.profiles FROM anon, authenticated;
GRANT SELECT ON public.profiles TO supabase_auth_admin;

DROP POLICY IF EXISTS profiles_auth_admin_select ON public.profiles;
CREATE POLICY profiles_auth_admin_select ON public.profiles
    FOR SELECT TO supabase_auth_admin USING (true);

-- Signup always yields 'user'; user-supplied metadata is never read.
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $fn$
BEGIN
    INSERT INTO public.profiles (id, role) VALUES (NEW.id, 'user')
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$fn$;

REVOKE EXECUTE ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- Writes the role into claims.app_metadata.user_role; all other claims are kept.
CREATE OR REPLACE FUNCTION public.custom_access_token_hook(event jsonb)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SET search_path = ''
AS $fn$
DECLARE
    claims jsonb := event -> 'claims';
    user_role text;
BEGIN
    SELECT p.role INTO user_role
    FROM public.profiles AS p
    WHERE p.id = (event ->> 'user_id')::uuid;

    IF jsonb_typeof(claims -> 'app_metadata') IS DISTINCT FROM 'object' THEN
        claims := jsonb_set(claims, '{app_metadata}', '{}'::jsonb);
    END IF;
    claims := jsonb_set(claims, '{app_metadata,user_role}', to_jsonb(COALESCE(user_role, 'user')));

    RETURN jsonb_set(event, '{claims}', claims);
END;
$fn$;

GRANT USAGE ON SCHEMA public TO supabase_auth_admin;
GRANT EXECUTE ON FUNCTION public.custom_access_token_hook(jsonb) TO supabase_auth_admin;
REVOKE EXECUTE ON FUNCTION public.custom_access_token_hook(jsonb) FROM PUBLIC, anon, authenticated;

INSERT INTO public.profiles (id) SELECT id FROM auth.users ON CONFLICT DO NOTHING;
