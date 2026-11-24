"""Gate error codes (exit 1) and the stream-contract error."""

from __future__ import annotations

FREEZE_GATE_MISSING = "freeze_gate_missing"
FREEZE_MANIFEST_MISMATCH = "freeze_manifest_mismatch"
LLM_SCOPE_REQUIRES_CIVIL_FAMILY = "llm_scope_requires_civil_family"
CORPUS_VERSION_REQUIRED = "corpus_version_required"
EVAL_REQUIRES_FROZEN_CORPUS = "eval_requires_frozen_corpus"
INVALID_ITEM = "invalid_item"
RUNG_NOT_SUPPORTED = "rung_not_supported"
RUN_FAILED = "run_failed"
LATENCY_REQUIRES_CACHE_OFF = "latency_requires_cache_off"
CORPUS_NOT_FROZEN = "corpus_not_frozen"
SPLIT_CHECK_FAILED = "split_check_failed"
TEST_ALREADY_RUN = "test_already_run"
TEST_RUN_INCOMPLETE = "test_run_incomplete"
RESUME_MISMATCH = "resume_mismatch"
PEAK_HOURS = "peak_hours"

EXIT_GATE = 1
EXIT_USAGE = 2


class GateError(Exception):
    """A gate refused the run; nothing was sent and nothing was written."""

    exit_code = EXIT_GATE

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


class EventContractError(Exception):
    """A stream frame outside the ``AskEvent`` union; names the frame's ``seq``."""

    def __init__(self, seq: object, message: str) -> None:
        super().__init__(f"seq={seq}: {message}")
        self.seq = seq
        self.message = message


class RunAborted(Exception):
    """A failure that stops the run (HTTP failure before ``meta``, broken stream)."""
