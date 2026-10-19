"""Write questions/README_eval_v2.md (narrative + tables computed from eval_v2/*.json).

    python scripts/eval_v2/make_readme.py
Run it after split_clusters.py / verify_split.py / currency_check.py so that the numbers match the files.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cluster_lib import near_duplicate_pairs  # noqa: E402

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "questions" / "eval_v2"
PY = sys.executable


def load(n):
    return json.loads((OUT / n).read_text(encoding="utf-8"))


def run(*args):
    env = {"PYTHONUTF8": "1", **__import__("os").environ}
    r = subprocess.run([PY, *args], capture_output=True, text=True, encoding="utf-8", cwd=BASE, env=env)
    return r.stdout.strip()


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(headers))) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def split_table(master, keyfn, label, order=None, with_smoke=False):
    c = defaultdict(Counter)
    for q in master:
        k = keyfn(q)
        c[k][q["split"]] += 1
        if q["smoke"]:
            c[k]["smoke"] += 1
    keys = order or sorted(c)
    hdr = [label, "dev", "test", "total", "dev %"] + (["smoke"] if with_smoke else [])
    rows = []
    for k in keys:
        d, t = c[k]["dev"], c[k]["test"]
        rows.append([k, d, t, d + t, f"{100 * d / (d + t):.0f}"] + ([c[k]["smoke"]] if with_smoke else []))
    d, t = sum(c[k]["dev"] for k in keys), sum(c[k]["test"] for k in keys)
    rows.append(["**total**", d, t, d + t, f"{100 * d / (d + t):.0f}"] + ([sum(c[k]["smoke"] for k in keys)] if with_smoke else []))
    return table(hdr, rows)


def origin(q):
    s = q["source"]
    if s != "self_written":
        return s
    i = q["id"]
    return "self_written: v2 drafts (v2-*)" if i.startswith("v2-") else (
        "self_written: civil (civ-*, tbl-*)" if i.startswith(("civ-", "tbl-")) else "self_written: supplementary (sup-*)")


def main() -> int:
    master = load("master.json")
    report = load("split_report.json")
    merge = load("merge_report.json")
    n = len(master)
    types = ["alqac", "everyday", "follow_up", "table", "compare", "exception", "version", "partial", "unanswerable"]

    t_type = split_table(master, lambda q: q["question_type"], "question_type", types, with_smoke=True)
    sub = [(q["question_type"], q.get("subtype", "-") or "-") for q in master if q["question_type"] != "alqac"]
    t_sub = split_table(master, lambda q: f"{q['question_type']} / {q.get('subtype') or '-'}" if q["question_type"] != "alqac"
                        else f"alqac / {q['answer_type']}",
                        "type / subtype (alqac: answer_type)",
                        sorted({f"{a} / {b}" for a, b in sub} | {f"alqac / {x}" for x in ("true_false", "multiple_choice", "free_text")},
                               key=lambda s: (types.index(s.split(" / ")[0]), s)))
    t_src = split_table(master, origin, "source")
    t_dom = split_table(master, lambda q: q.get("domain", "-"), "domain")
    t_rev = split_table(master, lambda q: q.get("review_status", "(ALQAC, none)"), "review_status")
    # question_date usage
    qd = [q for q in master if q.get("question_date")]
    by_type_qd = Counter(q["question_type"] for q in qd)
    t_qd = table(["question_type", "with question_date", "without (= run date)", "total"],
                 [[t, by_type_qd[t], sum(1 for q in master if q["question_type"] == t) - by_type_qd[t],
                   sum(1 for q in master if q["question_type"] == t)] for t in types]
                 + [["**total**", len(qd), n - len(qd), n]])
    dates = Counter(q["question_date"] for q in qd)
    smoke_ids = ", ".join(q["id"] for q in master if q["smoke"])
    nh = [q["id"] for q in master if q.get("review_status") == "needs_human"]
    nh_split = Counter(q["split"] for q in master if q.get("review_status") == "needs_human")
    verify_out = run("scripts/eval_v2/verify_split.py")
    cur_out = run("scripts/eval_v2/currency_check.py")
    schema_out = "\n".join(
        f"{f}.json: " + run("tools/schema.py", f"questions/eval_v2/{f}.json", *(["--no-refs"] if f == "smoke" else [])).splitlines()[-1]
        for f in ("master", "dev", "test", "smoke"))
    man_out = run("tools/manifest.py", "validate", "corpus/manifest.csv", "--pdf-dir", "raw/pdfs").splitlines()[-1]
    excl = merge["excluded_counts"]
    cur_rows = list(csv.DictReader(open(OUT / "currency_check.csv", encoding="utf-8")))
    sw_stale = sorted({r["id"] for r in cur_rows if r["source"] == "self_written" and not r["question_date"]})
    sizes = report["cluster_size_histogram"]
    near_pairs = near_duplicate_pairs(master)
    dated_ids = sorted(q["id"] for q in qd)
    dated_origins = sorted({origin(q) for q in qd})
    flagged_alqac = Counter(r["file"][:12] for r in cur_rows if r["source"].startswith("alqac_"))
    flagged_dated = sorted({r["id"] for r in cur_rows if r["question_date"]})

    txt = f"""# Evaluation question set v2 (`questions/eval_v2/`)

Status 2026-10-18. This folder replaces `pdf_set.json` and the `civil/*` splits for evaluation. One master file holds
every usable question once; `dev.json`, `test.json` and `smoke.json` are exports of it. Nothing here has been
reviewed by a human yet (see "Still pending"). The folder is not a git repository yet; `FREEZE.sha256` is the interim
freeze record.

## File layout

| File | What it is |
|---|---|
| `eval_v2/master.json` | All {n} questions, each once, with `split` (dev/test), `cluster_id`, `smoke` (bool) and `provenance` (source files, original id, ALQAC refs). |
| `eval_v2/dev.json`, `test.json` | {report['dev']} dev and {report['test']} test questions (filtered views of master). Tune only on dev. Test is run once (PRD FR-29). |
| `eval_v2/smoke.json` | 25 dev questions, stratified, one per cluster, no `needs_human` items, no paraphrases (ids below). |
| `eval_v2/split_manifest.json` | question id -> split, cluster id, smoke; seed, thresholds and the SHA-256 of every script. |
| `eval_v2/split_report.json`, `merge_report.json` | Cluster statistics and per-stratum targets; merge decisions, exclusions, anomalies. |
| `eval_v2/currency_check.csv` | Gold evidence that is not in force on the question date (informational, see below). |
| `eval_v2/FREEZE.sha256` | SHA-256 of master/dev/test/smoke/split_manifest, `corpus/manifest.csv`, schema/manifest tools and the scripts (`sha256sum -c` format, paths relative to `work/`). |
| `../../scripts/eval_v2/` | `build_master.py`, `update_manifest.py`, `cluster_lib.py`, `split_clusters.py`, `verify_split.py`, `currency_check.py`, `update_excel.py`, `freeze.py`, `make_readme.py`. |
| `../../tools/schema.py` | Validator (new question types and fields, `parts` rules, `paraphrase_of` checks). `tools/manifest.py` validates the manifest. |

## How it was built (exact commands)

Run from `F:\\RAG\\work`; on Windows set `PYTHONUTF8=1`. Python 3.14 with `pymupdf`, `openpyxl`, `pytest`.

```
python scripts/eval_v2/build_master.py      # 1. merge -> eval_v2/master.json (no split yet), merge_report.json
python scripts/eval_v2/update_manifest.py   # 2. manifest columns + 2 new decrees + caches (idempotent, run once)
python scripts/eval_v2/split_clusters.py    # 3. clusters, seed 42, dev/test/smoke, split_manifest.json
python scripts/eval_v2/verify_split.py      # 4. leakage checks (exit code 1 on failure)
python scripts/eval_v2/currency_check.py    # 5. gold in force on question date?  -> currency_check.csv
python scripts/eval_v2/update_excel.py      # 6. reports/civil_review.xlsx
python scripts/eval_v2/make_readme.py       # 7. this file
python scripts/eval_v2/freeze.py            # 8. FREEZE.sha256 (last, after any data change)
cd tools && python -m pytest -q tests && cd ..
for f in master dev test; do python tools/schema.py questions/eval_v2/$f.json; done
python tools/schema.py questions/eval_v2/smoke.json --no-refs
python tools/manifest.py validate corpus/manifest.csv --pdf-dir raw/pdfs
```

Validation just before this file was written:

```
{schema_out}
manifest: {man_out}
```

### Merge rules (`build_master.py`)

* Base is `pdf_set.json` (1,064 ALQAC + 27 self-written `sup-*`). The 385 ALQAC items in `civil/alqac_civil_{{dev,test,smoke}}.json` are
  exact copies (same id, same content, only `split` differs), so they map onto `pdf_set` by id; both files are listed in `provenance.files`.
* Civil self-written items (`civ-*`, `tbl-*`: 148 + 8) come from `civil_dev/test.json` and `probe_table.json`. `civil_smoke.json` copies dev items;
  `new_*.reviewed.json` and `new_version_table.json` were verified identical (modulo `split`), so the files that already carry the VERIFY page fixes are used.
* v2: the 203 kept drafts (`v2_drafts/*.json` except `dropped.json`), including the 7 `needs_human` items (kept, `review_status = needs_human`).
* Duplicates: merged by id (content must be identical or the build reports an anomaly; there were none). No question was removed for text duplication.
  Near-duplicates (token Jaccard >= 0.85) are {len(near_pairs)} pairs; they have different answers or formats, so they stay and are forced into one cluster.
  Two pairs have identical text but different format/answer (`alqac_0238`/`0282` TF vs MC, `alqac_0793`/`1315` MC vs free text) and are kept for the same reason.
* Excluded: `on_hold.json` ({excl['on_hold']}: sup-008, sup-021 need OCR, sup-023 may be answerable via NĐ 238/2025), v2 `dropped.json` ({excl['v2_dropped']}),
  civil items rejected in `review_v1.json` ({excl['civil_rejected']}), `alqac_unverified.json` ({excl['alqac_unverified (not merged)']}, no evidence, not in the pool),
  `alqac_noncore.json` ({excl['alqac_noncore (not merged)']}, outside the 12 core laws) and the 2 ALQAC items already removed as duplicates of the Zalo set ({", ".join(excl['alqac_core items not in pdf_set (Zalo duplicates removed earlier)'])}).
* Normalisation: null values removed, `notes` defaulted to `""`, `domain` derived from the first evidence file (`khac` if none, e.g. the evidence-less civil `out_of_corpus` items).
  For `sup-*` and `civ-*`/`tbl-*`, which had no authorship fields, `author = claude-draft` and `created` = date of the source document (2026-10-09 for sup, 2026-10-12 for civil)
  were filled in (`provenance.created_basis`); `review_status` is `ai_verified` for civil items with an ok/fix verdict in `review_v1.json`, otherwise `pending`
  (version, table and sup items were never reviewed). ALQAC items carry no review fields.
* Table questions (15) are kept and split like all others. The old `probe` value is not a valid split; the table probe is simply `question_type == "table"`.

## Counts

By question type (`smoke` counts are a subset of dev):

{t_type}

By subtype (ALQAC by answer type):

{t_sub}

By source:

{t_src}

By domain:

{t_dom}

By review status:

{t_rev}

`question_date` (ISO date; missing = run date, effective status is computed relative to it): {len(qd)} of {n} questions carry one
({len(dates)} distinct dates; origin: {', '.join(dated_origins)}).

{t_qd}

Needs-human items ({len(nh)}: {", ".join(nh)}): {nh_split['dev']} on dev, {nh_split['test']} on test. Report results with and without them if a number is close.

Smoke ids ({report['smoke']}): {smoke_ids}

## Split (`split_clusters.py`, seed 42)

* Clusters = union-find components over (a) shared gold `(law_id, article_id)` in `evidence`, `parts[].evidence` and `exception_article`,
  (b) `paraphrase_of`, (c) conversation id (prefix before `#`), (d) token Jaccard >= 0.85 on the question text, (e) same ALQAC original id,
  plus (f) the `alqac_*:ids` same-fact tags written by the v2 verifier (no effect: those links were already covered by (a)).
  Unanswerable items without evidence are singleton clusters unless linked by (b)-(d).
* {report['n_questions']} questions form {report['n_clusters']} clusters (sizes: {", ".join(f"{k}x{v}" for k, v in list(sizes.items())[:8])} ...; largest {report['largest_clusters'][0][0]}).
  Merges by edge kind (first edge that joined two groups): {report['merges_by_edge_kind']}.
* Strata: question type, plus subtype for `unanswerable`/`version`, plus answer type for `alqac`. Strata are filled from the smallest up; whole clusters go to dev
  while the stratum is below its target. Targets: 40% dev for partial, unanswerable, version and exception; the other strata use {load('split_manifest.json')['dev_ratio_rest']:.1%}
  so that the overall dev share is 1/3 ({report['dev']}/{n} = {report['dev'] / n:.1%}).
* Domain is not a stratification variable, so the dev share per domain varies (13% for `trong_tai`, whose 86 ALQAC questions sit in a few large clusters, to 51% for `cu_tru`); see the domain table.
* Smoke: 25 dev questions (ALQAC 5, unanswerable 4, partial 3, version 3, everyday 3, exception 2, compare 2, follow-up 2, table 1), one per cluster,
  unanswerable and version spread over their subtypes.

Leakage checks (`verify_split.py`, recomputed from the question content, not from the cluster ids):

```
{verify_out}
```

## Currency of the gold evidence (`currency_check.py`)

Gold is checked against `corpus/manifest.csv` (`effective_date`, `expiry_date`) on the question date, or on the run date 2026-10-18 when there is none:

```
{cur_out}
```

* The {len(flagged_dated)} flagged items that carry a `question_date` ({", ".join(flagged_dated)}) are the `not_yet_in_force` version stratum, whose gold is the new law's effectivity article. That is intended.
* The other flagged items cite a law that has expired since the question was written and have no `question_date`: ALQAC items by gold file {dict(flagged_alqac)}
  (core_24 = Luật ANM 2018, core_73 = PCMT 2021, core_58 = Viên chức 2010), and {len(sw_stale)} self-written items ({", ".join(sw_stale)}). Scored literally on the run date, their gold is stale (the successor laws 116/2025, 120/2025, 129/2025 are in the corpus).
  Decision needed: anchor them with a `question_date` inside the old law's window (the v2 drafts use 2025-06-01 for these three laws) or accept "as of the dataset's year". Nothing was changed.

## Still pending

1. **Human review.** Nothing is `human_verified`. The 7 `needs_human` items and a 30-item spot check are in `reports/civil_review.xlsx` (sheets `needs_human`, `v2_review_sample`).
   Civil `version`/`table` items and `sup-*` are `pending` (never reviewed).
2. **Text-layer copies.** NĐ 28/2026 (`dist_28`, current drug-list decree) has no text layer; the same holds for NĐ 53/2022, NĐ 105/2021, TT 75/2022, NQ 326/2016 and NĐ 74/2024.
   Six `needs_human` items depend on them (absence claims cannot be proven inside an image-only PDF); `sup-007` (NĐ 57/2022) was replaced by NĐ 28/2026.
3. **question_date for the stale-gold items** listed above (decision, not yet applied).
4. **Dev/Test scope.** The split covers all 12 core laws (PRD OQ13 is still open); civil-only subsets can be filtered with `domain`.
5. **git.** `git init`, commit `eval_v2/`, `corpus/`, `tools/`, `scripts/eval_v2/`, then tag `freeze-test-v2` (FR-29, AD-15); re-run `freeze.py` first and compare with `FREEZE.sha256`.
6. Manifest: the three consolidated texts (`dist_03`, `dist_07`, `dist_26`) have no `effective_date`; `article_index` of NĐ 283/2026 lacks Điều 17 and 67 (signature stamps hide the headings; `fulltext_cache` has them);
   `source_url` of NĐ 259/2026 is only the Công báo site and that of NĐ 283/2026 only the portal folder (full paths were not recorded).
7. ALQAC free-text `key_facts` (FR-36) are not split yet; SM-12 can only be reported on self-written items.

## Old files (superseded for evaluation, kept for history)

* `pdf_set.json` (1,091; split by question, leaks 130 gold Articles), `pdf_set.unsplit.json`, `supplementary*.json`, `on_hold.json`, `alqac_*.json`:
  inputs of the merge. Their `split` fields are not valid for evaluation.
* `civil/civil_dev.json`, `civil_test.json` (README_civil calls it "FROZEN"), `civil_smoke.json`, `alqac_civil_*`, `probe_table.json`, `new_*`, `review_v1.json`:
  a second, contradictory split of the same questions (78 ALQAC items are dev there and test in `pdf_set`). Superseded by `eval_v2/`; do not tune on them.
* `v2_drafts/`: inputs of the merge; the reviews and `VERIFY-report.md` document how each item was checked.
"""
    (BASE / "questions" / "README_eval_v2.md").write_text(txt, encoding="utf-8")
    print("wrote questions/README_eval_v2.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
