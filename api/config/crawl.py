"""Strict loader for ``crawl.yaml``: portal politeness, run caps, doc-type and domain rules."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from rag.domains import DOMAIN_LABELS

DEFAULT_CRAWL_PATH = Path(__file__).resolve().parent / "crawl.yaml"

_TOP_KEYS = ("crawl", "allowed_doc_types", "doc_type_agency_rules", "domain_keywords")
_INT_KEYS = ("max_attempts", "lookback_days", "max_fetch", "max_new", "recheck", "title_weight")
_FLOAT_KEYS = ("min_interval_seconds", "backoff_seconds", "timeout_seconds")
_STR_KEYS = ("base_url", "user_agent")
_BOOL_KEYS = ("include_local",)
_SECTION_KEYS = _INT_KEYS + _FLOAT_KEYS + _STR_KEYS + _BOOL_KEYS


@dataclass(frozen=True)
class CrawlConfig:
    base_url: str
    user_agent: str
    min_interval_seconds: float
    max_attempts: int
    backoff_seconds: float
    timeout_seconds: float
    lookback_days: int
    max_fetch: int
    max_new: int
    recheck: int
    title_weight: int
    include_local: bool
    allowed_doc_types: tuple[str, ...]
    doc_type_agency_rules: dict[str, str]
    domain_keywords: dict[str, tuple[str, ...]]


def _fail(path: object, message: str) -> ValueError:
    return ValueError(f"crawl config {str(path)!r} {message}")


def _check_section(section: dict, path: object) -> None:
    missing = [key for key in _SECTION_KEYS if key not in section]
    if missing:
        raise _fail(path, f"is missing crawl key(s): {', '.join(missing)}")
    unknown = sorted(str(key) for key in section if key not in _SECTION_KEYS)
    if unknown:
        raise _fail(path, f"has unknown crawl key(s): {', '.join(unknown)}")
    for key in _INT_KEYS:
        value = section[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise _fail(path, f"key {key!r} must be a non-negative integer, got {value!r}")
    for key in _FLOAT_KEYS:
        value = section[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise _fail(path, f"key {key!r} must be a non-negative number, got {value!r}")
    for key in _STR_KEYS:
        if not isinstance(section[key], str) or not section[key].strip():
            raise _fail(path, f"key {key!r} must be a non-empty string")
    for key in _BOOL_KEYS:
        if not isinstance(section[key], bool):
            raise _fail(path, f"key {key!r} must be true or false")


def _string_list(value: object, name: str, path: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not value or not all(isinstance(v, str) and v.strip() for v in value):
        raise _fail(path, f"{name!r} must be a non-empty list of strings")
    return tuple(value)


def load_crawl_config(path: str | Path = DEFAULT_CRAWL_PATH) -> CrawlConfig:
    """Load the strict crawler config; every problem is a ``ValueError`` naming the path/key."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read crawl config {str(path)!r}: {exc}") from exc
    if not isinstance(data, dict):
        raise _fail(path, "must be a mapping")
    unknown = sorted(str(key) for key in data if key not in _TOP_KEYS)
    if unknown:
        raise _fail(path, f"has unknown top-level key(s): {', '.join(unknown)}")
    missing = [key for key in _TOP_KEYS if key not in data]
    if missing:
        raise _fail(path, f"is missing top-level key(s): {', '.join(missing)}")
    section = data["crawl"]
    if not isinstance(section, dict):
        raise _fail(path, "needs a 'crawl:' mapping")
    _check_section(section, path)
    allowed = _string_list(data["allowed_doc_types"], "allowed_doc_types", path)
    rules = data["doc_type_agency_rules"]
    if not isinstance(rules, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in rules.items()):
        raise _fail(path, "'doc_type_agency_rules' must map doc type names to regex strings")
    for name, pattern in rules.items():
        try:
            re.compile(pattern)
        except re.error as exc:
            raise _fail(path, f"'doc_type_agency_rules' {name!r} is not a valid regex: {exc}") from exc
    keywords = data["domain_keywords"]
    if not isinstance(keywords, dict) or not keywords:
        raise _fail(path, "'domain_keywords' must be a non-empty mapping")
    unknown_domains = sorted(str(d) for d in keywords if d not in {value for value, _ in DOMAIN_LABELS})
    if unknown_domains:
        raise _fail(path, f"'domain_keywords' names unknown domain(s): {', '.join(unknown_domains)}")
    domain_keywords = {
        str(domain): _string_list(words, f"domain_keywords.{domain}", path) for domain, words in keywords.items()
    }
    return CrawlConfig(
        **{key: section[key] for key in _SECTION_KEYS},
        allowed_doc_types=allowed,
        doc_type_agency_rules=dict(rules),
        domain_keywords=domain_keywords,
    )
