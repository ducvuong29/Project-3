"""Retrieval metrics (Recall@k, MRR@k, nDCG@k, HitRate@k) + paired significance tests.

Promoted copy of ``work/tools/eval_retrieval.py`` (Story 3.1). It imports the canonical
normalizers from ``rag.text`` instead of ``work.tools.textutil`` so ``eval/tests`` runs under
the API environment. ``retrieval_metrics(run, gold, k=5)`` is the primary article-mode entry
point; its results equal ``evaluate(run, gold, k, "article")`` on the same inputs.

Normalizer divergence (pinned by the parity test): ``rag.text.norm_article_id`` strips a
trailing clause reference (``"5 khoản 2"`` -> ``"5"``), while the frozen
``work/tools/textutil.py`` keeps it. Article ids used for parity and trials are bare Articles
or letter ids (``"623"``, ``"15a"``), where both implementations agree.

Three kinds of gold data ("qrels"):
  * text mode   : queries.jsonl from load_zalo_vire.py -> {"qid", "positives": [doc_id, ...]}
  * article mode: questions from map_labels.py/split.py -> {"id", "evidence": [{law_id, article_id, ...}]}
                  The gold unit is (law_id, article_id), the primary scoring of FR-12 and
                  addendum E2. A debug chunk covers every Article in its "article_ids".
                  Gold evidence of a Question-Part (`parts[].evidence`) is included too.
  * pdf mode    : the same questions, scored by file plus page overlap. This is only a
                  DIAGNOSTIC and is never reported as Recall@k, because one page often
                  holds several Articles.
Auto mode selects text when the qrels have "positives" and article when the run chunks carry
"article_ids"/"article_id"; otherwise it keeps the historical pdf mode. Use --mode to force one.

Run file (JSONL, one line per query, ranked best first):
  text   : {"qid": "q1", "ranked": ["doc_a", "doc_b", ...]}
  article: {"qid": "q1", "ranked": [{"law_id": "91/2015/QH13", "article_ids": ["623"],
                                     "stage": "rerank"}, ...]}
  pdf    : {"qid": "q1", "ranked": [{"file": "luat.pdf", "page": 4}, ...]}
           (a chunk may also give "start_page"/"end_page" if it spans pages)
A TREC run file ("qid Q0 doc_id rank score tag", text mode only) is also accepted.

Stages (AD-15, addendum E2). Rank is 1-based inside one retrieval stage, so a run file that
carries several stages must be filtered: pass --stage. Without it, chunks spanning more than
one stage are an input error instead of being merged. One run file per stage is the normal
case and needs no flag.

Relevance:
  * text   : a retrieved doc is relevant if its id is in positives.
  * article: a retrieved chunk is relevant when its law_id matches and the gold Article is in
             its article_ids (or equals its article_id). Gold units are distinct pairs.
  * pdf    : a retrieved chunk is relevant to an evidence item if it is from the same file and
             its page range overlaps the evidence page range.
  Each gold unit (positive doc / article / evidence item) is credited at most once, at the
  first rank that covers it, so duplicate chunks of the same article do not inflate the scores.

Metrics per query (binary gains), averaged over all gold queries (missing run -> 0):
  HitRate@k = 1 if any gold unit is covered in the top k
  Recall@k  = (# gold units covered in top k) / (# gold units)
  MRR@k     = 1 / rank of the first relevant result in the top k (0 if none)
  nDCG@k    = DCG / IDCG, DCG = sum_{rank r, new unit covered} 1/log2(r+1),
              IDCG = sum_{r=1..min(k, #units)} 1/log2(r+1)
              In article mode this is a *chunk-level* nDCG: one chunk that covers several
              gold Articles earns one gain, while IDCG assumes one Article per rank. A
              perfect single chunk therefore has nDCG < 1; use Recall@k/MRR for FR-12 and
              do not compare this nDCG across different chunk granularities.

Examples (run from the repository root):
    python eval/tools/eval_retrieval.py --qrels work/questions/eval_v2/dev.json --split dev \\
        --run eval/runs/bm25.jsonl --k 1 5 10
    python eval/tools/eval_retrieval.py --qrels work/questions/eval_v2/master.json \\
        --run eval/runs/bm25.jsonl --run-b eval/runs/dense.jsonl --k 5 --bootstrap 10000
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path

# The CLI is documented from the repository root; make ``rag`` importable there too.
_API_ROOT = Path(__file__).resolve().parents[2] / "api"
if str(_API_ROOT) not in sys.path:
    sys.path.insert(0, str(_API_ROOT))

from rag.text import norm_article_id, norm_law_id

METRICS = ("hit", "recall", "mrr", "ndcg")
MODE_LABELS = {"text": "text", "article": "article", "pdf": "pdf (diagnostic)"}


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def read_json_or_jsonl(path: str | Path) -> list[dict]:
    """Read a .jsonl file (one object per line) or a .json file (list, or dict with a list)."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, dict):
        for key in ("data", "items", "questions"):
            if isinstance(data.get(key), list):
                return data[key]
        raise ValueError(f"{path}: JSON object has no list under data/items/questions")
    if not isinstance(data, list):
        raise ValueError(
            f"{path}: top-level JSON must be a list or an object with a list under "
            f"data/items/questions, not {type(data).__name__}"
        )
    return data


def load_qrels(path: str | Path, split: str | None = None,
               mode: str = "auto") -> tuple[dict[str, list], str]:
    """Return ({qid: gold units}, mode). Unanswerable questions (no evidence) are skipped.

    `mode` is 'auto' (text for positives, pdf for evidence: the historical behaviour), 'pdf',
    'article' or 'text'. In article mode the gold unit is the distinct (law_id, article_id)
    pair; an evidence entry missing either id raises ValueError naming the item.
    """
    gold, detected = {}, None
    for item in read_json_or_jsonl(path):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: every qrels item must be an object")
        if "evidence" in item and item.get("id") in (None, ""):
            raise ValueError(f"{path}: an evidence item has no id")
        if "evidence" in item:
            detected = detected or ("article" if mode == "article" else "pdf")
        elif "positives" in item:
            detected = detected or "text"
        if split and item.get("split") != split:
            continue
        if "evidence" in item:
            if mode == "article":
                evidence = list(item.get("evidence") or [])
                for part in item.get("parts") or []:
                    if isinstance(part, dict):
                        evidence += list(part.get("evidence") or [])
                units, seen = [], set()
                for ev in evidence:
                    if not isinstance(ev, dict):
                        raise ValueError(f"{path}: item {item.get('id')} has a non-object evidence entry")
                    key = (norm_law_id(ev.get("law_id") or ""),
                           norm_article_id(ev.get("article_id") or ""))
                    if not key[0] or not key[1]:
                        raise ValueError(f"{path}: item {item.get('id')} has evidence without "
                                         f"law_id/article_id")
                    if key not in seen:
                        seen.add(key)
                        units.append({"law_id": key[0], "article_id": key[1]})
                if units:
                    gold[str(item["id"])] = units
            else:
                if item["evidence"]:
                    gold[str(item["id"])] = item["evidence"]
        elif "positives" in item:
            if item["positives"]:
                gold[str(item["qid"])] = [str(d) for d in item["positives"]]
    if detected is None:
        raise ValueError(f"{path}: items need 'positives' (text mode) or 'evidence' (pdf/article mode)")
    if mode != "auto" and mode != detected:
        raise ValueError(f"{path}: requested mode '{mode}' but the qrels are '{detected}'")
    return gold, detected


def load_run(path: str | Path) -> dict[str, list]:
    """Return {qid: ranked list}. Accepts JSONL ({'qid','ranked'}) or TREC format."""
    path = Path(path)
    if path.suffix in (".jsonl", ".json"):
        run: dict[str, list] = {}
        for item in read_json_or_jsonl(path):
            if not isinstance(item, dict):
                raise ValueError(f"{path}: every run line must be an object")
            raw_qid = item.get("qid", item.get("id"))
            if raw_qid in (None, ""):
                raise ValueError(f"{path}: every run line needs a qid/id")
            qid = str(raw_qid)
            if qid in run:
                raise ValueError(f"{path}: duplicate qid '{qid}'")
            ranked = item.get("ranked", item.get("docs", []))
            if not isinstance(ranked, list):
                raise ValueError(f"{path}: qid '{qid}' needs a list under ranked/docs")
            run[qid] = [r if isinstance(r, dict) else str(r) for r in ranked]
        return run
    # TREC: qid Q0 docid rank score tag
    rows: dict[str, list[tuple[int, str]]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 4:
            try:
                rank = int(parts[3])
            except ValueError as exc:
                raise ValueError(f"{path}: bad TREC rank in line {line!r}") from exc
            rows.setdefault(parts[0], []).append((rank, parts[2]))
    return {q: [d for _, d in sorted(v)] for q, v in rows.items()}


def chunk_article_ids(chunk: dict):
    """Article ids of a chunk, falling back when article_ids is null/empty."""
    return chunk.get("article_ids") or chunk.get("article_id")


def has_article_chunks(run: dict[str, list]) -> bool:
    """True when some run chunk carries a non-empty article id (article mode is primary)."""
    for ranked in run.values():
        for item in ranked:
            if not isinstance(item, dict):
                continue
            ids = chunk_article_ids(item)
            if isinstance(ids, (list, tuple)):
                if any(value not in (None, "") for value in ids):
                    return True
            elif ids not in (None, ""):
                return True
    return False


def run_stages(run: dict[str, list]) -> set[str]:
    """Stage names present in the run chunks."""
    return {str(item["stage"]) for ranked in run.values() for item in ranked
            if isinstance(item, dict) and item.get("stage") not in (None, "")}


def filter_run_stage(run: dict[str, list], stage: str | None) -> dict[str, list]:
    """Keep one stage without merging ranks from different stages (AD-15, addendum E2)."""
    stages = run_stages(run)
    dict_chunks = [item for ranked in run.values() for item in ranked if isinstance(item, dict)]
    if stage is None:
        if len(stages) > 1:
            raise ValueError(f"run chunks span stages {sorted(stages)}; pass --stage to select one")
        if stages and any(item.get("stage") in (None, "") for item in dict_chunks):
            raise ValueError("some run chunks have no stage while others do; pass --stage")
        return run
    if not stages:
        raise ValueError(f"run chunks carry no stage; cannot select --stage {stage!r}")
    if stage not in stages:
        raise ValueError(f"no chunks at stage {stage!r} (stages in run: {sorted(stages)})")
    if any(item.get("stage") in (None, "") for item in dict_chunks):
        raise ValueError("some run chunks have no stage while --stage is set")
    return {qid: [item for item in ranked
                  if isinstance(item, dict) and str(item.get("stage")) == stage]
            for qid, ranked in run.items()}


# --------------------------------------------------------------------------- #
# Relevance and metrics
# --------------------------------------------------------------------------- #
def chunk_pages(chunk: dict) -> tuple[int, int]:
    if "page" in chunk:
        return int(chunk["page"]), int(chunk["page"])
    return int(chunk["start_page"]), int(chunk.get("end_page", chunk["start_page"]))


def covers(retrieved, unit, mode: str) -> bool:
    """Does one retrieved item match one gold unit?"""
    if mode == "text":
        return retrieved == unit
    if mode == "article":
        if not isinstance(retrieved, dict):
            return False
        if norm_law_id(retrieved.get("law_id") or "") != unit["law_id"]:
            return False
        ids = chunk_article_ids(retrieved)
        if ids is None:
            return False
        if isinstance(ids, (str, int)):
            ids = [ids]
        return any(norm_article_id(a) == unit["article_id"] for a in ids if a is not None)
    if not isinstance(retrieved, dict) or retrieved.get("file") != unit["file"]:
        return False
    s, e = chunk_pages(retrieved)
    return s <= unit["end_page"] and unit["start_page"] <= e  # interval overlap


def query_metrics(ranked: list, gold: list, k: int, mode: str) -> dict[str, float]:
    """Compute all metrics for one query at cutoff k."""
    covered: set[int] = set()
    dcg, first_rel = 0.0, None
    for rank, item in enumerate(ranked[:k], start=1):
        hits = {j for j, unit in enumerate(gold) if covers(item, unit, mode)}
        if hits and first_rel is None:
            first_rel = rank
        new = hits - covered
        if new:
            dcg += 1.0 / math.log2(rank + 1)
            covered |= new
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, min(k, len(gold)) + 1))
    return {
        "hit": 1.0 if first_rel else 0.0,
        "recall": len(covered) / len(gold),
        "mrr": 1.0 / first_rel if first_rel else 0.0,
        "ndcg": dcg / idcg if idcg else 0.0,
    }


def evaluate(run: dict[str, list], gold: dict[str, list], k: int, mode: str) -> dict[str, dict[str, float]]:
    """Per-query metrics for every gold query (queries missing in the run get an empty ranking)."""
    return {qid: query_metrics(run.get(qid, []), units, k, mode) for qid, units in gold.items()}


def retrieval_metrics(run: dict[str, list], gold: dict[str, list],
                      k: int = 5) -> dict[str, dict[str, float]]:
    """Article-mode per-query metrics at ``k`` (default 5): the promoted primary scorer.

    A gold ``(law_id, article_id)`` pair counts when any top-k chunk of the run carries the
    same normalized ``law_id`` and lists that Article in ``article_ids`` (or ``article_id``).
    Equal to ``evaluate(run, gold, k, "article")`` on the same inputs.
    """
    return evaluate(run, gold, k, "article")


def mean_metrics(per_query: dict[str, dict[str, float]]) -> dict[str, float]:
    n = len(per_query)
    return {m: (sum(v[m] for v in per_query.values()) / n if n else 0.0) for m in METRICS}


# --------------------------------------------------------------------------- #
# Significance tests
# --------------------------------------------------------------------------- #
def paired_bootstrap(a: list[float], b: list[float], n_resamples: int = 10000, seed: int = 0,
                     alpha: float = 0.05) -> dict[str, float]:
    """Paired bootstrap over queries for mean(b) - mean(a).

    Resample query indices with replacement; the (alpha/2, 1-alpha/2) percentiles of the
    resampled differences give the confidence interval. p_value is the two-sided
    bootstrap estimate 2 * min(P(diff <= 0), P(diff >= 0)).
    """
    assert len(a) == len(b) and a, "need two non-empty paired lists"
    n = len(a)
    d = [bi - ai for ai, bi in zip(a, b)]
    rng = random.Random(seed)
    stats = sorted(sum(rng.choices(d, k=n)) / n for _ in range(n_resamples))
    lo = stats[int(math.floor(alpha / 2 * n_resamples))]
    hi = stats[min(n_resamples - 1, int(math.ceil((1 - alpha / 2) * n_resamples)) - 1)]
    p_le = sum(1 for s in stats if s <= 0) / n_resamples
    p_ge = sum(1 for s in stats if s >= 0) / n_resamples
    return {"diff": sum(d) / n, "ci_low": lo, "ci_high": hi, "p_value": min(1.0, 2 * min(p_le, p_ge))}


def mcnemar(hits_a: list[float], hits_b: list[float]) -> dict[str, float]:
    """Exact McNemar test on paired binary outcomes (e.g. hit@k).

    b = #queries where A hits and B misses, c = #queries where A misses and B hits.
    Under H0, b ~ Binomial(b + c, 0.5); two-sided p = min(1, 2 * P(X <= min(b, c))).
    """
    b = sum(1 for x, y in zip(hits_a, hits_b) if x and not y)
    c = sum(1 for x, y in zip(hits_a, hits_b) if not x and y)
    n = b + c
    if n == 0:
        p = 1.0
    else:
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)
    return {"a_only": b, "b_only": c, "p_value": p}


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate retrieval runs (Recall/MRR/nDCG/HitRate@k) "
                                             "and compare two runs (paired bootstrap + McNemar).")
    ap.add_argument("--qrels", required=True, help="queries.jsonl (text) or questions with evidence (pdf)")
    ap.add_argument("--run", required=True, help="Run file A (JSONL or TREC)")
    ap.add_argument("--run-b", help="Optional run file B to compare against A")
    ap.add_argument("--k", type=int, nargs="+", default=[1, 5, 10])
    ap.add_argument("--split", help="Only evaluate questions with this split (pdf/article mode)")
    ap.add_argument("--mode", choices=("auto", "article", "pdf", "text"), default="auto",
                    help="Gold unit. article=(law_id, article_id) [primary]; pdf=file+page "
                         "(diagnostic; never Recall@k); auto detects from the qrels and run chunks")
    ap.add_argument("--stage",
                    help="Keep only chunks of this stage when the run file carries several stages")
    ap.add_argument("--bootstrap", type=int, default=10000, help="Number of bootstrap resamples")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json-out", help="Write all aggregate results as JSON")
    ap.add_argument("--per-query", help="Write per-query metrics of run A (largest k) to this CSV")
    args = ap.parse_args(argv)

    if any(k <= 0 for k in args.k):
        print("error: --k must be positive")
        return 1
    if args.bootstrap <= 0:
        print("error: --bootstrap must be positive")
        return 1
    try:
        run_a = filter_run_stage(load_run(args.run), args.stage)
        mode_arg = args.mode
        if mode_arg == "auto" and has_article_chunks(run_a):
            mode_arg = "article"
        gold, mode = load_qrels(args.qrels, args.split, mode_arg)
        run_b = filter_run_stage(load_run(args.run_b), args.stage) if args.run_b else None
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}")
        return 1
    if not gold:
        print("error: no gold queries selected")
        return 1
    missing = len(set(gold) - set(run_a))
    diagnostic = mode == "pdf"
    unit = {"article": "(law_id, article_id)", "pdf": "file + page overlap; not Recall@k",
            "text": "doc id"}[mode]
    print(f"mode={MODE_LABELS[mode]} (gold unit: {unit}), {len(gold)} gold queries, "
          f"{missing} missing from run A (scored 0)")
    results = {"mode": mode, "n_queries": len(gold), "runs": {}}
    for k in args.k:
        pa = evaluate(run_a, gold, k, mode)
        ma = mean_metrics(pa)
        label = " (diagnostic)" if diagnostic else ""
        print(f"@{k:<3} A{label}: " + "  ".join(f"{m}={ma[m]:.4f}" for m in METRICS))
        results["runs"].setdefault("A", {})[k] = ma
        if run_b is not None:
            pb = evaluate(run_b, gold, k, mode)
            mb = mean_metrics(pb)
            print(f"@{k:<3} B{label}: " + "  ".join(f"{m}={mb[m]:.4f}" for m in METRICS))
            results["runs"].setdefault("B", {})[k] = mb
            qids = sorted(gold)
            for m in METRICS:
                bs = paired_bootstrap([pa[q][m] for q in qids], [pb[q][m] for q in qids],
                                      args.bootstrap, args.seed)
                print(f"      B-A {m:<6} diff={bs['diff']:+.4f}  95% CI [{bs['ci_low']:+.4f}, {bs['ci_high']:+.4f}]"
                      f"  p={bs['p_value']:.4f}")
                results.setdefault("compare", {}).setdefault(k, {})[m] = bs
            mc = mcnemar([pa[q]["hit"] for q in qids], [pb[q]["hit"] for q in qids])
            print(f"      McNemar hit@{k}: A-only={mc['a_only']} B-only={mc['b_only']} p={mc['p_value']:.4f}")
            results["compare"][k]["mcnemar_hit"] = mc
    if args.per_query:
        k = max(args.k)
        pa = evaluate(run_a, gold, k, mode)
        out = Path(args.per_query)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["qid"] + [f"{m}@{k}" for m in METRICS])
            for q, v in pa.items():
                w.writerow([q] + [round(v[m], 6) for m in METRICS])
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
