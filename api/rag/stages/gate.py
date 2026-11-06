"""AD-19 score threshold gate; degraded scores are never compared."""
from typing import Literal

from rag.config import RungConfig
from rag.stages.rerank import RerankOutcome


def gate(config: RungConfig, outcome: RerankOutcome) -> Literal["off", "passed", "refused", "gate_skipped_degraded", "gate_skipped_nonfinite"]:
    if config.refusal_gate != "score_threshold":
        return "off"
    if outcome.degraded:
        return "gate_skipped_nonfinite" if outcome.nonfinite else "gate_skipped_degraded"
    if outcome.top_score is None or outcome.top_score < config.refusal_threshold:
        return "refused"
    return "passed"
