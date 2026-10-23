import { describe, expect, it } from "vitest";

import { crossOriginRequests, googleFontRequests } from "@/e2e/requests";

const ORIGIN = "http://localhost:3000";

describe("e2e request filters", () => {
  it("names Google Fonts requests and ignores same-origin ones", () => {
    const urls = [
      `${ORIGIN}/_next/static/media/a.woff2`,
      "https://fonts.gstatic.com/s/bevietnampro/v1/x.woff2",
      "https://fonts.googleapis.com/css2?family=Noto+Serif",
    ];
    expect(googleFontRequests(urls)).toEqual(urls.slice(1));
  });

  it("names cross-origin requests and skips data: URLs", () => {
    const urls = [`${ORIGIN}/`, "data:font/woff2;base64,AAAA", "https://cdn.example/x.js"];
    expect(crossOriginRequests(urls, ORIGIN)).toEqual(["https://cdn.example/x.js"]);
  });
});
