# -*- coding: utf-8 -*-
"""V4 independent checker: quotes vs fulltext, pages vs article_index, article-segment containment."""
import json, os, re, sys, unicodedata

ROOT = r"F:\RAG\work"
TARGET = os.path.join(ROOT, r"questions\v3_work\final\E_exception_final.json")
FULLTEXT = os.path.join(ROOT, "data", "fulltext_cache")
ARTIDX = os.path.join(ROOT, "data", "article_index")


def norm(s: str) -> str:
    if s is None:
        return ""
    s = s.replace("\u00d0", "\u0110").replace("\u00f0", "\u0111")  # Ð/ð -> Đ/đ
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def load_fulltext(pdf_name: str):
    stem = os.path.splitext(pdf_name)[0]
    path = os.path.join(FULLTEXT, stem + ".txt")
    if not os.path.exists(path):
        return None, None, None
    raw = open(path, encoding="utf-8").read()
    # page split
    parts = re.split(r"=====PAGE (\d+)=====", raw)
    # parts[0] is preamble; then pairs (num, text)
    pages = {}
    preamble = parts[0]
    for i in range(1, len(parts), 2):
        num = int(parts[i])
        txt = parts[i + 1] if i + 1 < len(parts) else ""
        pages[num] = txt
    return raw, pages, preamble


def load_article_index(pdf_name: str):
    stem = os.path.splitext(pdf_name)[0]
    path = os.path.join(ARTIDX, stem + ".json")
    if not os.path.exists(path):
        return None
    return json.load(open(path, encoding="utf-8"))


def page_of_offset(page_starts, offset):
    # page_starts: list of (start_offset, page_number)
    lo, hi = 0, len(page_starts) - 1
    ans = page_starts[0][1]
    while lo <= hi:
        mid = (lo + hi) // 2
        if page_starts[mid][0] <= offset:
            ans = page_starts[mid][1]
            lo = mid + 1
        else:
            hi = mid - 1
    return ans


def build_page_starts(raw: str):
    starts = []
    for m in re.finditer(r"=====PAGE (\d+)=====", raw):
        starts.append((m.end(), int(m.group(1))))
    return starts


def article_segment(raw, page_starts, art_id, art_start, art_end):
    """Find the article heading that lies on a page within the article span, then
    return (segment, heading_offset, heading_page). Segment ends at next 'Điều N.' heading."""
    pat = re.compile(r"(?m)^\s*Điều\s+" + re.escape(str(art_id)) + r"\s*\.")
    best = None
    for m in pat.finditer(raw):
        pg = page_of_offset(page_starts, m.start())
        if art_start <= pg <= art_end:
            best = m
            break
    if best is None:
        # fallback: any occurrence whose page is closest to span
        for m in pat.finditer(raw):
            pg = page_of_offset(page_starts, m.start())
            if art_start - 1 <= pg <= art_end + 1:
                best = m
                break
    if best is None:
        return None, None, None
    nxt = re.compile(r"(?m)^\s*Điều\s+\d+\s*\.").search(raw, best.end())
    seg = raw[best.start(): nxt.start() if nxt else len(raw)]
    return seg, best.start(), page_of_offset(page_starts, best.start())


def collect_evidence_lists(item):
    """Yield (list_name, ev) for all evidence-bearing lists."""
    for key in ("evidence", "distractor_evidence", "context_evidence", "related_evidence"):
        for ev in item.get(key) or []:
            yield key, ev
    for part in item.get("parts") or []:
        for ev in part.get("evidence") or []:
            yield "parts.evidence", ev
        for ev in part.get("context_evidence") or []:
            yield "parts.context_evidence", ev


def main():
    items = json.load(open(TARGET, encoding="utf-8"))
    total_quotes = 0
    mismatch = []
    page_not_in_span = []
    declared_not_in_article = []
    not_in_article_segment = []
    article_missing = []
    file_missing = []
    clause_notes = []
    per_item = {}

    for item in items:
        qid = item["id"]
        ok_quotes = bad_quotes = 0
        for lname, ev in collect_evidence_lists(item):
            fname = ev.get("file", "")
            art_id = str(ev.get("article_id", ""))
            quote = ev.get("quote")
            if not quote:
                continue
            total_quotes += 1
            raw, pages, pre = load_fulltext(fname)
            idx = load_article_index(fname)
            if raw is None:
                file_missing.append((qid, lname, fname))
                continue
            if idx is None:
                file_missing.append((qid, lname, fname + " (index)"))
                continue
            arts = {str(a["article_id"]): a for a in idx["articles"]}
            if art_id not in arts:
                article_missing.append((qid, lname, fname, art_id))
                continue
            art = arts[art_id]
            nq = norm(quote)

            # 1) quote substring of whole normalised text
            found_all = nq in norm(raw)
            if not found_all:
                mismatch.append((qid, lname, art_id, quote[:90]))
                bad_quotes += 1
                continue

            # 2) quote appears on a page within declared [start,end]
            sp, ep = ev.get("start_page"), ev.get("end_page")
            page_hits = [p for p, txt in pages.items() if sp <= p <= ep and nq in norm(txt)]
            if not page_hits:
                # try contiguous two-page merge (page marker in middle of quote)
                merged_hit = False
                for p in range(sp, ep):
                    merged = norm(pages.get(p, "") + " " + pages.get(p + 1, ""))
                    if nq in merged:
                        merged_hit = True
                        break
                if not merged_hit:
                    page_not_in_span.append((qid, lname, art_id, sp, ep))
                    bad_quotes += 1

            # 3) declared span within article span
            if not (art["start_page"] <= sp and ep <= art["end_page"]):
                declared_not_in_article.append(
                    (qid, lname, art_id, (sp, ep), (art["start_page"], art["end_page"]))
                )

            # 4) quote inside actual article segment
            page_starts = build_page_starts(raw)
            seg, hoff, hpage = article_segment(raw, page_starts, art_id, art["start_page"], art["end_page"])
            if seg is None:
                not_in_article_segment.append((qid, lname, art_id, "HEADING_NOT_FOUND"))
            elif nq not in norm(seg):
                not_in_article_segment.append((qid, lname, art_id, "QUOTE_NOT_IN_SEGMENT", quote[:70]))
            if ok_quotes + bad_quotes >= 0:
                pass
            if (qid, lname, art_id) not in [(a, b, c) for a, b, c in []]:
                pass
            ok_quotes += 1
        per_item[qid] = (ok_quotes, bad_quotes)

    print("ITEMS", len(items))
    print("QUOTES", total_quotes)
    print("MISMATCH", len(mismatch))
    print("PAGE_NOT_IN_DECLARED_SPAN", len(page_not_in_span))
    print("DECLARED_SPAN_OUTSIDE_ARTICLE", len(declared_not_in_article))
    print("QUOTE_NOT_IN_ARTICLE_SEGMENT", len(not_in_article_segment))
    print("ARTICLE_MISSING", len(article_missing))
    print("FILE_MISSING", len(file_missing))
    for label, arr in [
        ("MISMATCH", mismatch),
        ("PAGE_NOT_IN_DECLARED_SPAN", page_not_in_span),
        ("DECLARED_SPAN_OUTSIDE_ARTICLE", declared_not_in_article),
        ("QUOTE_NOT_IN_ARTICLE_SEGMENT", not_in_article_segment),
        ("ARTICLE_MISSING", article_missing),
        ("FILE_MISSING", file_missing),
    ]:
        for row in arr:
            print(label, "|", row)
    print("--- per item (ok_quotes, bad_quotes) ---")
    for qid, (ok, bad) in per_item.items():
        print(qid, ok, bad)


if __name__ == "__main__":
    main()
