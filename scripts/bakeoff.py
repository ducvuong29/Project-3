"""Week-2 model selection: write the selection note/JSON and pin ``models.yaml``.

Usage (from the repository root):
    python scripts/bakeoff.py
    python scripts/bakeoff.py --config selection.json --trial --pin
    python scripts/bakeoff.py --out-dir eval/runs --date 2026-11-01

The selection input is a JSON object with ``selection_id``, ``date``, ``roles`` (one entry
per role: ``provider``, ``model``, ``family``, ``source``, ``reason``, and ``dimension`` for
embedding) and optional ``trials``. Every trial changes exactly one knob that the probe
wires (``model``; ``top_n`` for the reranker) and runs BOTH arms over the same >=30
sequential queries, which are expected to come from the Dev split (the tool does not check
provenance). The first query of each arm is a cold-start sample and is excluded from that
arm's p50.

The report holds the role picks, one row per trial with ``base_p50_ms`` and
``candidate_p50_ms``, and a snapshot of ``models.yaml`` plus its sha256. ``--pin`` refuses an
incomplete report and rewrites only the ``model`` and ``selection_id`` lines, preserving all
comments. No secret is read or written.

Exit codes: 0 success; 2 invalid input/config, an I/O error, or a refused ``--pin``. An
incomplete report written without ``--pin`` still exits 0 so the missing samples can be
inspected; it simply cannot be pinned.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT / "api", ROOT / "eval" / "tools"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from adapters import registry
from config.models import (
    DEFAULT_MODELS_PATH,
    ROLE_NAMES,
    ConfigError,
    EmbeddingConfig,
    RoleConfig,
    load_model_roles,
    load_models_config,
)
from fixture_index import FixtureSearchIndex
from pydantic import BaseModel
from rag.model_ports import GenerateRequest, Message, RerankRequest
from rag.structured import ParseFailure, call_structured

DEFAULT_OUT_DIR = ROOT / "eval" / "runs"
DEFAULT_DATE = "2026-11-01"
MIN_QUERIES = 30
SELECTION_ID = "model-selection-2026-11-01"

DEFAULT_SELECTION: dict[str, Any] = {
    "selection_id": SELECTION_ID,
    "date": DEFAULT_DATE,
    "roles": {
        "embedding": {
            "provider": "openai",
            "model": "text-embedding-3-large",
            "family": "openai",
            "dimension": 1024,
            "source": "https://developers.openai.com/api/docs/pricing (accessed 2026-11-01)",
            "reason": (
                "Reference embedder; 1024 dims match the halfvec(1024) column, and a later "
                "switch costs one full re-embed."
            ),
        },
        "generator": {
            "provider": "deepseek",
            "model": "deepseek-flash",
            "family": "deepseek",
            "source": (
                "https://api-docs.deepseek.com/quick_start/pricing (accessed 2026-11-01)"
            ),
            "reason": (
                "Cheapest 1M-context option for the token-heavy role; JSON is not strict, "
                "so every output is validated."
            ),
        },
        "checker": {
            "provider": "openai",
            "model": "gpt-5.4-nano",
            "family": "openai",
            "source": (
                "https://developers.openai.com/api/docs/models/gpt-5.4-nano "
                "(accessed 2026-11-01)"
            ),
            "reason": (
                "Cross-family to the generator and the only pick with strict Structured "
                "Outputs; runner-up gpt-5-mini."
            ),
        },
        "reranker": {
            "provider": "jina",
            "model": "jina-reranker-v2-base-multilingual",
            "family": "jina",
            "source": "https://jina.ai/reranker (accessed 2026-11-01; cost to be confirmed)",
            "reason": (
                "Multilingual hosted reranker covering Vietnamese; the key-gated Dev trial "
                "still has to confirm it."
            ),
        },
    },
    "trials": [],
}

# The probe sends the configured model, so only these knobs can change what it measures.
# ``provider`` is not wired: the registry registers one connector per role, so a provider
# trial would fail at setup. A nested or otherwise unknown key is rejected rather than
# silently ignored.
_WIRED_KNOBS: dict[str, frozenset[str]] = {
    "embedding": frozenset({"model"}),
    "generator": frozenset({"model"}),
    "checker": frozenset({"model"}),
    "reranker": frozenset({"model", "top_n"}),
}

_SELECTION_KEYS = ("selection_id", "date", "roles", "trials", "trial_note")
_ROLE_KEYS = ("provider", "model", "family", "source", "reason")

Probe = Callable[..., list[dict]]


class SelectionError(ValueError):
    """Invalid selection input or an incomplete report; ``code`` names the failure."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def load_selection(path: str | Path | None = None) -> dict:
    if path is None:
        return copy.deepcopy(DEFAULT_SELECTION)
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise SelectionError(
            "io_error", f"cannot read selection config {str(path)!r}: {exc}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise SelectionError("invalid_selection", f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SelectionError("invalid_selection", f"{path}: the selection must be a JSON object")
    return data


def _non_empty(value: object, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SelectionError("invalid_selection", f"{what} must be a non-empty string")
    return value


def validate_selection(selection: dict) -> None:
    unknown = sorted(set(selection) - set(_SELECTION_KEYS))
    if unknown:
        raise SelectionError(
            "invalid_selection", f"unknown top-level key(s): {', '.join(unknown)}"
        )
    if "trial_note" in selection and not isinstance(selection["trial_note"], str):
        raise SelectionError("invalid_selection", "trial_note must be a string")
    _non_empty(selection.get("selection_id"), "selection_id")
    date = selection.get("date", DEFAULT_DATE)
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise SelectionError("invalid_selection", f"date {date!r} must be YYYY-MM-DD")
    roles = selection.get("roles")
    if not isinstance(roles, dict):
        raise SelectionError("invalid_selection", "selection needs a 'roles' object")
    unknown = sorted(set(roles) - set(ROLE_NAMES))
    if unknown:
        raise SelectionError("invalid_selection", f"unknown role(s): {', '.join(unknown)}")
    for role in ROLE_NAMES:
        entry = roles.get(role)
        if not isinstance(entry, dict):
            raise SelectionError("invalid_selection", f"selection has no roles.{role} object")
        unknown = sorted(
            set(entry)
            - set(_ROLE_KEYS)
            - ({"dimension"} if role == "embedding" else set())
        )
        if unknown:
            raise SelectionError(
                "invalid_selection",
                f"roles.{role} has unknown key(s): {', '.join(unknown)}",
            )
        for key in _ROLE_KEYS:
            _non_empty(entry.get(key), f"roles.{role}.{key}")
        if not entry["source"].startswith("http"):
            raise SelectionError(
                "invalid_selection", f"roles.{role}.source must be a source URL"
            )
        if role == "embedding":
            dimension = entry.get("dimension")
            if (
                isinstance(dimension, bool)
                or not isinstance(dimension, int)
                or dimension <= 0
            ):
                raise SelectionError(
                    "invalid_selection",
                    "roles.embedding.dimension must be a positive integer",
                )
    if (
        roles["checker"]["family"].strip().casefold()
        == roles["generator"]["family"].strip().casefold()
    ):
        raise SelectionError(
            "invalid_selection",
            "roles.checker.family must differ from roles.generator.family",
        )


def _flatten(data: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, Mapping):
            flat.update(_flatten(value, f"{path}."))
        else:
            flat[path] = value
    return flat


def diff_knobs(base: Mapping[str, Any], candidate: Mapping[str, Any]) -> list[str]:
    """Return the dotted paths whose values differ between two trial arms."""
    flat_base = _flatten(base)
    flat_candidate = _flatten(candidate)
    return sorted(
        key
        for key in set(flat_base) | set(flat_candidate)
        if flat_base.get(key) != flat_candidate.get(key)
    )


def validate_trial(trial: dict) -> None:
    if not isinstance(trial, dict):
        raise SelectionError("invalid_selection", "every trial must be an object")
    role = trial.get("role")
    if role not in ROLE_NAMES:
        raise SelectionError(
            "invalid_selection", f"trial role {role!r} is not one of {ROLE_NAMES}"
        )
    for name in ("base", "candidate"):
        config = trial.get(name)
        if not isinstance(config, dict) or not config:
            raise SelectionError(
                "invalid_selection", f"trial {role}: {name} must be a non-empty object"
            )
        for key in ("provider", "model"):
            _non_empty(config.get(key), f"trial {role}: {name}.{key}")
    differences = diff_knobs(trial["base"], trial["candidate"])
    if len(differences) != 1:
        raise SelectionError(
            "one_knob",
            f"trial {role}: base and candidate differ in {len(differences)} fields "
            f"({', '.join(differences) or 'none'}); exactly one knob may change",
        )
    knob = differences[0]
    wired = _WIRED_KNOBS[role]
    if knob not in wired:
        raise SelectionError(
            "unwired_knob",
            f"trial {role}: knob {knob!r} is not wired by the probe; "
            f"allowed knobs: {', '.join(sorted(wired))}",
        )
    queries = trial.get("queries")
    if not isinstance(queries, list) or any(
        not isinstance(query, str) or not query.strip() for query in queries
    ):
        raise SelectionError(
            "invalid_selection", f"trial {role}: queries must be a list of strings"
        )
    stripped = [query.strip() for query in queries]
    if len(set(stripped)) != len(stripped):
        raise SelectionError(
            "duplicate_queries",
            f"trial {role}: queries must be unique; the p50 of a repeated query is "
            f"meaningless",
        )


class _ProbeVerdict(BaseModel):
    verdict: str


def probe_candidate(
    role: str,
    config: Mapping[str, Any],
    queries: list[str],
    environ: Mapping[str, str] | None = None,
    search_index: FixtureSearchIndex | None = None,
    models_path: str | Path = DEFAULT_MODELS_PATH,
) -> list[dict]:
    """Run one arm; setup errors propagate, a per-query failure becomes an error row."""
    env = environ if environ is not None else os.environ
    role_config = RoleConfig(
        provider=str(config["provider"]),
        model=str(config["model"]),
        family=str(config.get("family", "")),
        price_ref=str(config.get("price_ref", "bakeoff")),
        selection_id=str(config.get("selection_id", "bakeoff")),
    )
    embedding_params: EmbeddingConfig | None = None
    if role == "embedding":
        embedding_params = load_models_config(models_path)
    adapter = registry.build(
        role, role_config, env, path=models_path, embedding_params=embedding_params
    )
    index = search_index
    if role == "reranker" and index is None:
        index = FixtureSearchIndex.from_work()
    rows: list[dict] = []
    for position, query in enumerate(queries):
        started = time.perf_counter()
        try:
            if role == "generator":
                adapter.generate_stream(
                    GenerateRequest(
                        messages=[Message(role="user", content=query)],
                        max_tokens=64,
                    )
                )
            elif role == "checker":
                prompt = f'Return JSON exactly as {{"verdict": "ok"}}. Text: {query}'
                parsed = call_structured(adapter, _ProbeVerdict, prompt, stage="bakeoff")
                if isinstance(parsed, ParseFailure):
                    raise RuntimeError(f"parse failure: {parsed.reason}")
            elif role == "embedding":
                adapter.embed([query])
            else:
                documents = [hit.text for hit in index.search(query, k=10)]
                adapter.rerank(
                    RerankRequest(
                        query=query,
                        documents=documents,
                        top_n=int(config.get("top_n", 5)),
                    )
                )
        except Exception as exc:
            rows.append(
                {
                    "query_index": position,
                    "query": query,
                    "error": str(exc) or type(exc).__name__,
                }
            )
        else:
            rows.append(
                {
                    "query_index": position,
                    "query": query,
                    "latency_ms": (time.perf_counter() - started) * 1000,
                }
            )
    return rows


def _arm_p50(results: list[dict], arm: str) -> tuple[float | None, list[str]]:
    """Return the warm p50 and the problems for one arm (first query is cold start)."""
    problems: list[str] = []
    errors = [result for result in results if "error" in result]
    if errors:
        problems.append(f"{arm}: {len(errors)} of {len(results)} queries failed")
    latencies = [
        result["latency_ms"]
        for result in results[1:]
        if isinstance(result.get("latency_ms"), (int, float))
    ]
    if not errors and len(latencies) < MIN_QUERIES - 1:
        problems.append(
            f"{arm}: only {len(latencies)} warm queries produced a latency"
        )
    p50 = round(statistics.median(latencies), 1) if latencies else None
    return p50, problems


def run_trial(
    trial: dict,
    probe: Probe | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict:
    """Probe both arms over the same query list and record one p50 per arm."""
    role = trial["role"]
    base = trial["base"]
    candidate = trial["candidate"]
    queries = list(trial.get("queries") or [])
    row = {
        "role": role,
        "base": base,
        "candidate": candidate,
        "knob": diff_knobs(base, candidate),
        "queries": len(queries),
        "base_p50_ms": None,
        "candidate_p50_ms": None,
        "status": "incomplete",
        "reason": None,
        "base_rows": [],
        "candidate_rows": [],
    }
    if len(queries) < MIN_QUERIES:
        row["reason"] = (
            f"needs at least {MIN_QUERIES} sequential Dev queries per arm, "
            f"got {len(queries)}"
        )
        return row
    if probe is None:
        search_index = (
            FixtureSearchIndex.from_work() if role == "reranker" else None
        )

        def runner(role_, config_, queries_, *, environ=None):
            return probe_candidate(
                role_,
                config_,
                queries_,
                environ=environ,
                search_index=search_index,
            )
    else:
        runner = probe
    base_results = runner(role, base, queries, environ=environ)
    candidate_results = runner(role, candidate, queries, environ=environ)
    row["base_rows"] = base_results
    row["candidate_rows"] = candidate_results
    problems: list[str] = []
    for arm, results in (("base", base_results), ("candidate", candidate_results)):
        if len(results) != len(queries):
            problems.append(
                f"{arm}: returned {len(results)} rows for {len(queries)} queries"
            )
        p50, arm_problems = _arm_p50(results, arm)
        row[f"{arm}_p50_ms"] = p50
        problems.extend(arm_problems)
    if problems:
        row["reason"] = "; ".join(problems) + "; rerun before pinning"
        return row
    row["status"] = "complete"
    return row


def not_run_row(trial: dict) -> dict:
    return {
        "role": trial["role"],
        "base": trial["base"],
        "candidate": trial["candidate"],
        "knob": diff_knobs(trial["base"], trial["candidate"]),
        "queries": len(trial.get("queries") or []),
        "base_p50_ms": None,
        "candidate_p50_ms": None,
        "status": "not run",
        "reason": "selection config has trial specs; rerun with --trial",
        "base_rows": [],
        "candidate_rows": [],
    }


def report_complete(report: dict) -> bool:
    selection_id = report.get("selection_id")
    if not isinstance(selection_id, str) or not selection_id.strip():
        return False
    models = report.get("models_yaml") or {}
    content = models.get("content")
    digest = models.get("sha256")
    if not isinstance(content, str) or not content:
        return False
    if not isinstance(digest, str) or not digest:
        return False
    if hashlib.sha256(content.encode("utf-8")).hexdigest() != digest:
        return False
    roles = report.get("roles") or {}
    for role in ROLE_NAMES:
        entry = roles.get(role) or {}
        if not all(entry.get(key) for key in ("model", "family", "source", "reason")):
            return False
        if role == "embedding":
            dimension = entry.get("dimension")
            if isinstance(dimension, bool) or not isinstance(dimension, int):
                return False
    trial_status = report.get("trial_status")
    trials = report.get("trials")
    if not isinstance(trials, list):
        return False
    if trial_status == "no Dev trial run":
        return not trials
    if trial_status != "complete":
        return False
    if not trials:
        return False
    for trial in trials:
        if not isinstance(trial, dict) or trial.get("status") != "complete":
            return False
        if trial.get("role") not in ROLE_NAMES:
            return False
        for arm in ("base", "candidate"):
            config = trial.get(arm)
            if not isinstance(config, dict):
                return False
            if not config.get("provider") or not config.get("model"):
                return False
        for key in ("base_p50_ms", "candidate_p50_ms"):
            value = trial.get(key)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                return False
    return True


def build_report(
    selection: dict,
    trials: list[dict],
    models_text: str,
    models_path: str | Path,
    generated_at: str | None = None,
) -> dict:
    roles = {
        role: {**selection["roles"][role], "dimension": selection["roles"][role].get("dimension")}
        for role in ROLE_NAMES
    }
    if not trials:
        trial_status = "no Dev trial run"
    elif all(trial["status"] == "complete" for trial in trials):
        trial_status = "complete"
    else:
        trial_status = "incomplete"
    try:
        displayed_path = Path(models_path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        displayed_path = str(models_path)
    report = {
        "selection_id": selection["selection_id"],
        "date": selection.get("date", DEFAULT_DATE),
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "roles": roles,
        "trials": trials,
        "trial_status": trial_status,
        "models_yaml": {
            "path": displayed_path,
            "sha256": hashlib.sha256(models_text.encode("utf-8")).hexdigest(),
            "content": models_text,
        },
    }
    if "trial_note" in selection:
        report["trial_note"] = selection["trial_note"]
    report["complete"] = report_complete(report)
    return report


def render_note(report: dict) -> str:
    roles = report["roles"]
    lines = [
        f"# Model selection — {report['date']}",
        "",
        (
            f"Selection id: `{report['selection_id']}`. Generated by `scripts/bakeoff.py` "
            f"at {report['generated_at']}. The tool verifies the `models.yaml` snapshot hash "
            f"and the trial rows it writes; it cannot verify query provenance, so trials must "
            f"be given Dev-split queries only."
        ),
        "",
        "## Role selections",
        "",
        "| Role | Provider | Model | Dimension | Source |",
        "| --- | --- | --- | --- | --- |",
    ]
    for role in ROLE_NAMES:
        entry = roles[role]
        dimension = entry.get("dimension") if role == "embedding" else "—"
        lines.append(
            f"| {role} | {entry['provider']} | `{entry['model']}` | {dimension} | "
            f"{entry['source']} |"
        )
    lines += ["", "### Reasons", ""]
    for role in ROLE_NAMES:
        entry = roles[role]
        family = f" (family `{entry['family']}`)" if entry.get("family") else ""
        lines.append(f"- **{role}** — `{entry['model']}`{family}: {entry['reason']}")
    lines += ["", "## Dev trial", ""]
    if report["trial_status"] == "no Dev trial run":
        lines.append(report.get("trial_note") or (
            "**No Dev trial run.** The owner decision of 2026-11-01 defers the one-knob "
            "trial until `JINA_API_KEY` exists; the trial code path and its tests are in "
            "place, and the selection must be re-pinned from the new note after that trial."
        ))
    else:
        lines += [
            "Each arm runs the same sequential query list; the first query of each arm is "
            "excluded from that arm's p50 as a cold start.",
            "",
            "| Role | Base | Candidate | Knob | Queries | Base p50 ms | Candidate p50 ms | Status |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for trial in report["trials"]:
            status = (
                trial["status"]
                if trial["status"] == "complete"
                else trial.get("reason") or trial["status"]
            )
            base_p50 = (
                trial["base_p50_ms"] if trial["base_p50_ms"] is not None else "—"
            )
            candidate_p50 = (
                trial["candidate_p50_ms"]
                if trial["candidate_p50_ms"] is not None
                else "—"
            )
            lines.append(
                f"| {trial['role']} | `{trial['base']['model']}` | "
                f"`{trial['candidate']['model']}` | {', '.join(trial['knob'])} | "
                f"{trial['queries']} | {base_p50} | {candidate_p50} | {status} |"
            )
    lines += [
        "",
        "## models.yaml snapshot",
        "",
        f"`{report['models_yaml']['path']}`, sha256 "
        f"`{report['models_yaml']['sha256']}`.",
        "",
        "```yaml",
        report["models_yaml"]["content"].rstrip("\n"),
        "```",
        "",
        (
            "Model names and prices were checked on the sources above; refresh them after "
            "2027-04 (addendum §B)."
        ),
        "",
    ]
    return "\n".join(lines)


def write_report(report: dict, out_dir: str | Path) -> tuple[Path, Path]:
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    stem = f"model-selection-{report['date']}"
    json_path = directory / f"{stem}.json"
    markdown_path = directory / f"{stem}.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    markdown_path.write_text(
        render_note(report) + "\n", encoding="utf-8", newline="\n"
    )
    return json_path, markdown_path


def _yaml_scalar(value: str) -> str:
    """Quote a scalar unless it is a simple token, so `` #`` cannot start a comment."""
    if re.fullmatch(r"[A-Za-z0-9._/+-]+", value):
        return value
    return json.dumps(value, ensure_ascii=False)


def _split_comment(value: str) -> tuple[str, str]:
    """Split a YAML scalar tail into its value and an inline comment.

    A ``#`` starts a comment only outside quotes and after whitespace, so a quoted value
    such as ``"weird # model"  # note`` keeps its comment when it is pinned again.
    """
    quote: str | None = None
    index = 0
    while index < len(value):
        char = value[index]
        if quote == '"':
            if char == "\\":
                index += 2
                continue
            if char == '"':
                quote = None
        elif quote == "'":
            if char == "'":
                if index + 1 < len(value) and value[index + 1] == "'":
                    index += 2
                    continue
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == "#" and (index == 0 or value[index - 1].isspace()):
            stripped = value[:index].rstrip()
            return stripped, value[len(stripped):]
        index += 1
    return value.rstrip(), ""


def pin_models_yaml(path: str | Path, roles: Mapping[str, Any], selection_id: str) -> None:
    target = Path(path)
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise SelectionError("io_error", f"cannot read {str(target)!r}: {exc}") from exc
    found = {role: {"model": False, "selection_id": False} for role in ROLE_NAMES}
    section: str | None = None
    for position, line in enumerate(lines):
        top = re.fullmatch(r"([A-Za-z_]+):\s*", line)
        if top:
            section = top.group(1)
            continue
        if section not in ROLE_NAMES:
            continue
        for key, value in (("model", roles[section]["model"]), ("selection_id", selection_id)):
            match = re.match(rf"(\s+){key}:\s*(.*)$", line)
            if not match:
                continue
            _, comment = _split_comment(match.group(2))
            lines[position] = (
                f"{match.group(1)}{key}: {_yaml_scalar(value)}{comment}"
            )
            found[section][key] = True
    missing = [
        f"{role}.{key}"
        for role, keys in found.items()
        for key, seen in keys.items()
        if not seen
    ]
    if missing:
        raise SelectionError(
            "invalid_models", f"{target}: missing line(s): {', '.join(missing)}"
        )
    temporary = target.with_name(f"{target.name}.tmp")
    try:
        temporary.write_text(
            "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
        )
        load_models_config(temporary)
        load_model_roles(temporary)
        os.replace(temporary, target)
    except (ConfigError, OSError) as exc:
        temporary.unlink(missing_ok=True)
        raise SelectionError("invalid_models", f"cannot pin {target}: {exc}") from exc


def _check_selection_id_date(selection_id: str, date: str) -> None:
    """Reject a selection id that embeds a date other than the report date."""
    match = re.search(r"model-selection-(\d{4}-\d{2}-\d{2})", selection_id)
    if match is None:
        match = re.search(r"(\d{4}-\d{2}-\d{2})$", selection_id)
    if match is not None and match.group(1) != date:
        raise SelectionError(
            "invalid_selection",
            f"selection_id {selection_id!r} embeds {match.group(1)}, which does not match "
            f"the report date {date}",
        )


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    probe: Probe | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--config", help="Selection JSON (defaults to the built-in 2026-11-01 picks)"
    )
    parser.add_argument(
        "--date", help=f"Report date YYYY-MM-DD (default {DEFAULT_DATE})"
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help=f"Report directory (default {DEFAULT_OUT_DIR.relative_to(ROOT)})",
    )
    parser.add_argument("--models-path", default=str(DEFAULT_MODELS_PATH))
    parser.add_argument(
        "--trial",
        action="store_true",
        help=(
            "Run every trial in the selection config (queries are expected to come from "
            "the Dev split; provenance is not checked)"
        ),
    )
    parser.add_argument(
        "--pin",
        action="store_true",
        help="Pin model + selection_id in models.yaml if the report is complete",
    )
    args = parser.parse_args(argv)
    try:
        selection = load_selection(args.config)
        validate_selection(selection)
        date = args.date or selection.get("date") or DEFAULT_DATE
        if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            raise SelectionError("invalid_selection", f"date {date!r} must be YYYY-MM-DD")
        _check_selection_id_date(selection["selection_id"], date)
        selection["date"] = date
        trials = selection.get("trials") or []
        if not isinstance(trials, list):
            raise SelectionError("invalid_selection", "trials must be a list")
        for trial in trials:
            validate_trial(trial)
        if args.trial:
            if not trials:
                raise SelectionError(
                    "no_trials", "--trial needs trials in the selection config"
                )
            rows = [run_trial(trial, probe=probe, environ=environ) for trial in trials]
        elif trials:
            rows = [not_run_row(trial) for trial in trials]
        else:
            rows = []
        models_text = Path(args.models_path).read_text(encoding="utf-8")
        report = build_report(selection, rows, models_text, args.models_path)
        json_path, markdown_path = write_report(report, args.out_dir)
        if args.pin:
            if not report["complete"]:
                raise SelectionError(
                    "incomplete",
                    f"refusing --pin: the report is incomplete "
                    f"(trial status: {report['trial_status']})",
                )
            pin_models_yaml(
                args.models_path, selection["roles"], selection["selection_id"]
            )
            pinned_text = Path(args.models_path).read_text(encoding="utf-8")
            if pinned_text != models_text:
                report = build_report(selection, rows, pinned_text, args.models_path)
                json_path, markdown_path = write_report(report, args.out_dir)
        print(
            json.dumps(
                {
                    "selection_id": report["selection_id"],
                    "date": report["date"],
                    "complete": report["complete"],
                    "trial_status": report["trial_status"],
                    "pinned": bool(args.pin),
                    "json": str(json_path),
                    "markdown": str(markdown_path),
                },
                ensure_ascii=False,
            )
        )
        return 0
    except SelectionError as exc:
        print(f"bakeoff: {exc.code}: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"bakeoff: io_error: {exc}", file=sys.stderr)
        return 2
    except (ConfigError, ValueError) as exc:
        print(f"bakeoff: invalid_config: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
