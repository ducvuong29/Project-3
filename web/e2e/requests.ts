// Pure request filters shared by the e2e suite and its vitest coverage.
export const GOOGLE_FONT_HOSTS = ["fonts.googleapis.com", "fonts.gstatic.com"];

export const isNetworkUrl = (url: string) => /^https?:/.test(url);

export const googleFontRequests = (urls: string[]) =>
  urls.filter(
    (url) => isNetworkUrl(url) && GOOGLE_FONT_HOSTS.includes(new URL(url).hostname),
  );

export const crossOriginRequests = (urls: string[], origin: string) =>
  urls.filter((url) => isNetworkUrl(url) && new URL(url).origin !== origin);
