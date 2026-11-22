"""Reader for the Story 4.5 grading files (Story 4.2b reads, Story 4.5 must reuse and write this format).

Layout under ``<grades_dir>/<sample_id>/``:

- ``key.csv``: ``sample_id, claim_id, question_id, rung, runtime_verdict`` (+ ``run_id``, ``record_claim_id``,
  ``answer_status``; extra columns ignored). ``claim_id`` is ``<question_id>:<record claim_id>``.
- ``grades/<grader_id>.csv``: ``claim_id, grader_id, claim_label, citation_label`` (+ ``note``).
  ``grader_id`` is ``ai_judge:<model>`` or ``human:<name>``; the column decides, not the file name
  (``:`` is not legal in Windows file names).
- ``keyfacts/<grader_id>.csv`` (optional): ``question_id, fact_index, covered``. There is no grader
  column, so the file name must start with ``ai_judge`` or ``human``.

``eval/runs/agreement-<date>.json`` carries ``sm1_claimable`` (and the calibration numbers).
AI rows and human rows are kept apart and never mixed or summed.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from metrics.load import MetricsError

CLAIM_LABELS = ("supported", "partially_supported", "unsupported", "contradicted")
CITATION_LABELS = ("correct", "incorrect", "not_applicable")
UNSUPPORTED = ("unsupported", "contradicted")
KEY_COLUMNS = ("sample_id", "claim_id", "question_id", "rung")
GRADE_COLUMNS = ("claim_id", "grader_id", "claim_label", "citation_label")
KEYFACT_COLUMNS = ("question_id", "fact_index", "covered")
KINDS = ("ai", "human")


def grader_kind(grader_id: str, prefixes: tuple[str, str] = ("ai_judge:", "human:")) -> str:
    """``ai`` for ``ai_judge:*``, ``human`` for ``human:*``; anything else is an error."""
    if grader_id.startswith(prefixes[0]):
        return "ai"
    if grader_id.startswith(prefixes[1]):
        return "human"
    raise MetricsError("bad_grader_id", grader_id)


@dataclass(frozen=True)
class GradedClaim:
    sample_id: str
    claim_id: str
    question_id: str
    rung: str
    runtime_verdict: str
    claim_label: str
    citation_label: str
    run_id: str = ""


@dataclass
class GradeSet:
    key: dict[tuple[str, str], dict[str, str]] = field(default_factory=dict)   # (sample, claim) -> key row
    labels: dict[str, dict[tuple[str, str], dict[str, str]]] = field(
        default_factory=lambda: {k: {} for k in KINDS})                        # kind -> (sample, claim) -> grade
    keyfacts: dict[str, dict[tuple[str, int], bool]] = field(
        default_factory=lambda: {k: {} for k in KINDS})                        # kind -> (sample, question, index) -> covered
    keyfact_samples: set[str] = field(default_factory=set)                     # samples that have a keyfacts file

    def claims(self, kind: str, rung: str | None = None) -> list[GradedClaim]:
        """Graded Claims of one grader kind (sorted), optionally of one rung/arm."""
        out = []
        for (sample, claim), grade in sorted(self.labels[kind].items()):
            key = self.key[(sample, claim)]
            if rung is None or key["rung"] == rung:
                out.append(GradedClaim(sample, claim, key["question_id"], key["rung"],
                                       key.get("runtime_verdict", ""), grade["claim_label"],
                                       grade["citation_label"], key.get("run_id", "")))
        return out

    def sample_rung(self, sample_id: str) -> str | None:
        """The one rung of a sample's ``key.csv`` (None for an empty key)."""
        rungs = {k["rung"] for (s, _), k in self.key.items() if s == sample_id}
        return next(iter(rungs)) if len(rungs) == 1 else None

    def keyfact_samples_of(self, rung: str) -> list[str]:
        """Samples with a keyfacts file whose ``key.csv`` rung is ``rung`` (sorted)."""
        return sorted(s for s in self.keyfact_samples if self.sample_rung(s) == rung)

    def questions(self, sample_id: str) -> set[str]:
        """Questions with a sampled Claim in one sample (the scope of its key-fact judgments)."""
        return {k["question_id"] for (s, _), k in self.key.items() if s == sample_id}

    def human_questions(self, sample_id: str) -> set[str]:
        """Questions of one sample with at least one human-graded Claim (the calibration sample)."""
        return {self.key[k]["question_id"] for k in self.labels["human"] if k[0] == sample_id}


def _rows(path: Path, required: tuple[str, ...]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise MetricsError("bad_grade_file", f"{path.name}: missing columns {missing}")
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in reader]


def _read_key(sample: Path, out: GradeSet) -> None:
    for row in _rows(sample / "key.csv", KEY_COLUMNS):
        ident = (row["sample_id"], row["claim_id"])
        if ident in out.key:
            raise MetricsError("duplicate_claim_id", f"{row['claim_id']} (key.csv)")
        out.key[ident] = row


def _read_grades(path: Path, out: GradeSet, sample_id: str) -> None:
    for row in _rows(path, GRADE_COLUMNS):
        claim = row["claim_id"]
        if row["claim_label"] not in CLAIM_LABELS:
            raise MetricsError("bad_grade_label", f"claim_id={claim}: claim_label={row['claim_label']!r}")
        if row["citation_label"] not in CITATION_LABELS:
            raise MetricsError("bad_grade_label", f"claim_id={claim}: citation_label={row['citation_label']!r}")
        kind, ident = grader_kind(row["grader_id"]), (sample_id, claim)
        if ident in out.labels[kind]:
            raise MetricsError("duplicate_claim_id", claim)
        if ident not in out.key:
            raise MetricsError("bad_grade_file", f"claim_id={claim} is not in key.csv")
        out.labels[kind][ident] = {"claim_label": row["claim_label"], "citation_label": row["citation_label"]}


def _read_keyfacts(path: Path, out: GradeSet, sample_id: str) -> None:
    kind = grader_kind(path.stem, ("ai_judge", "human"))
    out.keyfact_samples.add(sample_id)
    for row in _rows(path, KEYFACT_COLUMNS):
        if row["covered"] not in ("true", "false"):
            raise MetricsError("bad_keyfact_label", f"question_id={row['question_id']}: covered={row['covered']!r}")
        try:
            index = int(row["fact_index"])
        except ValueError:
            raise MetricsError("bad_keyfact_label", f"question_id={row['question_id']}: fact_index") from None
        ident = (sample_id, row["question_id"], index)
        if ident in out.keyfacts[kind]:
            raise MetricsError("duplicate_keyfact", f"{ident[1]}#{index}")
        out.keyfacts[kind][ident] = row["covered"] == "true"


def load_grades(grades_dir: Path | None) -> GradeSet | None:
    """Read every sample under ``grades_dir``; None when there are no grading files at all."""
    if grades_dir is None or not Path(grades_dir).is_dir():
        return None
    samples = sorted(p for p in Path(grades_dir).iterdir() if (p / "key.csv").is_file())
    if not samples:
        return None
    out = GradeSet()
    for sample in samples:
        _read_key(sample, out)
    for sample in samples:
        if list((sample / "keyfacts").glob("*.csv")) and len({k["rung"] for (s, _), k in out.key.items()
                                                              if s == sample.name}) > 1:
            raise MetricsError("bad_grade_file", f"{sample.name}: keyfacts need a key.csv with one rung")
        for path in sorted((sample / "grades").glob("*.csv")):
            _read_grades(path, out, sample.name)
        for path in sorted((sample / "keyfacts").glob("*.csv")):
            _read_keyfacts(path, out, sample.name)
    return out


def load_agreement(path: Path | None) -> dict[str, Any] | None:
    """Parse one ``agreement-<date>.json``; None when absent."""
    if path is None or not Path(path).is_file():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def latest_agreement(runs_dir: Path) -> Path | None:
    """The newest ``agreement-<date>.json`` in ``runs_dir`` (ISO dates sort by name)."""
    found = sorted(Path(runs_dir).glob("agreement-*.json"))
    return found[-1] if found else None
