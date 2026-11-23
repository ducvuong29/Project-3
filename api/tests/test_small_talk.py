"""Small-talk router (rag/small_talk.py): pre-filter, data, threshold and the exemplar cache."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from rag.domains import DOMAIN_LABELS
from rag.small_talk import (
    INTENTS,
    MAX_WORDS,
    SmallTalkData,
    SmallTalkRouter,
    clear_cache,
    is_candidate,
    load_data,
    normalize,
)

PREFIX = "P:"


class TableEmbedder:
    """Unit vectors from a lookup table keyed by the unprefixed text; others get ``default``."""

    def __init__(self, table: dict[str, Sequence[float]], default: Sequence[float], *, fail: bool = False):
        self.table = table
        self.default = list(default)
        self.fail = fail
        self.calls: list[list[str]] = []

    @property
    def dimension(self) -> int:
        return len(self.default)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if self.fail:
            raise RuntimeError("embedder down")
        return [list(self.table.get(text.removeprefix(PREFIX), self.default)) for text in texts]


DATA = SmallTalkData(
    exemplars={intent: (f"mau {intent}",) for intent in INTENTS},
    replies={intent: f"reply {intent}" if intent != "domains" else "Lĩnh vực: {domains}." for intent in INTENTS},
)


def make_router(table: dict[str, Sequence[float]], *, threshold: float = 0.8, fail: bool = False):
    # identity exemplar on axis 0; every other exemplar on axis 1; unknown text on axis 2
    base = {f"mau {intent}": [0.0, 1.0, 0.0] for intent in INTENTS}
    base["mau identity"] = [1.0, 0.0, 0.0]
    embedder = TableEmbedder({**base, **table}, default=[0.0, 0.0, 1.0], fail=fail)
    return SmallTalkRouter(embedder, data=DATA, threshold=threshold, prefix=PREFIX), embedder


@pytest.fixture(autouse=True)
def _fresh_cache():
    clear_cache()
    yield
    clear_cache()


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Bạn là ai?", "ban la ai"), ("  ĐIỀU 5,  khoản 2 ", "dieu 5 khoan 2"), ("", "")],
)
def test_normalize_folds_diacritics_and_punctuation(text: str, expected: str) -> None:
    assert normalize(text) == expected


@pytest.mark.parametrize(
    "text",
    ["Bạn là ai?", "ban giup duoc gi", "Thế vậy bạn là ai", "Cách đặt câu hỏi?", "Ai phát triển bạn?"],
)
def test_short_chatty_text_is_a_candidate(text: str) -> None:
    # vậy/đặt/phát fold to vay/dat/phat but only the legal phrases are vetoed
    assert is_candidate(text)


@pytest.mark.parametrize(
    "text",
    [
        "Bạn ơi vay tiền không trả thì sao",
        "Ly hôn thì con ở với ai?",
        "Điều 15 nói gì?",
        "Tôi bị phạt vì không đội mũ",
        "Tôi bị sa thải",
        "Bạn giúp tôi đòi nợ được không?",
        "",
        "   ",
    ],
)
def test_legal_or_empty_text_is_not_a_candidate(text: str) -> None:
    assert not is_candidate(text)


def test_text_longer_than_the_word_limit_is_not_a_candidate() -> None:
    assert is_candidate(" ".join(["chao"] * MAX_WORDS))
    assert not is_candidate(" ".join(["chao"] * (MAX_WORDS + 1)))


def test_shipped_data_has_every_intent_and_a_domains_reply_from_the_registry() -> None:
    data = load_data()
    assert set(data.exemplars) == set(INTENTS) == set(data.replies)
    assert all(data.exemplars[intent] for intent in INTENTS)
    reply = data.reply("domains")
    assert all(label in reply for _, label in DOMAIN_LABELS)
    assert "{domains}" not in reply


def test_shipped_exemplars_pass_the_pre_filter() -> None:
    # an exemplar the pre-filter rejects could never be matched in production
    data = load_data()
    rejected = [text for texts in data.exemplars.values() for text in texts if not is_candidate(text)]
    assert rejected == []


def test_shipped_replies_never_claim_the_law_is_silent() -> None:
    data = load_data()
    for intent in INTENTS:
        assert "không quy định" not in data.reply(intent).lower()


def test_route_matches_above_threshold_with_the_intent_reply() -> None:
    router, _ = make_router({"ban la ai": [0.9, 0.0, 0.43589]})

    match = router.route("ban la ai", model_key="m")

    assert match is not None
    assert match.intent == "identity"
    assert match.reply == "reply identity"
    assert match.score == pytest.approx(0.9, abs=1e-4)


def test_route_below_threshold_returns_none() -> None:
    router, _ = make_router({"ban la ai": [0.7, 0.0, 0.71414]})

    assert router.route("ban la ai", model_key="m") is None


def test_route_score_equal_to_threshold_matches() -> None:
    router, _ = make_router({"ban la ai": [0.8, 0.0, 0.6]})

    assert router.route("ban la ai", model_key="m") is not None


def test_route_fills_the_domains_reply_from_the_registry() -> None:
    router = SmallTalkRouter(
        TableEmbedder({"mau domains": [1.0, 0.0], "linh vuc nao": [1.0, 0.0]}, default=[0.0, 1.0]),
        data=DATA, threshold=0.8, prefix=PREFIX,
    )

    match = router.route("linh vuc nao", model_key="m")

    assert match is not None and match.intent == "domains"
    labels = ", ".join(label for _, label in DOMAIN_LABELS)
    assert match.reply == f"Lĩnh vực: {labels}."


def test_a_rejected_question_makes_no_embed_call() -> None:
    router, embedder = make_router({})

    assert router.route("Ly hôn thì con ở với ai?", model_key="m") is None
    assert embedder.calls == []


def test_exemplars_are_embedded_once_per_model_key() -> None:
    router, embedder = make_router({})

    router.route("xin chao", model_key="m")
    router.route("chao ban", model_key="m")
    router.route("chao ban", model_key="other")

    exemplar_calls = [call for call in embedder.calls if len(call) == len(INTENTS)]
    assert len(exemplar_calls) == 2  # one per model key; question calls carry one text
    assert all(text.startswith(PREFIX) for call in embedder.calls for text in call)


def test_embedder_errors_propagate_to_the_caller() -> None:
    router, _ = make_router({}, fail=True)

    with pytest.raises(RuntimeError):
        router.route("xin chao", model_key="m")


def test_wrong_vector_count_is_an_error() -> None:
    class ShortEmbedder(TableEmbedder):
        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            return super().embed(texts)[:-1]

    router = SmallTalkRouter(ShortEmbedder({}, default=[1.0]), data=DATA, prefix=PREFIX)

    with pytest.raises(ValueError):
        router.route("xin chao", model_key="m")
