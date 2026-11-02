"""Story 3.3a: the vendored DeepSeek-V3 counter used by the context budget."""

from __future__ import annotations

from rag.prompts import document_block
from rag.tokens import (
    TOKENIZER_PATH,
    TOKENIZER_REVISION,
    TOKENIZER_SHA256,
    DeepSeekTokenCounter,
    sha256_file,
)


def test_vendored_tokenizer_matches_the_pinned_sha256() -> None:
    assert TOKENIZER_PATH.is_file()
    assert sha256_file() == TOKENIZER_SHA256
    assert TOKENIZER_REVISION == "e815299b0bcbac849fa540c768ef21845365c9eb"


def test_count_is_zero_for_empty_text() -> None:
    assert DeepSeekTokenCounter().count("") == 0


def test_counts_are_pinned_for_the_deepseek_v3_tokenizer() -> None:
    counter = DeepSeekTokenCounter()
    assert counter.count("a") == 1
    assert counter.count("hello world") == 2
    assert counter.count("Điều") == 3
    assert counter.count("Điều 15 Bộ luật Dân sự.") == 14
    assert counter.count("Người lao động được nghỉ phép bao nhiêu ngày?") == 16


def test_repeated_text_costs_more_tokens() -> None:
    counter = DeepSeekTokenCounter()
    once = counter.count("Điều 15 Bộ luật Dân sự.")
    assert counter.count("Điều 15 Bộ luật Dân sự. " * 3) > once


def test_counting_a_rendered_document_block_includes_its_tags() -> None:
    counter = DeepSeekTokenCounter()
    body = "Điều 15. Quyền thừa kế."
    block = document_block(("doc1", body))
    assert counter.count(block) > counter.count(body)
