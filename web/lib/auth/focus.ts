// One-shot flag: the login/register form marks it before the post-auth
// redirect, the destination page takes it and focuses its <h1>. Without the
// flag a normal page load must not steal focus.
const KEY = "auth.focusLanding";

export function markLandingFocus(): void {
  try {
    window.sessionStorage.setItem(KEY, "1");
  } catch {
    // Storage can be unavailable (private mode); focus is an enhancement.
  }
}

export function takeLandingFocus(): boolean {
  try {
    if (window.sessionStorage.getItem(KEY) !== "1") return false;
    window.sessionStorage.removeItem(KEY);
    return true;
  } catch {
    return false;
  }
}
