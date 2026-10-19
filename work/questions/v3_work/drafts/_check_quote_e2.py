# -*- coding: utf-8 -*-
"""Kiem tra quote nguyen van + trung ID/gold pair cho E2_exception.json.

Chay: PYTHONIOENCODING=utf-8 python questions/v3_work/drafts/_check_quote_e2.py
Kiem tra:
  1. Moi evidence.quote xuat hien nguyen van (NFC, gop whitespace) trong fulltext cache.
  2. Khoang trang khai bao chua quote (tu dong goi y neu sai).
  3. evidence.law_id khop voi corpus/manifest.csv.
  4. ID khong trung master.json.
  5. Gold pair (exception_article) khong trung item exception da co trong master
     (canh bao neu trung evidence pair cua exception cu / cau ALQAC dan su - gia dinh).
"""
from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(r"F:\RAG\work")
DRAFT = ROOT / "questions/v3_work/drafts/E2_exception.json"
MASTER = ROOT / "questions/eval_v2/master.json"
MANIFEST = ROOT / "corpus/manifest.csv"
CACHE = ROOT / "data/fulltext_cache"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def load_pages(path: Path):
    raw = path.read_text(encoding="utf-8")
    parts = re.split(r"=====PAGE\s+(\d+)=====", raw)
    return [(int(parts[i]), parts[i + 1]) for i in range(1, len(parts), 2)]


def find_pages(pages, quote: str):
    q = norm(quote)
    single = [p for p, txt in pages if q in norm(txt)]
    if single:
        return [(p, p) for p in single]
    spans = []
    for i in range(len(pages) - 1):
        if q in norm(pages[i][1] + " " + pages[i + 1][1]):
            spans.append((pages[i][0], pages[i + 1][0]))
    if spans:
        return spans
    for i in range(len(pages) - 2):
        if q in norm(" ".join(pages[i + k][1] for k in range(3))):
            spans.append((pages[i][0], pages[i + 2][0]))
    return spans


def load_manifest():
    rows = {}
    with MANIFEST.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            fname = (row.get("file") or "").strip()
            if fname:
                rows[Path(fname).stem] = (row.get("law_id") or "").strip()
    return rows


def main() -> int:
    if not DRAFT.exists():
        print(f"Khong thay {DRAFT}")
        return 2
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    if isinstance(draft, dict):
        draft = draft.get("questions", [])
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    if isinstance(master, dict):
        master = master.get("questions", [])
    manifest = load_manifest()

    master_ids = {q.get("id") for q in master}
    exc_ea, exc_ev, alqac_pairs = set(), set(), set()
    for q in master:
        if q.get("question_type") == "exception":
            ea = q.get("exception_article") or {}
            if ea.get("law_id") and ea.get("article_id"):
                exc_ea.add((ea["law_id"], str(ea["article_id"])))
            for ev in q.get("evidence") or []:
                exc_ev.add((ev.get("law_id"), str(ev.get("article_id"))))
        if str(q.get("source", "")).startswith("alqac") and q.get("domain") in (
            "dan_su",
            "hon_nhan_gia_dinh",
        ):
            for ev in q.get("evidence") or []:
                alqac_pairs.add((ev.get("law_id"), str(ev.get("article_id"))))

    errs, warns = [], []
    n_quotes = 0
    pages_cache = {}

    for item in draft:
        qid = item.get("id", "<no-id>")
        if qid in master_ids:
            errs.append(f"[{qid}] ID trung master.json")

        ea = item.get("exception_article") or {}
        gold = (ea.get("law_id"), str(ea.get("article_id")))
        if not all(gold):
            errs.append(f"[{qid}] thieu exception_article")
        else:
            if gold in exc_ea:
                errs.append(f"[{qid}] gold pair {gold} da dung trong exception cu")
            if gold in alqac_pairs:
                errs.append(f"[{qid}] gold pair {gold} trung cau ALQAC dan su - gia dinh")
            if gold in exc_ev:
                warns.append(f"[{qid}] gold pair {gold} da xuat hien trong evidence exception cu")

        for k, ev in enumerate(item.get("evidence") or []):
            n_quotes += 1
            fname = ev.get("file", "")
            stem = Path(fname).stem
            if ev.get("law_id") != manifest.get(stem):
                errs.append(
                    f"[{qid}] evidence[{k}] law_id {ev.get('law_id')!r} != manifest {manifest.get(stem)!r}"
                )
            path = CACHE / f"{stem}.txt"
            if not path.exists():
                errs.append(f"[{qid}] evidence[{k}] khong thay cache {path.name}")
                continue
            if stem not in pages_cache:
                pages_cache[stem] = load_pages(path)
            pages = pages_cache[stem]
            quote = ev.get("quote") or ""
            if not quote.strip():
                errs.append(f"[{qid}] evidence[{k}] quote rong")
                continue
            hits = find_pages(pages, quote)
            if not hits:
                errs.append(f"[{qid}] evidence[{k}] QUOTE KHONG KHOP trong {path.name}")
                continue
            claimed = (ev.get("start_page"), ev.get("end_page"))
            if claimed not in hits:
                errs.append(
                    f"[{qid}] evidence[{k}] page khai {claimed} nhung quote nam trong {hits}"
                )

        for k, ev in enumerate(item.get("distractor_evidence") or []):
            n_quotes += 1
            dstem = Path(ev.get("file", "")).stem
            path = CACHE / f"{dstem}.txt"
            if not path.exists():
                errs.append(f"[{qid}] distractor_evidence[{k}] khong thay cache {path.name}")
            else:
                if dstem not in pages_cache:
                    pages_cache[dstem] = load_pages(path)
                if not find_pages(pages_cache[dstem], ev.get("quote") or ""):
                    errs.append(f"[{qid}] distractor_evidence[{k}] quote khong khop")
            if ev.get("law_id") != manifest.get(dstem):
                errs.append(f"[{qid}] distractor_evidence[{k}] law_id khong khop manifest")

    print(f"{len(draft)} items, {n_quotes} quotes")
    for w in warns:
        print("WARN", w)
    for e in errs:
        print("ERR ", e)
    print(f"RESULT: {len(errs)} errors, {len(warns)} warnings")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
