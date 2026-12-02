export const DOMAINS = {
  domains: [
    { value: "hon_nhan", label: "Hôn nhân và gia đình" },
    { value: "lao_dong", label: "Lao động" },
    { value: "dat_dai", label: "Đất đai" },
  ],
  corpus_as_of: "2026-09-15",
};

export const DRAFT_KEY = "auth.draft";

// apiFetch stand-in for a signed-in home: domains plus an empty history list.
export function homeApi(path: string): Promise<unknown> {
  return Promise.resolve(path === "/v1/conversations" ? { items: [] } : DOMAINS);
}
