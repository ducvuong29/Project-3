"""Opt-in live provider smoke tests (owner decision 2026-11-01).

They run only when the provider key is present; CI without keys skips them. The rerank
smoke uses DeepInfra when ``DEEPINFRA_API_KEY`` is available.
"""
from __future__ import annotations

import os

import pytest
from pydantic import BaseModel

from adapters.llm import deepseek, openai_checker
from config.models import load_model_roles
from rag.model_ports import GenerateRequest, Message
from rag.structured import ParseFailure, call_structured


class _Verdict(BaseModel):
    verdict: str


@pytest.mark.skipif(
    not os.environ.get("DEEPSEEK_API_KEY"), reason="DEEPSEEK_API_KEY is not set"
)
def test_deepseek_live_generation_returns_text() -> None:
    roles = load_model_roles()
    generator = deepseek.connect(os.environ, roles.generator)
    result = generator.generate_stream(
        GenerateRequest(
            messages=[Message(role="user", content="Trả lời đúng một từ: xin chào")],
            max_tokens=16,
        )
    )
    assert result.text.strip()
    assert result.ttft_ms >= 0


@pytest.mark.skipif(
    not os.environ.get("DEEPINFRA_API_KEY"), reason="DEEPINFRA_API_KEY is not set"
)
def test_deepinfra_checker_live_structured_output_parses() -> None:
    roles = load_model_roles()
    checker = openai_checker.connect_deepinfra(os.environ, roles.checker)
    parsed = call_structured(
        checker,
        _Verdict,
        'Return JSON exactly as {"verdict": "ok"}.',
        stage="live_smoke",
    )
    assert not isinstance(parsed, ParseFailure), parsed
    assert parsed.value.verdict == "ok"


@pytest.mark.skipif(not os.environ.get("DEEPINFRA_API_KEY"), reason="DEEPINFRA_API_KEY is not set")
def test_deepinfra_live_rerank():
    from adapters.rerank.deepinfra import connect
    from rag.model_ports import RerankRequest
    result = connect(os.environ, load_model_roles().reranker).rerank(RerankRequest(
        query="Điều kiện kết hôn?", documents=["Nam từ đủ 20 tuổi, nữ từ đủ 18 tuổi.", "Thuế thu nhập."], top_n=2))
    assert len(result.results) == 2
    assert all(0 <= hit.relevance_score <= 1 for hit in result.results)
