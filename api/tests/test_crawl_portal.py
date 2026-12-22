"""Portal page parsing (flight payload, RSC text row), central/local and doc-type filters."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from config.crawl import load_crawl_config
from rag.crawl.filters import is_allowed_type, is_central
from rag.crawl.portal import (
    PortalParseError,
    flight_payload,
    parse_page,
    relations_from_diagram,
    rsc_text_row,
)

FIXTURES = Path(__file__).parent / "fixtures" / "crawl"
CENTRAL_LUAT = ("36870", "page_36870_luat_hngd.html")
LOCAL_NQ = ("185163", "page_185163_nq_hdnd_danang.html")
LOCAL_QD = ("4ca1bd70-fda7-11f1-9c32-1bf1ca9fe86e", "page_4ca1_qd_ubnd_sonla.html")
CENTRAL_VBHN = ("1990aab0-fab2-11f1-b748-5571157463f9", "page_1990_vbhn_nhnn.html")


def load(sample: tuple[str, str]):
    portal_id, name = sample
    return parse_page((FIXTURES / name).read_text(encoding="utf-8"), portal_id)


@pytest.fixture(scope="module")
def config():
    return load_crawl_config()


def test_flight_chunks_are_concatenated_and_unescaped() -> None:
    page = (
        '<script>self.__next_f.push([1,"a\\"b\\n"])</script>'
        '<script>self.__next_f.push([1,"c\\u00e1"])</script>'
    )
    assert flight_payload(page) == 'a"b\ncá'


def test_rsc_text_row_uses_utf8_byte_length_and_ignores_digit_prefixed_refs() -> None:
    body = "Điều 1"  # 9 UTF-8 bytes, 6 characters
    flight = f"x2c:T3,zzz]2c:T{len(body.encode()):x},{body}tail"
    # "x2c:T" is another row's tail and must not match; the standalone row does, cut by bytes.
    assert rsc_text_row(flight, "2c") == body
    assert rsc_text_row(flight, "zz") == ""


def test_central_luat_page_metadata_and_content() -> None:
    doc = load(CENTRAL_LUAT)
    assert doc.law_id == "52/2014/QH13"
    assert doc.doc_type_name == "Luật"
    assert doc.agency_name == "Quốc hội"
    assert doc.org_type == "0"
    assert doc.issue_date.isoformat() == "2014-06-19"
    assert doc.effective_date is not None
    assert doc.eff_status == "Còn hiệu lực"
    assert [f["name"] for f in doc.portal_fields] == ["Chưa phân loại"]
    assert doc.updated_at is not None and doc.updated_at.utcoffset() is not None
    assert "Điều 1" in doc.content_html and doc.content_html.lstrip().startswith("<")
    assert "documentContent" not in doc.meta


def test_missing_document_object_is_a_structural_error() -> None:
    page = (FIXTURES / CENTRAL_LUAT[1]).read_text(encoding="utf-8")
    with pytest.raises(PortalParseError, match="not found"):
        parse_page(page, "99999")


def test_missing_content_row_is_a_structural_error() -> None:
    page = (FIXTURES / CENTRAL_LUAT[1]).read_text(encoding="utf-8").replace(":T", ":X")
    with pytest.raises(PortalParseError, match="content"):
        parse_page(page, CENTRAL_LUAT[0])


def test_relations_from_diagram_fixture_keeps_outgoing_and_incoming() -> None:
    payload = json.loads((FIXTURES / "diagram_36870.json").read_text(encoding="utf-8"))
    data = relations_from_diagram(payload)
    assert set(data) == {"documentNamesByType", "documentNamesBySource"}
    assert any("33/2005/QH11" in i["name"] for i in data["documentNamesByType"]["4"])
    with pytest.raises(PortalParseError):
        relations_from_diagram({"success": False})


@pytest.mark.parametrize(
    ("sample", "central"),
    [(CENTRAL_LUAT, True), (CENTRAL_VBHN, True), (LOCAL_NQ, False), (LOCAL_QD, False)],
)
def test_central_vs_local_on_real_samples(sample, central) -> None:
    assert is_central(load(sample)) is central


def test_local_agency_wins_even_without_org_type() -> None:
    doc = load(LOCAL_NQ)
    meta = {**doc.meta, "organization": {"name": "Đà Nẵng 1"}}  # real page: orgType absent
    assert is_central(type(doc)(doc.portal_id, meta, doc.content_html)) is False


def test_unknown_org_type_falls_back_to_the_so_hieu_suffix() -> None:
    doc = load(CENTRAL_LUAT)
    base = {**doc.meta, "organization": {}, "agencyName": "Văn phòng"}
    make = lambda num: type(doc)(doc.portal_id, {**base, "docNum": num}, "x")  # noqa: E731
    assert is_central(make("12/2025/NQ-HĐND")) is False
    assert is_central(make("12/2025/NĐ-CP")) is True


def test_allowed_types_and_quyet_dinh_only_from_thu_tuong(config) -> None:
    doc = load(CENTRAL_LUAT)

    def with_(type_name: str, agency: str):
        meta = {**doc.meta, "docType": {"name": type_name}, "agencyName": agency}
        return type(doc)(doc.portal_id, meta, "x")

    for name in ("Luật", "Bộ luật", "Nghị định", "Thông tư", "Thông tư liên tịch", "Nghị quyết",
                 "Pháp lệnh", "Văn bản hợp nhất"):
        assert is_allowed_type(with_(name, "Chính phủ"), config), name
    assert is_allowed_type(with_("Quyết định", "Thủ tướng Chính phủ"), config)
    assert not is_allowed_type(with_("Quyết định", "Bộ Tài chính"), config)
    assert not is_allowed_type(with_("Văn bản hành chính liên quan", "Chính phủ"), config)
    assert not is_allowed_type(with_("Công văn", "Chính phủ"), config)


def test_a_corrupt_flight_chunk_is_a_parse_error_not_a_crash() -> None:
    page = r'<script>self.__next_f.push([1,"bad \q escape"])</script>'
    with pytest.raises(PortalParseError, match="not valid JSON"):
        flight_payload(page)
    with pytest.raises(PortalParseError):
        parse_page(page, "123")
