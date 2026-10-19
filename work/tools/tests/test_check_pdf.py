from check_pdf import check_folder, main as check_main


def test_check_folder(pdf_dir, tmp_path):
    reps = {r.file: r for r in check_folder(pdf_dir)}
    law = reps["luat_99_2024.pdf"]
    assert law.pages == 5 and not law.is_scanned and law.has_text_layer
    assert law.table_pages == "5"
    scan = reps["scanned_nghi_dinh.pdf"]
    assert scan.is_scanned and scan.n_scanned_pages == 3 and not scan.has_text_layer
    assert check_main([str(pdf_dir), "--out", str(tmp_path / "c.csv"), "--pages-out", str(tmp_path / "p.csv")]) == 0
    assert (tmp_path / "p.csv").read_text().count("\n") == 1 + 5 + 2 + 3
