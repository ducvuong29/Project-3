"""Small-talk router: answer greetings and questions about the assistant without V6.

A question about the assistant itself ("Bạn là ai?", "Bạn giúp được gì?") has no
article to cite, so V6 can only refuse it. This router runs as the ``small_talk``
stage right after ``lang_check`` and, on a match, the pipeline ends with a fixed
``message_vi`` reply, exactly like the non-Vietnamese path. It is not part of any
rung: it never changes a ``config_hash``, and eval-key requests skip it so eval runs
measure the rung alone (see the pipeline).

Precision comes before recall. A legal question routed here loses its answer; a
missed small-talk question only gets the normal refusal. So:

1. a cheap pre-filter rejects long text and any legal term without an embed call;
2. the question is embedded and compared with the self-written exemplars in
   ``data/small_talk.yaml``; it is routed only above :data:`THRESHOLD`, which was set
   above the Dev floor, so no Dev question is routed (``eval/runs/small-talk-threshold-*.json``).

Exemplar embeddings are computed once per process and model, then cached. Embedding
errors propagate: the pipeline logs them and falls through to the rung (fail-open).
"""
from __future__ import annotations

import hashlib
import math
import re
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import yaml

from rag.domains import DOMAIN_LABELS
from rag.text import nfc, strip_diacritics

DEFAULT_DATA_PATH = Path(__file__).resolve().parent / "data" / "small_talk.yaml"

INTENTS = ("greeting", "thanks", "identity", "capabilities", "domains", "advice", "howto")

# Longer text is a real question (or a greeting followed by one); never routed.
MAX_WORDS = 15

# Symmetric instruction for both the exemplars and the question: Qwen3-Embedding is
# instruction-tuned, and a shared instruction makes the comparison message-to-message.
# The retrieval prefix (models.yaml) is not reused: it asks for "law articles that
# answer it", which pulls every question toward legal content. Chosen on Dev against
# the no-prefix variant (see the tuning artifact).
EMBED_PREFIX = (
    "Instruct: Given a short message sent to a Vietnamese legal assistant, "
    "retrieve messages with the same intent\nQuery:"
)

# Cosine similarity a question needs to its nearest exemplar. The Dev floor is 0.75
# (eval/runs/small-talk-threshold-2026-11-22.json, variant "instruct": highest Dev
# nearest-exemplar cosine 0.719, pre-filter ignored, + 0.03 margin), so no Dev question
# is routed. Raised to 0.80 because legal tasks phrased as requests to the bot ("Bạn giúp
# tôi <legal task> được không?") scored up to 0.754 while genuine small talk in that
# shape scored >= 0.90 (...-help-pattern.json); checked once on a fresh set written after
# the choice (...-check-080.json).
THRESHOLD = 0.80

# Any of these (diacritic-folded, whole words) marks a legal question: never routed.
# Collisions after folding are spelled as phrases: toi (tôi/tội), dat (đặt/đất),
# vay (vậy/vay), nha (nha/nhà), phat (phát/phạt). Same list as
# web/lib/citizen/small-talk.ts.
_LEGAL_TERMS = (
    "bi phat", "xu phat", "phat tien", "muc phat", "nop phat", "vi pham",
    "ly hon", "ket hon", "hop dong", "thua ke", "di chuc", "tai san",
    "vay tien", "cho vay", "vay no", "no nan", "doi no", "dat dai", "nha dat",
    "mua nha", "nha o", "su dung dat", "so do", "toi pham", "pham toi",
    "toi danh", "hinh su", "boi thuong", "sa thai", "luong", "bao hiem",
    "cap duong", "nuoi con", "con nuoi", "giam ho", "khoi kien", "kien tung",
    "toa an", "an phi", "le phi", "cu tru", "ho khau", "tam tru", "thuong tru",
    "ho tich", "vien chuc", "ma tuy", "khieu nai", "to cao", "trong tai",
    "dien anh", "du lich", "giao duc", "lao dong", "an ninh mang", r"dieu \d+",
    r"khoan \d+", "nghi dinh", "thong tu", "bo luat", "quy dinh", "trach nhiem",
    "thoi hieu", "cong chung", "chung thuc", "giay to", "nghia vu",
)
_LEGAL_RE = re.compile(r"\b(?:" + "|".join(_LEGAL_TERMS) + r")\b")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize(text: str) -> str:
    """Lowercase ASCII words: diacritics folded, punctuation to single spaces."""
    return _NON_ALNUM.sub(" ", strip_diacritics(text)).strip()


def is_candidate(question: str) -> bool:
    """Cheap gate before any embed call: short, non-empty and no legal term."""
    folded = normalize(question)
    if not folded or len(folded.split(" ")) > MAX_WORDS:
        return False
    return _LEGAL_RE.search(folded) is None


@dataclass(frozen=True)
class SmallTalkData:
    exemplars: Mapping[str, tuple[str, ...]]
    replies: Mapping[str, str]

    @property
    def digest(self) -> str:
        body = repr(sorted((k, v) for k, v in self.exemplars.items())).encode("utf-8")
        return hashlib.sha256(body).hexdigest()

    def reply(self, intent: str) -> str:
        text = self.replies[intent]
        if intent == "domains":
            text = text.format(domains=", ".join(label for _, label in DOMAIN_LABELS))
        return text


@lru_cache(maxsize=4)
def load_data(path: str = str(DEFAULT_DATA_PATH)) -> SmallTalkData:
    with open(path, encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    exemplars = {intent: tuple(nfc(text) for text in raw["exemplars"][intent]) for intent in INTENTS}
    replies = {intent: nfc(raw["replies"][intent]) for intent in INTENTS}
    if set(raw["exemplars"]) != set(INTENTS) or set(raw["replies"]) != set(INTENTS):
        raise ValueError(f"small_talk data must define exactly the intents {INTENTS}")
    if any(not texts for texts in exemplars.values()):
        raise ValueError("every small-talk intent needs at least one exemplar")
    return SmallTalkData(exemplars=exemplars, replies=replies)


class Embedder(Protocol):
    @property
    def dimension(self) -> int: ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class SmallTalkMatch:
    intent: str
    score: float
    reply: str


def _unit(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


# (model key, dimension, prefix, data digest) -> [(intent, unit vector)]; per process.
_EXEMPLAR_CACHE: dict[tuple[str, int, str, str], list[tuple[str, list[float]]]] = {}
_CACHE_LOCK = threading.Lock()


def clear_cache() -> None:
    """Drop cached exemplar embeddings (tests, or after a model change)."""
    with _CACHE_LOCK:
        _EXEMPLAR_CACHE.clear()


class SmallTalkRouter:
    """Routes a question to a small-talk intent, or returns ``None`` for the rung."""

    def __init__(
        self,
        embedder: Embedder,
        *,
        data: SmallTalkData | None = None,
        threshold: float = THRESHOLD,
        prefix: str = EMBED_PREFIX,
    ) -> None:
        self._embedder = embedder
        self._data = data or load_data()
        self._threshold = threshold
        self._prefix = prefix

    def _exemplars(self, model_key: str) -> list[tuple[str, list[float]]]:
        key = (model_key, self._embedder.dimension, self._prefix, self._data.digest)
        with _CACHE_LOCK:
            cached = _EXEMPLAR_CACHE.get(key)
        if cached is not None:
            return cached
        labelled = [(intent, text) for intent, texts in self._data.exemplars.items() for text in texts]
        vectors = self._embedder.embed([self._prefix + text for _, text in labelled])
        if len(vectors) != len(labelled):
            raise ValueError("embedder returned a different number of exemplar vectors")
        built = [(intent, _unit(vector)) for (intent, _), vector in zip(labelled, vectors, strict=True)]
        with _CACHE_LOCK:
            _EXEMPLAR_CACHE[key] = built
        return built

    def nearest(self, question: str, *, model_key: str) -> tuple[str, float]:
        """The nearest exemplar's intent and its cosine similarity (no gate, no threshold)."""
        exemplars = self._exemplars(model_key)
        vectors = self._embedder.embed([self._prefix + nfc(question)])
        if len(vectors) != 1:
            raise ValueError("embedder returned a different number of question vectors")
        query = _unit(vectors[0])
        best_intent, best_score = "", -1.0
        for intent, vector in exemplars:
            score = _dot(query, vector)
            if score > best_score:
                best_intent, best_score = intent, score
        return best_intent, best_score

    def route(self, question: str, *, model_key: str) -> SmallTalkMatch | None:
        """A match when the question passes the gate and its nearest exemplar is close enough."""
        if not is_candidate(question):
            return None
        intent, score = self.nearest(question, model_key=model_key)
        if score < self._threshold:
            return None
        return SmallTalkMatch(intent=intent, score=score, reply=self._data.reply(intent))
