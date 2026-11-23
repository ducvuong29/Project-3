#!/usr/bin/env python3
"""Tune the small-talk router threshold on Dev only (rag/small_talk.py).

    bash scripts/local_eval.sh uv run --locked --project api python eval/tools/small_talk_threshold.py

Embeds every Dev question, the router exemplars and the self-written held-out cases
(``eval/fixtures/small_talk_cases.json``) with the pinned embedding model, for two
embedding treatments (the router's symmetric instruction prefix and no prefix). For
each treatment the threshold is the highest Dev nearest-exemplar similarity plus
``--margin`` (rounded up to 0.01), so no Dev question is routed even without the
lexical pre-filter. The artifact records Dev by id only (FR-30), never question text.
The Test split is never read. Network: one embedding provider; key read from the
process environment only, never printed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "api"))

from adapters import registry  # noqa: E402
from config.models import load_models_config  # noqa: E402
from rag.small_talk import EMBED_PREFIX, INTENTS, is_candidate, load_data  # noqa: E402

DEV = REPO / "work" / "questions" / "eval_v2" / "dev.json"
CASES = REPO / "eval" / "fixtures" / "small_talk_cases.json"
RUNS = REPO / "eval" / "runs"
BATCH = 32


def lf_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def unit(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def embed_all(embedder: Any, texts: list[str], attempts: int = 4) -> list[list[float]]:
    out: list[list[float]] = []
    for start in range(0, len(texts), BATCH):
        batch = texts[start:start + BATCH]
        for attempt in range(attempts):
            try:
                vectors = embedder.embed(batch)
                break
            except Exception as exc:  # transient provider errors: retry with backoff
                if attempt == attempts - 1:
                    raise
                print(f"embed retry {attempt + 1}: {type(exc).__name__}", file=sys.stderr)
                time.sleep(2 ** attempt)
        out.extend(unit(v) for v in vectors)
    return out


def nearest(query: list[float], exemplars: list[tuple[str, list[float]]]) -> tuple[str, float]:
    best = ("", -1.0)
    for intent, vector in exemplars:
        score = sum(a * b for a, b in zip(query, vector, strict=True))
        if score > best[1]:
            best = (intent, score)
    return best


def evaluate(embedder: Any, prefix: str, dev: list[dict[str, Any]], cases: dict[str, Any],
             margin: float, fixed: float | None = None) -> dict[str, Any]:
    data = load_data()
    labelled = [(intent, text) for intent in INTENTS for text in data.exemplars[intent]]
    exemplar_vecs = embed_all(embedder, [prefix + text for _, text in labelled])
    exemplars = [(intent, vec) for (intent, _), vec in zip(labelled, exemplar_vecs, strict=True)]

    dev_vecs = embed_all(embedder, [prefix + item["question"] for item in dev])
    dev_scores = []
    for item, vec in zip(dev, dev_vecs, strict=True):
        intent, score = nearest(vec, exemplars)
        dev_scores.append({"id": item["id"], "intent": intent, "score": round(score, 4),
                           "candidate": is_candidate(item["question"])})
    dev_scores.sort(key=lambda row: -row["score"])
    max_dev = dev_scores[0]["score"]
    max_dev_candidate = max((r["score"] for r in dev_scores if r["candidate"]), default=None)
    dev_floor = math.ceil((max_dev + margin) * 100) / 100
    threshold = dev_floor if fixed is None else fixed

    def score_cases(texts: list[str]) -> list[tuple[str, float]]:
        return [nearest(vec, exemplars) for vec in embed_all(embedder, [prefix + t for t in texts])]

    st = cases["small_talk"]
    st_scored = score_cases([c["text"] for c in st])
    st_rows = []
    for case, (intent, score) in zip(st, st_scored, strict=True):
        candidate = is_candidate(case["text"])
        routed = candidate and score >= threshold
        st_rows.append({"text": case["text"], "expected": case["intent"], "nearest": intent,
                        "score": round(score, 4), "candidate": candidate, "routed": routed,
                        "intent_ok": routed and intent == case["intent"]})
    legal = cases["legal"]
    legal_scored = score_cases(legal)
    legal_rows = []
    for text, (intent, score) in zip(legal, legal_scored, strict=True):
        candidate = is_candidate(text)
        legal_rows.append({"text": text, "nearest": intent, "score": round(score, 4),
                           "candidate": candidate, "routed": candidate and score >= threshold,
                           "routed_without_prefilter": score >= threshold})

    per_intent_max = {}
    for row in dev_scores:
        per_intent_max[row["intent"]] = max(per_intent_max.get(row["intent"], -1.0), row["score"])
    return {
        "prefix": prefix,
        "dev": {
            "n": len(dev_scores),
            "max_score": max_dev,
            "max_score_prefilter_candidates": max_dev_candidate,
            "prefilter_candidates": sum(1 for r in dev_scores if r["candidate"]),
            "max_score_by_nearest_intent": {k: round(v, 4) for k, v in sorted(per_intent_max.items())},
            "top10": dev_scores[:10],
            "routed_at_threshold": sum(1 for r in dev_scores if r["candidate"] and r["score"] >= threshold),
            "above_threshold_without_prefilter": sum(1 for r in dev_scores if r["score"] >= threshold),
        },
        "dev_floor": dev_floor,
        "threshold": threshold,
        "small_talk": {
            "n": len(st_rows),
            "routed": sum(r["routed"] for r in st_rows),
            "intent_correct": sum(r["intent_ok"] for r in st_rows),
            "recall": round(sum(r["routed"] for r in st_rows) / len(st_rows), 4),
            "rows": st_rows,
        },
        "legal_hard_negatives": {
            "n": len(legal_rows),
            "routed": sum(r["routed"] for r in legal_rows),
            "routed_without_prefilter": sum(r["routed_without_prefilter"] for r in legal_rows),
            "rows": legal_rows,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--margin", type=float, default=0.03)
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--cases", type=Path, default=CASES, help="held-out cases JSON")
    parser.add_argument("--tag", default="", help="suffix for the artifact name, e.g. help-pattern")
    parser.add_argument("--threshold", type=float, default=None,
                        help="score the instruct variant at this threshold instead of the Dev floor")
    args = parser.parse_args(argv)

    dev = json.loads(DEV.read_text(encoding="utf-8"))
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    import os
    embedder = registry.resolve("embedding", os.environ)
    model = load_models_config().model
    variants = {"instruct": evaluate(embedder, EMBED_PREFIX, dev, cases, args.margin, args.threshold),
                "no_prefix": evaluate(embedder, "", dev, cases, args.margin)}
    artifact = {
        "tool": "eval/tools/small_talk_threshold.py",
        "date": args.date,
        "split": "dev",
        "dev_sha256_lf": lf_sha256(DEV),
        "cases": args.cases.resolve().relative_to(REPO).as_posix(),
        "cases_sha256_lf": lf_sha256(args.cases),
        "embedding_model": model,
        "margin": args.margin,
        "rule": "threshold = ceil((max Dev nearest-exemplar cosine + margin) * 100) / 100; a question is routed iff it passes the lexical pre-filter and its nearest-exemplar cosine >= threshold",
        "variants": variants,
    }
    suffix = f"-{args.tag}" if args.tag else ""
    out = RUNS / f"small-talk-threshold-{args.date}{suffix}.json"
    out.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, v in variants.items():
        print(f"{name}: threshold={v['threshold']} dev_max={v['dev']['max_score']} "
              f"dev_routed={v['dev']['routed_at_threshold']} "
              f"small_talk_recall={v['small_talk']['routed']}/{v['small_talk']['n']} "
              f"intent_ok={v['small_talk']['intent_correct']} "
              f"legal_fp={v['legal_hard_negatives']['routed']}/{v['legal_hard_negatives']['n']} "
              f"(no prefilter {v['legal_hard_negatives']['routed_without_prefilter']})")
    print(f"wrote {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
