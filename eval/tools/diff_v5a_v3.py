#!/usr/bin/env python3
"""Compare V3/V5a Dev20 drafts over HTTP; persist only IDs and diagnostics."""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import date as Date
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from ask_client import stream_ask
import week4_checkpoint as week4


def load_items(fixture_path):
    fixture = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
    source = fixture["source"]
    path = (week4.REPO_ROOT / source["path"]).resolve()
    if path.name != "dev.json" or week4.git_blob_sha1(path) != source["git_blob_sha1"]:
        raise ValueError("Dev source hash or path mismatch")
    items = week4._fixture_items(Path(fixture_path), path)
    if not items or any(item.get("split") != "dev" for item in items):
        raise ValueError("fixture must contain Dev items only")
    if len({item["id"] for item in items}) != len(items):
        raise ValueError("fixture IDs must be unique")
    return fixture, items


def compare_outcomes(v3, v5a):
    outcomes = {"V3": v3, "V5a": v5a}
    failure = {}
    http_status = {rung: outcome.http_status if type(outcome.http_status) is int
                   and 100 <= outcome.http_status <= 599 else None
                   for rung, outcome in outcomes.items()}
    for rung, outcome in outcomes.items():
        terminal = outcome.events[-1].root if outcome.events else None
        if outcome.error or terminal is None or terminal.type != "final":
            failure[rung] = (terminal.code.value if terminal is not None and terminal.type == "error"
                             else "transport_failure" if http_status[rung] is None
                             else "http_error" if http_status[rung] != 200 else "invalid_stream")
    if failure:
        return {"outcome": "request_failure", "failures": failure, "http_status": http_status}
    claims = {rung: [event.root for event in outcome.events if event.root.type == "claim"]
              for rung, outcome in outcomes.items()}
    key = lambda row: (row.part_id, row.kind.value, row.text)
    same = [key(row) for row in claims["V3"]] == [key(row) for row in claims["V5a"]]
    by_text = defaultdict(deque)
    for row in claims["V3"]:
        by_text[key(row)].append(row)
    matched = []
    for row in claims["V5a"]:
        if not by_text[key(row)]:
            continue
        before = by_text[key(row)].popleft()
        matched.append({"v3_claim_id": before.claim_id, "v5a_claim_id": row.claim_id,
            "part_id": row.part_id, "kind": row.kind.value,
            "v3_verdict": before.verdict.value, "v5a_verdict": row.verdict.value,
            "v3_support": [str(c.chunk_id) for c in before.citations],
            "v5a_support": [str(c.chunk_id) for c in row.citations],
            "v5a_clauses": [c.clause for c in row.citations],
            "checker_sources_only": all(c.source.value == "checker" for c in row.citations)})
    metadata = {}
    for rung, outcome in outcomes.items():
        meta = next((e.root for e in outcome.events if e.root.type == "meta"), None)
        metadata[rung] = {"observe_only": meta.observe_only, "rung": meta.rung.value,
                          "config_hash": meta.config_hash, "git_commit": meta.git_commit}
    if metadata["V3"]["git_commit"] != metadata["V5a"]["git_commit"]:
        return {"outcome": "incomparable", "reason": "revision_mismatch", "metadata": metadata}
    valid = (metadata["V3"]["rung"] == "V3" and metadata["V5a"]["rung"] == "V5a"
             and metadata["V3"]["observe_only"] is False
             and metadata["V5a"]["observe_only"] is True
             and all(row["checker_sources_only"] and row["v5a_verdict"] != "unchecked" for row in matched))
    return {"outcome": "checker_failure" if not valid else "draft_nondeterminism" if not same else "matched",
            "draft_nondeterminism": not same, "checker_failure": not valid,
            "draft_counts": {rung: len(rows) for rung, rows in claims.items()},
            "matched_claims": matched, "metadata": metadata}


def run_diff(*, call, fixture_path=week4.FIXTURES / "dev20.json", date, base_url):
    url = urlsplit(base_url)
    if url.scheme not in ("http", "https") or not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment:
        raise ValueError("base URL must be HTTP(S) without credentials, query or fragment")
    fixture, items = load_items(fixture_path)
    rows = []
    for item in items:
        outcomes = [call(week4._body(item, debug=False, rung=rung)) for rung in ("V3", "V5a")]
        rows.append({"id": item["id"], **compare_outcomes(*outcomes)})
    return {"date": date, "backend_url": base_url, "source": fixture["source"],
            "ids": fixture["ids"], "items": rows}


def main(argv=None, *, environ=None, client_factory=None):
    parser = week4._Parser(description=__doc__)
    parser.add_argument("--date", default=Date.today().isoformat())
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--jwt")
    parser.add_argument("--eval-key")
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ
    try:
        date = week4._check_date(args.date)
        jwt, key = args.jwt or env.get("EVAL_JWT"), args.eval_key or env.get("EVAL_KEY")
        if not jwt or not key:
            raise ValueError("EVAL_JWT and EVAL_KEY are required")
        destination = week4.RUNS / f"v5a-v3-diff-{date}.json"
        if destination.exists():
            print("diff_v5a_v3: report already exists", file=sys.stderr)
            return 2
        with (client_factory or week4._default_client)(args.base_url) as client:
            report = run_diff(date=date, base_url=args.base_url,
                call=lambda body: stream_ask(client, body, jwt=jwt, eval_key=key))
        week4._write_json(destination, report)
        print(f"diff_v5a_v3: compared {len(report['items'])} Dev items")
        return 4 if any(row["outcome"] in ("request_failure", "checker_failure", "incomparable") for row in report["items"]) else 0
    except (ValueError, KeyError, OSError, week4._CliError):
        print("diff_v5a_v3: invalid input or unavailable source", file=sys.stderr)
        return 2
    except Exception:
        print("diff_v5a_v3: request unavailable", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
