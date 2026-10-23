// Where the confirmation link lands. The route is a 404 until story 1.6.
export function emailRedirectTo(): string {
  return `${window.location.origin}/auth/login`;
}
