# -*- coding: utf-8 -*-
"""K2 support/gold checks for K1 key_facts, fresh implementation.

Metrics:
- gold_recall_token: share of GOLD answer tokens found in the item's key_facts
  (the correct direction per instruction: gold tokens inside bullets).
- gold_verbatim: normalized gold string is a substring of concatenated bullets.
- trigram_support: share of bullet word-trigrams found in the cited Article text.
- numeric_support: numeric expressions in bullet found in Article text.
- citation mismatch: bullet cites an Article different from evidence Article.
"""
import json, re, unicodedata, os, sys
from collections import Counter, defaultdict

BASE = r"F:\RAG\work"
PATCH = BASE + r"\questions\v3_work\final\master_patch_v3d.json"
MASTER = BASE + r"\questions\eval_v2\master.json"
CACHE = BASE + r"\data\fulltext_cache"
AINDEX = BASE + r"\data\article_index"
OUT = BASE + r"\questions\v3_work\reviews"

STOP = set("""và của thì là mà những các một người được có không phải cho với trong khi nếu
thì đã sẽ đang bị bởi về theo trên dưới từ đến tại do nên nhưng hoặc vì nên này đó kia
ấy mỗi mọi tất cả các việc trường hợp quy định pháp luật theo tại đồng thời còn
""".split())

NUMWORD = {
    "một": "1", "hai": "2", "ba": "3", "bốn": "4", "năm": "5", "sáu": "6",
    "bảy": "7", "tám": "8", "chín": "9", "mười": "10", "mười một": "11",
    "mười hai": "12", "mười lăm": "15", "hai mươi": "20", "ba mươi": "30",
    "một trăm": "100",
}

def nfc(s):
    return unicodedata.normalize("NFC", s)

def clean_text(t):
    t = re.sub(r"=====PAGE \d+=====", " ", t)
    lines = []
    for ln in t.split("\n"):
        if re.match(r"\s*CÔNG BÁO/Số", ln):
            continue
        if re.match(r"\s*\d+\s*$", ln):
            continue
        lines.append(ln)
    t = " ".join(lines)
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def norm_string(s):
    s = nfc(s).lower()
    s = re.sub(r"[“”\"'`]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def norm_num(s):
    # unify 01 -> 1, 1,0 -> 1 etc. and Vietnamese number words for recall purposes
    s = re.sub(r"\b0+(\d)", r"\1", s)
    for w, d in sorted(NUMWORD.items(), key=lambda x: -len(x[0])):
        s = re.sub(r"\b" + re.escape(w) + r"\b", d, s)
    return s

def tokens(s):
    s = nfc(s).lower()
    return re.findall(r"\w+", s, re.UNICODE)

def content_tokens(s):
    return [w for w in tokens(s) if w not in STOP and len(w) > 1]

def trigrams(ws):
    return [" ".join(ws[i:i+3]) for i in range(len(ws) - 2)]

# ---------- load ----------
patch = json.load(open(PATCH, encoding="utf-8"))
master = json.load(open(MASTER, encoding="utf-8"))
byid = {x["id"]: x for x in master}

# ---------- article extraction ----------
_head_re = re.compile(r"Điều\s+(\d+[a-zA-Z]?)\s*\.", re.UNICODE)
_cache = {}
_idx_cache = {}

def load_index(fname_pdf):
    base = fname_pdf[:-4] if fname_pdf.lower().endswith(".pdf") else fname_pdf
    jf = os.path.join(AINDEX, base + ".json")
    if jf not in _idx_cache:
        _idx_cache[jf] = json.load(open(jf, encoding="utf-8")) if os.path.exists(jf) else None
    return _idx_cache[jf]

def load_text(fname_pdf):
    base = fname_pdf[:-4] if fname_pdf.lower().endswith(".pdf") else fname_pdf
    tf = os.path.join(CACHE, base + ".txt")
    if tf not in _cache:
        _cache[tf] = clean_text(open(tf, encoding="utf-8").read()) if os.path.exists(tf) else None
    return _cache[tf]

def extract_article(fname_pdf, aid):
    """Return article text from heading 'Điều aid.' to the next heading of any Article."""
    txt = load_text(fname_pdf)
    if txt is None:
        return None, "no text file"
    idx = load_index(fname_pdf)
    title = ""
    if idx:
        for a in idx.get("articles", []):
            if str(a.get("article_id")) == str(aid):
                title = a.get("title", "")
                break
    ms = list(_head_re.finditer(txt))
    cand = [m for m in ms if m.group(1) == str(aid)]
    if not cand:
        return None, "heading not found"
    # choose occurrence whose following 80 chars best match title
    best = cand[0]
    if title:
        tks = set(content_tokens(title))
        bestscore = -1
        for m in cand:
            seg = txt[m.end():m.end()+160]
            sc = len(tks & set(content_tokens(seg)))
            if sc > bestscore:
                bestscore, best = sc, m
    start = best.start()
    nxt = [m for m in ms if m.start() > start]
    end = nxt[0].start() if nxt else len(txt)
    seg = txt[start:end]
    return seg, ""

# ---------- numeric expressions ----------
_unit = r"(?:ngày|tháng|năm|tuần|giờ|tháng tuổi|tuổi|%|phần trăm|mức lương cơ sở|tháng lương|người)"
_num_re = re.compile(r"(\d+(?:[.,]\d+)?\s*" + _unit + r"|\d+(?:[.,]\d+)?\s*%)", re.UNICODE)
_numword_re = re.compile(r"\b((?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)(?:\s+(?:mươi|trăm|lăm|mốt|tư|nhăm))?\s+(?:ngày|tháng|năm|tuần|giờ|tuổi|lần|phần trăm))\b", re.UNICODE)

def nums_in(s):
    s = nfc(s).lower()
    return set(re.sub(r"\s+", " ", m.group(0)) for m in _num_re.finditer(s)) | set(m.group(1) for m in _numword_re.finditer(s))

# ---------- evaluate ----------
rows = []
for i, e in sorted(patch.items()):
    x = byid[i]
    kf = e["set"]["key_facts"]
    bullets = [re.sub(r"\s*\(Điều[^)]*\)\s*", " ", b) for b in kf]
    all_b = " ".join(bullets)
    gold = x.get("answer", "")

    # gold recall (correct direction)
    g_toks = [t for t in tokens(norm_num(gold))]
    b_toks = tokens(norm_num(all_b))
    bset = set(b_toks)
    hit = [t for t in g_toks if t in bset]
    gr = (len(hit) / len(g_toks)) if g_toks else 0.0
    gold_norm = norm_num(norm_string(gold))
    b_norm = norm_num(norm_string(all_b))
    gv = gold_norm in b_norm if gold_norm else False

    # article support
    ev = x.get("evidence") or []
    arts, errs, aids = [], [], []
    for evi in ev:
        aid = str(evi.get("article_id", ""))
        aids.append(aid)
        at, err = extract_article(evi.get("file", ""), aid)
        if at is None:
            errs.append(f"{aid}:{err}")
        else:
            arts.append(at)
    art = " ".join(arts)
    art_norm = norm_string(art)
    art_toks = tokens(art_norm)

    # trigram support: bullets vs article (character substring on normalized text)
    btr = trigrams(tokens(norm_string(all_b)))
    sup = sum(1 for g in btr if g in art_norm) / len(btr) if btr else 0.0

    # numeric support
    bn = nums_in(all_b)
    an = nums_in(art)
    # normalize leading zeros for set compare
    def nz(s): return re.sub(r"\b0+(\d)", r"\1", s)
    an2 = set(nz(v) for v in an)
    nums_missing = sorted(v for v in bn if nz(v) not in an2)

    # citations
    cited = [m.group(1) for m in re.finditer(r"Điều\s+(\d+[a-zA-Z]?)", all_b)]
    cited_set = sorted(set(cited))
    art_ids = [str(a) for a in aids]
    cite_odd = [c for c in cited_set if c not in art_ids]

    # clause/point mention existence in article
    clause_bad = []
    for m in re.finditer(r"khoản\s+(\d+)", all_b):
        c = m.group(1)
        # article text should contain "<c>." start of clause
        if not re.search(r"(?<![\d.,])" + c + r"\.\s", art):
            clause_bad.append("khoản " + c)
    for m in re.finditer(r"điểm\s+([a-zđ])", all_b):
        c = m.group(1)
        if not re.search(r"\b" + c + r"\)", art):
            clause_bad.append("điểm " + c)

    # question leakage: 4-gram overlap with question
    q = norm_string(x.get("question", ""))
    qtr = set(trigrams(tokens(q)))  # 3-grams; long enough for Vietnamese
    leak = sum(1 for g in btr if g in qtr) / len(btr) if btr else 0.0

    rows.append(dict(id=i, split=x.get("split"), n=len(kf), gold=gold,
                     gold_recall=round(gr, 3), gold_verbatim=gv,
                     trigram=round(sup, 3), nums_missing=nums_missing,
                     cite_odd=cite_odd, clause_bad=clause_bad,
                     leak=round(leak, 3), aids=art_ids, errs=errs,
                     bullet_chars=len(all_b)))

    # save article texts for later manual reading
    # (only ids selected later)

json.dump(rows, open(os.path.join(OUT, "_k2_metrics2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---------- report ----------
def p(*a): print(*a)

p("== K2 METRICS (fresh, correct gold direction) ==")
p("items:", len(rows))
p("gold_recall distribution:", Counter(r["gold_recall"] for r in rows).most_common())
p("gold_verbatim True:", sum(r["gold_verbatim"] for r in rows), "/", len(rows))
low = [r for r in rows if r["gold_recall"] < 1.0]
p("items with gold_recall<1:", len(low))
for r in sorted(low, key=lambda z: z["gold_recall"])[:40]:
    p("  ", r["id"], r["split"], "gr=", r["gold_recall"], "gold=", repr(r["gold"])[:80])

p("\n-- trigram support buckets --")
buckets = Counter()
for r in rows:
    v = r["trigram"]
    buckets["1.0" if v == 1 else "0.9+" if v >= .9 else "0.8+" if v >= .8 else "0.6+" if v >= .6 else "<0.6"] += 1
p(dict(buckets))
p("items trigram<0.8 (inspect):")
for r in sorted(rows, key=lambda z: z["trigram"])[:30]:
    p("  ", r["id"], r["split"], r["trigram"], "n=", r["n"], "len=", r["bullet_chars"])

p("\n-- numeric missing --")
nm = [r for r in rows if r["nums_missing"]]
p("items with numeric expr not found in article:", len(nm))
for r in nm[:60]:
    p("  ", r["id"], r["nums_missing"])

p("\n-- citation anomalies --")
co = [r for r in rows if r["cite_odd"]]
p("items citing article != evidence article:", len(co))
for r in co[:60]:
    p("  ", r["id"], "evidence=", r["aids"], "cited=", r["cite_odd"])

cb = [r for r in rows if r["clause_bad"]]
p("items with clause/point not found in article:", len(cb))
for r in cb[:60]:
    p("  ", r["id"], r["clause_bad"], "evidence=", r["aids"])

p("\n-- question leakage (3-gram overlap) --")
lk = [r for r in rows if r["leak"] > 0.25]
p("items leak>0.25:", len(lk))
for r in sorted(lk, key=lambda z: -z["leak"])[:40]:
    p("  ", r["id"], r["leak"], "n=", r["n"])

p("\n-- extraction errors --")
er = [r for r in rows if r["errs"]]
p("items with article extraction errors:", len(er))
for r in er[:20]:
    p("  ", r["id"], r["errs"])
