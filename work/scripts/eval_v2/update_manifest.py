"""Task 3: extend corpus/manifest.csv (domain, effective_status, expiry_date, replaced_by), add the two
downloaded decrees (NĐ 259/2026, NĐ 283/2026), build their fulltext_cache + article_index, then validate.

Re-runnable (idempotent). Values come from reports/07_corpus_currency_audit.md section 3; confidence L (and
M with an unofficial source) is flagged in `notes`. effective_status is computed as of AS_OF with
manifest.status_on and is informational only: callers must compute status from the question date.

    python scripts/eval_v2/update_manifest.py
    python tools/manifest.py validate corpus/manifest.csv --pdf-dir raw/pdfs
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "tools"))

import pymupdf  # noqa: E402
from article_pages import index_pdf  # noqa: E402
from check_pdf import check_pdf  # noqa: E402
from manifest import (COLUMNS, domain_of_file, read_manifest, status_on,  # noqa: E402
                      validate_manifest, write_manifest)

import json  # noqa: E402

AS_OF = "2026-10-18"
MANIFEST = BASE / "corpus" / "manifest.csv"
PDFS = BASE / "raw" / "pdfs"

# file prefix -> (audit effective_status, expiry_date, replaced_by, confidence, flag)
# flag: "" | "unofficial" (M but resting on unofficial sources)
AUDIT = {
    "core_91-2015": ("in_force", "", "", "M", ""),
    "core_01-VBHN": ("in_force_amended", "", "", "M", ""),
    "core_45-2019": ("in_force_amended", "", "", "M", ""),
    "core_24-2018": ("expired", "2026-06-30", "116/2025/QH15", "H", ""),
    "core_54-2010": ("in_force_amended_unverified", "", "", "L", ""),
    "core_68-2020": ("in_force_amended", "", "", "M", ""),
    "core_52-2014": ("in_force", "", "", "M", ""),
    "core_73-2021": ("expired", "2026-06-30", "120/2025/QH15", "H", ""),
    "core_05-2022": ("in_force", "", "", "M", ""),
    "core_43-2019": ("in_force_amended", "", "", "M", ""),
    "core_09-2017": ("in_force", "", "", "M", ""),
    "core_58-2010": ("expired", "2026-06-30", "129/2025/QH15", "H", ""),
    "guid_145-2020": ("in_force", "", "", "M", ""),
    "guid_135-2020": ("in_force", "", "", "L", ""),
    "guid_293-2025": ("in_force", "", "", "H", ""),
    "guid_11-2020": ("in_force_amended", "", "", "M", ""),
    "guid_09-2020": ("in_force", "", "", "L", ""),
    # confirmed from the signed decree text now in the corpus: Điều 66.4 of NĐ 283/2026
    "guid_12-2022": ("expired", "2026-09-09", "283/2026/NĐ-CP", "H", ""),
    "guid_154-2024": ("in_force", "", "", "M", ""),
    "guid_75-2022": ("in_force_unverified", "", "", "L", ""),
    "guid_53-2022": ("in_force_unverified", "", "", "L", ""),
    "guid_105-2021": ("in_force_unverified", "", "", "L", ""),
    "guid_57-2022": ("expired", "2026-01-18", "28/2026/NĐ-CP", "M", "unofficial"),
    "guid_168-2017": ("in_force_amended", "", "", "M", ""),
    "guid_131-2022": ("in_force", "", "", "M", ""),
    "guid_238-2025": ("in_force", "", "", "H", ""),
    # confirmed from the Công báo text now in the corpus: Điều 61.2.a of NĐ 259/2026
    "guid_115-2020": ("expired", "2026-06-30", "259/2026/NĐ-CP", "H", ""),
    "guid_63-2011": ("in_force_amended_unverified", "", "", "L", ""),
    "guid_126-2014": ("in_force", "", "", "L", ""),
    "guid_326-2016": ("in_force", "", "", "L", ""),
    "dist_10-2012": ("expired", "2020-12-31", "45/2019/QH14", "H", ""),
    "dist_03-VBHN": ("expired", "2021-06-30", "68/2020/QH14", "H", ""),
    "dist_07-VBHN": ("expired", "2020-06-30", "43/2019/QH14", "H", ""),
    "dist_100-2015": ("superseded_text", "2017-12-31", "01/VBHN-VPQH", "H", ""),
    "dist_116-2025": ("in_force", "", "", "H", ""),
    "dist_120-2025": ("in_force", "", "", "H", ""),
    "dist_129-2025": ("in_force", "", "", "H", ""),
    "dist_26-VBHN": ("expired", "2022-12-31", "05/2022/QH15", "H", ""),
    "dist_60-2014": ("in_force", "", "", "L", ""),
    "dist_52-2010": ("in_force", "", "", "M", ""),
    "dist_02-2011": ("in_force_amended", "", "", "M", ""),
    "dist_74-2024": ("expired", "2025-12-31", "293/2025/NĐ-CP", "H", ""),
    "dist_28-2026": ("in_force", "", "", "M", "unofficial"),
    "dist_62-2021": ("expired", "2025-01-09", "154/2024/NĐ-CP", "H", ""),
    "dist_81-2021": ("expired", "2025-09-02", "238/2025/NĐ-CP", "H", ""),
    "dist_22-2000": ("expired", "2014-12-31", "52/2014/QH13", "H", ""),
    "dist_33-2005": ("expired", "2016-12-31", "91/2015/QH13", "H", ""),
}

NEW_ROWS = [
    {
        "file": "guid_259-2026-ND-CP_tuyen-dung-quan-ly-vien-chuc.pdf",
        "law_id": "259/2026/NĐ-CP",
        "title_vi": "Nghị định quy định về tuyển dụng, sử dụng và quản lý viên chức",
        "doc_type": "nghi_dinh", "role": "guidance",
        "issued_date": "2026-06-30", "effective_date": "2026-07-01",
        "source_url": "https://congbao.chinhphu.vn",
        "downloaded_at": "2026-10-17", "url_kind": "official_page", "scan_risk": "low",
        "table_note": "unknown", "amended_by": "",
        "effective_status": "in_force", "expiry_date": "", "replaced_by": "",
        "notes": "Guides 129/2025/QH15 (Luật Viên chức). Công báo số 411, 18-07-2026 (text layer). Điều 61: effective "
                 "2026-07-01 and repeals NĐ 115/2020, NĐ 85/2023, NĐ 101/2017, NĐ 89/2021. Direct Công báo URL not "
                 "recorded (source_url is the site root).",
    },
    {
        "file": "guid_283-2026-ND-CP_xu-phat-vphc-lao-dong-bhxh.pdf",
        "law_id": "283/2026/NĐ-CP",
        "title_vi": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực lao động, bảo hiểm xã hội, "
                    "người lao động Việt Nam đi làm việc ở nước ngoài theo hợp đồng",
        "doc_type": "nghi_dinh", "role": "guidance",
        "issued_date": "2026-07-15", "effective_date": "2026-09-10",
        "source_url": "https://storage-vnportal.vnpt.vn/qnm-ubnd/7872/",
        "downloaded_at": "2026-10-17", "url_kind": "pdf_direct", "scan_risk": "low",
        "table_note": "unknown", "amended_by": "",
        "effective_status": "in_force", "expiry_date": "", "replaced_by": "",
        "notes": "Replaces 12/2022/NĐ-CP (Điều 66.4). Signed copy from the Quảng Nam UBND portal (full file path not "
                 "recorded; source_url is the portal folder); the official datafiles copy is image-only. Điều 66.2-3: "
                 "some provisions take effect later (Điều 61.2, 63.11; Điều 7.2.e-h and 14). article_index lacks Điều 17 and "
                 "Điều 67 (digital-signature stamp text hides the headings; use fulltext_cache).",
    },
]

BLDS_AMENDED_BY = ("No amending law found (currency audit 07, conf. M). 142/2025/QH15 is the Luật Phục hồi, phá sản "
                   "(issued 2025-12-11, effective 2026-03-01), NOT a BLDS amendment; the earlier 'amended by "
                   "142/2025/QH15' claim (luatvietnam.vn, unofficial) was wrong.")
NO_TEXT_NOTE = "NEEDS TEXT-LAYER COPY: this PDF has no text layer (current drug-list decree; OCR or a Công báo text copy needed)."


def add_note(row: dict, text: str) -> None:
    if text not in row["notes"]:
        row["notes"] = (row["notes"] + " | " if row["notes"] else "") + text


def build_caches(fname: str) -> tuple[int, int]:
    """fulltext_cache and article_index built the same way as for the existing files."""
    stem = fname[:-4]
    doc = pymupdf.open(PDFS / fname)
    text = "".join(f"\n=====PAGE {i + 1}=====\n" + p.get_text() for i, p in enumerate(doc))
    with open(BASE / "data" / "fulltext_cache" / f"{stem}.txt", "w", encoding="utf-8", newline="") as f:
        f.write(text)
    idx = index_pdf(PDFS / fname)
    (BASE / "data" / "article_index" / f"{stem}.json").write_text(
        json.dumps(idx.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return len(doc), len(idx.articles)


def main() -> int:
    rows = read_manifest(MANIFEST)
    by_file = {r["file"]: r for r in rows}
    for r in rows:  # make sure every column exists
        for c in COLUMNS:
            r.setdefault(c, "")

    # new rows: pages / text layer / table pages filled by check_pdf (same as `manifest.py init`)
    for spec in NEW_ROWS:
        row = by_file.get(spec["file"]) or {c: "" for c in COLUMNS}
        if spec["file"] not in by_file:
            rows.append(row)
            by_file[spec["file"]] = row
        rep = check_pdf(PDFS / spec["file"])
        row.update(spec)
        row["pages"], row["has_text_layer"], row["n_table_pages"] = (
            str(rep.pages), "true" if rep.has_text_layer else "false", str(rep.n_table_pages))
        n_pages, n_art = build_caches(spec["file"])
        print(f"{spec['file']}: {n_pages} pages, text layer {row['has_text_layer']}, {n_art} articles indexed")

    # audit values for every row
    for r in rows:
        key = next((k for k in AUDIT if r["file"].startswith(k)), None)
        r["domain"] = domain_of_file(r["file"])
        if key is None:
            continue  # the two new rows already carry their values
        status, expiry, repl, conf, flag = AUDIT[key]
        r["effective_status"], r["expiry_date"], r["replaced_by"] = status, expiry, repl
        if conf == "L":
            add_note(r, "[currency audit 2026-10-16] LOW CONFIDENCE (L): status/expiry unverified.")
        elif flag == "unofficial":
            add_note(r, "[currency audit 2026-10-16] confidence M: status/expiry rest on unofficial sources.")
    # status as of AS_OF (informational)
    for r in rows:
        r["effective_status"] = status_on(r, AS_OF)

    # fixes requested
    blds = by_file["core_91-2015-QH13_bo-luat-dan-su.pdf"]
    blds["amended_by"] = BLDS_AMENDED_BY
    n28 = by_file["dist_28-2026-ND-CP_danh-muc-chat-ma-tuy-2026.pdf"]
    add_note(n28, NO_TEXT_NOTE)
    n115 = by_file["guid_115-2020-ND-CP_tuyen-dung-su-dung-quan-ly-vien-chuc.pdf"]
    n115["amended_by"] = ("85/2023/NĐ-CP; REPLACED by 259/2026/NĐ-CP from 2026-07-01 (Điều 61.2.a of 259/2026, "
                         "text in corpus)")
    n12 = by_file["guid_12-2022-ND-CP_xu-phat-vphc-lao-dong-bhxh.pdf"]
    n12["amended_by"] = "REPLACED by 283/2026/NĐ-CP from 2026-09-10 (Điều 66.4 of 283/2026, text in corpus)"

    write_manifest(rows, MANIFEST)
    errs = validate_manifest(read_manifest(MANIFEST), PDFS)
    for e in errs:
        print(e)
    print(f"{len(rows)} rows, {len(errs)} errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
