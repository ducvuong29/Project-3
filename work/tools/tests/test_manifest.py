from manifest import COLUMNS, domain_of_file, status_on, validate_manifest


def row(**kw):
    base = {c: "" for c in COLUMNS}
    base.update(file="a.pdf", law_id="05/2022/QH15", title_vi="Luật", doc_type="luat", role="core",
                issued_date="2022-06-15", effective_date="2023-01-01", effective_status="in_force")
    base.update(kw)
    return base


def has(errs, text):
    return any(text in e for e in errs)


def test_valid_row_and_new_columns():
    assert {"domain", "effective_status", "expiry_date", "replaced_by"} <= set(COLUMNS)
    assert validate_manifest([row(domain="dien_anh", expiry_date="2030-01-01")]) == []


def test_new_column_rules():
    assert has(validate_manifest([row(effective_status="old")]), "effective_status 'old'")
    assert has(validate_manifest([row(effective_status="expired")]), "needs an expiry_date")
    assert has(validate_manifest([row(expiry_date="2022-12-31")]), "expiry_date is before effective_date")
    assert has(validate_manifest([row(expiry_date="2023-13-01")]), "expiry_date")
    assert has(validate_manifest([row(domain="food")]), "domain 'food'")
    assert validate_manifest([row(effective_status="expired", expiry_date="2025-01-09")]) == []


def test_status_on_depends_on_date():
    r = row(effective_status="in_force_amended")
    assert status_on(r, "2022-12-31") == "not_yet_in_force"
    assert status_on(r, "2024-01-01") == "in_force_amended"
    old = row(effective_status="expired", expiry_date="2026-06-30")
    assert status_on(old, "2026-06-30") == "in_force"  # last day in force, inclusive
    assert status_on(old, "2026-07-01") == "expired"
    sup = row(effective_status="superseded_text", effective_date="2016-07-01", expiry_date="2017-12-31")
    assert status_on(sup, "2018-01-01") == "superseded_text"
    assert status_on(row(effective_status=""), "2024-01-01") == "in_force"


def test_domain_of_file():
    assert domain_of_file("core_91-2015-QH13_bo-luat-dan-su.pdf") == "dan_su"
    assert domain_of_file("guid_259-2026-ND-CP_x.pdf") == "vien_chuc"
    assert domain_of_file("dist_02-2011-QH13_luat-khieu-nai.pdf") == "khac"
