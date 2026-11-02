"""Story 3.3a: the frozen two-rule Vietnamese check and its syllable list."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

import pytest

from rag.lang import DEFAULT_SYLLABLES_PATH, is_vietnamese

DEV_QUESTIONS = (
    Path(__file__).resolve().parents[2] / "work" / "questions" / "eval_v2" / "dev.json"
)
SYLLABLE_SHA256 = "5eb7b880421da47e2a163eb94f816a065faad33f5a1405909215b04415b0f7b7"

ENGLISH_SENTENCES = [
    "What is the inheritance law",
    "The employee is entitled to annual leave.",
    "This contract shall be governed by the laws of Vietnam.",
    "Please explain the procedure for registering a company.",
    "How many days of paid leave does the worker get?",
    "The court dismissed the claim because the evidence was insufficient.",
    "A lease agreement must be in writing.",
    "The parties may terminate the contract at any time.",
    "Criminal liability requires intent and a prohibited act.",
    "The company must pay compensation for the damage.",
]


def test_syllable_list_is_sorted_unique_and_pinned() -> None:
    data = DEFAULT_SYLLABLES_PATH.read_bytes()
    lines = data.decode("utf-8").splitlines()
    assert len(lines) == 1039
    assert lines == sorted(lines)
    assert len(set(lines)) == len(lines)
    assert all(line and line == line.strip() for line in lines)
    assert hashlib.sha256(data).hexdigest() == SYLLABLE_SHA256


def test_every_dev_question_is_accepted() -> None:
    items = json.loads(DEV_QUESTIONS.read_text(encoding="utf-8"))
    questions = [item["question"] for item in items]
    assert len(questions) == 527
    rejected = [question for question in questions if not is_vietnamese(question)]
    accepted = len(questions) - len(rejected)
    assert accepted / len(questions) >= 0.99, (
        f"{len(rejected)}/{len(questions)} dev questions rejected:\n"
        + "\n".join(rejected[:20])
    )


@pytest.mark.parametrize("sentence", ENGLISH_SENTENCES)
def test_english_sentences_are_rejected(sentence: str) -> None:
    assert not is_vietnamese(sentence)


def test_known_review_sentences() -> None:
    assert not is_vietnamese("What is the inheritance law")
    assert is_vietnamese("nguoi lao dong duoc nghi phep bao nhieu ngay")


def test_accent_rule_accepts_text_with_a_vietnamese_mark() -> None:
    assert is_vietnamese("Điều")
    assert is_vietnamese("café")
    assert not is_vietnamese("Mañana")


def test_second_rule_requires_at_least_two_tokens() -> None:
    assert not is_vietnamese("nghi")
    assert not is_vietnamese("")
    assert not is_vietnamese("   ")


def test_two_syllable_rule_accepts_unaccented_vietnamese() -> None:
    assert is_vietnamese("nguoi lao dong")
    assert is_vietnamese("NGUOI LAO DONG")
    assert is_vietnamese("quyen va nghia vu")


def test_syllable_ratio_boundary_is_sixty_percent() -> None:
    # 3 of 5 tokens are in the syllable list: exactly 60%, accepted.
    assert is_vietnamese("nguoi lao dong xyz abc")
    # 2 of 4 tokens: 50%, rejected.
    assert not is_vietnamese("nguoi lao xyz abc")


def test_decomposed_text_is_normalized_before_the_check() -> None:
    decomposed = unicodedata.normalize("NFD", "Điều 15 Bộ luật Dân sự")
    assert decomposed != unicodedata.normalize("NFC", decomposed)
    assert is_vietnamese(decomposed)
