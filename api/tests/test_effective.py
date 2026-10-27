"""Golden tests for the canonical effective-status rule (AD-18; AD-13 stores nothing, AD-14 keeps role out)."""

from __future__ import annotations

import ast
import inspect
import zoneinfo
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path

import pytest

import rag.effective
from rag.effective import EffectiveStatus, effective_status_at, today_ict

API_ROOT = Path(__file__).resolve().parents[1]
QUESTION_DATE = date(2025, 6, 1)
STATUS_LITERALS = ("not_yet_in_force", "in_force", "replaced_repealed")


def test_exports_exactly_the_canonical_api():
    assert rag.effective.__all__ == ["effective_status_at", "today_ict", "EffectiveStatus"]


def test_each_member_serializes_to_its_own_name() -> None:
    # The wire values are what 2.6b and the web render; an identity-only suite would not see a typo.
    assert tuple(member.value for member in EffectiveStatus) == STATUS_LITERALS


# ------------------------------------------------------------------ boundaries


@pytest.mark.parametrize(
    ("d", "expected"),
    [
        (date(2023, 12, 31), EffectiveStatus.not_yet_in_force),
        (date(2024, 1, 1), EffectiveStatus.in_force),
        (date(2024, 6, 15), EffectiveStatus.in_force),
        (date(2024, 12, 31), EffectiveStatus.in_force),
        (date(2025, 1, 1), EffectiveStatus.replaced_repealed),
    ],
)
def test_boundary_days_are_inclusive_on_both_ends(d: date, expected: EffectiveStatus) -> None:
    assert effective_status_at(date(2024, 1, 1), date(2024, 12, 31), d) is expected


def test_a_one_day_window_is_in_force_only_on_that_day() -> None:
    assert effective_status_at(date(2024, 1, 1), date(2024, 1, 1), date(2023, 12, 31)) is EffectiveStatus.not_yet_in_force
    assert effective_status_at(date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 1)) is EffectiveStatus.in_force
    assert effective_status_at(date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 2)) is EffectiveStatus.replaced_repealed


def test_null_expiry_never_expires() -> None:
    eff = date(2024, 1, 1)
    assert effective_status_at(eff, None, date(2023, 12, 31)) is EffectiveStatus.not_yet_in_force
    for d in (eff, date(2024, 1, 2), date(2030, 1, 1), date(9999, 12, 31)):
        assert effective_status_at(eff, None, d) is EffectiveStatus.in_force


# ------------------------------------------------------- replaced_by / role


def test_the_rule_takes_only_dates_never_role_or_replaced_by() -> None:
    # Both successions are covered here: replaced_by + expiry follows the expiry, and a
    # replaced_by without an expiry cannot expire because it is not even an input.
    assert list(inspect.signature(effective_status_at).parameters) == ["effective_date", "expiry_date", "d"]
    assert list(inspect.signature(today_ict).parameters) == ["now"]


def test_replaced_by_plus_expiry_follows_the_expiry_exactly() -> None:
    # Manifest row 34 (100/2015/QH13) carries replaced_by 01/VBHN-VPQH and expires 2017-12-31.
    eff, exp = date(2016, 7, 1), date(2017, 12, 31)
    assert effective_status_at(eff, exp, date(2016, 7, 1)) is EffectiveStatus.in_force
    assert effective_status_at(eff, exp, date(2017, 12, 31)) is EffectiveStatus.in_force
    assert effective_status_at(eff, exp, date(2018, 1, 1)) is EffectiveStatus.replaced_repealed


def test_a_distractor_row_is_computed_from_its_dates_not_its_role() -> None:
    # Manifest row 40: 52/2010/QH12, role=distractor, effective 2011-01-01, no expiry.
    assert effective_status_at(date(2011, 1, 1), None, QUESTION_DATE) is EffectiveStatus.in_force
    assert "role" not in inspect.signature(effective_status_at).parameters


# -------------------------------------------------------------- precondition


def test_expiry_before_effective_raises_value_error() -> None:
    with pytest.raises(ValueError, match="precedes effective_date"):
        effective_status_at(date(2024, 1, 2), date(2024, 1, 1), date(2024, 1, 2))
    # The precondition wins even before effective_date; no not_yet_in_force shortcut.
    with pytest.raises(ValueError, match="precedes effective_date"):
        effective_status_at(date(2024, 1, 2), date(2024, 1, 1), date(2020, 1, 1))


# ---------------------------------------------------------------------- clock


def test_today_ict_crosses_midnight_at_1700_utc() -> None:
    assert today_ict(datetime(2025, 12, 31, 17, 30, tzinfo=timezone.utc)) == date(2026, 1, 1)
    assert today_ict(datetime(2025, 12, 31, 16, 59, 59, tzinfo=timezone.utc)) == date(2025, 12, 31)


def test_today_ict_uses_the_instant_not_the_caller_wall_clock() -> None:
    # 23:30 on 2025-12-31 at UTC+14 is 16:30 ICT on the same day.
    assert today_ict(datetime(2025, 12, 31, 23, 30, tzinfo=timezone(timedelta(hours=14)))) == date(2025, 12, 31)


def test_today_ict_rejects_a_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        today_ict(datetime(2025, 12, 31, 17, 30))


def test_today_ict_rejects_a_tzinfo_without_a_utcoffset() -> None:
    class _UnknownOffset(tzinfo):
        def utcoffset(self, dt):
            return None

    with pytest.raises(ValueError, match="timezone-aware"):
        today_ict(datetime(2025, 12, 31, 17, 30, tzinfo=_UnknownOffset()))


def test_the_bundled_tzdata_database_resolves_ict() -> None:
    # Windows has no system zone database while Linux CI does, so clear TZPATH to exercise the
    # tzdata fallback the pinned dependency exists for.
    previous = zoneinfo.TZPATH
    zoneinfo.reset_tzpath([])
    try:
        zone = zoneinfo.ZoneInfo.no_cache("Asia/Ho_Chi_Minh")
        assert datetime(2025, 12, 31, 17, 30, tzinfo=timezone.utc).astimezone(zone).date() == date(2026, 1, 1)
    finally:
        zoneinfo.reset_tzpath(previous)


class _FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        assert tz is timezone.utc, "today_ict must default to the UTC clock"
        return datetime(2025, 12, 31, 17, 30, tzinfo=timezone.utc)


def test_today_ict_defaults_to_the_utc_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    # A machine-local implementation (date.today()) ignores the frozen clock and fails here too.
    monkeypatch.setattr(rag.effective, "datetime", _FrozenDatetime)
    assert today_ict() == date(2026, 1, 1)


def test_composed_badge_call_uses_ict_today() -> None:
    clock = datetime(2025, 12, 31, 17, 30, tzinfo=timezone.utc)  # already 2026-01-01 in ICT
    today = today_ict(clock)
    assert today == date(2026, 1, 1)
    assert effective_status_at(date(2026, 1, 1), None, today) is EffectiveStatus.in_force  # effective day counts
    assert effective_status_at(date(2026, 1, 2), None, today) is EffectiveStatus.not_yet_in_force


# ---------------------------------------------------------------- golden table


# Provenance: work/corpus/manifest.csv data rows 2, 34, 47 and 49. The dates are pinned here
# rather than read from work/ at api-test runtime; the manifest's stored effective_status is a
# dated annotation with a different vocabulary, never an oracle (AD-14).
GOLDEN = [
    # Row 2: 01/VBHN-VPQH, effective 2018-01-01, no expiry.
    ("01/VBHN-VPQH", date(2018, 1, 1), None, EffectiveStatus.in_force),
    # Row 34: 100/2015/QH13, effective 2016-07-01, expiry 2017-12-31, replaced_by 01/VBHN-VPQH.
    ("100/2015/QH13", date(2016, 7, 1), date(2017, 12, 31), EffectiveStatus.replaced_repealed),
    # Row 47: 33/2005/QH11, effective 2006-01-01, expiry 2016-12-31, replaced_by 91/2015/QH13.
    ("33/2005/QH11", date(2006, 1, 1), date(2016, 12, 31), EffectiveStatus.replaced_repealed),
    # Row 49: 283/2026/NĐ-CP, effective 2026-09-10, no expiry. Its stored status says
    # in_force: a dated annotation (downloaded 2026-10-17), so it differs at the 2025-06-01
    # question date; only the dates decide.
    ("283/2026/NĐ-CP", date(2026, 9, 10), None, EffectiveStatus.not_yet_in_force),
]


@pytest.mark.parametrize(("eff", "exp", "expected"), [row[1:] for row in GOLDEN], ids=[row[0] for row in GOLDEN])
def test_manifest_golden_table_at_the_default_question_date(
    eff: date, exp: date | None, expected: EffectiveStatus
) -> None:
    assert effective_status_at(eff, exp, QUESTION_DATE) is expected


def test_golden_table_covers_every_outcome_and_a_null_expiry() -> None:
    assert {row[3] for row in GOLDEN} == set(EffectiveStatus)
    assert any(row[2] is None for row in GOLDEN)


# ---------------------------------------------------- single implementation


_EXCLUDED_DIRS = {"tests", "integration_tests", "testing"}
_CANONICAL = Path("rag") / "effective.py"


def _production_modules() -> list[tuple[Path, Path]]:
    """Every product Python module under api/, minus test trees and the canonical home."""
    modules = []
    for path in sorted(API_ROOT.rglob("*.py")):
        rel = path.relative_to(API_ROOT)
        if _EXCLUDED_DIRS & set(rel.parts[:-1]):
            continue
        if path.name == "conftest.py" or path.name.startswith("test_"):
            continue
        if rel == _CANONICAL:
            continue
        modules.append((rel, path))
    return modules


def _spells_a_status_literal(source: str) -> bool:
    """True when the source holds one of the three vocabularies as a string constant.

    Member access such as ``EffectiveStatus.in_force`` imports the canonical enum rather than
    duplicating its literal, so the check parses the module instead of substring-matching it.
    """
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in STATUS_LITERALS:
            return True
    return False


def test_only_effective_py_spells_the_status_literals_in_api_product_code() -> None:
    offenders = [
        str(rel)
        for rel, path in _production_modules()
        if _spells_a_status_literal(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_the_single_implementation_guard_scans_every_product_package() -> None:
    scanned = {rel for rel, _ in _production_modules()}
    assert _CANONICAL not in scanned  # the canonical home is skipped on purpose
    # One real module per top-level product package: narrowing the scan root to rag/ fails here.
    assert {
        Path("app/main.py"),
        Path("adapters/search_index/qdrant.py"),
        Path("config/settings.py"),
        Path("rag/text.py"),
    } <= scanned


def test_the_guard_flags_a_hardcoded_literal_and_allows_the_enum_member() -> None:
    assert _spells_a_status_literal('label = "in_force"\n')
    assert _spells_a_status_literal('LABELS = {"replaced_repealed": "Hết hiệu lực"}\n')
    assert not _spells_a_status_literal("if status is EffectiveStatus.in_force:\n    pass\n")
