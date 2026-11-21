"""Story 3.2b ask gate: the AD-12/AD-19 privilege matrix on the raw JSON body."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from rag.effective import today_ict

from app.ask_gate import Privilege, ResolvedAsk, privilege_for, resolve_ask
from app.errors import ApiErrorResponse
from rag.config import PresetMeta, load_rungs
from rag.contracts import ApiErrorCode, QuestionDateSource, Rung


@pytest.fixture(scope="module")
def registry():
    return load_rungs()


EVAL_MODE = {"options": [{"key": "A", "text": "Một"}, {"key": "B", "text": "Hai"}]}


def _body(**overrides):
    return {"question": "Luật này quy định gì?", **overrides}


@pytest.mark.parametrize(
    "role, eval_key, expected",
    [
        (None, False, Privilege.none),
        ("viewer", False, Privilege.none),
        ("editor", False, Privilege.admin),
        ("admin", False, Privilege.admin),
        ("editor", True, Privilege.eval),
        ("admin", True, Privilege.eval),
        (None, True, Privilege.eval),
    ],
)
def test_privilege_mapping(role, eval_key, expected):
    assert privilege_for(role, eval_key=eval_key) is expected


def test_unprivileged_eval_fields_are_overridden_and_reported(registry):
    resolved = resolve_ask(
        _body(rung="V3", question_date="2020-01-01", debug=True),
        Privilege.none,
        registry,
    )
    assert resolved.rung is Rung.prod
    assert resolved.config == registry["prod"]
    assert resolved.corpus_version == "live"
    assert resolved.question_date == today_ict()
    assert resolved.question_date_source is QuestionDateSource.today
    assert resolved.debug is False
    assert resolved.stop_after is None
    assert resolved.stage_cache is False
    assert resolved.ignored is True
    assert resolved.ignored_fields == ("debug", "question_date", "rung")
    assert "2020-01-01" not in resolved.model_dump_json()
    assert "2020-01-01" not in repr(resolved)


def test_unprivileged_eval_mode_and_corpus_version_are_ignored(registry):
    resolved = resolve_ask(
        _body(
            corpus_version="v2",
            eval_mode=EVAL_MODE,
            stage_cache=True,
        ),
        Privilege.none,
        registry,
    )
    assert resolved.corpus_version == "live"
    assert resolved.stage_cache is False
    assert resolved.ignored_fields == (
        "corpus_version",
        "eval_mode",
        "stage_cache",
    )


@pytest.mark.parametrize(
    "body",
    [
        {"question": "Hỏi?"},
        {"question": "Hỏi?", "rung": "prod"},
        {"question": "Hỏi?", "debug": False, "corpus_version": "live"},
    ],
)
def test_unprivileged_defaults_report_nothing_ignored(registry, body):
    resolved = resolve_ask(body, Privilege.none, registry)
    assert resolved.ignored is False
    assert resolved.ignored_fields == ()
    assert resolved.rung is Rung.prod


def test_unprivileged_stop_after_is_ignored(registry):
    resolved = resolve_ask(_body(stop_after="rerank"), Privilege.none, registry)
    assert resolved.stop_after is None
    assert resolved.ignored is True
    assert "stop_after" in resolved.ignored_fields


def test_editor_privilege_behaves_like_admin(registry):
    assert privilege_for("editor", eval_key=False) is Privilege.admin
    resolved = resolve_ask(
        _body(rung="V3", debug=True, stop_after="rerank"),
        privilege_for("editor", eval_key=False),
        registry,
    )
    assert resolved.rung is Rung.V3
    assert resolved.config == registry["V3"]
    assert resolved.debug is True
    assert resolved.stop_after is None
    assert resolved.ignored_fields == ("stop_after",)


def test_admin_honours_ask_fields_but_not_eval_only_fields(registry):
    resolved = resolve_ask(
        _body(
            rung="V3",
            corpus_version="v2",
            question_date="2020-01-01",
            debug=True,
            stop_after="rerank",
            stage_cache=True,
        ),
        Privilege.admin,
        registry,
    )
    assert resolved.rung is Rung.V3
    assert resolved.corpus_version == "v2"
    assert resolved.question_date.isoformat() == "2020-01-01"
    assert resolved.question_date_source is QuestionDateSource.request
    assert resolved.debug is True
    assert resolved.stop_after is None
    assert resolved.stage_cache is False
    assert resolved.ignored is True
    assert resolved.ignored_fields == ("stage_cache", "stop_after")


@pytest.mark.parametrize("privilege", [Privilege.admin, Privilege.eval])
def test_a_privileged_caller_eval_mode_reaches_the_resolved_ask(registry, privilege):
    resolved = resolve_ask(_body(eval_mode=EVAL_MODE), privilege, registry)
    assert [(o.key, o.text) for o in resolved.eval_mode.options] == [("A", "Một"), ("B", "Hai")]
    assert "eval_mode" not in resolved.ignored_fields


@pytest.mark.parametrize("privilege", [Privilege.none, Privilege.admin, Privilege.eval])
def test_without_eval_mode_the_resolved_ask_has_none(registry, privilege):
    assert resolve_ask(_body(), privilege, registry).eval_mode is None


def test_an_unprivileged_eval_mode_is_dropped_and_listed(registry):
    resolved = resolve_ask(_body(eval_mode=EVAL_MODE), Privilege.none, registry)
    assert resolved.eval_mode is None
    assert resolved.ignored_fields == ("eval_mode",)


@pytest.mark.parametrize(
    "options",
    [[{"key": "A", "text": "x"}], [{"key": "A", "text": "x"}, {"key": "A", "text": "y"}], ["A", "B"]],
)
def test_a_malformed_eval_mode_is_a_validation_error(registry, options):
    with pytest.raises(ValidationError):
        resolve_ask(_body(eval_mode={"options": options}), Privilege.eval, registry)


def test_admin_falsey_eval_only_fields_are_not_reported_ignored(registry):
    resolved = resolve_ask(
        _body(rung="V3", stop_after=None, stage_cache=False),
        Privilege.admin,
        registry,
    )
    assert resolved.ignored is False
    assert resolved.ignored_fields == ()


def test_eval_key_honours_every_field(registry):
    resolved = resolve_ask(
        _body(
            rung="V3",
            corpus_version="v2",
            question_date="2020-01-01",
            debug=True,
            stop_after="rerank",
            stage_cache=True,
            question_id="q-001",
        ),
        Privilege.eval,
        registry,
    )
    assert resolved.question_id == "q-001"
    assert resolved.eval_privileged is True
    assert resolved.rung is Rung.V3
    assert resolved.corpus_version == "v2"
    assert resolved.question_date.isoformat() == "2020-01-01"
    assert resolved.question_date_source is QuestionDateSource.request
    assert resolved.debug is True
    assert resolved.stop_after == "rerank"
    assert resolved.stage_cache is True
    assert resolved.ignored is False
    assert resolved.ignored_fields == ()


@pytest.mark.parametrize("name", ["B0", "B_thr", "B_prompt"])
def test_admin_cannot_use_the_baseline_presets(registry, name):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(rung=name), Privilege.admin, registry)
    assert caught.value.status_code == 409
    assert caught.value.error.code is ApiErrorCode.rung_not_available


@pytest.mark.parametrize("name", ["B0", "B_thr", "B_prompt"])
def test_eval_key_can_use_the_baseline_presets(registry, name):
    resolved = resolve_ask(_body(rung=name), Privilege.eval, registry)
    assert resolved.rung.value == name
    assert resolved.config == registry[name]


@pytest.mark.parametrize("name", ["V4", "V5a_v4", "V5b_v4", "V6_v4"])
@pytest.mark.parametrize("privilege", [Privilege.admin, Privilege.eval])
def test_thesis_presets_are_not_available(registry, name, privilege):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(rung=name), privilege, registry)
    assert caught.value.status_code == 409
    assert caught.value.error.code is ApiErrorCode.rung_not_available


def test_unprivileged_thesis_request_falls_back_to_prod(registry):
    resolved = resolve_ask(_body(rung="V4"), Privilege.none, registry)
    assert resolved.rung is Rung.prod
    assert resolved.ignored_fields == ("rung",)


def test_thesis_preset_names_beat_yaml_metadata():
    class FalseMetaRegistry(dict):
        def meta(self, name):
            return PresetMeta(
                name=name, description="Out-of-spec metadata.", thesis_phase=False, tuned=False
            )

    registry = FalseMetaRegistry({member.value: None for member in Rung})
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(rung="V4"), Privilege.eval, registry)
    assert caught.value.error.code is ApiErrorCode.rung_not_available


@pytest.mark.parametrize("privilege", list(Privilege))
@pytest.mark.parametrize("rung", ["V2", "v3", "unknown", 3])
def test_unknown_rung_is_rejected_for_every_privilege(registry, privilege, rung):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(rung=rung), privilege, registry)
    assert caught.value.status_code == 422
    assert caught.value.error.code is ApiErrorCode.unknown_rung


def test_unknown_rung_is_checked_before_request_validation(registry):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask({"rung": "V2", "layout": "fixed"}, Privilege.none, registry)
    assert caught.value.error.code is ApiErrorCode.unknown_rung


def test_a_loose_flag_is_a_validation_error(registry):
    with pytest.raises(ValidationError):
        resolve_ask({**_body(), "layout": "fixed"}, Privilege.none, registry)


def test_resolved_ask_keeps_only_honoured_fields(registry):
    assert set(ResolvedAsk.model_fields) == {
        "question",
        "history",
        "conversation_id",
        "conversation_is_new",
        "domain",
        "rung",
        "config",
        "corpus_version",
        "question_date",
        "question_date_source",
        "debug",
        "stop_after",
        "stage_cache",
        "question_id",
        "eval_mode",
        "eval_privileged",
        "ignored",
        "ignored_fields",
    }
    resolved = resolve_ask(
        _body(history=[{"role": "user", "content": "Trước?"}]),
        Privilege.none,
        registry,
    )
    assert resolved.model_fields_set == set(ResolvedAsk.model_fields)
    with pytest.raises(ValidationError):
        resolved.debug = True


@pytest.mark.parametrize("privilege", list(Privilege))
def test_an_absent_conversation_id_is_generated(registry, privilege):
    resolved = resolve_ask(_body(), privilege, registry)
    assert isinstance(resolved.conversation_id, UUID)
    assert "conversation_id" not in resolved.ignored_fields


@pytest.mark.parametrize("privilege", list(Privilege))
def test_conversation_id_is_honoured_for_every_privilege(registry, privilege):
    supplied = uuid4()
    resolved = resolve_ask(
        _body(conversation_id=str(supplied)), privilege, registry
    )
    assert resolved.conversation_id == supplied
    assert "conversation_id" not in resolved.ignored_fields


def test_a_non_uuid_conversation_id_is_a_validation_error(registry):
    with pytest.raises(ValidationError):
        resolve_ask(_body(conversation_id="not-a-uuid"), Privilege.none, registry)


@pytest.mark.parametrize("question", ["", "   "])
def test_a_blank_question_is_422_invalid_question(registry, question):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(question=question), Privilege.none, registry)
    assert caught.value.status_code == 422
    assert caught.value.error.code is ApiErrorCode.invalid_question


def test_a_2001_character_question_is_422_invalid_question(registry):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(question="x" * 2001), Privilege.none, registry)
    assert caught.value.status_code == 422
    assert caught.value.error.code is ApiErrorCode.invalid_question


def test_a_2000_character_question_is_accepted(registry):
    resolved = resolve_ask(_body(question="x" * 2000), Privilege.none, registry)
    assert len(resolved.question) == 2000


def test_unknown_rung_still_wins_over_an_invalid_question(registry):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(rung="V2", question="x" * 2001), Privilege.none, registry)
    assert caught.value.error.code is ApiErrorCode.unknown_rung


@pytest.mark.parametrize(
    "history",
    [
        [{"role": "user", "content": "A"}] * 4,
        [{"question": "A"}],
        [{"question": "A", "answer": "B"}],
        [{"role": "system", "content": "A"}],
        [{"role": "user", "content": ""}],
    ],
)
def test_bad_history_is_a_validation_error(registry, history):
    with pytest.raises(ValidationError):
        resolve_ask(_body(history=history), Privilege.none, registry)


@pytest.mark.parametrize('privilege', [Privilege.none, Privilege.admin, Privilege.eval])
def test_gate_passes_shared_clock_to_question_date_resolver(registry, privilege):
    from datetime import date, datetime, timezone
    now = datetime(2025, 6, 1, 17, 0, 0, tzinfo=timezone.utc)
    resolved = resolve_ask(_body(), privilege, registry, now=now)
    assert resolved.question_date == date(2025, 6, 2)
    assert resolved.question_date_source is QuestionDateSource.today


def test_stage_cache_without_a_question_id_is_a_standard_422_for_the_eval_key(registry):
    with pytest.raises(ValidationError) as caught:
        resolve_ask(_body(corpus_version="v2", stage_cache=True), Privilege.eval, registry)
    assert [error["loc"] for error in caught.value.errors()] == [("question_id",)]
    assert caught.value.errors()[0]["type"] == "missing"
    # Without the cache a missing id is fine.
    assert resolve_ask(_body(corpus_version="v2"), Privilege.eval, registry).question_id is None


@pytest.mark.parametrize("privilege", [Privilege.none, Privilege.admin])
def test_question_id_is_ignored_unless_the_eval_key_is_present(registry, privilege):
    resolved = resolve_ask(
        _body(question_id="q-001", stage_cache=True), privilege, registry
    )
    assert resolved.question_id is None
    assert resolved.stage_cache is False
    assert resolved.eval_privileged is False
    assert "question_id" in resolved.ignored_fields


def test_question_id_must_be_non_blank_and_bounded(registry):
    for bad in ("", "   ", "x" * 129):
        with pytest.raises(ValidationError):
            resolve_ask(_body(question_id=bad), Privilege.eval, registry)


def test_v6_shadow_is_eval_only(registry):
    with pytest.raises(ApiErrorResponse) as caught:
        resolve_ask(_body(rung="V6_shadow"), Privilege.admin, registry)
    assert caught.value.error.code is ApiErrorCode.rung_not_available
    assert resolve_ask(_body(rung="V6_shadow"), Privilege.eval, registry).rung.value == "V6_shadow"
    anonymous = resolve_ask(_body(rung="V6_shadow"), Privilege.none, registry)
    assert anonymous.rung is Rung.prod and anonymous.ignored_fields == ("rung",)
