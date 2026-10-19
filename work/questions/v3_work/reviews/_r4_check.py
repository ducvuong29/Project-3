# -*- coding: utf-8 -*-
"""R4 independent checker for E1/E2 exception drafts.

Checks:
  1. every evidence/distractor quote is verbatim in fulltext cache (NFC, whitespace collapsed)
  2. quote page span vs claimed start/end page
  3. evidence article_id vs article_index page range
  4. law_id vs corpus/manifest.csv; effective status at 2025-06-01
  5. duplicate id / gold pair / evidence pair vs master + W2 final + F2 dropped
  6. near-duplicate question text (4-gram containment) vs master, ALQAC dan_su/hon_nhan_gia_dinh,
     W2 final, F2 dropped, and E1 vs E2
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(r"F:\RAG\work")
DRAFTS = [ROOT / "questions/v3_work/drafts/E1_exception.json",
          ROOT / "questions/v3_work/drafts/E2_exception.json"]
MASTER = ROOT / "questions/eval_v2/master.json"
W2 = ROOT / "questions/v3_work/final/W2_exception_final.json"
F2 = ROOT / "questions/v3_work/final/F2_dropped.json"
MANIFEST = ROOT / "corpus/manifest.csv"
CACHE = ROOT / "data/fulltext_cache"
AINDEX = ROOT / "data/article_index"
QDATE = "2025-06-01"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = s.translate(str.maketrans({"Ð": "Đ", "ð": "đ"}))
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def load_pages(path: Path):
    raw = path.read_text(encoding="utf-8")
    parts = re.split(r"=====PAGE\s+(\d+)=====", raw)
    return [(int(parts[i]), parts[i + 1]) for i in range(1, len(parts), 2)]


def find_spans(pages, quote: str, max_join=3):
    q = norm(quote)
    hits = []
    single = [p for p, txt in pages if q in norm(txt)]
    if single:
        return [(p, p) for p in single]
    for n in range(2, max_join + 1):
        for i in range(len(pages) - n + 1):
            joined = norm(" ".join(pages[i + k][1] for k in range(n)))
            if q in joined:
                hits.append((pages[i][0], pages[i + n - 1][0]))
    return hits


def load_manifest():
    rows = {}
    with MANIFEST.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            fname = (row.get("file") or "").strip()
            if fname:
                rows[Path(fname).stem] = row
    return rows


def article_index(stem):
    p = AINDEX / f"{stem}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def ngrams(text: str, n=4):
    toks = re.findall(r"\w+", norm(text).lower())
    return {tuple(toks[i:i + n]) for i in range(max(0, len(toks) - n + 1))}


def containment(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def main():
    manifest = load_manifest()
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    w2 = json.loads(W2.read_text(encoding="utf-8"))
    f2 = json.loads(F2.read_text(encoding="utf-8"))
    drafts = []
    for f in DRAFTS:
        items = json.loads(f.read_text(encoding="utf-8"))
        for it in items:
            it["_src"] = f.stem
        drafts.extend(items)

    print(f"== {len(drafts)} draft items ==")
    pages_cache = {}

    # --- ids / pairs in reference sets
    master_ids = {q.get("id") for q in master}
    w2_ids = {q.get("id") for q in w2}
    f2_ids = {q.get("id") for q in f2}
    exc_gold = {}
    for q in master:
        if q.get("question_type") == "exception":
            ea = q.get("exception_article") or {}
            if ea.get("law_id"):
                exc_gold[(ea["law_id"], str(ea["article_id"]))] = q.get("id")
    for q in w2:
        ea = q.get("exception_article") or {}
        if ea.get("law_id"):
            exc_gold.setdefault((ea["law_id"], str(ea["article_id"])), q.get("id"))
    for q in f2:
        print("F2 dropped:", q.get("id"), "|", str(q.get("reason"))[:160])

    # reference questions for similarity
    refs = []
    for q in master:
        is_alqac_dg = str(q.get("source", "")).startswith("alqac") and q.get("domain") in ("dan_su", "hon_nhan_gia_dinh")
        tag = "ALQAC-DS/GĐ" if is_alqac_dg else ("MASTER-exc" if q.get("question_type") == "exception" else "MASTER")
        refs.append((q.get("id"), tag, q.get("question", ""), q.get("question_type"), q.get("source", "")))
    for q in w2:
        refs.append((q.get("id"), "W2-final", q.get("question", ""), q.get("question_type"), q.get("source", "")))
    for q in f2:
        refs.append((q.get("id"), "F2-dropped", q.get("question", ""), None, None))
    ref_ng = [(rid, tag, ngrams(txt)) for rid, tag, txt, _, _ in refs]

    # duplicate-evidence pairs in exception refs
    exc_ev_pairs = {}
    for q in master + w2:
        if q.get("question_type") == "exception":
            for ev in q.get("evidence") or []:
                exc_ev_pairs.setdefault((ev.get("law_id"), str(ev.get("article_id"))), []).append(q.get("id"))

    for item in drafts:
        qid = item["id"]
        print(f"\n--- {qid} ({item['_src']}) ---")
        errs = []

        # ids
        for label, idset in (("master", master_ids), ("W2", w2_ids), ("F2", f2_ids)):
            if qid in idset:
                errs.append(f"ID trung {label}")

        # gold pair
        ea = item.get("exception_article") or {}
        gold = (ea.get("law_id"), str(ea.get("article_id")))
        if gold in exc_gold:
            errs.append(f"gold pair {gold} trung exception {exc_gold[gold]}")
        if gold in exc_ev_pairs:
            print(f"  WARN gold pair {gold} xuat hien trong evidence cua {exc_ev_pairs[gold]}")

        # evidence
        for k, ev in enumerate(item.get("evidence") or []):
            stem = Path(ev.get("file", "")).stem
            row = manifest.get(stem)
            if not row:
                errs.append(f"ev[{k}] file khong co manifest: {stem}")
                continue
            if ev.get("law_id") != row.get("law_id"):
                errs.append(f"ev[{k}] law_id {ev.get('law_id')} != manifest {row.get('law_id')}")
            # effective status
            eff = (row.get("effective_date") or "").strip()
            exp = (row.get("expiry_date") or "").strip()
            status = (row.get("effective_status") or "").strip()
            ok = bool(eff) and eff <= QDATE and (not exp or exp >= QDATE)
            print(f"  ev[{k}] {stem} law={row.get('law_id')} eff={eff} exp={exp or '-'} status={status} in_force@2025-06-01={ok}")
            if not ok:
                errs.append(f"ev[{k}] van ban khong hieu luc tai {QDATE}")
            path = CACHE / f"{stem}.txt"
            if not path.exists():
                errs.append(f"ev[{k}] khong thay cache {path.name}")
                continue
            if stem not in pages_cache:
                pages_cache[stem] = load_pages(path)
            pages = pages_cache[stem]
            quote = ev.get("quote") or ""
            if not norm(quote):
                errs.append(f"ev[{k}] quote rong")
                continue
            spans = find_spans(pages, quote)
            if not spans:
                errs.append(f"ev[{k}] QUOTE KHONG KHOP")
                # diagnostics: try first 40 chars
                head = norm(quote)[:60]
                near = [p for p, txt in pages if head[:30] in norm(txt)]
                print(f"      quote head: {head!r}; head-30 pages: {near}")
            else:
                claimed = (ev.get("start_page"), ev.get("end_page"))
                flag = "OK" if claimed in spans else f"PAGE-LECH claimed={claimed} actual={spans}"
                print(f"  ev[{k}] quote {flag}")
                if claimed not in spans:
                    errs.append(f"ev[{k}] page {flag}")
            # article index
            ai = article_index(stem)
            if ai:
                arts = {str(a.get("article_id")).lower(): a for a in ai.get("articles", [])}
                aid = str(ev.get("article_id")).lower()
                a = arts.get(aid)
                if not a:
                    errs.append(f"ev[{k}] article {aid} khong co trong article_index")
                else:
                    print(f"  ev[{k}] article_index {aid}: pages {a.get('start_page')}-{a.get('end_page')} | {a.get('title','')}")
                    if (ev.get("start_page"), ev.get("end_page")) != (a.get("start_page"), a.get("end_page")):
                        print(f"      NOTE claimed pages != article_index pages")
                    # quote page must be within article range
                    if spans and not any(a.get("start_page") <= s and e <= a.get("end_page") for s, e in spans):
                        errs.append(f"ev[{k}] quote nam ngoai khoang trang article_index")
        # exception_article exists in index? find file with matching law_id
        if gold[0] and gold[1]:
            found = False
            for stem, row in manifest.items():
                if row.get("law_id") == gold[0]:
                    ai = article_index(stem)
                    if ai:
                        arts = {str(a.get("article_id")).lower() for a in ai.get("articles", [])}
                        if str(gold[1]).lower() in arts:
                            found = True
                    break
            if not found:
                errs.append(f"exception_article {gold} khong tim thay trong article_index (co the do file khong co index)")

        # duplicate text similarity
        mine = ngrams(item.get("question", ""))
        best = []
        for rid, tag, ng in ref_ng:
            s = containment(mine, ng)
            if s >= 0.30:
                best.append((s, rid, tag))
        best.sort(reverse=True)
        for s, rid, tag in best[:6]:
            print(f"  SIM {s:.2f} vs {rid} [{tag}]")
        if best and best[0][0] >= 0.55:
            errs.append(f"gan trung cau hoi voi {best[0][1]} ({best[0][0]:.2f})")

        print("  ISSUES:", errs if errs else "none")

    # cross E1 vs E2
    print("\n== cross E1/E2 similarity >= 0.40 ==")
    e1 = [x for x in drafts if x["id"].startswith("e1")]
    e2 = [x for x in drafts if x["id"].startswith("e2")]
    for a in e1:
        for b in e2:
            s = containment(ngrams(a["question"]), ngrams(b["question"]))
            if s >= 0.40:
                print(f"  {a['id']} vs {b['id']}: {s:.2f}")


if __name__ == "__main__":
    main()
