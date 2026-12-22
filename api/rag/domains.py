"""The public domain catalogue (Story 2.6b).

One registry owns the 14 seeded values and their Vietnamese labels (owner decision
2026-10-27); ``GET /v1/domains`` is the shape Epic 3's header and filter consume.
``corpus_as_of`` is the ICT date of the latest ``live`` build, ``None`` before any seed.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from rag.contracts import DomainOption

DOMAIN_LABELS: tuple[tuple[str, str], ...] = (
    ("dan_su", "Dân sự"),
    ("hon_nhan_gia_dinh", "Hôn nhân và gia đình"),
    ("hinh_su", "Hình sự"),
    ("lao_dong", "Lao động"),
    ("an_ninh_mang", "An ninh mạng"),
    ("ma_tuy", "Ma túy"),
    ("vien_chuc", "Viên chức"),
    ("cu_tru", "Cư trú"),
    ("giao_duc", "Giáo dục"),
    ("dien_anh", "Điện ảnh"),
    ("du_lich", "Du lịch"),
    ("trong_tai", "Trọng tài"),
    ("giao_thong", "Giao thông"),
    ("khac", "Khác"),
)

_ICT = ZoneInfo("Asia/Ho_Chi_Minh")


def list_domains() -> list[DomainOption]:
    """The registry as response models, in its pinned order."""
    return [DomainOption(value=value, label=label) for value, label in DOMAIN_LABELS]


def corpus_as_of(conn: Any) -> date | None:
    """The ICT date of the latest ``live`` corpus build, or ``None`` before a seed."""
    row = conn.execute(
        "SELECT max(built_at) FROM public.corpus_versions WHERE name = 'live'"
    ).fetchone()
    built_at: datetime | None = row[0] if row is not None else None
    return None if built_at is None else built_at.astimezone(_ICT).date()
