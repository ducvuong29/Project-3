import pytest
from rag.stages.gate import gate
from rag.stages.rerank import RerankOutcome
from test_pipeline import make_config

@pytest.mark.parametrize("score,degraded,nonfinite,expected", [
    (.3, False, False, "refused"), (.5, False, False, "passed"),
    (.6, False, False, "passed"), (None, False, False, "refused"),
    (.3, True, False, "gate_skipped_degraded"),
    (float("nan"), True, True, "gate_skipped_nonfinite"),
])
def test_gate_outcomes(score, degraded, nonfinite, expected):
    outcome = RerankOutcome([], degraded, nonfinite, score)
    assert gate(make_config("B_thr", refusal_threshold=.5), outcome) == expected
    assert gate(make_config("V3"), outcome) == "off"
