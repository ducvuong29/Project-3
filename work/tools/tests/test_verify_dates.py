import csv
import json
from datetime import date

import pytest

from textutil import norm_law_id
from verify_dates import (check_item, effective_status_at, load_manifest, main as verify_main,
                          mentions_boundary)


def manifest(*rows):
    return {norm_law_id(row["law_id"]): row for row in rows}


MANIFEST = manifest(
    {"law_id": "91/2015/QH13", "effective_date": "2017-01-01", "expiry_date": "",
     "issued_date": "2015-11-24", "title_vi": "Bộ luật Dân sự"},
    {"law_id": "33/2005/QH11", "effective_date": "2006-01-01", "expiry_date": "2016-12-31",
     "replaced_by": "91/2015/QH13", "issued_date": "2005-06-14",
     "title_vi": "Bộ luật Dân sự 2005"},
    {"law_id": "45/2019/QH14", "effective_date": "2021-01-01", "expiry_date": ""},
    {"law_id": "10/2012/QH13", "effective_date": "2013-05-01", "expiry_date": "2020-12-31"},
    {"law_id": "22/2000/QH10", "effective_date": "2001-01-01", "expiry_date": "2014-12-31",
     "replaced_by": "52/2014/QH13", "issued_date": "2000-06-09",
     "title_vi": "Luật Hôn nhân và gia đình 2000"},
    {"law_id": "52/2014/QH13", "effective_date": "2015-01-01", "expiry_date": "",
     "issued_date": "2014-06-19", "title_vi": "Luật Hôn nhân và gia đình"},
    {"law_id": "01/VBHN-VPQH", "effective_date": "2018-01-01", "expiry_date": "",
     "issued_date": "2017-07-10", "title_vi": "Bộ luật Hình sự"},
    {"law_id": "100/2015/QH13", "effective_date": "2016-07-01", "expiry_date": "2017-12-31",
     "replaced_by": "01/VBHN-VPQH", "issued_date": "2015-11-27",
     "title_vi": "Bộ luật Hình sự 2015"},
)


def gold(law_id, article_id="1"):
    return {"law_id": law_id, "article_id": article_id}


def item(**overrides):
    base = {"id": "q1", "question_date": "2025-06-01", "evidence": [gold("91/2015/QH13", "623")]}
    base.update(overrides)
    return base


def categories(errors):
    return [category for category, _ in errors]


# --------------------------------------------------------------------------- #
# Effective status and date forms
# --------------------------------------------------------------------------- #
def test_effective_status_boundaries():
    row = {"effective_date": "2017-01-01", "expiry_date": "2020-12-31"}
    assert effective_status_at(row, date(2016, 12, 31)) == "not_yet_in_force"
    assert effective_status_at(row, date(2017, 1, 1)) == "in_force"
    assert effective_status_at(row, date(2020, 12, 31)) == "in_force"
    assert effective_status_at(row, date(2021, 1, 1)) == "replaced_repealed"
    assert effective_status_at({"effective_date": "", "expiry_date": ""}, date(2025, 6, 1)) == "unknown"
    assert effective_status_at({"effective_date": " 2017-01-01 ", "expiry_date": ""},
                               date(2017, 1, 1)) == "in_force"


@pytest.mark.parametrize("text", [
    "BLDS 2005 hết hiệu lực sau ngày 31/12/2016",
    "BLDS 2005 hết hiệu lực sau ngày 31-12-2016",
    "BLDS 2005 hết hiệu lực sau ngày 2016-12-31",
    "BLDS 2005 hết hiệu lực sau ngày 31 tháng 12 năm 2016",
    "BLDS 2005 hết hiệu lực sau ngày 31.12.2016",
    "BLDS 2005 hết hiệu lực từ ngày 01/01/2017",  # the first day out of force
    "BLDS 2005 hết hiệu lực từ ngày 1/1/2017",    # unpadded numeric
])
def test_mentions_boundary_accepts_real_formats(text):
    assert mentions_boundary(text, date(2016, 12, 31), "replaced_repealed")


@pytest.mark.parametrize("text", [
    "ngày 1/1/2017", "ngày 1-1-2017", "ngày 1.1.2017", "1/1/2017",
    "ngày 1 tháng 1 năm 2017", "01/01/2017",
])
def test_mentions_boundary_accepts_unpadded_numeric(text):
    assert mentions_boundary(text, date(2017, 1, 1), "in_force")


def test_mentions_boundary_rejects_missing_date():
    assert not mentions_boundary("ba mươi tháng lương tối thiểu", date(2016, 12, 31), "replaced_repealed")


def test_mentions_boundary_accepts_day_before_effective_date():
    # "chưa có hiệu lực đến hết 31/12/2020" means it becomes effective on 2021-01-01.
    assert mentions_boundary("chưa có hiệu lực đến hết 31/12/2020", date(2021, 1, 1),
                             "not_yet_in_force")


# --------------------------------------------------------------------------- #
# check_item: pass and fail branches
# --------------------------------------------------------------------------- #
def test_pass_gold_in_force_and_distractor_expired():
    q = item(distractor_evidence=[gold("33/2005/QH11", "645")])
    assert check_item(q, MANIFEST) == []


def test_missing_question_date_fails():
    q = item()
    del q["question_date"]
    assert categories(check_item(q, MANIFEST)) == ["missing_date"]


def test_invalid_question_date_fails():
    assert categories(check_item(item(question_date="01/06/2025"), MANIFEST)) == ["missing_date"]


def test_gold_not_in_force_fails():
    q = item(evidence=[gold("33/2005/QH11", "645")])
    errs = check_item(q, MANIFEST)
    assert categories(errs) == ["gold_not_in_force"]
    assert "33/2005/QH11" in errs[0][1] and "2025-06-01" in errs[0][1]


def test_signal_item_passes_with_expiry_date_and_successor():
    q = item(evidence=[gold("33/2005/QH11", "609")], depends_on_text_signal=True,
             key_facts=["ba mươi tháng lương tối thiểu",
                        "Bộ luật Dân sự 2005 hết hiệu lực sau ngày 31/12/2016",
                        "thay bằng BLDS 2015"])
    assert check_item(q, MANIFEST) == []


def test_signal_item_accepts_successor_law_id():
    q = item(evidence=[gold("33/2005/QH11", "609")], depends_on_text_signal=True,
             key_facts=["hết hiệu lực sau ngày 31/12/2016", "thay bằng 91/2015/QH13"])
    assert check_item(q, MANIFEST) == []


def test_signal_item_without_expiry_date_in_key_facts_fails():
    q = item(evidence=[gold("33/2005/QH11", "609")], depends_on_text_signal=True,
             key_facts=["ba mươi tháng lương tối thiểu", "thay bằng BLDS 2015"])
    assert categories(check_item(q, MANIFEST)) == ["key_facts_missing_date"]


def test_signal_item_without_successor_fails():
    q = item(evidence=[gold("33/2005/QH11", "609")], depends_on_text_signal=True,
             key_facts=["Bộ luật Dân sự 2005 hết hiệu lực sau ngày 31/12/2016"])
    assert categories(check_item(q, MANIFEST)) == ["key_facts_missing_successor"]


def test_signal_item_successor_alias_for_marriage_law():
    q = item(evidence=[gold("22/2000/QH10", "29")], depends_on_text_signal=True,
             key_facts=["Luật Hôn nhân và gia đình 2000 hết hiệu lực sau ngày 31/12/2014",
                        "được thay bằng Luật HNGĐ 2014"])
    assert check_item(q, MANIFEST) == []


def test_signal_item_not_yet_in_force_checks_effective_date():
    q = item(question_date="2020-06-01", evidence=[gold("45/2019/QH14", "90")],
             depends_on_text_signal=True, key_facts=["chưa có hiệu lực", "01/01/2021", "60 tuổi"])
    assert check_item(q, MANIFEST) == []

    q["key_facts"] = ["chưa có hiệu lực", "60 tuổi"]
    assert categories(check_item(q, MANIFEST)) == ["key_facts_missing_date"]


def test_signal_key_facts_may_live_in_parts():
    q = item(question_type="partial",
             evidence=[],
             parts=[{"part_id": "p1", "answerable": True, "answer": "x", "key_facts": [],
                     "evidence": [gold("33/2005/QH11", "609")]},
                    {"part_id": "p2", "answerable": True, "answer": "y",
                     "key_facts": ["hết hiệu lực từ ngày 01/01/2017", "thay bằng BLDS 2015"],
                     "evidence": [gold("91/2015/QH13", "623")]}],
             depends_on_text_signal=True)
    assert check_item(q, MANIFEST) == []


def test_parts_evidence_is_checked_as_gold():
    q = item(question_type="partial", evidence=[],
             parts=[{"part_id": "p1", "answerable": True, "answer": "x", "key_facts": [],
                     "evidence": [gold("33/2005/QH11", "609")]}])
    assert categories(check_item(q, MANIFEST)) == ["gold_not_in_force"]


def test_distractor_in_force_fails():
    q = item(distractor_evidence=[gold("45/2019/QH14", "90")])
    assert categories(check_item(q, MANIFEST)) == ["distractor_in_force"]


def test_signal_distractor_is_exempt_only_when_it_is_the_gold_successor():
    # Real shape civ-ver-013/014/015: old gold law + its successor as distractor.
    q = item(evidence=[gold("33/2005/QH11", "609")], distractor_evidence=[gold("91/2015/QH13", "590")],
             depends_on_text_signal=True,
             key_facts=["Bộ luật Dân sự 2005 hết hiệu lực sau ngày 31/12/2016",
                        "thay bằng BLDS 2015"])
    assert check_item(q, MANIFEST) == []


def test_signal_distractor_in_force_unrelated_still_fails():
    q = item(evidence=[gold("33/2005/QH11", "609")], distractor_evidence=[gold("45/2019/QH14", "90")],
             depends_on_text_signal=True,
             key_facts=["Bộ luật Dân sự 2005 hết hiệu lực sau ngày 31/12/2016",
                        "thay bằng BLDS 2015"])
    assert categories(check_item(q, MANIFEST)) == ["distractor_in_force"]


def test_signal_distractor_may_be_the_predecessor_superseded_by_gold():
    # Real shape v2-ver-013: a consolidated gold not yet in force, the original text as
    # distractor; the manifest says the distractor is replaced by the gold.
    q = item(question_date="2017-12-01", evidence=[gold("01/VBHN-VPQH", "426")],
             distractor_evidence=[gold("100/2015/QH13", "426")],
             depends_on_text_signal=True, key_facts=["01/01/2018", "chưa có hiệu lực"])
    assert check_item(q, MANIFEST) == []


def test_signal_distractor_with_unknown_manifest_date_is_not_skipped():
    local = dict(MANIFEST)
    local[norm_law_id("X/1")] = {"law_id": "X/1", "effective_date": "", "expiry_date": ""}
    q = item(evidence=[gold("33/2005/QH11", "609")], distractor_evidence=[gold("X/1", "1")],
             depends_on_text_signal=True,
             key_facts=["hết hiệu lực sau ngày 31/12/2016", "thay bằng BLDS 2015"])
    assert categories(check_item(q, local)) == ["manifest_date"]


def test_depends_on_text_signal_accepts_boolean_strings():
    base = dict(question_date="2025-06-01", evidence=[gold("33/2005/QH11", "609")],
                key_facts=["hết hiệu lực sau ngày 31/12/2016", "thay bằng BLDS 2015"])
    assert check_item({"id": "q1", "depends_on_text_signal": "true", **base}, MANIFEST) == []
    errs = check_item({"id": "q1", "depends_on_text_signal": "false", **base}, MANIFEST)
    assert categories(errs) == ["gold_not_in_force"]


def test_depends_on_text_signal_rejects_other_types():
    q = item(evidence=[gold("33/2005/QH11", "609")], depends_on_text_signal=1,
             key_facts=["hết hiệu lực sau ngày 31/12/2016", "thay bằng BLDS 2015"])
    errs = check_item(q, MANIFEST)
    assert categories(errs) == ["bad_item"]
    assert "depends_on_text_signal" in errs[0][1]


def test_unknown_law_in_evidence_and_distractor_fails():
    q = item(evidence=[gold("99/1999/QH99", "1")],
             distractor_evidence=[gold("98/1998/QH98", "2")])
    errs = check_item(q, MANIFEST)
    assert categories(errs) == ["unknown_law", "unknown_law"]
    assert "99/1999/QH99" in errs[0][1] and "98/1998/QH98" in errs[1][1]


def test_duplicate_evidence_is_reported_once():
    q = item(evidence=[gold("33/2005/QH11", "609"), gold("33/2005/QH11", "610")])
    assert categories(check_item(q, MANIFEST)) == ["gold_not_in_force"]


def test_manifest_without_effective_date_is_an_error():
    manifest_bad = manifest({"law_id": "X/1", "effective_date": "", "expiry_date": ""})
    errs = check_item(item(evidence=[gold("X/1")]), manifest_bad)
    assert categories(errs) == ["manifest_date"]


# --------------------------------------------------------------------------- #
# load_manifest and CLI
# --------------------------------------------------------------------------- #
def write_manifest(path, rows=None):
    rows = rows or [
        ["core_91.pdf", "91/2015/QH13", "2017-01-01", ""],
        ["dist_33.pdf", "33/2005/QH11", "2006-01-01", "2016-12-31"],
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "law_id", "effective_date", "expiry_date", "replaced_by"])
        writer.writerows(rows)


def test_load_manifest_normalizes_law_id(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path)
    rows = load_manifest(path)
    assert set(rows) == {norm_law_id("91/2015/QH13"), norm_law_id("33/2005/QH11")}


def test_load_manifest_rejects_duplicates_and_bad_dates(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [["a.pdf", "91/2015/QH13", "2017-01-01", ""],
                          ["b.pdf", "91/2015/qh13", "2018-01-01", ""]])
    with pytest.raises(ValueError, match="duplicate law_id"):
        load_manifest(path)

    write_manifest(path, [["a.pdf", "91/2015/QH13", "2017-01-01", "2016-12-31"]])
    with pytest.raises(ValueError, match="expires"):
        load_manifest(path)

    write_manifest(path, [["a.pdf", "91/2015/QH13", "2017-01-01", "", "92/2016/QH13"]])
    with pytest.raises(ValueError, match="replaced_by but no expiry_date"):
        load_manifest(path)

    write_manifest(path, [["a.pdf", "91/2015/QH13", "2017-01-01", "not-a-date"]])
    with pytest.raises(ValueError, match="invalid expiry_date"):
        load_manifest(path)


def test_load_manifest_rejects_missing_columns(tmp_path):
    path = tmp_path / "manifest.csv"
    path.write_text("law_id,effective_date\n91/2015/QH13,2017-01-01\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing column"):
        load_manifest(path)


def test_cli_exit_codes_and_json_report(tmp_path, capsys):
    write_manifest(tmp_path / "manifest.csv")
    good = item(distractor_evidence=[gold("33/2005/QH11", "645")])
    bad = item(evidence=[gold("33/2005/QH11", "645")])
    (tmp_path / "good.json").write_text(json.dumps([good]), encoding="utf-8")
    (tmp_path / "bad.json").write_text(json.dumps([bad]), encoding="utf-8")

    rc = verify_main([str(tmp_path / "good.json"), "--manifest", str(tmp_path / "manifest.csv"),
                      "--json-out", str(tmp_path / "report.json")])
    assert rc == 0
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["totals"]["errors"] == 0

    rc = verify_main([str(tmp_path / "bad.json"), "--manifest", str(tmp_path / "manifest.csv"),
                      "--json-out", str(tmp_path / "report.json")])
    assert rc == 1
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["totals"]["counts"]["gold_not_in_force"] == 1
    assert "not in force" in capsys.readouterr().out


def test_cli_missing_file_fails(tmp_path, capsys):
    write_manifest(tmp_path / "manifest.csv")
    rc = verify_main([str(tmp_path / "nope.json"), "--manifest", str(tmp_path / "manifest.csv")])
    assert rc == 1
    assert "not found" in capsys.readouterr().out


def test_cli_malformed_question_file_fails_cleanly(tmp_path, capsys):
    write_manifest(tmp_path / "manifest.csv")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    rc = verify_main([str(bad), "--manifest", str(tmp_path / "manifest.csv")])
    assert rc == 1
    out = capsys.readouterr().out
    assert "error:" in out and "bad.json" in out
