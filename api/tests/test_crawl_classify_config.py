"""suggested_domain rules and the crawl.yaml loader."""

from __future__ import annotations

import pytest

from config.crawl import DEFAULT_CRAWL_PATH, load_crawl_config
from rag.crawl.classify import domain_from_keywords, domain_from_relations, suggest_domain
from rag.domains import DOMAIN_LABELS

CONFIG = load_crawl_config()
LAWS = {"91/2015/QH13": "dan_su", "52/2014/QH13": "hon_nhan_gia_dinh", "100/2015/QH13": "hinh_su"}


def relations(*names: str) -> dict:
    return {"documentNamesByType": {"4": [{"id": str(i), "name": n} for i, n in enumerate(names)]},
            "documentNamesBySource": {}}


def test_relation_to_a_corpus_law_inherits_its_domain() -> None:
    rel = relations("Bộ luật Dân sự số 91/2015/QH13", "Hiến pháp năm 2013")
    assert domain_from_relations(rel, LAWS) == "dan_su"
    # no keyword hit -> falls back to the relation
    assert suggest_domain("Nghị định về thuế thu nhập", "", rel, LAWS, CONFIG) == "dan_su"


def test_keywords_beat_relations() -> None:
    cites_civil_code = relations("Bộ luật Dân sự số 91/2015/QH13")
    assert suggest_domain("Luật Hôn nhân và gia đình", "", cites_civil_code, LAWS, CONFIG) == "hon_nhan_gia_dinh"
    assert suggest_domain("Bộ luật Dân sự", "", relations(), LAWS, CONFIG) == "dan_su"


def test_relation_majority_vote_and_incoming_relations_are_ignored() -> None:
    rel = relations("Luật số 52/2014/QH13", "Luật số 52/2014/QH13", "Bộ luật số 100/2015/QH13")
    assert domain_from_relations(rel, LAWS) == "hon_nhan_gia_dinh"
    incoming = {"documentNamesByType": {}, "documentNamesBySource": {"3": [{"name": "Luật 91/2015/QH13"}]}}
    assert domain_from_relations(incoming, LAWS) is None


def test_unknown_so_hieu_does_not_match() -> None:
    assert domain_from_relations(relations("Luật số 33/2005/QH11"), LAWS) is None


def test_keyword_rules_prefer_title_over_abstract() -> None:
    assert domain_from_keywords("Nghị định về xử phạt vi phạm trong lĩnh vực giao thông đường bộ", "", CONFIG) == "giao_thong"
    assert domain_from_keywords("Thông tư hướng dẫn", "quy định về hôn nhân và gia đình", CONFIG) == "hon_nhan_gia_dinh"
    assert domain_from_keywords("Luật Du lịch", "dân sự", CONFIG) == "du_lich"


def test_fallback_is_khac() -> None:
    assert suggest_domain("Nghị định về thuế thu nhập", "ngân sách", relations(), LAWS, CONFIG) == "khac"


def test_every_keyword_domain_is_in_the_catalogue_and_khac_has_no_rules() -> None:
    catalogue = {name for name, _ in DOMAIN_LABELS}
    assert set(CONFIG.domain_keywords) <= catalogue
    assert "khac" not in CONFIG.domain_keywords
    assert catalogue - {"khac"} == set(CONFIG.domain_keywords)


def test_title_weight_comes_from_the_config() -> None:
    from dataclasses import replace

    assert CONFIG.title_weight == 3
    # one title hit (weight 1) loses against one abstract hit + one more abstract hit of another rule
    heavy = replace(CONFIG, title_weight=1)
    assert domain_from_keywords("Luật Du lịch", "dân sự, tài sản", heavy) == "dan_su"
    assert domain_from_keywords("Luật Du lịch", "dân sự, tài sản", CONFIG) == "du_lich"


def test_default_config_values() -> None:
    assert (CONFIG.lookback_days, CONFIG.max_fetch, CONFIG.max_new, CONFIG.recheck) == (30, 120, 50, 20)
    assert CONFIG.include_local is False and CONFIG.min_interval_seconds == 1.0


@pytest.mark.parametrize("old, new", [("max_new: 50", "max_new: -1"), ("include_local: false", "include_local: 0"),
                                      ("  recheck: 20", "  recheck: 20\n  bogus: 1")])
def test_loader_rejects_bad_values(tmp_path, old, new) -> None:
    text = DEFAULT_CRAWL_PATH.read_text(encoding="utf-8").replace(old, new, 1)
    path = tmp_path / "crawl.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="crawl config"):
        load_crawl_config(path)
