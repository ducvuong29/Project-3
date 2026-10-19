# -*- coding: utf-8 -*-
"""Check that every evidence quote in E1_exception.json appears verbatim
(NFC-normalized, whitespace-insensitive) in the matching fulltext cache file."""
import json
import os
import re
import sys
import unicodedata

BASE = r"F:\RAG\work"
DRAFTS = os.path.join(BASE, "questions", "v3_work", "drafts")
CACHE = os.path.join(BASE, "data", "fulltext_cache")
TARGET = os.path.join(DRAFTS, "E1_exception.json")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    if not os.path.exists(TARGET):
        print("No E1_exception.json yet.")
        return 1
    items = json.load(open(TARGET, encoding="utf-8"))
    cache = {}
    total = 0
    bad = 0
    for q in items:
        for i, ev in enumerate(q.get("evidence") or []):
            total += 1
            stem = os.path.splitext(ev["file"])[0]
            txt_path = os.path.join(CACHE, stem + ".txt")
            if txt_path not in cache:
                if not os.path.exists(txt_path):
                    print(f"MISSING FILE {txt_path}")
                    bad += 1
                    continue
                cache[txt_path] = norm(open(txt_path, encoding="utf-8").read())
            quote = ev.get("quote") or ""
            ok = norm(quote) in cache[txt_path]
            if ok:
                print(f"OK       {q['id']} evidence[{i}] art.{ev.get('article_id')} "
                      f"cl.{ev.get('clause')} p.{ev.get('start_page')}-{ev.get('end_page')}")
            else:
                bad += 1
                print(f"MISMATCH {q['id']} evidence[{i}] art.{ev.get('article_id')} "
                      f"cl.{ev.get('clause')}")
                print("  quote:", quote[:180])
    print(f"\n{len(items)} items, {total} quotes, {bad} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
