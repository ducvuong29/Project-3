import csv
import json

from manifest import COLUMNS, validate_manifest, write_manifest, init_manifest, read_manifest, guess_doc_type
from map_labels import main as map_main, map_labels
from schema import validate_dataset


def make_manifest(pdf_dir):
    base = {c: "" for c in COLUMNS}
    return [
        base | {"file": "luat_99_2024.pdf", "law_id": "99/2024/QH15", "title_vi": "Luật Thử nghiệm",
                "doc_type": "luat", "role": "core"},
        base | {"file": "luat_100_2024_sua_doi.pdf", "law_id": "100/2024/QH15", "title_vi": "Luật sửa đổi",
                "doc_type": "luat", "role": "core"},
    ]


QUESTIONS = [
    {"question_id": "q1", "text": "Luật áp dụng với cá nhân đúng hay sai?", "question_type": "Đúng/Sai",
     "answer": "đúng", "relevant_articles": [{"law_id": "99/2024/qh15", "article_id": "Điều 3"}]},
    {"question_id": "q2", "text": "Hiệu lực?", "question_type": "Trắc nghiệm", "answer": "b",
     "choices": {"A": "2024", "B": "2025", "C": "2026", "D": "2027"},
     "relevant_articles": [{"law_id": "100/2024/QH15", "article_id": "2"},
                           {"law_id": "99/2024/QH15", "article_id": "8"}]},
    {"question_id": "q3", "text": "Không có luật", "answer": "x",
     "relevant_articles": [{"law_id": "01/2000/QH10", "article_id": "1"},
                           {"law_id": "99/2024/QH15", "article_id": "77"}]},
]


def test_map_labels(pdf_dir):
    out, report = map_labels(QUESTIONS, make_manifest(pdf_dir), pdf_dir, source="alqac_2023_train")
    q1, q2, q3 = out
    assert q1["answer"] == "Đúng" and q1["answer_type"] == "true_false"
    assert q1["evidence"] == [{"file": "luat_99_2024.pdf", "law_id": "99/2024/QH15", "article_id": "3",
                               "start_page": 1, "end_page": 2}]
    assert q2["answer"] == "B" and q2["answer_type"] == "multiple_choice"
    assert [(e["file"], e["start_page"], e["end_page"]) for e in q2["evidence"]] == [
        ("luat_100_2024_sua_doi.pdf", 2, 2), ("luat_99_2024.pdf", 4, 4)]
    assert q3["evidence"] == [] and q3["notes"].startswith("UNMAPPED")
    assert [(r["id"], r["law_id"], r["reason"].split(":")[0]) for r in report] == [
        ("q3", "01/2000/QH10", "law not in manifest"), ("q3", "99/2024/QH15", "luat_99_2024.pdf")]
    assert "article not found" in report[1]["reason"]
    # Mapped questions satisfy the schema (before splitting)
    assert validate_dataset([q1, q2], require_split=False) == []


def test_map_labels_cli(pdf_dir, tmp_path):
    write_manifest(make_manifest(pdf_dir), tmp_path / "manifest.csv")
    (tmp_path / "q.json").write_text(json.dumps(QUESTIONS, ensure_ascii=False), encoding="utf-8")
    rc = map_main(["--questions", str(tmp_path / "q.json"), "--manifest", str(tmp_path / "manifest.csv"),
                   "--pdf-dir", str(pdf_dir), "--out", str(tmp_path / "out.jsonl"),
                   "--report", str(tmp_path / "rep.csv"), "--drop-unmapped"])
    assert rc == 0
    lines = (tmp_path / "out.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    with open(tmp_path / "rep.csv", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 2


def test_manifest_init_and_validate(pdf_dir, tmp_path):
    rows = init_manifest(pdf_dir)
    assert {r["file"] for r in rows} == {"luat_99_2024.pdf", "luat_100_2024_sua_doi.pdf", "scanned_nghi_dinh.pdf"}
    by = {r["file"]: r for r in rows}
    assert by["luat_99_2024.pdf"]["pages"] == "5" and by["luat_99_2024.pdf"]["n_table_pages"] == "1"
    assert by["scanned_nghi_dinh.pdf"]["has_text_layer"] == "false"
    # Empty manual fields are reported
    assert any("missing required 'law_id'" in e for e in validate_manifest(rows, pdf_dir))

    good = make_manifest(pdf_dir)
    assert validate_manifest(good, pdf_dir) == []
    bad = [dict(r) for r in good] + [dict(good[0], file="missing.pdf", role="core", doc_type="decree",
                                          issued_date="2024-13-01")]
    errs = validate_manifest(bad, pdf_dir)
    assert any("used by 2 core documents" in e for e in errs)
    assert any("file not found" in e for e in errs)
    assert any("doc_type 'decree'" in e for e in errs)
    assert any("not a valid date" in e for e in errs)

    write_manifest(good, tmp_path / "m.csv")
    assert read_manifest(tmp_path / "m.csv")[0]["law_id"] == "99/2024/QH15"


def test_guess_doc_type():
    assert guess_doc_type("05/2022/QH15") == "luat"
    assert guess_doc_type("100/2015/NĐ-CP") == "nghi_dinh"
    assert guess_doc_type("47/2011/TT-BCA") == "thong_tu"
