"""Token counting for the context budget (AD-17 token accounting).

The production counter is the public DeepSeek-V3 ``tokenizer.json``, vendored at
``api/rag/data/deepseek_tokenizer.json`` and loaded through ``tokenizers``:

- repository: https://huggingface.co/deepseek-ai/DeepSeek-V3
- revision: ``e815299b0bcbac849fa540c768ef21845365c9eb``
- SHA-256: ``621ac2e32d0dba658404412318818aaa8ce8cda492e59830109d8da6b517fb41``

It only approximates ``deepseek-flash``, which has no public tokenizer under that
name; the budget needs consistent counting across rungs, not provider-exact
counts. ``count`` is defined over the rendered document block.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Protocol

TOKENIZER_PATH = Path(__file__).resolve().parent / "data" / "deepseek_tokenizer.json"
TOKENIZER_REPO = "deepseek-ai/DeepSeek-V3"
TOKENIZER_REVISION = "e815299b0bcbac849fa540c768ef21845365c9eb"
TOKENIZER_SHA256 = "621ac2e32d0dba658404412318818aaa8ce8cda492e59830109d8da6b517fb41"


class TokenCounter(Protocol):
    """Counts tokens of the exact text a generator reads."""

    def count(self, text: str) -> int: ...


def sha256_file(path: str | Path = TOKENIZER_PATH) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class DeepSeekTokenCounter(TokenCounter):
    """The vendored DeepSeek-V3 tokenizer (no special tokens added)."""

    def __init__(self, path: str | Path = TOKENIZER_PATH) -> None:
        from tokenizers import Tokenizer

        self._tokenizer = Tokenizer.from_file(str(path))

    def count(self, text: str) -> int:
        return len(self._tokenizer.encode(text, add_special_tokens=False).ids)
