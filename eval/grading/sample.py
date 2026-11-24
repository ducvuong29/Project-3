"""Story 4.5: draw the seeded, Answer-Status-stratified blind grading sample from one run.

    python eval/grading/sample.py draw <run_id> --seed N [--n 400] [--calibration-n 100] [--verdicts F] [--sample-id ID]

Writes ``eval/grading/samples/<sample_id>/``: ``blind.csv`` (all sampled Claims, for the AI judge),
``calibration.csv`` (the subset the owner grades), ``key.csv`` (joined only by agreement/metrics),
``excluded.json`` and ``manifest.json``. Blind files hold no rung, runtime verdict or status.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import unicodedata
from pathlib import Path
from typing import Any

_EVAL = Path(__file__).resolve().parents[1]
for _p in (_EVAL, _EVAL / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from metrics.load import RUNS_DIR, MetricsError, RunData, exclusion_lists, load_run_data  # noqa: E402

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"
BLIND_COLUMNS = ("sample_id", "claim_id", "question_id", "part_id", "claim_text", "citation_chunk_ids",
                 "cited_article_text", "grader_id", "claim_label", "citation_label", "note")
KEY_COLUMNS = ("sample_id", "claim_id", "question_id", "rung", "runtime_verdict",
               "run_id", "record_claim_id", "answer_status")
STRATA = ("fully", "partial")
MIN_CALIBRATION = 50
ARTICLE_SEPARATOR = "\n\n----- Điều tiếp theo được trích -----\n\n"


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def list_hash(ids: list[str]) -> str:
    """SHA-256 of the ``\\n``-joined, sorted claim ids."""
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def allocate(sizes: dict[str, int], total: int) -> dict[str, int]:
    """Proportional allocation of ``total`` over strata (largest remainder, ties by stratum name)."""
    pool = sum(sizes.values())
    if total >= pool:
        return dict(sizes)
    raw = {s: total * n / pool for s, n in sizes.items()}
    out = {s: int(v) for s, v in raw.items()}
    for s in sorted(sizes, key=lambda s: (-(raw[s] - out[s]), s))[: total - sum(out.values())]:
        out[s] += 1
    return out


def displayed_claims(data: RunData, verdicts: dict[tuple[str, str], str]) -> tuple[list[dict], dict[str, Any]]:
    """Displayed Claims of answered (fully/partial) items, plus the excluded/refused item lists."""
    lists = exclusion_lists(data.items)
    parse_ids = {q for ids in lists["parse_failures"].values() for q in ids}
    refused, claims = [], []
    for item in data.items:
        if item.question_id in parse_ids or item.errored or item.answer_status is None:
            continue
        if item.answer_status == "refused":
            refused.append(item.question_id)
            continue
        for claim in item.record.get("claims") or []:
            claims.append({"claim_id": f"{item.question_id}:{claim['claim_id']}",
                           "record_claim_id": claim["claim_id"], "question_id": item.question_id,
                           "part_id": claim.get("part_id") or "", "text": _nfc(claim["text"]),
                           "citations": claim.get("citations") or [], "status": item.answer_status,
                           "verdict": verdicts.get((item.question_id, claim["claim_id"]), "")})
    excluded = {"parse_failures": lists["parse_failures"], "errors": lists["errors"]}
    return claims, {"excluded": excluded, "refused": sorted(refused)}


def load_verdicts(path: Path | None) -> dict[tuple[str, str], str]:
    """``(question_id, claim_id) -> verdict`` from a shadow-verdicts export; empty when absent."""
    if path is None or not Path(path).is_file():
        return {}
    items = json.loads(Path(path).read_text(encoding="utf-8"))["items"]
    return {(i["question_id"], v["claim_id"]): v["verdict"]
            for i in items for v in i.get("shadow_verdicts") or []}


def draw_ids(claims: list[dict], seed: int, n: int, calibration_n: int) -> tuple[list[dict], list[dict]]:
    """The seeded sample and its calibration subset, both stratified by Answer Status."""
    rng = random.Random(seed)
    by_status: dict[str, list[dict]] = {s: [] for s in STRATA}
    for claim in sorted(claims, key=lambda c: c["claim_id"]):
        by_status[claim["status"]].append(claim)
    take = allocate({s: len(v) for s, v in by_status.items()}, n)
    sample: list[dict] = []
    for status in STRATA:
        sample += rng.sample(by_status[status], take[status])
    sample.sort(key=lambda c: c["claim_id"])
    cal_by: dict[str, list[dict]] = {s: [c for c in sample if c["status"] == s] for s in STRATA}
    cal_take = allocate({s: len(v) for s, v in cal_by.items()}, min(calibration_n, len(sample)))
    calibration: list[dict] = []
    for status in STRATA:
        calibration += rng.sample(cal_by[status], cal_take[status])
    return sample, calibration


def article_lookup(index: Any) -> dict[tuple[str, str], str]:
    from rag.text import norm_article_id, norm_law_id
    return {(norm_law_id(c["law_id"]), norm_article_id(c["article_id"])): c["text"] for c in index.chunks}


def article_text(claim: dict, articles: dict[tuple[str, str], str]) -> str:
    """Full source Article text (NFC) of every distinct cited Article, with labelled separators."""
    from rag.text import norm_article_id, norm_law_id
    parts, seen = [], set()
    for cite in claim["citations"]:
        key = (norm_law_id(cite["law_id"]), norm_article_id(cite["article_id"]))
        if key in seen:
            continue
        seen.add(key)
        if key not in articles:
            raise MetricsError("article_unresolvable", f"claim_id={claim['claim_id']}: {key[0]} Điều {key[1]}")
        parts.append(f"[{key[0]} - Điều {key[1]}]\n{_nfc(articles[key])}")
    if not parts:
        raise MetricsError("article_unresolvable", f"claim_id={claim['claim_id']}: no citation")
    return ARTICLE_SEPARATOR.join(parts)


def _write_csv(path: Path, header: tuple[str, ...], rows: list[dict], encoding: str = "utf-8") -> None:
    with path.open("w", encoding=encoding, newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def draw(run_id: str, seed: int, n: int = 400, calibration_n: int = 100, verdicts: Path | None = None,
         sample_id: str | None = None, *, runs_dir: Path = RUNS_DIR, out_root: Path = SAMPLES_DIR, index: Any = None) -> Path:
    """Draw and write one sample; returns its directory."""
    if calibration_n < MIN_CALIBRATION:
        raise MetricsError("calibration_too_small", f"--calibration-n {calibration_n} < {MIN_CALIBRATION}")
    data = load_run_data(run_id, runs_dir=runs_dir)
    if verdicts is not None and not Path(verdicts).is_file():
        raise MetricsError("verdicts_not_found", str(verdicts))
    if verdicts is None:
        default = Path(runs_dir) / f"{run_id}.shadow-verdicts.json"
        verdicts = default if default.is_file() else None
    claims, info = displayed_claims(data, load_verdicts(verdicts))
    sample, calibration = draw_ids(claims, seed, n, calibration_n)
    if index is None:
        from fixture_index import FixtureSearchIndex
        index = FixtureSearchIndex.from_work()
    articles = article_lookup(index)
    texts = {c["claim_id"]: article_text(c, articles) for c in sample}

    order = [c["claim_id"] for c in sample]
    random.Random(seed).shuffle(order)
    blind_id = {claim_id: f"S{k:04d}" for k, claim_id in enumerate(order, 1)}
    by_id = {c["claim_id"]: c for c in sample}

    def blind_row(claim: dict) -> dict:
        chunks = ";".join(cite.get("chunk_id") or "" for cite in claim["citations"])
        return {"sample_id": blind_id[claim["claim_id"]], "claim_id": claim["claim_id"],
                "question_id": claim["question_id"], "part_id": claim["part_id"], "claim_text": claim["text"],
                "citation_chunk_ids": chunks, "cited_article_text": texts[claim["claim_id"]],
                "grader_id": "", "claim_label": "", "citation_label": "", "note": ""}

    sample_id = sample_id or f"{data.arm}-seed{seed}"
    out = Path(out_root) / sample_id
    if (out / "manifest.json").exists():
        raise MetricsError("sample_exists", str(out))
    out.mkdir(parents=True, exist_ok=True)
    blind = [blind_row(by_id[c]) for c in sorted(order, key=blind_id.get)]
    cal_ids = {c["claim_id"] for c in calibration}
    _write_csv(out / "blind.csv", BLIND_COLUMNS, blind, "utf-8-sig")
    _write_csv(out / "calibration.csv", BLIND_COLUMNS, [r for r in blind if r["claim_id"] in cal_ids], "utf-8-sig")
    key = [{"sample_id": sample_id, "claim_id": c["claim_id"], "question_id": c["question_id"],
            "rung": data.arm, "runtime_verdict": c["verdict"], "run_id": run_id,
            "record_claim_id": c["record_claim_id"], "answer_status": c["status"]}
           for c in sample]
    _write_csv(out / "key.csv", KEY_COLUMNS, key)
    (out / "excluded.json").write_text(
        json.dumps(info["excluded"], ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    strata = {s: {"displayed": sum(c["status"] == s for c in claims),
                  "sampled": sum(c["status"] == s for c in sample),
                  "calibration": sum(c["status"] == s for c in calibration)} for s in STRATA}
    manifest = {"sample_id": sample_id, "run_id": run_id, "rung": data.arm, "seed": seed,
                "n_requested": n, "n": len(sample), "calibration_n": len(calibration),
                "displayed_claims": len(claims),
                "sample_sha256": list_hash([c["claim_id"] for c in sample]),
                "calibration_sha256": list_hash(sorted(cal_ids)),
                "strata": strata,
                "refused_items": {"count": len(info["refused"]), "claims": 0, "question_ids": info["refused"]},
                "blind_sha256": _sha(out / "blind.csv")}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sample")
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("draw")
    d.add_argument("run_id")
    d.add_argument("--seed", type=int, required=True)
    d.add_argument("--n", type=int, default=400)
    d.add_argument("--calibration-n", type=int, default=100)
    d.add_argument("--verdicts", type=Path)
    d.add_argument("--sample-id", help="sample folder name (default: <arm>-seed<seed>)")
    args = parser.parse_args(argv)
    try:
        out = draw(args.run_id, args.seed, args.n, args.calibration_n, args.verdicts, args.sample_id)
    except MetricsError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    print(f"{out}\nn={manifest['n']} calibration_n={manifest['calibration_n']} "
          f"sample_sha256={manifest['sample_sha256']} calibration_sha256={manifest['calibration_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
