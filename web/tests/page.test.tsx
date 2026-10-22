import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import HomePage from "@/app/page";
import { APP_NAME } from "@/lib/app";

describe("home page", () => {
  it("renders the product-name heading", () => {
    const html = renderToStaticMarkup(<HomePage />);
    expect(html).toContain(`>${APP_NAME}</h1>`);
  });
});
