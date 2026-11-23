// Client-side small talk: greetings, questions about the assistant itself, its
// scope and its limits get a fixed reply instead of a legal search that would
// end in the refusal. Pure and dependency-free; the replies live in
// lib/strings.ts (SMALL_TALK).
//
// Precision over recall: a legal question caught here loses its answer, while a
// missed small-talk question only gets the normal refusal. So every pattern is
// about the assistant, the text must be short, and any legal term vetoes it.

export type SmallTalkIntent =
  | "greeting"
  | "thanks"
  | "identity"
  | "capabilities"
  | "domains"
  | "advice"
  | "howto";

const MAX_WORDS = 15;

// Lowercase, no diacritics (đ -> d), punctuation to spaces, single-spaced, so
// "Bạn là ai?" and "ban la ai" normalize the same.
export function normalizeSmallTalk(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "d")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

// Who the question is about: the assistant.
const BOT = "(?:ban|em|may|cau|ad|admin|tro ly|he thong|chatbot|bot|can cu|ung dung|app|trang nay|web nay)";

// Any of these means a real legal question, never small talk.
const LEGAL_TERMS = new RegExp(
  "\\b(?:" +
    [
      // Diacritic-free collisions are spelled as phrases: toi (tôi/tội),
      // dat (đặt/đất), vay (vậy/vay), nha (nha/nhà), phat (phát/phạt).
      "bi phat", "xu phat", "phat tien", "muc phat", "nop phat", "vi pham",
      "ly hon", "ket hon", "hop dong", "thua ke", "di chuc", "tai san",
      "vay tien", "cho vay", "vay no", "no nan", "doi no", "dat dai", "nha dat",
      "mua nha", "nha o", "su dung dat", "so do", "toi pham", "pham toi",
      "toi danh", "hinh su", "boi thuong", "sa thai", "luong", "bao hiem",
      "cap duong", "nuoi con", "con nuoi", "giam ho", "khoi kien", "kien tung",
      "toa an", "an phi",
      "le phi", "cu tru", "ho khau", "tam tru", "thuong tru", "ho tich",
      "vien chuc", "ma tuy", "khieu nai", "to cao", "trong tai", "dien anh",
      "du lich", "giao duc", "lao dong", "an ninh mang", "dieu \\d+",
      "khoan \\d+", "nghi dinh", "thong tu", "bo luat", "quy dinh", "trach nhiem",
      "thoi hieu", "cong chung", "chung thuc", "giay to", "nghia vu",
    ].join("|") +
    ")\\b",
);

const PATTERNS: ReadonlyArray<readonly [SmallTalkIntent, RegExp]> = [
  [
    "greeting",
    /^(?:xin )?(?:chao|hello|helo|hi|alo|hey)(?: (?:ban|em|ad|admin|bot|can cu|moi nguoi|anh|chi|shop))?(?: (?:a|nhe|nha|nhe ban))?$|^chao buoi (?:sang|trua|chieu|toi)(?: \w+)?$/,
  ],
  [
    "thanks",
    /^(?:ok |oke |vang |da )?(?:cam on|thank you|thanks|thank|tks|tam biet|bye|bai bai)(?: (?:ban|em|nhieu|nhe|nha|a|ad|bot))*$/,
  ],
  [
    "identity",
    new RegExp(
      `\\b${BOT} (?:la ai|la gi|ten (?:la )?gi|ten la)\\b|^(?:ai|gi) day$|\\bai (?:tao ra|lam ra|phat trien|xay dung) ${BOT}\\b|\\bgioi thieu (?:ve )?(?:ban than|${BOT})\\b`,
    ),
  ],
  [
    "domains",
    new RegExp(
      `\\blinh vuc (?:nao|gi)\\b|\\bnhung linh vuc\\b|\\b${BOT} (?:co the )?(?:biet|hieu|tra cuu|ho tro|tra loi)(?: duoc)? (?:ve )?(?:nhung )?(?:luat|linh vuc|van ban|chu de)\\b|\\b(?:kho|bo) (?:van ban|du lieu|luat)\\b|\\bpham vi\\b`,
    ),
  ],
  [
    "advice",
    new RegExp(
      `\\b${BOT} (?:co phai )?(?:la )?luat su\\b|\\btu van(?: phap ly| luat)?(?: duoc)? khong\\b|\\b(?:tin|tin tuong|dang tin)(?: duoc)? (?:khong|cay)\\b|\\bchinh xac (?:khong|den dau|the nao)\\b|\\bnhan (?:tin cay|nay|do|xanh|vang|do)?\\s*(?:nghia la gi|la gi|co y nghia gi)\\b`,
    ),
  ],
  [
    "capabilities",
    new RegExp(
      // "làm gì" alone is a legal question ("... phải làm gì?"); it needs the assistant as subject.
      `\\b(?:${BOT} )?(?:giup|ho tro)(?: duoc)?(?: cho (?:toi|minh|tui|em))? (?:duoc )?(?:gi|nhung gi|viec gi)\\b|\\b${BOT} (?:co the |biet )?lam (?:duoc )?(?:gi|nhung gi)\\b|\\b(?:chuc nang|kha nang|tinh nang)\\b|\\b${BOT} biet (?:nhung )?gi\\b`,
    ),
  ],
  [
    "howto",
    /\b(?:hoi|dat cau hoi|su dung|dung) (?:the nao|nhu the nao|ra sao|sao)\b|\bnen hoi (?:gi|nhu the nao|the nao)\b|\bcach (?:hoi|dat cau hoi|dung|su dung)\b|\bvi du (?:cau hoi|ve cau hoi)\b|\bhoi (?:duoc )?(?:nhung )?(?:gi|cau gi|cau nao)\b/,
  ],
];

export function detectSmallTalk(text: string): SmallTalkIntent | null {
  const normalized = normalizeSmallTalk(text);
  if (!normalized) return null;
  if (normalized.split(" ").length > MAX_WORDS) return null;
  if (LEGAL_TERMS.test(normalized)) return null;
  for (const [intent, pattern] of PATTERNS) {
    if (pattern.test(normalized)) return intent;
  }
  return null;
}
