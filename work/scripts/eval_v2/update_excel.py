"""Task 5: update reports/civil_review.xlsx (openpyxl; formatting, hyperlinks and dropdowns are kept).

  1. Sheet 1_Cau_tu_soan, column F ('Căn cứ'): new page values for civ-cmp-001/003/005/006/008/009/012/015
     (civ-cmp-010 unchanged), taken from the current evidence in eval_v2/master.json and cross-checked against the
     values listed in questions/v2_drafts/reviews/VERIFY-report.md.
  2. New sheet 'needs_human': the 7 needs_human items with empty decision/date columns.
  3. New sheet 'v2_review_sample': 30 random kept v2 items (random.Random(7) over the sorted ids) for a spot check.
  4. Two lines appended to the Huong_dan sheet describing the new sheets.
Re-runnable: the new sheets are replaced; page edits are idempotent.

    python scripts/eval_v2/update_excel.py
"""
from __future__ import annotations

import csv
import json
import random
import re
import sys
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.worksheet.datavalidation import DataValidation

BASE = Path(__file__).resolve().parents[2]
XLSX = BASE / "reports" / "civil_review.xlsx"
MASTER = BASE / "questions" / "eval_v2" / "master.json"

# page values listed in VERIFY-report.md section 2 (law 91/2015/QH13 = BLDS, 52/2014/QH13 = HNGĐ)
EXPECTED = {
    "civ-cmp-001": {"623": (154, 155)},
    "civ-cmp-003": {"51": (15, 16), "56": (16, 17)},
    "civ-cmp-005": {"12": (6, 7)},
    "civ-cmp-006": {"33": (10, 11), "40": (12, 13)},
    "civ-cmp-008": {"328": (85, 86)},
    "civ-cmp-009": {"629": (155, 156)},
    "civ-cmp-012": {"82": (24, 25)},
    "civ-cmp-015": {"468": (118, 119)},
}
LINE = re.compile(r"^(?P<law>\S+) Điều (?P<art>\w+)(?P<mid>.*?) – trang (?P<s>\d+)–(?P<e>\d+)$")

WHY = {
    "v2-par-008": ("Phần 'không có căn cứ' (mức phạt hành chính cho người đăng tin sai sự thật) chưa chứng minh được là không có "
                   "trong kho: NĐ 53/2022 (hướng dẫn Luật ANM 2018) chỉ có bản scan, không tìm kiếm chữ được.",
                   "Mở NĐ 53/2022 (bản scan) và tìm quy định phạt tiền / xử phạt đối với đăng tin sai sự thật. Nếu có thì câu "
                   "không còn là 'một phần'. Đối chiếu thêm phần có căn cứ: Điều 8 khoản 1 điểm d, Điều 16 khoản 5, Điều 26 khoản 2 "
                   "điểm b Luật ANM 2018. question_date 2026-03-01 (Luật ANM 2018 còn hiệu lực)."),
    "v2-par-009": ("Phần 'không có căn cứ' (độ tuổi tối thiểu tự lập tài khoản mạng xã hội) chưa chứng minh được: NĐ 53/2022 "
                   "chỉ có bản scan, chưa tìm kiếm được.",
                   "Mở NĐ 53/2022 (bản scan) và tìm quy định về độ tuổi/tài khoản mạng xã hội của trẻ em. Đối chiếu phần có căn cứ: "
                   "Điều 29 khoản 2 Luật ANM 2018. question_date 2026-03-01."),
    "v2-par-010": ("Phần 'không có căn cứ' (mức phạt hành chính khi sử dụng trái phép chất ma túy) dựa trên việc NĐ 105/2021 "
                   "(bản scan, không tìm kiếm được) được cho là không liên quan.",
                   "Mở NĐ 105/2021 (bản scan) và tìm mức phạt hành chính đối với hành vi sử dụng trái phép chất ma túy. Đối chiếu phần "
                   "có căn cứ: Điều 30 khoản 2 và khoản 5 Luật PCMT 2021. question_date 2025-03-01 (trước Luật 81/2025 và Luật 120/2025)."),
    "v2-un-005": ("Câu không trả lời được (số điện thoại đường dây nóng báo sự cố an ninh mạng): chưa chứng minh được không có "
                  "trong NĐ 53/2022 vì file chỉ có bản scan.",
                  "Mở NĐ 53/2022 (bản scan) và kiểm tra có nêu số điện thoại / đường dây nóng tiếp nhận báo cáo sự cố không. "
                  "Nếu có thì bỏ hoặc chuyển câu thành có đáp án."),
    "v2-un-006": ("Câu không trả lời được (ngưỡng nồng độ ma túy để kết luận dương tính): chưa chứng minh được không có "
                  "trong NĐ 105/2021 và NĐ 28/2026 vì hai file chỉ có bản scan.",
                  "Mở NĐ 105/2021 (bản scan) và NĐ 28/2026 (bản scan) và tìm ngưỡng nồng độ (ng/mL) hoặc quy định xét nghiệm nhanh."),
    "v2-un-007": ("Câu không trả lời được (chi phí một lần xét nghiệm ma túy): chưa chứng minh được không có trong NĐ 105/2021 "
                  "vì file chỉ có bản scan.",
                  "Mở NĐ 105/2021 (bản scan) và tìm giá / chi phí xét nghiệm ma túy."),
    "v2-exc-005": ("Bản Luật Viên chức trong kho là văn bản 2010 gốc; chưa xác nhận Luật 52/2019/QH14 (hiệu lực 01/07/2020) "
                   "không sửa Điều 22 khoản 1 điểm b (độ tuổi dự tuyển).",
                   "Kiểm tra trên nguồn chính thức (Luật 52/2019/QH14, Công báo) xem Điều 22 khoản 1 điểm b có bị sửa không. Đối "
                   "chiếu NĐ 115/2020 Điều 5 khoản 2. question_date 2021-06-01."),
}
PDF_PAGES = {  # extra PDFs for the scan files (whole file, no text layer)
    "v2-par-008": ["guid_53-2022-ND-CP_quy-dinh-chi-tiet-luat-an-ninh-mang.pdf (bản scan, xem toàn văn)"],
    "v2-par-009": ["guid_53-2022-ND-CP_quy-dinh-chi-tiet-luat-an-ninh-mang.pdf (bản scan, xem toàn văn)"],
    "v2-par-010": ["guid_105-2021-ND-CP_quy-dinh-chi-tiet-luat-phong-chong-ma-tuy.pdf (bản scan, xem toàn văn)"],
    "v2-un-005": ["guid_53-2022-ND-CP_quy-dinh-chi-tiet-luat-an-ninh-mang.pdf (bản scan, xem toàn văn)"],
    "v2-un-006": ["guid_105-2021-ND-CP_quy-dinh-chi-tiet-luat-phong-chong-ma-tuy.pdf (bản scan)",
                  "dist_28-2026-ND-CP_danh-muc-chat-ma-tuy-2026.pdf (bản scan)"],
    "v2-un-007": ["guid_105-2021-ND-CP_quy-dinh-chi-tiet-luat-phong-chong-ma-tuy.pdf (bản scan, xem toàn văn)"],
    "v2-exc-005": [],
}


def ev_summary(evs: list[dict]) -> str:
    out = []
    for e in evs:
        cl = f" khoản {e['clause']}" if e.get("clause") else ""
        out.append(f"{e['law_id']} Điều {e['article_id']}{cl} – trang {e['start_page']}–{e['end_page']}\n   File: {e['file']}")
    return "\n".join(out)


def style_like(dst, src):
    dst.font, dst.fill, dst.alignment, dst.border = copy(src.font), copy(src.fill), copy(src.alignment), copy(src.border)


def make_sheet(wb, name, headers, widths, rows, ref_ws, dv_col=None, dv_list=None):
    if name in wb.sheetnames:
        del wb[name]
    ws = wb.create_sheet(name)
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(1, c, h)
        style_like(cell, ref_ws["A1"])
        ws.column_dimensions[openpyxl.utils.get_column_letter(c)].width = widths[c - 1]
    ws.row_dimensions[1].height = ref_ws.row_dimensions[1].height
    body_ref = ref_ws["D5"]
    for r, row in enumerate(rows, start=2):
        for c, v in enumerate(row, start=1):
            cell = ws.cell(r, c, v)
            style_like(cell, body_ref)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{openpyxl.utils.get_column_letter(len(headers))}{len(rows) + 1}"
    if dv_col and dv_list:
        dv = DataValidation(type="list", formula1=f'"{dv_list}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{dv_col}2:{dv_col}{len(rows) + 1}")
    return ws


def main() -> int:
    master = {q["id"]: q for q in json.loads(MASTER.read_text(encoding="utf-8"))}
    wb = openpyxl.load_workbook(XLSX)
    ws1 = wb["1_Cau_tu_soan"]

    # --- 1. page values
    changed = []
    for r in range(2, ws1.max_row + 1):
        qid = ws1.cell(r, 2).value
        if qid not in EXPECTED:
            continue
        spans: dict[tuple, list[int]] = {}
        for e in master[qid]["evidence"]:
            k = (e["law_id"], e["article_id"])
            s = spans.setdefault(k, [e["start_page"], e["end_page"]])
            s[0], s[1] = min(s[0], e["start_page"]), max(s[1], e["end_page"])
        cell = ws1.cell(r, 6)
        new_lines = []
        for line in str(cell.value).split("\n"):
            m = LINE.match(line)
            if m:
                s, e = spans[(m["law"], m["art"])]
                new = f"{m['law']} Điều {m['art']}{m['mid']} – trang {s}–{e}"
                if new != line:
                    changed.append((qid, line, new))
                line = new
                if m["art"] in EXPECTED[qid]:
                    assert (s, e) == EXPECTED[qid][m["art"]], (qid, m["art"], (s, e))
            new_lines.append(line)
        cell.value = "\n".join(new_lines)
    for c in changed:
        print("page fix:", *c, sep="\n   ")
    print(f"{len(changed)} page lines changed")
    # any other mention of these ids elsewhere (other sheets) is reported
    for ws in wb:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and any(i in cell.value for i in EXPECTED) and not (
                        ws.title == "1_Cau_tu_soan" and cell.column == 2):
                    print("note: id mentioned in", ws.title, cell.coordinate)

    # --- 2. needs_human
    nh = [q for q in master.values() if q.get("review_status") == "needs_human"]
    assert sorted(WHY) == sorted(q["id"] for q in nh), "needs_human set changed"
    man = {r["file"]: r for r in csv.DictReader(open(BASE / "corpus" / "manifest.csv", encoding="utf-8-sig"))}
    rows = []
    for k, q in enumerate(sorted(nh, key=lambda x: x["id"]), start=1):
        evs = list(q["evidence"])
        pdfs = []
        seen = set()
        for e in evs:
            key = (e["file"], e["article_id"], e.get("clause"))
            if key not in seen:
                seen.add(key)
                cl = f" khoản {e['clause']}" if e.get("clause") else ""
                pdfs.append(f"{e['file']} – Điều {e['article_id']}{cl}, trang {e['start_page']}–{e['end_page']}")
        for extra in PDF_PAGES[q["id"]]:
            f = extra.split(" ")[0]
            pdfs.append(extra.replace(" (", f" ({man[f]['pages']} trang; ", 1) if f in man else extra)
        rows.append([k, q["id"], q["provenance"]["files"][0].replace("questions/", ""), q["question"],
                     WHY[q["id"]][0], WHY[q["id"]][1], "\n".join(pdfs), None, None, None])
    make_sheet(wb, "needs_human",
               ["STT", "Mã câu", "File", "Câu hỏi", "Vì sao bị gắn cờ", "Cần kiểm tra gì", "PDF / trang cần xem",
                "Quyết định của bạn", "Ngày quyết định", "Ghi chú của bạn"],
               [6, 14, 28, 60, 55, 60, 60, 16, 16, 30], rows, ws1, dv_col="H", dv_list="Giữ nguyên,Sửa,Bỏ")

    # --- 3. v2 spot-check sample
    v2 = sorted(i for i, q in master.items() if i.startswith("v2-"))
    sample = random.Random(7).sample(v2, 30)
    srows = []
    for k, i in enumerate(sample, start=1):
        q = master[i]
        evs = list(q["evidence"]) + [e for p in q.get("parts", []) for e in p["evidence"]]
        quotes = "\n".join(f"[{e['law_id']} Điều {e['article_id']}] {e.get('quote', '')}" for e in evs)[:1500]
        srows.append([k, i, q["question_type"] + ("/" + q["subtype"] if q.get("subtype") else ""), q["question"], q["answer"],
                      ev_summary(evs) if evs else "(không có căn cứ – câu không trả lời được)", quotes, None, None])
    make_sheet(wb, "v2_review_sample",
               ["STT", "Mã câu", "Loại", "Câu hỏi", "Đáp án mẫu", "Căn cứ", "Trích nguyên văn", "Kết luận", "Ghi chú của bạn"],
               [6, 14, 24, 55, 60, 60, 70, 14, 30], srows, ws1, dv_col="H", dv_list="Đúng,Sửa,Bỏ")

    # --- 4. guide lines
    g = wb["Huong_dan"]
    marker = "needs_human:"
    if not any(isinstance(g.cell(r, 1).value, str) and g.cell(r, 1).value.startswith(marker) for r in range(1, g.max_row + 1)):
        for text in ("needs_human: 7 câu mà AI không tự kết luận được (phần lớn do PDF chỉ là bản scan). Cột 'Cần kiểm tra gì' ghi việc cần làm; chọn Giữ nguyên / Sửa / Bỏ và ghi ngày.",
                     "v2_review_sample: 30 câu soạn mới (bộ v2) chọn ngẫu nhiên (seed 7) để kiểm tra chéo; chọn Đúng / Sửa / Bỏ ở cột Kết luận."):
            r = g.max_row + 1
            c = g.cell(r, 1, text)
            style_like(c, g.cell(8, 1))
            g.row_dimensions[r].height = 30
    wb.save(XLSX)
    print("saved", XLSX, "sheets:", wb.sheetnames, "| sample ids:", sample[:5], "...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
