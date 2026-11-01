"""``FixtureSearchIndex``: BM25 over a synthetic ``work/`` tree."""

from __future__ import annotations

import json

import pytest

from fixture_index import FixtureHit, FixtureSearchIndex

FULLTEXT = (
    "=====PAGE 1=====\n"
    "Điều 1. Phạm vi điều chỉnh\n"
    "Bộ luật này quy định về hợp đồng lao động.\n"
    "Điều 2. Đối tượng áp dụng\n"
    "Người lao động và người sử dụng lao động.\n"
    "=====PAGE 2=====\n"
    "Điều 3. Nguyên tắc\n"
    "Bảo vệ quyền của người lao động.\n"
)

ARTICLES = [
    {"article_id": "1", "title": "Phạm vi điều chỉnh", "start_page": 1, "end_page": 1},
    {"article_id": "2", "title": "Đối tượng áp dụng", "start_page": 1, "end_page": 1},
    {"article_id": "3", "title": "Nguyên tắc", "start_page": 2, "end_page": 2},
]


def _work_tree(tmp_path, articles=None, manifest="file,law_id\ndoc.pdf, 91/2015/qh13 \n",
               fulltext=FULLTEXT):
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "manifest.csv").write_text(manifest, encoding="utf-8")
    (tmp_path / "data" / "article_index").mkdir(parents=True)
    (tmp_path / "data" / "fulltext_cache").mkdir(parents=True)
    (tmp_path / "data" / "fulltext_cache" / "doc.txt").write_text(fulltext, encoding="utf-8")
    index = {"file": "doc.pdf", "articles": ARTICLES if articles is None else articles}
    (tmp_path / "data" / "article_index" / "doc.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_search_ranks_the_best_matching_article_first(tmp_path):
    index = FixtureSearchIndex.from_work(_work_tree(tmp_path))
    hits = index.search("hợp đồng lao động", k=3)
    assert hits[0].article_id == "1"
    assert {hit.article_id for hit in hits} == {"1", "2", "3"}


def test_search_respects_k_and_returns_descending_scores(tmp_path):
    index = FixtureSearchIndex.from_work(_work_tree(tmp_path))
    assert len(index.search("lao động", k=1)) == 1
    hits = index.search("lao động", k=3)
    assert len(hits) == 3
    scores = [hit.score for hit in hits]
    assert scores == sorted(scores, reverse=True)
    with pytest.raises(ValueError, match="k must be positive"):
        index.search("lao động", k=0)


def test_article_text_is_trimmed_to_its_heading(tmp_path):
    index = FixtureSearchIndex.from_work(_work_tree(tmp_path))
    article_two = next(
        hit for hit in index.search("người sử dụng", k=3) if hit.article_id == "2"
    )
    assert article_two.text.startswith("Điều 2. Đối tượng áp dụng")
    assert "Điều 1." not in article_two.text
    assert "Điều 3." not in article_two.text


def test_a_blank_line_and_indented_heading_do_not_drop_the_article(tmp_path):
    fulltext = (
        "=====PAGE 1=====\n"
        "Điều 1. Phạm vi điều chỉnh\n"
        "Nội dung một.\n"
        "\n"
        "  Điều 2. Đối tượng áp dụng\n"
        "Nội dung hai giữ nguyên.\n"
        "\n"
        "Điều 3. Nguyên tắc\n"
        "Nội dung ba.\n"
    )
    articles = [
        {"article_id": "1", "title": "Phạm vi", "start_page": 1, "end_page": 1},
        {"article_id": "2", "title": "Đối tượng", "start_page": 1, "end_page": 1},
        {"article_id": "3", "title": "Nguyên tắc", "start_page": 1, "end_page": 1},
    ]
    index = FixtureSearchIndex.from_work(
        _work_tree(tmp_path, articles=articles, fulltext=fulltext)
    )
    assert len(index) == 3
    article_two = next(
        hit for hit in index.search("đối tượng", k=3) if hit.article_id == "2"
    )
    assert article_two.text == (
        "Điều 2. Đối tượng áp dụng\nNội dung hai giữ nguyên."
    )


def test_law_id_is_normalized_from_the_manifest(tmp_path):
    index = FixtureSearchIndex.from_work(_work_tree(tmp_path))
    assert index.search("hợp đồng", k=1)[0].law_id == "91/2015/QH13"


def test_as_chunk_matches_the_article_run_shape(tmp_path):
    index = FixtureSearchIndex.from_work(_work_tree(tmp_path))
    hit = index.search("hợp đồng", k=1)[0]
    chunk = hit.as_chunk()
    assert chunk["law_id"] == "91/2015/QH13"
    assert chunk["article_id"] == "1"
    assert chunk["article_ids"] == ["1"]
    assert isinstance(chunk["score"], float)
    assert chunk["text"] == hit.text


def test_a_file_missing_from_the_manifest_is_an_error(tmp_path):
    tree = _work_tree(tmp_path, manifest="file,law_id\nother.pdf,1/1\n")
    with pytest.raises(ValueError, match="not in the corpus manifest"):
        FixtureSearchIndex.from_work(tree)


def test_an_empty_index_is_rejected():
    with pytest.raises(ValueError, match="at least one article"):
        FixtureSearchIndex([])


def test_an_article_on_a_missing_page_is_skipped(tmp_path):
    articles = [
        {"article_id": "9", "title": "Không có", "start_page": 99, "end_page": 99},
        {"article_id": "1", "title": "Phạm vi", "start_page": 1, "end_page": 1},
    ]
    index = FixtureSearchIndex.from_work(_work_tree(tmp_path, articles=articles))
    assert len(index) == 1
    assert [hit.article_id for hit in index.search("hợp đồng", k=1)] == ["1"]
