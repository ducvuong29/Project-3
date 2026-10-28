import { describe, expect, it, vi } from "vitest";

import {
  UPLOAD_DRAFT_KEY,
  clearUploadDraft,
  readUploadDraft,
  writeUploadDraft,
} from "@/lib/admin/draft";
import { emptyUploadInput, type UploadInput } from "@/lib/admin/upload";

function memoryStore(): Storage {
  const map = new Map<string, string>();
  return {
    get length() {
      return map.size;
    },
    clear: () => map.clear(),
    getItem: (key) => map.get(key) ?? null,
    key: (index) => [...map.keys()][index] ?? null,
    removeItem: (key) => {
      map.delete(key);
    },
    setItem: (key, value) => {
      map.set(key, String(value));
    },
  };
}

function sample(): UploadInput {
  const input = emptyUploadInput();
  input.title_vi = "Bộ luật Lao động";
  input.law_id = "45/2019/QH14";
  input.domain = "lao_dong";
  input.test_questions[0] = {
    question: "Câu hỏi",
    expected_article: "Điều 90",
  };
  return input;
}

describe("upload draft", () => {
  it("round-trips the metadata and clears it", () => {
    const store = memoryStore();
    writeUploadDraft(sample(), store);
    expect(readUploadDraft(store)).toEqual(sample());
    clearUploadDraft(store);
    expect(readUploadDraft(store)).toBeNull();
  });

  it("returns null for malformed or wrongly shaped drafts", () => {
    const store = memoryStore();
    store.setItem(UPLOAD_DRAFT_KEY, "{not json");
    expect(readUploadDraft(store)).toBeNull();
    store.setItem(UPLOAD_DRAFT_KEY, JSON.stringify({ title_vi: 1 }));
    expect(readUploadDraft(store)).toBeNull();
    const oneRow = sample();
    oneRow.test_questions = [oneRow.test_questions[0]];
    store.setItem(UPLOAD_DRAFT_KEY, JSON.stringify(oneRow));
    expect(readUploadDraft(store)).toBeNull();
    store.setItem(
      UPLOAD_DRAFT_KEY,
      JSON.stringify({ ...sample(), test_questions: undefined }),
    );
    expect(readUploadDraft(store)).toBeNull();
  });

  it("never throws when storage is unavailable or full", () => {
    expect(readUploadDraft(null)).toBeNull();
    expect(() => writeUploadDraft(sample(), null)).not.toThrow();
    expect(() => clearUploadDraft(null)).not.toThrow();
    const broken = {
      ...memoryStore(),
      getItem: vi.fn(() => {
        throw new Error("blocked");
      }),
      setItem: vi.fn(() => {
        throw new Error("quota");
      }),
    } as unknown as Storage;
    expect(readUploadDraft(broken)).toBeNull();
    expect(() => writeUploadDraft(sample(), broken)).not.toThrow();
  });
});
