"""Query-prefix behaviour that needs no database: ingest verify embeds and config_hash."""
from __future__ import annotations

from adapters.embed.fake import FakeEmbedder
from rag.config import config_hash, load_rungs
from rag.ingest.stages import EmbedCache, TestQuestion, _embed_questions, _text_key


class _Recording(FakeEmbedder):
    def __init__(self) -> None:
        super().__init__(4)
        self.texts: list[str] = []

    def embed(self, texts):
        self.texts.extend(texts)
        return super().embed(texts)


def test_verify_questions_embed_prefixed_and_cache_on_the_prefixed_text() -> None:
    embedder, cache = _Recording(), EmbedCache()
    questions = [TestQuestion("câu một", "1"), TestQuestion("câu hai", "2")]
    _embed_questions(embedder, cache, questions, "P:")
    assert embedder.texts == ["P:câu một", "P:câu hai"]
    assert cache.get(_text_key("P:câu một")) is not None
    assert cache.get(_text_key("câu một")) is None
    _embed_questions(embedder, cache, questions, "P:")  # all cached: no second call
    assert len(embedder.texts) == 2
    _embed_questions(embedder, cache, questions, "")  # a different prefix never reuses
    assert embedder.texts[2:] == ["câu một", "câu hai"]


def test_query_prefix_is_part_of_config_hash() -> None:
    config = load_rungs()["V3"]
    assert config.models.embedding_provider == "deepinfra"
    assert config.models.embedding_query_prefix.startswith("Instruct: ")
    other = config.model_copy(
        update={"models": config.models.model_copy(update={"embedding_query_prefix": ""})}
    )
    assert config_hash(config) != config_hash(other)
