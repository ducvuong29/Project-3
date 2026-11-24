"""Story 4.5: blind sample draw (seeded, stratified, blind files, Article text)."""

from __future__ import annotations

import csv
import hashlib
import json
import unicodedata
from pathlib import Path

import pytest
from fixture_index import FixtureSearchIndex
from grading import sample
from grading.sample import BLIND_COLUMNS, KEY_COLUMNS, draw, list_hash, main
from metrics.load import MetricsError

RUN_ID = "dev-V6_shadow-test"
LAW = "91/2015/QH13"
PINNED_SAMPLE_SHA = "78a164420f255f05c03f9aada59376671f6f31ca145e69254a2dab55cdfd7033"


def _nfd(text: str) -> str:
    return unicodedata.normalize("NFD", text)


def article_index(count: int = 3) -> FixtureSearchIndex:
    return FixtureSearchIndex([{"law_id": LAW, "article_id": str(n), "text": _nfd(f"Điều {n}. Nội dung đầy đủ số {n}.")}
                               for n in range(1, count + 1)])


def make_claim(cid: str, article: str = "1", extra: tuple[str, ...] = ()) -> dict:
    cites = [{"law_id": LAW, "article_id": a, "chunk_id": f"chunk-{a}-short"} for a in (article, *extra)]
    return {"claim_id": cid, "part_id": "p1", "kind": "answer", "text": _nfd(f"Khẳng định {cid}"),
            "verdict": "unchecked", "citations": cites}


def make_item(qid: str, status: str | None, claims: list[dict] | None = None, parse: dict | None = None) -> dict:
    return {"question_id": qid, "answer_status": status, "error_code": None, "stop_after": None,
            "parse_failures": parse or {}, "record": {"claims": claims or []}}


def write_run(root: Path, results: list[dict], verdicts: dict | None = None) -> Path:
    runs = root / "runs"
    runs.mkdir(exist_ok=True)
    run = {"run_id": RUN_ID, "rung": "V6_shadow", "tier": "dev", "status": "completed"}
    (runs / f"{RUN_ID}.json").write_text(json.dumps({"run": run, "results": results}), encoding="utf-8")
    if verdicts is not None:
        items = [{"question_id": q, "request_id": "r", "shadow_verdicts": v} for q, v in verdicts.items()]
        (runs / f"{RUN_ID}.shadow-verdicts.json").write_text(
            json.dumps({"run_id": RUN_ID, "items": items}), encoding="utf-8")
    return runs


def big_run(root: Path, fully: int = 60, partial: int = 20, per_item: int = 2) -> Path:
    """``fully``/``partial`` items, 4 refused items and 1 parse-failure item."""
    results, verdicts = [], {}
    for n in range(fully):
        qid = f"qf{n:03d}"
        results.append(make_item(qid, "fully", [make_claim(f"c{k}", str(1 + k % 3)) for k in range(per_item)]))
        verdicts[qid] = [{"claim_id": f"c{k}", "verdict": "unsupported" if k else "grounded"} for k in range(per_item)]
    for n in range(partial):
        results.append(make_item(f"qp{n:03d}", "partial", [make_claim("c0")]))
    results += [make_item(f"qr{n}", "refused") for n in range(4)]
    results.append(make_item("qbad", "fully", [make_claim("c0")], parse={"checker": 1}))
    return write_run(root, results, verdicts)


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def manifest_of(out: Path) -> dict:
    return json.loads((out / "manifest.json").read_text(encoding="utf-8"))


def do_draw(tmp_path, runs, seed=7, n=40, cal=50, root="samples", verdicts=None):
    return draw(RUN_ID, seed, n, cal, verdicts, runs_dir=runs, out_root=tmp_path / root, index=article_index())


def test_the_same_run_and_seed_give_identical_ids_and_hashes(tmp_path):
    runs = big_run(tmp_path)
    out = do_draw(tmp_path, runs)
    first = manifest_of(out)
    ids = [r["claim_id"] for r in read(out / "key.csv")]
    assert manifest_of(do_draw(tmp_path, runs, root="again")) == first
    assert first["sample_sha256"] == hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest() == list_hash(ids)
    assert manifest_of(do_draw(tmp_path, runs, seed=8, root="other"))["sample_sha256"] != first["sample_sha256"]


def test_the_sample_hash_is_pinned_for_the_fixture_run(tmp_path):
    assert manifest_of(do_draw(tmp_path, big_run(tmp_path)))["sample_sha256"] == PINNED_SAMPLE_SHA


def test_a_small_run_is_sampled_in_full(tmp_path):
    out = do_draw(tmp_path, big_run(tmp_path, fully=5, partial=2), n=400)
    manifest = manifest_of(out)
    assert manifest["n"] == manifest["displayed_claims"] == 12 and manifest["calibration_n"] == 12


def test_calibration_is_an_exact_subset_and_below_the_floor_exits_1(tmp_path, capsys):
    runs = big_run(tmp_path)  # 140 Claims
    out = do_draw(tmp_path, runs, n=100, cal=50)
    sample_ids = {r["claim_id"] for r in read(out / "blind.csv")}
    cal = {r["claim_id"] for r in read(out / "calibration.csv")}
    assert len(sample_ids) == 100 and len(cal) == 50 and cal <= sample_ids
    assert manifest_of(out)["calibration_sha256"] == list_hash(sorted(cal))
    with pytest.raises(MetricsError) as err:
        do_draw(tmp_path, runs, cal=49)
    assert err.value.code == "calibration_too_small"
    assert main(["draw", RUN_ID, "--seed", "1", "--calibration-n", "49"]) == 1
    assert "calibration_too_small" in capsys.readouterr().err


def test_strata_are_proportional_and_refused_items_are_listed_not_sampled(tmp_path):
    out = do_draw(tmp_path, big_run(tmp_path), n=70)  # displayed: fully 120, partial 20
    manifest = manifest_of(out)
    assert manifest["strata"]["fully"]["displayed"] == 120 and manifest["strata"]["fully"]["sampled"] == 60
    assert manifest["strata"]["partial"]["sampled"] == 10
    assert sum(s["calibration"] for s in manifest["strata"].values()) == 50
    assert manifest["refused_items"] == {"count": 4, "claims": 0, "question_ids": [f"qr{n}" for n in range(4)]}
    assert not any(r["question_id"].startswith("qr") for r in read(out / "key.csv"))


def test_parse_failure_items_never_enter_the_blind_file_and_are_listed(tmp_path):
    out = do_draw(tmp_path, big_run(tmp_path), n=400)
    assert "qbad" not in (out / "blind.csv").read_text(encoding="utf-8-sig")
    assert json.loads((out / "excluded.json").read_text(encoding="utf-8"))["parse_failures"] == {"checker": ["qbad"]}


def test_blind_and_calibration_bytes_carry_no_rung_verdict_or_status(tmp_path):
    out = do_draw(tmp_path, big_run(tmp_path))
    for name in ("blind.csv", "calibration.csv"):
        raw = (out / name).read_bytes()
        assert tuple(read(out / name)[0]) == BLIND_COLUMNS
        for needle in (b"V6_shadow", b"rung", b"runtime_verdict", b"shadow", b"grounded", b"unsupported",
                       b"fully", b"partial", b"answer_status", RUN_ID.encode()):
            assert needle not in raw, (name, needle)
    rows = read(out / "blind.csv")
    assert [r["sample_id"] for r in rows] == [f"S{n:04d}" for n in range(1, len(rows) + 1)]
    assert all(not r["grader_id"] and not r["claim_label"] and not r["note"] for r in rows)
    assert [r["claim_id"] for r in rows] != sorted(r["claim_id"] for r in rows)  # shuffled


def test_the_key_joins_run_status_and_the_shadow_verdict(tmp_path):
    out = do_draw(tmp_path, big_run(tmp_path), n=400)
    key = read(out / "key.csv")
    assert tuple(key[0]) == KEY_COLUMNS and {r["sample_id"] for r in key} == {out.name}
    row = next(r for r in key if r["claim_id"] == "qf000:c1")
    assert (row["run_id"], row["record_claim_id"], row["answer_status"], row["runtime_verdict"], row["rung"]) == (
        RUN_ID, "c1", "fully", "unsupported", "V6_shadow")
    assert next(r for r in key if r["claim_id"] == "qp000:c0")["runtime_verdict"] == ""  # no shadow verdict


def test_the_blind_file_holds_the_nfc_article_text_not_the_chunk_text(tmp_path):
    runs = write_run(tmp_path, [make_item("q1", "fully", [make_claim("c1", "1", extra=("2", "1"))])])
    row = read(do_draw(tmp_path, runs, n=400) / "blind.csv")[0]
    text = row["cited_article_text"]
    assert text == unicodedata.normalize("NFC", text)
    assert row["claim_text"] == unicodedata.normalize("NFC", row["claim_text"])
    assert "Nội dung đầy đủ số 1" in text and "Nội dung đầy đủ số 2" in text
    assert text.count("Nội dung đầy đủ số 1") == 1 and sample.ARTICLE_SEPARATOR in text
    assert row["citation_chunk_ids"] == "chunk-1-short;chunk-2-short;chunk-1-short"


def test_an_unresolvable_article_exits_1_naming_the_claim_id(tmp_path):
    runs = write_run(tmp_path, [make_item("q1", "fully", [make_claim("c1", "99")])])
    with pytest.raises(MetricsError) as err:
        do_draw(tmp_path, runs)
    assert err.value.code == "article_unresolvable" and "claim_id=q1:c1" in str(err.value)


def test_claim_ids_are_composite_because_record_ids_repeat(tmp_path):
    runs = write_run(tmp_path, [make_item("q1", "fully", [make_claim("c1")]),
                                make_item("q2", "fully", [make_claim("c1")])])
    assert [r["claim_id"] for r in read(do_draw(tmp_path, runs, n=400) / "key.csv")] == ["q1:c1", "q2:c1"]


def test_drawing_over_an_existing_sample_exits_1_and_keeps_its_files(tmp_path):
    runs = big_run(tmp_path)
    out = do_draw(tmp_path, runs)
    before = (out / "key.csv").read_bytes()
    with pytest.raises(MetricsError) as err:
        do_draw(tmp_path, runs)
    assert err.value.code == "sample_exists" and (out / "key.csv").read_bytes() == before


def test_an_explicit_verdicts_path_that_is_not_a_file_exits_1(tmp_path):
    with pytest.raises(MetricsError) as err:
        do_draw(tmp_path, big_run(tmp_path), verdicts=tmp_path / "nope.json")
    assert err.value.code == "verdicts_not_found"


def test_sample_id_names_the_folder_and_avoids_a_collision_with_the_default(tmp_path):
    runs = big_run(tmp_path)
    default = do_draw(tmp_path, runs, seed=7)
    assert default.name == "V6_shadow-seed7"
    named = draw(RUN_ID, 7, 40, 50, None, "test-V6_shadow-seed7", runs_dir=runs,
                 out_root=tmp_path / "samples", index=article_index())
    assert named.name == "test-V6_shadow-seed7" and manifest_of(named)["sample_id"] == "test-V6_shadow-seed7"
    assert {r["sample_id"] for r in read(named / "key.csv")} == {"test-V6_shadow-seed7"}
    with pytest.raises(MetricsError) as err:
        draw(RUN_ID, 7, 40, 50, None, "test-V6_shadow-seed7", runs_dir=runs,
             out_root=tmp_path / "samples", index=article_index())
    assert err.value.code == "sample_exists"
