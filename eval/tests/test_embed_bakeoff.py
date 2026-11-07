"""Embedding bake-off: offline tests only (no network, no database)."""
import json
import math

import httpx
import pytest

import embed_bakeoff as eb
from rag.ingest.stages import EmbedCache, _text_key
from rag.ports import EmbedderUnavailable

SECRET = "sk-test-secret-value"


# ---- helpers --------------------------------------------------------------- #
def unit(*coords):
    vec = list(coords) + [0.0] * (eb.DIMENSION - len(coords))
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec]


def chunk(cid, text, law="L1", art=("1",), eff="2020-01-01", exp=None, counts=None, dl=3):
    return {"chunk_id": cid, "law_id": law, "article_ids": list(art), "effective_date": eff,
            "expiry_date": exp, "text": text, "dl": dl, "counts": counts or {}}


class FakeEmbedder:
    def __init__(self, fail=0, dim=eb.DIMENSION):
        self.calls, self.fail, self.dim = [], fail, dim

    def embed(self, texts):
        self.calls.append(list(texts))
        if self.fail:
            self.fail -= 1
            raise EmbedderUnavailable("boom")
        if self.dim == eb.DIMENSION:
            return [unit(1.0, float(len(t))) for t in texts]
        return [[1.0] * self.dim for _ in texts]


# ---- secrets --------------------------------------------------------------- #
def test_resolve_key_prefers_environment_then_dotenv_and_names_only_when_missing(tmp_path):
    assert eb.resolve_key("DEEPINFRA_API_KEY", {"DEEPINFRA_API_KEY": SECRET}, None) == SECRET
    envfile = tmp_path / "dotenv"
    envfile.write_text(f"OPENAI_API_KEY='{SECRET}'\n", encoding="utf-8")
    assert eb.resolve_key("OPENAI_API_KEY", {}, envfile) == SECRET
    with pytest.raises(eb.CliError) as err:
        eb.resolve_key("DEV_DATABASE_URL", {}, envfile)
    assert str(err.value) == "DEV_DATABASE_URL is not set" and err.value.exit_code == 2


def test_missing_key_exits_2_naming_only_the_variable(tmp_path, capsys):
    code = eb.main(["--cache-dir", str(tmp_path), "--env-file", str(tmp_path / "none"), "probe"], environ={})
    assert code == 2
    assert "DEEPINFRA_API_KEY" in capsys.readouterr().err


# ---- vectors --------------------------------------------------------------- #
def test_truncate_normalize_cuts_to_dimension_and_unit_norm():
    out = eb.truncate_normalize([3.0, 4.0] + [0.0] * (eb.DIMENSION - 2) + [9.0] * 10)
    assert len(out) == eb.DIMENSION and out[:2] == pytest.approx([0.6, 0.8])
    with pytest.raises(ValueError):
        eb.truncate_normalize([1.0] * 10)


def test_query_prefix_only_for_qwen():
    assert eb.query_text("qwen", "Q?").startswith("Instruct:") and eb.query_text("qwen", "Q?").endswith("Query:Q?")
    assert eb.query_text("bge", "Q?") == "Q?" and eb.query_text("openai", "Q?") == "Q?"


# ---- embed cache: normal run, re-run, failure ------------------------------ #
def test_embed_missing_then_rerun_makes_no_api_call_and_truncates_wide_vectors():
    cache, texts = EmbedCache(), ["a", "bb", "a"]
    stats = eb.embed_missing(texts, cache, FakeEmbedder(dim=eb.DIMENSION + 5))
    assert stats["embedded"] == 2 and len(cache) == 2
    assert all(len(cache.get(_text_key(t))) == eb.DIMENSION for t in ("a", "bb"))
    again = FakeEmbedder()
    assert eb.embed_missing(texts, cache, again)["calls"] == 0 and again.calls == []


def test_embed_missing_provider_failure_keeps_cache_saves_and_resumes():
    cache, saved = EmbedCache(), []
    with pytest.raises(EmbedderUnavailable):
        eb.embed_missing(["x"], cache, FakeEmbedder(fail=eb.RETRIES), save=lambda: saved.append(1),
                         sleep=lambda s: None)
    assert saved == [1] and len(cache) == 0
    resume = FakeEmbedder()
    eb.embed_missing(["x"], cache, resume, save=lambda: saved.append(2), sleep=lambda s: None)
    assert len(cache) == 1 and len(resume.calls) == 1


def test_overlong_chunk_is_embedded_alone_and_token_usage_recorded():
    meter, long_tokens = eb.Meter(), {}
    meter.last = 9000
    big = "x" * (eb.SUSPECT_CHARS + 1)
    eb.embed_missing(["a", big, "b"], EmbedCache(), FakeEmbedder(), meter=meter, long_tokens=long_tokens)
    assert long_tokens == {_text_key(big): 9000}
    assert [len(b) for b in eb._batches(["a", big, "b"])] == [1, 1, 1]


def test_cmd_embed_failure_exits_4_and_rerun_resumes(tmp_path):
    snapshot = {"chunks": [chunk("c1", "t1")], "questions": [{"id": "q1", "question": "Q"}]}
    (tmp_path / "prepare.json").write_text(json.dumps(snapshot), encoding="utf-8")
    (tmp_path / "probe.json").write_text(
        json.dumps({"bge": {"dimensions_honoured": True, "native_dim": 1024}}), encoding="utf-8")
    env = {"DEEPINFRA_API_KEY": SECRET}
    argv = ["--cache-dir", str(tmp_path), "--env-file", str(tmp_path / "none"), "embed", "--arm", "bge"]
    failing = FakeEmbedder(fail=99)
    assert eb.main(argv, environ=env, embedder_factory=lambda *a: failing, sleep=lambda s: None) == 4
    assert eb.main(argv, environ=env, embedder_factory=lambda *a: FakeEmbedder()) == 0

    def no_call(*a):
        pytest.fail("API call on re-run")

    class NoCallEmbedder:
        embed = staticmethod(no_call)

    assert eb.main(argv, environ=env, embedder_factory=lambda *a: NoCallEmbedder()) == 0
    meta = json.loads((tmp_path / "embed-bge.meta.json").read_text(encoding="utf-8"))
    assert meta["truncated_client_side"] is False and SECRET not in json.dumps(meta)


# ---- text drift ------------------------------------------------------------ #
def test_check_seed_hits_exit_2_with_count_and_first_chunk_id():
    seed = EmbedCache()
    seed.put(_text_key("known"), unit(1.0))
    chunks = [chunk("c1", "known"), chunk("c2", "drift"), chunk("c3", "drift2")]
    with pytest.raises(eb.CliError) as err:
        eb.check_seed_hits(chunks, seed)
    assert "2 of 3" in str(err.value) and "c2" in str(err.value) and err.value.exit_code == 2
    assert eb.check_seed_hits(chunks[:1], seed) == 1


# ---- probe ----------------------------------------------------------------- #
def test_probe_reports_dims_and_whether_dimensions_is_honoured_without_secrets(tmp_path, capsys):
    def post(url, body, key):
        assert key == SECRET
        dims = 4096 if body["model"].startswith("Qwen") else eb.DIMENSION  # Qwen ignores `dimensions`
        return httpx.Response(200, json={"data": [{"embedding": [0.1] * dims}], "usage": {"prompt_tokens": 7}})

    args = eb.build_parser().parse_args(["--cache-dir", str(tmp_path), "probe"])
    result = eb.cmd_probe(args, {"DEEPINFRA_API_KEY": SECRET}, None, post)
    assert result["bge"]["dimensions_honoured"] is True
    assert result["qwen"]["dimensions_honoured"] is False and result["qwen"]["native_dim"] == 4096
    assert SECRET not in capsys.readouterr().out + (tmp_path / "probe.json").read_text(encoding="utf-8")


# ---- retrieval pieces ------------------------------------------------------ #
def test_rrf_fuse_scores_by_reciprocal_rank_with_pool_limit():
    fused = eb.rrf_fuse([[0, 1, 2], [2, 1]], k=60, limit=2)
    assert fused == [2, 1]  # 2: 1/63+1/61 ; 1: 1/62+1/62 ; 0: 1/61
    assert eb.rrf_fuse([[0], []], limit=50) == [0]
    assert len(eb.rrf_fuse([list(range(100)), list(range(100, 200))])) == eb.POOL


def test_date_window_is_inclusive_of_expiry_and_excludes_future_and_expired():
    chunks = [chunk("a", "t", eff="2020-01-01"), chunk("b", "t", eff="2025-06-02"),
              chunk("c", "t", eff="2020-01-01", exp="2025-05-31"), chunk("d", "t", eff="2020-01-01", exp="2025-06-01")]
    assert eb.window_mask(chunks, "2025-06-01").tolist() == [True, False, False, True]


def test_dense_rank_masks_and_orders_by_cosine():
    import numpy as np

    matrix = np.asarray([unit(1.0), unit(1.0, 1.0), unit(0.0, 1.0)], dtype=np.float32)
    mask = np.asarray([True, True, False])
    assert eb.dense_rank(unit(1.0, 0.1), matrix, mask, 10) == [0, 1]


def test_sparse_query_uses_in_memory_vocab_and_live_df_and_ranks_bm25():
    import numpy as np
    from rag.text import tokenize

    chunks = [chunk("a", "t", counts={"1": 2}, dl=2), chunk("b", "t", counts={"1": 1, "2": 1}, dl=2),
              chunk("c", "t", counts={"2": 1}, dl=1)]
    term = tokenize("thuế", eb.TOKENIZER)[0]
    questions = [{"id": "q", "question": "thuế"}, {"id": "oov", "question": "xyzzy"}]
    eb.attach_sparse(questions, {term: 1}, chunks)
    assert questions[0]["sparse"]["indices"] == [1] and questions[0]["sparse"]["values"][0] > 0
    assert questions[1]["sparse"] is None
    postings = eb.build_postings(chunks, {"k1": 1.2, "b": 0.75, "avgdl": 1.5})
    mask = np.asarray([True, True, True])
    assert eb.sparse_rank(questions[0]["sparse"], postings, mask, 100) == [0, 1]
    assert eb.sparse_rank(None, postings, mask, 100) == []


def test_retrieve_arm_hybrid_combines_both_legs():
    import numpy as np

    chunks = [chunk(f"c{i}", "t", counts={"1": 1}) for i in range(3)]
    matrix = np.asarray([unit(1.0), unit(0.0, 1.0), unit(0.0, 0.0, 1.0)], dtype=np.float32)
    q = {"id": "q", "question_date": "2025-06-01", "sparse": {"indices": [1], "values": [1.0]}}
    postings = {1: [(2, 5.0), (1, 1.0)]}
    out = eb.retrieve_arm(chunks, matrix, {"q": unit(1.0)}, [q], postings)
    assert out["dense"]["q"][0] == 0 and out["hybrid"]["q"][0] in (0, 2) and set(out["hybrid"]["q"]) == {0, 1, 2}


# ---- scoring and decision -------------------------------------------------- #
GOLD = {"q1": [{"law_id": "L1", "article_id": "1"}], "q2": [{"law_id": "L1", "article_id": "2"}]}


def test_score_ranking_recall_mrr_and_hit():
    chunks = [chunk("a", "t", art=("1",)), chunk("b", "t", art=("9",)), chunk("c", "t", art=("2",))]
    scored = eb.score_ranking(eb.as_run({"q1": [1, 0], "q2": [1]}, chunks), GOLD)
    assert scored["q1"] == {"recall5": 1.0, "mrr10": 0.5, "recall50": 1.0, "hit50": 1.0}
    assert scored["q2"]["recall50"] == 0.0 and scored["q2"]["hit50"] == 0.0
    assert eb.mean_of(scored)["n"] == 2


def vec(hits, n=484):
    return [1.0 if i < hits else 0.0 for i in range(n)]


def test_decision_picks_qwen_when_delta_and_ci_clear():
    d = eb.decide(vec(330), vec(300), vec(330))
    assert d["picked"] == "qwen" and d["outcome"] == "adopt_qwen" and d["delta_qwen_minus_bge"]["ci_low"] > 0


def test_decision_picks_bge_when_delta_small_or_ci_includes_zero():
    assert eb.decide(vec(305), vec(300), None)["picked"] == "bge"  # +0.010 < 0.02
    noisy = ([1.0, 0.0] * 242)
    other = ([0.0, 1.0] * 242)
    assert eb.decide(noisy, other, None)["picked"] == "bge"  # zero delta


def test_decision_owner_keep_when_pick_trails_3large_by_tolerance():
    assert eb.decide(vec(330), vec(300), vec(484))["outcome"] == "owner_decision_keep"
    assert eb.decide(vec(330), vec(300), vec(335))["outcome"] == "adopt_qwen"


def test_headroom_share_of_v3_misses_with_gold_in_top50():
    baseline = {"per_query": {"q1": {"recall": 0.0}, "q2": {"recall": 0.5}, "q3": {"recall": 1.0},
                              "q4": {"recall": 0.0}}}
    types = {"q1": "follow_up", "q2": "table", "q3": "version", "q4": "alqac"}
    scored = {"bge": {"q1": {"hit50": 1.0, "recall50": 1.0}, "q2": {"hit50": 1.0, "recall50": 0.5},
                      "q3": {"hit50": 1.0, "recall50": 1.0}, "q4": {"hit50": 0.0, "recall50": 0.0}}}
    h = eb.headroom(baseline, scored, types)
    assert h["ids"] == ["q1", "q2"] and h["arms"]["bge"] == {"any_gold_in_top50": 1.0, "all_gold_in_top50": 0.5}


# ---- inputs and end to end ------------------------------------------------- #
def test_load_questions_skips_unanswerable_and_rejects_blank_date(tmp_path):
    dev = tmp_path / "dev.json"
    items = [{"id": "q1", "question": "Q", "question_type": "alqac", "question_date": "2025-06-01",
              "evidence": [{"law_id": "15/2015/QH13", "article_id": "1"}]},
             {"id": "q2", "question": "U", "question_type": "x", "question_date": "2025-06-01", "evidence": []}]
    dev.write_text(json.dumps(items), encoding="utf-8")
    rows, gold = eb.load_questions(dev)
    assert [r["id"] for r in rows] == ["q1"] and set(gold) == {"q1"}
    items[0]["question_date"] = ""
    dev.write_text(json.dumps(items), encoding="utf-8")
    with pytest.raises(eb.CliError):
        eb.load_questions(dev)


def test_compute_arms_and_report_end_to_end():
    chunks = [chunk("a", "ta", art=("1",), counts={"1": 1}), chunk("b", "tb", art=("2",), counts={"1": 1})]
    questions = [
        {"id": "q1", "question": "Q1", "question_type": "alqac", "question_date": "2025-06-01", "sparse": None},
        {"id": "q2", "question": "Q2", "question_type": "self", "question_date": "2025-06-01", "sparse": None}]
    gold = {"q1": [{"law_id": "L1", "article_id": "1"}], "q2": [{"law_id": "L1", "article_id": "2"}]}
    snapshot = {"chunks": chunks, "questions": questions, "bm25": {"k1": 1.2, "b": 0.75, "avgdl": 3.0},
                "suspect_long_chunk_ids": []}

    def cache_for(arm):
        cache, prefix = EmbedCache(), eb.ARMS[arm][5]
        cache.put(_text_key("ta"), unit(1.0))
        cache.put(_text_key("tb"), unit(0.0, 1.0))
        cache.put(_text_key(prefix + "Q1"), unit(1.0))
        cache.put(_text_key(prefix + "Q2"), unit(0.0, 1.0))
        return cache

    arms = eb.compute_arms(snapshot, cache_for, lambda: cache_for("openai"), gold)
    assert arms["bge"]["dense"]["q1"]["recall5"] == 1.0
    metas = {a: {"context_limit_tokens": 8192, "overlong_chunk_ids": [], "tokens": 1000} for a in arms}
    probe = {a: {"native_dim": 1024, "dimensions_honoured": True} for a in eb.CANDIDATES}
    report = eb.build_report(arms, questions, gold, snapshot, metas, probe, None, "2026-11-08")
    assert report["n"] == 2 and report["arms"]["qwen"]["hybrid"]["alqac"]["n"] == 1
    assert report["decision"]["outcome"] in {"adopt_bge", "adopt_qwen", "owner_decision_keep"}
    markdown = eb.render_markdown(report)
    assert "n = 2" in markdown and "Outcome" in markdown


def test_compute_arms_reports_missing_vectors_as_exit_2():
    snapshot = {"chunks": [chunk("a", "ta")], "questions": [], "bm25": {"k1": 1.2, "b": 0.75, "avgdl": 3.0}}
    with pytest.raises(eb.CliError) as err:
        eb.compute_arms(snapshot, lambda arm: EmbedCache(), EmbedCache, {})
    assert err.value.exit_code == 2 and "embed --arm" in str(err.value)


# ---- DB selection and read-only session ------------------------------------ #
def test_connect_read_only_sets_server_option_and_driver_flag():
    seen = {}

    class Conn:
        read_only = False

    def fake_connect(dsn, **kwargs):
        seen.update(dsn=dsn, **kwargs)
        return Conn()

    conn = eb.connect_read_only("dsn-value", fake_connect)
    assert seen["options"] == "-c default_transaction_read_only=on" and conn.read_only is True


def test_db_env_flag_defaults_to_dev_variable_and_default_dotenv_is_a_plain_repo_path(tmp_path):
    base = ["--cache-dir", str(tmp_path), "prepare"]
    assert eb.build_parser().parse_args(base).db_env == "DEV_DATABASE_URL"
    assert eb.build_parser().parse_args([*base, "--db-env", "DATABASE_URL"]).db_env == "DATABASE_URL"
    assert eb.DEFAULT_ENV_FILE.parent == eb._REPO_ROOT


def test_prepare_missing_db_variable_exits_2_and_connection_failure_hides_value(tmp_path, capsys):
    dev = tmp_path / "dev.json"
    dev.write_text(json.dumps([{"id": "q1", "question": "Q", "question_type": "a", "question_date": "2025-06-01",
                                "evidence": [{"law_id": "15/2015/QH13", "article_id": "1"}]}]), encoding="utf-8")
    seed = EmbedCache()
    seed.put("k", unit(1.0))
    seed.save(tmp_path / "seed.json", provider="openai", model="text-embedding-3-large", dimension=eb.DIMENSION)
    argv = ["--cache-dir", str(tmp_path), "--env-file", str(tmp_path / "none"), "--dev", str(dev),
            "--seed-cache", str(tmp_path / "seed.json"), "prepare", "--db-env", "OTHER_DB"]
    assert eb.main(argv, environ={}) == 2
    assert "OTHER_DB is not set" in capsys.readouterr().err

    def boom(dsn):
        raise RuntimeError(f"cannot connect to {dsn}")

    assert eb.main(argv, environ={"OTHER_DB": "postgres://user:pw@host/db"}, open_db=boom) == 4
    err = capsys.readouterr().err
    assert "pw" not in err and "host" not in err and "RuntimeError" in err


def test_embedded_text_matches_production_chunk_property():
    import uuid
    from rag.ingest.chunk import Chunk

    for crumb in ("Luật A > Điều 1", ""):
        c = Chunk(uuid.uuid4(), uuid.uuid4(), "article_bc", 0, ["1"], [], crumb, "t", "body", 1, 1)
        assert eb.embedded_text(crumb, "body") == c.embedded_text


def test_unavailable_reference_arm_is_reported_not_fabricated():
    chunks = [chunk("a", "ta", art=("1",)), chunk("b", "tb", art=("2",))]
    questions = [
        {"id": "q1", "question": "Q1", "question_type": "alqac", "question_date": "2025-06-01", "sparse": None},
        {"id": "q2", "question": "Q2", "question_type": "self", "question_date": "2025-06-01", "sparse": None}]
    gold = {"q1": [{"law_id": "L1", "article_id": "1"}], "q2": [{"law_id": "L1", "article_id": "2"}]}
    snapshot = {"chunks": chunks, "questions": questions, "bm25": {"k1": 1.2, "b": 0.75, "avgdl": 3.0},
                "suspect_long_chunk_ids": []}

    def cache_for(arm):
        cache, prefix = EmbedCache(), eb.ARMS[arm][5]
        cache.put(_text_key("ta"), unit(1.0))
        cache.put(_text_key("tb"), unit(0.0, 1.0))
        if arm != "openai":  # no question vectors for the reference arm
            cache.put(_text_key(prefix + "Q1"), unit(1.0))
            cache.put(_text_key(prefix + "Q2"), unit(0.0, 1.0))
        return cache

    arms = eb.compute_arms(snapshot, cache_for, lambda: cache_for("openai"), gold)
    assert "unavailable" in arms["openai"] and "missing query vector" in arms["openai"]["unavailable"]
    metas = {a: {"context_limit_tokens": 8192, "overlong_chunk_ids": [], "tokens": 1} for a in eb.CANDIDATES}
    probe = {a: {"native_dim": 1024, "dimensions_honoured": True} for a in eb.CANDIDATES}
    report = eb.build_report(arms, questions, gold, snapshot, metas, probe, None, "2026-11-08",
                             reference_note="3-large arm unavailable (OpenAI 401)")
    d = report["decision"]
    assert d["reference_primary"] is None and d["outcome"] in {"adopt_bge", "adopt_qwen"}
    assert d["provisional"] is True
    assert "(provisional: 3-large check not evaluated)" in eb.render_markdown(report)
    assert d["reference_check"] == "not_evaluated: 3-large arm unavailable (OpenAI 401)"
    assert "unavailable" in report["arms"]["openai"]
    assert "not_evaluated" in eb.render_markdown(report)


# ---- fetch_snapshot and the score command ----------------------------------- #
class FakeConn:
    def __init__(self, chunk_rows, bm25_row, vocab_rows):
        self.chunk_rows, self.bm25_row, self.vocab_rows = chunk_rows, bm25_row, vocab_rows

    def execute(self, sql, params=None):
        rows = {"chunks": self.chunk_rows, "corpus_versions": [self.bm25_row] if self.bm25_row else [],
                "vocab": self.vocab_rows}
        key = next(k for k in rows if f"public.{k}" in sql)

        class Result:
            def fetchall(_):
                return rows[key]

            def fetchone(_):
                return rows[key][0] if rows[key] else None
        return Result()


def test_fetch_snapshot_maps_rows_and_rejects_missing_or_empty_bm25_row():
    from datetime import date

    row = ("cid-1", "15/2015/QH13", ["1", "2"], date(2020, 1, 1), None, "body", 7, {"3": 2}, "Luật > Điều 1")
    snap = eb.fetch_snapshot(FakeConn([row], (1.2, 0.75, 9.5), [("thuế", 3)]), [{"id": "q", "question": "zzz"}])
    c = snap["chunks"][0]
    assert (c["chunk_id"], c["law_id"], c["article_ids"]) == ("cid-1", "15/2015/QH13", ["1", "2"])
    assert c["effective_date"] == "2020-01-01" and c["expiry_date"] is None
    assert c["dl"] == 7 and c["counts"] == {"3": 2} and c["text"] == eb.embedded_text("Luật > Điều 1", "body")
    assert snap["bm25"] == {"k1": 1.2, "b": 0.75, "avgdl": 9.5}
    dated = (*row[:4], date(2021, 5, 31), *row[5:])
    assert eb.fetch_snapshot(FakeConn([dated], (1.2, 0.75, 9.5), []), [])["chunks"][0]["expiry_date"] == "2021-05-31"
    for bad in (None, (1.2, 0.75, 0)):
        with pytest.raises(eb.CliError):
            eb.fetch_snapshot(FakeConn([row], bad, []), [])


def _score_workspace(tmp_path, snapshot_ids=("q1", "q2")):
    law = "15/2015/QH13"
    dev = tmp_path / "dev.json"
    dev.write_text(json.dumps([
        {"id": i, "question": f"Q{n}", "question_type": "alqac" if n == 1 else "self", "question_date": "2025-06-01",
         "evidence": [{"law_id": law, "article_id": str(n)}]} for n, i in enumerate(("q1", "q2"), start=1)]),
        encoding="utf-8")
    chunks = [chunk("a", "ta", law=law, art=("1",), counts={"1": 1}), chunk("b", "tb", law=law, art=("2",))]
    snapshot = {"chunks": chunks, "bm25": {"k1": 1.2, "b": 0.75, "avgdl": 3.0}, "suspect_long_chunk_ids": [],
                "questions": [{"id": i, "sparse": {"indices": [1], "values": [1.0]} if i == "q1" else None}
                              for i in snapshot_ids]}
    (tmp_path / "prepare.json").write_text(json.dumps(snapshot), encoding="utf-8")
    (tmp_path / "probe.json").write_text(json.dumps(
        {a: {"native_dim": 1024, "dimensions_honoured": True} for a in eb.CANDIDATES}), encoding="utf-8")
    for arm in eb.CANDIDATES:
        cache, prefix = EmbedCache(), eb.ARMS[arm][5]
        for text, v in (("ta", unit(1.0)), ("tb", unit(0.0, 1.0)), (prefix + "Q1", unit(1.0)),
                        (prefix + "Q2", unit(0.0, 1.0))):
            cache.put(_text_key(text), v)
        eb.save_arm_cache(cache, tmp_path, arm)
        (tmp_path / f"embed-{arm}.meta.json").write_text(json.dumps(
            {"tokens": 10, "context_limit_tokens": 8192, "overlong_chunk_ids": []}), encoding="utf-8")
    runs = tmp_path / "runs"
    return ["--cache-dir", str(tmp_path), "--dev", str(dev), "score", "--date", "2026-11-08",
            "--baseline", str(tmp_path / "none.json"), "--runs-dir", str(runs)], runs


def test_cmd_score_writes_both_reports_and_merges_snapshot_sparse(tmp_path, monkeypatch):
    argv, runs = _score_workspace(tmp_path)
    captured = {}
    original = eb.compute_arms

    def spy(snapshot, *args):
        captured["questions"] = snapshot["questions"]
        return original(snapshot, *args)

    monkeypatch.setattr(eb, "compute_arms", spy)
    assert eb.main(argv, environ={}) == 0
    assert (runs / "embed-bakeoff-2026-11-08.json").is_file() and (runs / "embed-bakeoff-2026-11-08.md").is_file()
    by_id = {q["id"]: q for q in captured["questions"]}
    assert by_id["q1"]["sparse"] == {"indices": [1], "values": [1.0]} and by_id["q2"]["sparse"] is None
    assert by_id["q1"]["question"] == "Q1"  # Dev fields merged with the snapshot's sparse query
    assert json.loads((runs / "embed-bakeoff-2026-11-08.json").read_text(encoding="utf-8"))["decision"]["provisional"]


def test_cmd_score_exits_2_when_snapshot_and_dev_ids_differ(tmp_path, capsys):
    argv, runs = _score_workspace(tmp_path, snapshot_ids=("q2", "q1"))
    assert eb.main(argv, environ={}) == 2
    assert "re-run prepare" in capsys.readouterr().err and not runs.exists()
