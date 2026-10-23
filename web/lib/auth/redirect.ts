// Where the email link lands: /auth/confirm verifies the token_hash.
export function emailRedirectTo(): string {
  return `${window.location.origin}/auth/confirm`;
}
