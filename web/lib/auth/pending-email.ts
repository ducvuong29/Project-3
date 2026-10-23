// The sign-up email travels from G1 to G2 in sessionStorage, never in the URL.
// Storage can throw (private mode, blocked site data), so every access is guarded.
const KEY = "auth.pendingEmail";

export function readPendingEmail(): string | null {
  try {
    return window.sessionStorage.getItem(KEY) || null;
  } catch {
    return null;
  }
}

export function writePendingEmail(email: string): void {
  try {
    window.sessionStorage.setItem(KEY, email);
  } catch {
    // G2 then shows no email line; the user can still go back.
  }
}

export function clearPendingEmail(): void {
  try {
    window.sessionStorage.removeItem(KEY);
  } catch {
    // nothing stored, nothing to clear
  }
}
