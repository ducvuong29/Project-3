# -*- coding: utf-8 -*-
"""F4 final checker: quote verbatim, page ranges, schema-adjacent checks,
duplicate ids/gold pairs, 4-gram similarity, manifest effectiveness."""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import unicodedata

BASE = r"F:\RAG\work"
CACHE = os.path.join(BASE, "data", "fulltext_cache")
INDEX = os.path.join(BASE, "data", "article_index")
MASTER = os.path.join(BASE, "questions", "eval_v2", "master.json")
W2 = os.path.join(BASE, "questions", "v3_work", "final", "W2_exception_final.json")
F2D = os.path.join(BASE, "questions", "v3_work", "final", "F2_dropped.json")
MANIFEST = os.path.join(BASE, "corpus", "manifest.csv")
DATE = "2025-06-01"


def norm(s: str) -> str:
    s = s.replace("Ð", "Đ").replace("ð", "đ")
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip()


def page_split(text: str):
    marks = list(re.finditer(r"=====PAGE (\d+)=====", text))
    pages = {}
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        pages[int(m.group(1))] = norm(text[start:end])
    return pages, norm(text)


def load_index(stem: str):
    p = os.path.join(INDEX, stem + ".json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding="utf-8"))
    return {str(a.get("article_id")): a for a in d.get("articles", [])}


def grams(s: str, n=4):
    words = re.findall(r"\w+", s.lower(), flags=re.UNICODE)
    return set(tuple(words[i:i + n]) for i in range(len(words) - n + 1))


def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=os.path.join(BASE, "questions", "v3_work", "final", "E_exception_final.json"))
    ap.add_argument("--no-sim", action="store_true")
    args = ap.parse_args()

    items = json.load(open(args.target, encoding="utf-8"))
    print("TARGET", args.target)
    print("ITEMS", len(items))

    # ---------- quote + page ----------
    quote_total = 0
    quote_bad = 0
    page_bad = 0
    page_span = 0
    art_missing = 0
    caches = {}
    indexes = {}
    for q in items:
        for i, ev in enumerate(q.get("evidence") or []):
            quote_total += 1
            stem = os.path.splitext(ev.get("file", ""))[0]
            if stem not in caches:
                txt_path = os.path.join(CACHE, stem + ".txt")
                if not os.path.exists(txt_path):
                    print("MISSING CACHE", stem)
                    caches[stem] = ({}, "")
                else:
                    caches[stem] = page_split(open(txt_path, encoding="utf-8").read())
                indexes[stem] = load_index(stem)
            pages, whole = caches[stem]
            idx = indexes.get(stem)
            qn = norm(ev.get("quote") or "")
            if not qn or qn not in whole:
                quote_bad += 1
                print("QUOTE_MISMATCH", q["id"], "art", ev.get("article_id"), "cl", ev.get("clause"), "|", qn[:90])
                continue
            found = [p for p, t in pages.items() if qn in t]
            sp, ep = ev.get("start_page"), ev.get("end_page")
            if not isinstance(sp, int) or not isinstance(ep, int) or sp > ep:
                page_bad += 1
                print("PAGE_RANGE_INVALID", q["id"], "art", ev.get("article_id"), sp, ep)
            elif found:
                if not any(sp <= p <= ep for p in found):
                    page_bad += 1
                    print("QUOTE_PAGE_OUTSIDE_DECLARED", q["id"], "art", ev.get("article_id"),
                          "declared", sp, ep, "found", found)
            else:
                page_span += 1
                print("QUOTE_SPANS_PAGE_MARKER", q["id"], "art", ev.get("article_id"), "declared", sp, ep)
            if idx is not None:
                art = idx.get(str(ev.get("article_id")))
                if art is None:
                    art_missing += 1
                    print("ARTICLE_NOT_IN_INDEX", q["id"], "art", ev.get("article_id"))
                elif isinstance(sp, int) and isinstance(ep, int):
                    if not (art["start_page"] <= sp <= ep <= art["end_page"]):
                        page_bad += 1
                        print("DECLARED_OUTSIDE_ARTICLE", q["id"], "art", ev.get("article_id"),
                              "declared", sp, ep, "article", art["start_page"], art["end_page"])
    print("QUOTES", quote_total, "MISMATCH", quote_bad, "PAGEBAD", page_bad,
          "SPAN", page_span, "ART_MISSING", art_missing)

    # ---------- ids + gold pairs ----------
    master = json.load(open(MASTER, encoding="utf-8"))
    w2 = json.load(open(W2, encoding="utf-8"))
    f2d = json.load(open(F2D, encoding="utf-8"))
    ids_master = {q.get("id") for q in master}
    ids_w2 = {q.get("id") for q in w2}
    ids_f2 = {q.get("id") for q in f2d}
    ids_final = [q.get("id") for q in items]
    dup_ids = [i for i in ids_final if i in ids_master or i in ids_w2 or i in ids_f2]
    dup_self = sorted({i for i in ids_final if ids_final.count(i) > 1})
    print("DUP_IDS_WITH_MASTER_W2_F2", dup_ids, "DUP_SELF", dup_self)

    def exc_pairs(qs):
        out = {}
        for q in qs:
            ea = q.get("exception_article")
            if isinstance(ea, dict) and ea.get("law_id") and ea.get("article_id") is not None:
                out.setdefault((str(ea["law_id"]), str(ea["article_id"])), []).append(q.get("id"))
        return out

    master_exc = [q for q in master if q.get("question_type") == "exception"]
    p_master = exc_pairs(master_exc)
    p_w2 = exc_pairs(w2)
    p_final = exc_pairs(items)
    collisions = []
    for pair, qids in p_final.items():
        if pair in p_master or pair in p_w2:
            collisions.append((pair, qids, p_master.get(pair), p_w2.get(pair)))
    print("GOLD_PAIR_COLLISIONS", collisions if collisions else "NONE")

    # evidence article pairs that are used as exception gold elsewhere (informational)
    def ev_pairs(qs):
        out = {}
        for q in qs:
            for ev in q.get("evidence") or []:
                if ev.get("law_id") and ev.get("article_id") is not None:
                    out.setdefault((str(ev["law_id"]), str(ev["article_id"])), []).append(q.get("id"))
        return out
    ev_final = ev_pairs(items)
    ev_exc_elsewhere = {}
    for src_name, qs in (("master_exc", master_exc), ("w2", w2)):
        for pair, qids in ev_pairs(qs).items():
            if pair in ev_final:
                ev_exc_elsewhere.setdefault(pair, {})[src_name] = qids
    print("EVIDENCE_ARTICLE_ALSO_IN_EXCEPTION_ELSEWHERE", json.dumps(ev_exc_elsewhere, ensure_ascii=False))

    # ---------- manifest ----------
    man = {}
    with open(MANIFEST, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            man[row.get("law_id")] = row
    law_ids = sorted({ev.get("law_id") for q in items for ev in (q.get("evidence") or []) if ev.get("law_id")})
    print("LAWS", law_ids)
    for law in law_ids:
        row = man.get(law)
        if not row:
            print("LAW_NOT_IN_MANIFEST", law)
            continue
        eff = row.get("effective_date") or ""
        exp = row.get("expiry_date") or ""
        ok = (eff <= DATE) and (not exp or exp >= DATE)
        print("LAW", law, "eff", eff, "exp", exp or "-", "IN_FORCE", ok, "status", row.get("effective_status"))

    # ---------- 4-gram ----------
    if not args.no_sim:
        corpus = []
        for q in master:
            corpus.append((q.get("id"), "master", q.get("domain"), q.get("question", "")))
        for q in w2:
            corpus.append((q.get("id"), "w2", q.get("domain"), q.get("question", "")))
        for q in f2d:
            corpus.append((q.get("id"), "f2drop", q.get("domain"), q.get("question", "")))
        cg = [(cid, src, dom, grams(txt), txt) for cid, src, dom, txt in corpus if txt]
        print("SIM_CORPUS", len(cg))
        for q in items:
            g = grams(q.get("question", ""))
            scored = sorted(((jac(g, x[3]), x[0], x[1], x[2], x[4]) for x in cg), reverse=True)
            top = scored[:3]
            print("SIM", q["id"], "TOP", [(round(s, 3), cid, src) for s, cid, src, dom, txt in top])
            alq = [x for x in scored if str(x[1]).startswith("alqac_")]
            if alq:
                s, cid, src, dom, txt = alq[0]
                print("SIM_ALQAC", q["id"], round(s, 3), cid)

    # ---------- schema ----------
    cmd = [sys.executable, os.path.join(BASE, "tools", "schema.py"), args.target, "--no-split", "--no-refs"]
    print("SCHEMA_CMD", " ".join(cmd))
    p = subprocess.run(cmd, cwd=BASE, capture_output=True, text=True, encoding="utf-8")
    print("SCHEMA_RC", p.returncode)
    print(p.stdout.strip())
    if p.stderr.strip():
        print("SCHEMA_STDERR", p.stderr.strip())


if __name__ == "__main__":
    main()
