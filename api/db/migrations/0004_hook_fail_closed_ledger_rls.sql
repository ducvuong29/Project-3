-- Story 1.7b: the access-token hook fails closed to 'user'; the migration ledger gets RLS.
-- Applied migrations are immutable: 0003 stays untouched and this file replaces the hook in place.
-- CREATE OR REPLACE keeps the function (never dropped while the hook is enabled) and its grants.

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
    -- Only the lookup is guarded: any failure logs SQLSTATE + user_id (never claims) and
    -- falls back to the least-privileged role instead of failing the login.
    BEGIN
        SELECT p.role INTO user_role
        FROM public.profiles AS p
        WHERE p.id = (event ->> 'user_id')::uuid;
    EXCEPTION WHEN OTHERS THEN
        RAISE WARNING 'custom_access_token_hook: profile lookup failed, role=user (SQLSTATE %, user_id %)',
            SQLSTATE, event ->> 'user_id';
        user_role := NULL;
    END;

    IF jsonb_typeof(claims) IS DISTINCT FROM 'object' THEN
        claims := '{}'::jsonb;
    END IF;
    IF jsonb_typeof(claims -> 'app_metadata') IS DISTINCT FROM 'object' THEN
        claims := jsonb_set(claims, '{app_metadata}', '{}'::jsonb);
    END IF;
    claims := jsonb_set(claims, '{app_metadata,user_role}', to_jsonb(COALESCE(user_role, 'user')));

    RETURN jsonb_set(event, '{claims}', claims);
END;
$fn$;

GRANT EXECUTE ON FUNCTION public.custom_access_token_hook(jsonb) TO supabase_auth_admin;
REVOKE EXECUTE ON FUNCTION public.custom_access_token_hook(jsonb) FROM PUBLIC, anon, authenticated;

-- The runner owns the ledger, so owner bypass keeps migrate.py working. Unqualified, like 0001.
ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON schema_migrations FROM anon, authenticated;
