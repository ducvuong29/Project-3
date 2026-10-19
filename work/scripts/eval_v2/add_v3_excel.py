"""v3: add sheet 'v3_review' to reports/civil_review.xlsx listing the 101 new Civil–Family items (all pending,
written and reviewed by agents only), with empty decision/reviewer/date columns for the human review.
Re-runnable (the sheet is replaced).   python scripts/eval_v2/add_v3_excel.py
"""
import json
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

BASE = Path(__file__).resolve().parents[2]
XLSX = BASE / "reports" / "civil_review.xlsx"
master = json.loads((BASE / "questions" / "eval_v2" / "master.json").read_text(encoding="utf-8"))
items = [q for q in master if q.get("provenance", {}).get("v3_source")]

wb = load_workbook(XLSX)
if "v3_review" in wb.sheetnames:
    del wb["v3_review"]
ws = wb.create_sheet("v3_review")
head = ["id", "split", "type", "subtype", "domain", "question_date", "question", "answer", "key_facts",
        "evidence (law: article)", "decision (ok / sửa / loại)", "ghi chú", "người duyệt", "ngày"]
ws.append(head)
for c in ws[1]:
    c.font = Font(bold=True)
for q in sorted(items, key=lambda x: x["id"]):
    ev = list(q.get("evidence", []))
    for p in q.get("parts", []) or []:
        ev += p.get("evidence", [])
    ws.append([q["id"], q["split"], q["question_type"], q.get("subtype", ""), q.get("domain", ""),
               q.get("question_date", ""), q["question"], q.get("answer", ""), "\n".join(q.get("key_facts", [])),
               "; ".join(f"{e['law_id']}: Đ{e['article_id']}" for e in ev)])
dv = DataValidation(type="list", formula1='"ok,sửa,loại"', allow_blank=True)
ws.add_data_validation(dv)
dv.add(f"K2:K{ws.max_row}")
for col, w in zip("ABCDEFGHIJKLMN", [16, 6, 12, 18, 16, 12, 60, 60, 40, 30, 14, 30, 14, 12]):
    ws.column_dimensions[col].width = w
for row in ws.iter_rows(min_row=2):
    for c in row:
        c.alignment = Alignment(wrap_text=True, vertical="top")
ws.freeze_panes = "B2"
if "Huong_dan" in wb.sheetnames:
    wb["Huong_dan"].append(["v3_review: 101 câu mới mảng Dân sự – Gia đình (2026-10-18), do agent soạn và review, "
                            "chưa có người duyệt. Chọn ok / sửa / loại ở cột K."])
wb.save(XLSX)
print(f"v3_review: {len(items)} rows")
