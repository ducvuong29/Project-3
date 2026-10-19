"""Verify question dates against corpus/manifest.csv (AD-16, AD-18, FR-37).

Every frozen item carries a `question_date`. The Effective Status of a Document is computed
from the manifest at that date, never stored:

    in force on D  <=>  effective_date <= D and (expiry_date is empty or D <= expiry_date)

The tool prints every error and exits 1 when:
  * an item has no `question_date` (or it is not an ISO date);
  * a gold Document (top-level `evidence` plus `parts[].evidence`) is not in force on
    `question_date`, unless the item has `depends_on_text_signal: true`;
  * a `depends_on_text_signal` item has an out-of-force gold Document whose key facts do not
    state the boundary date: `expiry_date` for a repealed Document, `effective_date` for one
    that is not yet in force (the Version Note facts of AD-16);
  * a repealed gold Document of a `depends_on_text_signal` item has no successor in its key
    facts: FR-37 requires the Version Note facts to name the successor, as its `replaced_by`
    law_id or an alias/title+year from the manifest (e.g. "BLDS 2015");
  * a `distractor_evidence` Document is in force on `question_date` (AD-16/FR-37). The only
    exemption is a `depends_on_text_signal` item whose distractor is the manifest successor of
    the gold (`gold.replaced_by == distractor`) or the predecessor superseded by the gold
    (`distractor.replaced_by == gold`); an unrelated in-force distractor still fails;
  * an evidence `law_id` is not in the manifest;
  * the manifest itself is invalid (duplicate law_id, unreadable date, expiry before effective
    date, or `replaced_by` without an `expiry_date`).

`depends_on_text_signal` must be a JSON boolean (or "true"/"false"); a string such as "false"
is not silently truthy, and another type is an input error.

Examples:
    cd F:/RAG/work && python tools/verify_dates.py
    python tools/verify_dates.py questions/eval_v2/dev.json --manifest corpus/manifest.csv
    python tools/verify_dates.py questions/eval_v2/test.json --json-out reports/dates.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from textutil import nfc, norm_law_id, read_json_or_jsonl

DEFAULT_FILES = ("master.json", "dev.json", "test.json", "smoke.json")
CATEGORIES = ("missing_date", "gold_not_in_force", "key_facts_missing_date",
              "key_facts_missing_successor", "distractor_in_force", "unknown_law",
              "manifest_date", "bad_item")

# Abbreviations used in Vietnamese key facts, keyed by successor law_id. Law ids and the
# manifest title + year are matched generically; add an entry when a new abbreviation appears.
SUCCESSOR_ALIASES = {
    "91/2015/QH13": ("BLDS 2015", "Bộ luật DS 2015"),
    "52/2014/QH13": ("Luật HNGĐ 2014", "Luật HN&GĐ 2014"),
}


def _as_date(value) -> date | None:
    """Parse an ISO date (trimmed); None when the value is empty or invalid."""
    if value is None or value == "":
        return None
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def _norm_text(text) -> str:
    return " ".join(nfc(str(text)).lower().split())


def _bool_field(value, field: str) -> tuple[bool | None, str | None]:
    """Strict boolean: None -> False; bool -> itself; 'true'/'false' -> bool; else error."""
    if value is None:
        return False, None
    if isinstance(value, bool):
        return value, None
    if isinstance(value, str):
        text = value.strip().lower()
        if text == "true":
            return True, None
        if text == "false":
            return False, None
    return None, f"{field} must be a boolean (true/false), got {value!r}"


def effective_status_at(row: dict, on: date) -> str:
    """AD-18 status of one manifest row on `on`.

    Returns `in_force`, `not_yet_in_force`, `replaced_repealed`, or `unknown` when the
    manifest dates cannot be read.
    """
    eff = _as_date(row.get("effective_date"))
    if eff is None:
        return "unknown"
    if on < eff:
        return "not_yet_in_force"
    if row.get("expiry_date"):
        exp = _as_date(row.get("expiry_date"))
        if exp is None:
            return "unknown"
        if on > exp:
            return "replaced_repealed"
    return "in_force"


def load_manifest(path: str | Path) -> dict[str, dict]:
    """Return {normalized law_id: row}, validating the manifest dates and uniqueness."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [column for column in ("law_id", "effective_date", "expiry_date")
                   if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: manifest is missing column(s) {', '.join(missing)}")
        rows = [row for row in reader if (row.get("law_id") or "").strip()]
    manifest: dict[str, dict] = {}
    for row in rows:
        law = norm_law_id(row.get("law_id") or "")
        if law in manifest:
            raise ValueError(f"{path}: duplicate law_id '{law}'")
        effective = _as_date(row.get("effective_date"))
        if effective is None:
            raise ValueError(f"{path}: {law} has no valid effective_date")
        expiry = _as_date(row.get("expiry_date")) if row.get("expiry_date") else None
        if row.get("expiry_date") and expiry is None:
            raise ValueError(f"{path}: {law} has an invalid expiry_date "
                             f"'{row.get('expiry_date')}'")
        if expiry is not None and expiry < effective:
            raise ValueError(f"{path}: {law} expires ({expiry}) before it is effective "
                             f"({effective})")
        if (row.get("replaced_by") or "").strip() and expiry is None:
            raise ValueError(f"{path}: {law} has replaced_by but no expiry_date")
        manifest[law] = row
    return manifest


def evidence_of(item: dict, key: str) -> list[dict]:
    """Evidence objects for `key`; gold evidence also includes parts[].evidence, in item order."""
    out = [e for e in (item.get(key) or []) if isinstance(e, dict)]
    if key == "evidence":
        for part in item.get("parts") or []:
            if isinstance(part, dict):
                out += [e for e in (part.get("evidence") or []) if isinstance(e, dict)]
    return out


def _key_facts_text(item: dict) -> str:
    facts = [x for x in (item.get("key_facts") or []) if isinstance(x, str)]
    for part in item.get("parts") or []:
        if isinstance(part, dict):
            facts += [x for x in (part.get("key_facts") or []) if isinstance(x, str)]
    return " ".join(facts)


def _date_forms(d: date) -> set[str]:
    """Common ways a Vietnamese key fact writes one date, padded and unpadded."""
    dd, mm, yyyy = f"{d.day:02d}", f"{d.month:02d}", f"{d.year:04d}"
    return {
        d.isoformat(),
        f"{dd}/{mm}/{yyyy}", f"{dd}-{mm}-{yyyy}", f"{dd}.{mm}.{yyyy}",
        f"{d.day}/{d.month}/{d.year}", f"{d.day}-{d.month}-{d.year}",
        f"{d.day}.{d.month}.{d.year}",
        f"ngày {dd}/{mm}/{yyyy}", f"ngày {dd}-{mm}-{yyyy}",
        f"ngày {d.day}/{d.month}/{d.year}", f"ngày {d.day}-{d.month}-{d.year}",
        f"ngày {dd} tháng {mm} năm {yyyy}", f"{dd} tháng {mm} năm {yyyy}",
        f"ngày {d.day} tháng {d.month} năm {yyyy}", f"{d.day} tháng {d.month} năm {yyyy}",
    }


def mentions_boundary(text: str, boundary: date, status: str) -> bool:
    """Do the key facts state the boundary date (or the adjacent day that means the same)?

    `replaced_repealed` accepts the day after expiry ("hết hiệu lực từ ngày 01/01/2017");
    `not_yet_in_force` accepts the day before the effective date ("chưa có hiệu lực đến hết
    31/12/2020").
    """
    norm = _norm_text(text)
    candidates = [boundary]
    if status == "replaced_repealed":
        candidates.append(boundary + timedelta(days=1))
    elif status == "not_yet_in_force":
        candidates.append(boundary - timedelta(days=1))
    return any(form in norm for d in candidates for form in _date_forms(d))


def successor_aliases(row: dict) -> set[str]:
    """Ways the key facts may name this successor: law_id, title + year, known abbreviation."""
    law = norm_law_id(row.get("law_id") or "")
    aliases: set[str] = set()
    if law:
        aliases.add(_norm_text(law))
    title = str(row.get("title_vi") or "").split(" (")[0].strip()
    issued = _as_date(row.get("issued_date")) or _as_date(row.get("effective_date"))
    if title and issued is not None:
        aliases.add(_norm_text(f"{title} {issued.year}"))
    aliases |= {_norm_text(alias) for alias in SUCCESSOR_ALIASES.get(law, ())}
    return {alias for alias in aliases if alias}


def mentions_successor(text: str, row: dict) -> bool:
    """Do the key facts name the successor law_id or one of its aliases?"""
    norm = _norm_text(text)
    return any(alias in norm for alias in successor_aliases(row))


def check_item(item: dict, manifest: dict[str, dict]) -> list[tuple[str, str]]:
    """Return (category, message) errors for one question item."""
    errs: list[tuple[str, str]] = []
    qid = str(item.get("id") or "<no id>")
    raw_date = item.get("question_date")
    if not raw_date:
        return [("missing_date", f"[{qid}] missing question_date")]
    on = _as_date(raw_date)
    if on is None:
        return [("missing_date", f"[{qid}] question_date '{raw_date}' is not an ISO date (YYYY-MM-DD)")]

    signal, signal_error = _bool_field(item.get("depends_on_text_signal"),
                                       "depends_on_text_signal")
    if signal_error:
        return [("bad_item", f"[{qid}] {signal_error}")]
    facts = _key_facts_text(item) if signal else ""

    gold_rows: dict[str, dict] = {}
    seen: set[str] = set()
    for ev in evidence_of(item, "evidence"):
        raw_law = ev.get("law_id") or ""
        law = norm_law_id(raw_law)
        if law in seen:
            continue
        seen.add(law)
        row = manifest.get(law)
        if row is None:
            errs.append(("unknown_law", f"[{qid}] gold law_id '{raw_law}' is not in the manifest"))
            continue
        gold_rows[law] = row
        status = effective_status_at(row, on)
        if status == "unknown":
            errs.append(("manifest_date",
                         f"[{qid}] cannot compute the status of {law}: effective_date="
                         f"'{row.get('effective_date', '')}', expiry_date='{row.get('expiry_date', '')}'"))
            continue
        if status == "in_force":
            continue
        dates = (f"effective_date={row.get('effective_date', '') or '?'}, "
                 f"expiry_date={row.get('expiry_date', '') or 'none'}")
        if not signal:
            errs.append(("gold_not_in_force",
                         f"[{qid}] gold {law} is not in force on {on} ({status}; {dates})"))
            continue
        boundary = _as_date(row.get("effective_date") if status == "not_yet_in_force"
                            else row.get("expiry_date"))
        if boundary is None or not mentions_boundary(facts, boundary, status):
            errs.append(("key_facts_missing_date",
                         f"[{qid}] depends_on_text_signal: key_facts must state the "
                         f"{'effective' if status == 'not_yet_in_force' else 'expiry'} date "
                         f"{boundary.isoformat() if boundary else '?'} of {law} as a Version Note fact"))
        if status == "replaced_repealed":
            successor = norm_law_id(row.get("replaced_by") or "")
            if not successor:
                errs.append(("manifest_date",
                             f"[{qid}] gold {law} is replaced but has no replaced_by successor "
                             f"in the manifest"))
            elif successor not in manifest:
                errs.append(("manifest_date",
                             f"[{qid}] successor {successor} of {law} is not in the manifest"))
            elif not mentions_successor(facts, manifest[successor]):
                errs.append(("key_facts_missing_successor",
                             f"[{qid}] depends_on_text_signal: key_facts must name the successor "
                             f"{successor} of {law} (law_id or title+year) as a Version Note fact"))

    gold_successors = {norm_law_id(row.get("replaced_by") or "") for row in gold_rows.values()}
    gold_successors.discard("")
    seen.clear()
    for ev in evidence_of(item, "distractor_evidence"):
        raw_law = ev.get("law_id") or ""
        law = norm_law_id(raw_law)
        if law in seen:
            continue
        seen.add(law)
        row = manifest.get(law)
        if row is None:
            errs.append(("unknown_law", f"[{qid}] distractor law_id '{raw_law}' is not in the manifest"))
            continue
        status = effective_status_at(row, on)
        if status == "unknown":
            errs.append(("manifest_date",
                         f"[{qid}] cannot compute the status of distractor {law}: effective_date="
                         f"'{row.get('effective_date', '')}', expiry_date='{row.get('expiry_date', '')}'"))
            continue
        if status != "in_force":
            continue
        related = False
        if signal:
            distractor_successor = norm_law_id(row.get("replaced_by") or "")
            related = law in gold_successors or (
                bool(distractor_successor) and distractor_successor in gold_rows)
        if not related:
            errs.append(("distractor_in_force",
                         f"[{qid}] distractor {law} is in force on {on} "
                         f"(effective_date={row.get('effective_date', '') or '?'}, "
                         f"expiry_date={row.get('expiry_date', '') or 'none'})"))
    return errs


def check_file(path: str | Path, manifest: dict[str, dict]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Return (items, errors) for one question file."""
    items = read_json_or_jsonl(path)
    errs: list[tuple[str, str]] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            errs.append(("bad_item", f"item {i} in {path} is not an object"))
            continue
        errs += check_item(item, manifest)
    return items, errs


def main(argv=None) -> int:
    work = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description="Verify question_date against corpus/manifest.csv (AD-16, AD-18).")
    ap.add_argument("paths", nargs="*", help="Question files (JSON/JSONL). "
                                             "Default: questions/eval_v2/master.json dev.json test.json smoke.json")
    ap.add_argument("--manifest", default=str(work / "corpus" / "manifest.csv"))
    ap.add_argument("--json-out", help="Write the full report as JSON")
    args = ap.parse_args(argv)

    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        print(f"error: manifest not found: {manifest_path}")
        return 1
    try:
        manifest = load_manifest(manifest_path)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}")
        return 1
    paths = ([Path(p) for p in args.paths] or
             [work / "questions" / "eval_v2" / name for name in DEFAULT_FILES])

    totals: Counter[str] = Counter()
    n_items = 0
    missing_file = False
    report = {"manifest": str(manifest_path), "files": {}, "totals": {}}
    for path in paths:
        if not path.is_file():
            print(f"error: question file not found: {path}")
            missing_file = True
            continue
        try:
            items, errs = check_file(path, manifest)
        except (OSError, ValueError, json.JSONDecodeError, csv.Error) as exc:
            print(f"error: {path}: {exc}")
            missing_file = True
            continue
        n_items += len(items)
        counts = Counter(category for category, _ in errs)
        totals.update(counts)
        report["files"][str(path)] = {
            "items": len(items),
            "errors": [{"category": category, "message": message} for category, message in errs],
            "counts": dict(sorted(counts.items())),
        }
        print(f"{path}: {len(items)} items, {len(errs)} errors")
        for _, message in errs:
            print(f"  {message}")

    total_errors = sum(totals.values())
    report["totals"] = {
        "items": n_items,
        "errors": total_errors,
        "counts": {category: totals.get(category, 0) for category in CATEGORIES},
    }
    print(f"checked {n_items} items in {len(report['files'])} files, {total_errors} errors")
    if total_errors or missing_file:
        print("  " + ", ".join(f"{category}={totals.get(category, 0)}" for category in CATEGORIES))
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if (total_errors or missing_file) else 0


if __name__ == "__main__":
    sys.exit(main())
