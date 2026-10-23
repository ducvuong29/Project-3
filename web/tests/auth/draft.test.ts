// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { clearDraft, readDraft, writeDraft } from "@/lib/auth/draft";

const KEY = "auth.draft";

beforeEach(() => window.sessionStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("draft", () => {
  it("reads a valid draft", () => {
    const draft = { question: "Q", domain: "dat-dai", returnTo: "/" };
    window.sessionStorage.setItem(KEY, JSON.stringify(draft));
    expect(readDraft()).toEqual(draft);
  });

  it("accepts a null domain", () => {
    window.sessionStorage.setItem(KEY, JSON.stringify({ question: "", domain: null, returnTo: "/" }));
    expect(readDraft()).toEqual({ question: "", domain: null, returnTo: "/" });
  });

  it.each([
    ["corrupt JSON", "{nope"],
    ["wrong shape", JSON.stringify({ question: 1, domain: null, returnTo: "/" })],
    ["missing returnTo", JSON.stringify({ question: "Q", domain: null })],
    ["non-object", JSON.stringify("text")],
    ["null", "null"],
  ])("%s reads as null and is not deleted", (_name, raw) => {
    window.sessionStorage.setItem(KEY, raw);
    expect(readDraft()).toBeNull();
    expect(window.sessionStorage.getItem(KEY)).toBe(raw);
  });

  it("nothing stored reads as null", () => {
    expect(readDraft()).toBeNull();
  });

  it("clearDraft removes it", () => {
    window.sessionStorage.setItem(KEY, "x");
    clearDraft();
    expect(window.sessionStorage.getItem(KEY)).toBeNull();
  });

  it("writeDraft round-trips through readDraft, domain included", () => {
    const draft = { question: "Ly hôn thì con ở với ai?", domain: "hon-nhan", returnTo: "/" };
    writeDraft(draft);
    expect(readDraft()).toEqual(draft);
  });

  it("throwing storage never throws", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(() => writeDraft({ question: "Q", domain: null, returnTo: "/" })).not.toThrow();
    vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(readDraft()).toBeNull();
    expect(() => clearDraft()).not.toThrow();
  });
});
