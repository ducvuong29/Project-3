export function normalizeSearchText(text: string) {
  return text.trim().toLocaleLowerCase("vi").normalize("NFD").replace(/\p{M}/gu, "").replaceAll("đ", "d");
}
