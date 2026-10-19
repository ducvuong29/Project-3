"""Replace the 6 scanned PDFs (no text layer) with text-layer copies found by agent D1
(questions/v3_work/legal_verify/D1_textcopies.json), rebuild their fulltext_cache + article_index,
and update manifest.csv (pages, has_text_layer, source_url, url_kind, notes).

The scans are moved to raw/pdfs/_scans_original/ (kept, never deleted). No eval item cites these files
(checked 2026-10-18), so no evidence page numbers change. Re-runnable.

    python scripts/eval_v2/swap_textcopies.py
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_pdf import check_pdf  # noqa: E402
from manifest import read_manifest, validate_manifest, write_manifest  # noqa: E402
from update_manifest import add_note, build_caches  # noqa: E402

MANIFEST = BASE / "corpus" / "manifest.csv"
PDFS = BASE / "raw" / "pdfs"
COPIES = PDFS / "_textcopies"
SCANS = PDFS / "_scans_original"

# file -> (url, url_kind, note)
SWAP = {
    "guid_326-2016-UBTVQH14_an-phi-le-phi-toa-an.pdf": (
        "https://vplsdms.vn/upload/post/NQ_326_2016.pdf", "unofficial_mirror",
        "Text copy from a law-firm mirror (official Công báo 125+126 is a scan); annex A (án phí) checked "
        "against the official scan page 35 on 2026-10-18: amounts match. Minor typos possible (e.g. 'phân'/'phần')."),
    "guid_53-2022-ND-CP_quy-dinh-chi-tiet-luat-an-ninh-mang.pdf": (
        "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-53-2022-nd-cp-39253.htm", "official_congbao",
        "Text copy: Công báo 691+692 (08-5-2023)."),
    "guid_105-2021-ND-CP_quy-dinh-chi-tiet-luat-phong-chong-ma-tuy.pdf": (
        "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-105-2021-nd-cp-34944.htm", "official_congbao",
        "Text copy: Công báo 1047+1048 (20-12-2021)."),
    "guid_75-2022-TT-BTC_le-phi-dang-ky-cu-tru.pdf": (
        "https://congbao.chinhphu.vn/van-ban/thong-tu-so-75-2022-tt-btc-38451.htm", "official_congbao",
        "Text copy: Công báo 15+16 (14-01-2023)."),
    "dist_28-2026-ND-CP_danh-muc-chat-ma-tuy-2026.pdf": (
        "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-28-2026-nd-cp-468827.htm", "official_congbao",
        "Text copy: Công báo 82 (04-02-2026)."),
    "dist_74-2024-ND-CP_muc-luong-toi-thieu-2024.pdf": (
        "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-74-2024-nd-cp-42170.htm", "official_congbao",
        "Text copy: Công báo 787+788 (13-7-2024)."),
}


def main() -> int:
    SCANS.mkdir(exist_ok=True)
    rows = read_manifest(MANIFEST)
    by_file = {r["file"]: r for r in rows}
    for fname, (url, kind, note) in SWAP.items():
        copy = COPIES / fname
        if (PDFS / fname).exists() and not (SCANS / fname).exists():
            shutil.move(PDFS / fname, SCANS / fname)
        shutil.copy2(copy, PDFS / fname)
        rep = check_pdf(PDFS / fname)
        row = by_file[fname]
        row["pages"], row["has_text_layer"] = str(rep.pages), "true" if rep.has_text_layer else "false"
        row["n_table_pages"] = str(rep.n_table_pages)
        row["source_url"], row["url_kind"], row["scan_risk"] = url, kind, ""
        add_note(row, f"[2026-10-18] {note} Scan kept in raw/pdfs/_scans_original/.")
        n_pages, n_art = build_caches(fname)
        print(f"{fname}: {n_pages} pages, text layer {row['has_text_layer']}, {n_art} articles indexed")
    write_manifest(rows, MANIFEST)
    errs = validate_manifest(read_manifest(MANIFEST), PDFS)
    for e in errs:
        print(e)
    print(f"{len(rows)} rows, {len(errs)} errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
