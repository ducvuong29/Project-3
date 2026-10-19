"""Create and validate manifest.csv (one row per PDF in the corpus).

Examples:
    # Create a manifest skeleton from a PDF folder (pages / text layer / tables are auto-filled;
    # existing rows are kept, new PDFs are appended)
    python manifest.py init ../raw/pdfs --out ../data/manifest.csv

    # Validate after filling in law_id, title_vi, role, ... by hand
    python manifest.py validate ../data/manifest.csv --pdf-dir ../raw/pdfs
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from textutil import norm_law_id

COLUMNS = ["file", "law_id", "title_vi", "doc_type", "role", "issued_date", "effective_date",
           "source_url", "downloaded_at", "pages", "has_text_layer", "n_table_pages", "notes",
           "url_kind", "scan_risk", "table_note", "amended_by", "est_pages",
           "domain", "effective_status", "expiry_date", "replaced_by"]
DOC_TYPES = {"luat", "nghi_dinh", "thong_tu", "other"}
ROLES = {"core", "guidance", "distractor"}
REQUIRED = ["file", "law_id", "title_vi", "doc_type", "role"]
DATE_COLS = ["issued_date", "effective_date", "downloaded_at", "expiry_date"]
# effective_status is informational: it is computed relative to a date (see status_on). expiry_date is
# the last calendar day the document was in force (inclusive); empty = still in force.
EFFECTIVE_STATUSES = {"in_force", "in_force_amended", "in_force_unverified", "in_force_amended_unverified",
                      "expired", "superseded_text", "not_yet_in_force"}
EXPIRED_STATUSES = {"expired", "superseded_text"}
DOMAINS = {"dan_su", "hon_nhan_gia_dinh", "hinh_su", "lao_dong", "an_ninh_mang", "ma_tuy", "vien_chuc",
           "cu_tru", "giao_duc", "dien_anh", "du_lich", "trong_tai", "khac"}
# file stem (after core_/guid_/dist_) prefix -> domain
DOMAIN_BY_FILE = [
    (("91-2015", "33-2005"), "dan_su"),
    (("52-2014", "22-2000", "126-2014", "52-2010"), "hon_nhan_gia_dinh"),
    (("01-VBHN", "100-2015"), "hinh_su"),
    (("45-2019", "10-2012", "145-2020", "135-2020", "12-2022", "283-2026", "11-2020", "09-2020",
      "293-2025", "74-2024"), "lao_dong"),
    (("24-2018", "116-2025", "53-2022"), "an_ninh_mang"),
    (("73-2021", "120-2025", "105-2021", "57-2022", "28-2026"), "ma_tuy"),
    (("58-2010", "129-2025", "115-2020", "259-2026"), "vien_chuc"),
    (("68-2020", "03-VBHN", "154-2024", "62-2021", "75-2022", "60-2014"), "cu_tru"),
    (("43-2019", "07-VBHN", "238-2025", "81-2021"), "giao_duc"),
    (("05-2022", "26-VBHN", "131-2022"), "dien_anh"),
    (("09-2017", "168-2017"), "du_lich"),
    (("54-2010", "63-2011"), "trong_tai"),
]
RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def guess_doc_type(law_id: str) -> str:
    """Guess doc_type from the number: '.../QH15' -> luat, '.../NĐ-CP' -> nghi_dinh, '.../TT-...' -> thong_tu."""
    s = norm_law_id(law_id)
    if re.search(r"/QH\d*$", s):
        return "luat"
    if "NĐ-CP" in s or "ND-CP" in s:
        return "nghi_dinh"
    if "/TT" in s:
        return "thong_tu"
    return "other" if s else ""


def domain_of_file(fname: str) -> str:
    """Legal domain label of a corpus file ('khac' when not mapped)."""
    stem = fname.split("_", 1)[-1]
    for prefixes, dom in DOMAIN_BY_FILE:
        if stem.startswith(prefixes):
            return dom
    return "khac"


def status_on(row: dict, on: str) -> str:
    """Effective status of a manifest row on date `on` (YYYY-MM-DD).

    not_yet_in_force before effective_date; expired / superseded_text after expiry_date; otherwise the
    stored in_force* label (default in_force). A document's status depends on the question date, so
    callers should use this instead of trusting a frozen label.
    """
    stored = row.get("effective_status", "")
    if row.get("effective_date") and on < row["effective_date"]:
        return "not_yet_in_force"
    if row.get("expiry_date") and on > row["expiry_date"]:
        return stored if stored in EXPIRED_STATUSES else "expired"
    return stored if stored.startswith("in_force") else "in_force"


def read_manifest(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def write_manifest(rows: list[dict], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})


def init_manifest(pdf_dir: str | Path, existing: list[dict] | None = None, inspect: bool = True) -> list[dict]:
    """Return manifest rows for all PDFs in pdf_dir; keeps manual fields of existing rows."""
    rows = {r["file"]: r for r in (existing or [])}
    for pdf in sorted(Path(pdf_dir).glob("*.pdf")):
        row = rows.setdefault(pdf.name, {c: "" for c in COLUMNS} | {"file": pdf.name})
        if inspect:
            from check_pdf import check_pdf
            rep = check_pdf(pdf)
            row["pages"] = str(rep.pages)
            row["has_text_layer"] = "true" if rep.has_text_layer else "false"
            row["n_table_pages"] = str(rep.n_table_pages)
        if not row.get("doc_type") and row.get("law_id"):
            row["doc_type"] = guess_doc_type(row["law_id"])
        if not row.get("domain"):
            row["domain"] = domain_of_file(pdf.name)
    return list(rows.values())


def validate_manifest(rows: list[dict], pdf_dir: str | Path | None = None) -> list[str]:
    """Return a list of error messages (empty = valid)."""
    errs: list[str] = []
    if rows and set(COLUMNS) - set(rows[0]):
        errs.append(f"missing columns: {sorted(set(COLUMNS) - set(rows[0]))}")
    files = Counter(r.get("file", "") for r in rows)
    for f, c in files.items():
        if c > 1:
            errs.append(f"file '{f}' listed {c} times")
    core_ids = Counter(norm_law_id(r["law_id"]) for r in rows if r.get("role") == "core" and r.get("law_id"))
    for lid, c in core_ids.items():
        if c > 1:
            errs.append(f"law_id '{lid}' used by {c} core documents (must be unique)")

    for i, r in enumerate(rows, start=2):  # line 1 is the header
        where = f"line {i} ({r.get('file', '?')})"
        for col in REQUIRED:
            if not r.get(col):
                errs.append(f"{where}: missing required '{col}'")
        if r.get("doc_type") and r["doc_type"] not in DOC_TYPES:
            errs.append(f"{where}: doc_type '{r['doc_type']}' not in {sorted(DOC_TYPES)}")
        if r.get("role") and r["role"] not in ROLES:
            errs.append(f"{where}: role '{r['role']}' not in {sorted(ROLES)}")
        for col in DATE_COLS:
            v = r.get(col, "")
            if v:
                if not RE_DATE.match(v):
                    errs.append(f"{where}: {col} '{v}' is not YYYY-MM-DD")
                else:
                    try:
                        date.fromisoformat(v)
                    except ValueError:
                        errs.append(f"{where}: {col} '{v}' is not a valid date")
        if r.get("issued_date") and r.get("effective_date") and RE_DATE.match(r["issued_date"]) \
                and RE_DATE.match(r["effective_date"]) and r["effective_date"] < r["issued_date"]                 and "VBHN" not in r.get("law_id", ""):  # a VBHN carries the date of the latest amendment it merges
            errs.append(f"{where}: effective_date is before issued_date")
        if r.get("effective_date") and r.get("expiry_date") and RE_DATE.match(r["effective_date"]) \
                and RE_DATE.match(r["expiry_date"]) and r["expiry_date"] < r["effective_date"]:
            errs.append(f"{where}: expiry_date is before effective_date")
        if r.get("effective_status") and r["effective_status"] not in EFFECTIVE_STATUSES:
            errs.append(f"{where}: effective_status '{r['effective_status']}' not in {sorted(EFFECTIVE_STATUSES)}")
        if r.get("effective_status") in EXPIRED_STATUSES and not r.get("expiry_date"):
            errs.append(f"{where}: effective_status '{r['effective_status']}' needs an expiry_date")
        if r.get("domain") and r["domain"] not in DOMAINS:
            errs.append(f"{where}: domain '{r['domain']}' not in {sorted(DOMAINS)}")
        for col in ("pages", "n_table_pages"):
            if r.get(col) and not r[col].isdigit():
                errs.append(f"{where}: {col} must be an integer")
        if r.get("has_text_layer") and r["has_text_layer"].lower() not in ("true", "false"):
            errs.append(f"{where}: has_text_layer must be true/false")
        if pdf_dir and r.get("file") and not (Path(pdf_dir) / r["file"]).is_file():
            errs.append(f"{where}: file not found in {pdf_dir}")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Create or validate the corpus manifest.csv.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="Create/update manifest rows from a PDF folder")
    p_init.add_argument("pdf_dir")
    p_init.add_argument("--out", default="manifest.csv")
    p_init.add_argument("--no-inspect", action="store_true", help="Do not open PDFs to fill pages/text/tables")
    p_val = sub.add_parser("validate", help="Validate a manifest")
    p_val.add_argument("manifest")
    p_val.add_argument("--pdf-dir", help="Check that every file exists in this folder")
    args = ap.parse_args(argv)

    if args.cmd == "init":
        existing = read_manifest(args.out) if Path(args.out).exists() else []
        rows = init_manifest(args.pdf_dir, existing, inspect=not args.no_inspect)
        write_manifest(rows, args.out)
        print(f"Wrote {len(rows)} rows to {args.out}. Fill in law_id, title_vi, role, dates, source_url.")
        return 0

    rows = read_manifest(args.manifest)
    errs = validate_manifest(rows, args.pdf_dir)
    for e in errs:
        print(e)
    print(f"{len(rows)} rows, {len(errs)} errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
