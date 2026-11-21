"""Frozen rung presets: ``RungConfig``, the ``rungs.yaml`` loader and the config hash.

``RungConfig`` holds only the knobs the pipeline branches on. Preset metadata
(``description``, ``thesis_phase``, ``tuned``) lives beside each preset in
``api/config/rungs.yaml`` and is exposed through :class:`RungRegistry`, never on
the frozen config itself. ``prod`` is the only alias: it resolves to V6's exact
``RungConfig`` and therefore the same ``config_hash``, while ``meta.name`` keeps
the requested name.

The hash is RFC 8785 JCS over the AD-7-normalized resolved config (``rag.text.nfc``:
NFC, ``Ð``/``ð`` repaired to ``Đ``/``đ``, no-break space to a normal space,
zero-width space removed), including the rung's ``prompt_set_hash`` and the four
model ids. Non-finite floats are rejected before ``rfc8785.dumps`` so a bad
threshold can never yield a hash.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Any, Literal

import rfc8785
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from config.models import DEFAULT_MODELS_PATH, ConfigError, load_model_roles, load_models_config
from rag.contracts import Rung
from rag.prompts import (
    DEFAULT_PROMPTS_DIR,
    PromptError,
    prompt_set_hash,
    rung_prompt_names,
)
from rag.text import nfc

DEFAULT_RUNGS_PATH = Path(__file__).resolve().parent.parent / "config" / "rungs.yaml"

Layout = Literal["fixed", "article", "article_bc", "none"]
Sparse = Literal["off", "bm25"]
Tokenizer = Literal["word", "syllable"]
Fusion = Literal["none", "rrf"]
Grounding = Literal["off", "observe", "shadow", "enforce"]
RefusalGate = Literal["off", "score_threshold"]

PositiveInt = Annotated[int, Field(gt=0, strict=True)]
_HEX64 = Field(pattern=r"^[0-9a-f]{64}$")


class Features(BaseModel):
    """The four feature flags a rung may bundle (spine AD-1)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    split_parts: bool = False
    exceptions_prompt: bool = False
    xref: bool = False
    version_select: bool = False


class ModelIds(BaseModel):
    """The ``model`` value of each ``models.yaml`` role."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    embedding: str = Field(min_length=1)
    embedding_provider: str = Field(min_length=1)
    embedding_query_prefix: str = ""
    generator: str = Field(min_length=1)
    checker: str = Field(min_length=1)
    reranker: str = Field(min_length=1)
    generator_thinking: Literal["enabled", "disabled"] | None = None


class RungConfig(BaseModel):
    """One frozen pipeline configuration. Field set is pinned by Story 3.2b."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    layout: Layout
    dense: bool
    sparse: Sparse
    tokenizer: Tokenizer
    fusion: Fusion
    rerank: bool
    rewrite: bool
    grounding: Grounding
    refusal_gate: RefusalGate
    refusal_threshold: float | None = Field(default=None, allow_inf_nan=False)
    abstain_prompt: bool
    features: Features
    xref_cap: PositiveInt
    retrieve_top_k: PositiveInt
    rerank_pool_size: PositiveInt
    top_k: PositiveInt
    context_token_budget: PositiveInt
    rrf_k: PositiveInt
    models: ModelIds
    temperature: Literal[0]
    prompt_set_hash: str = _HEX64

    @field_validator("refusal_threshold")
    @classmethod
    def _finite_threshold(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("refusal_threshold must be finite")
        return value

    @model_validator(mode="after")
    def _consistent_flags(self) -> RungConfig:
        if self.layout == "none" and (
            self.dense or self.sparse != "off" or self.fusion != "none" or self.rerank
        ):
            raise ValueError(
                "layout=none requires dense=false, sparse=off, fusion=none and rerank=false"
            )
        if self.fusion == "rrf" and (not self.dense or self.sparse != "bm25"):
            raise ValueError("fusion=rrf requires dense=true and sparse=bm25")
        if self.refusal_gate == "off":
            if self.refusal_threshold is not None:
                raise ValueError("refusal_threshold must be null when refusal_gate=off")
        else:
            if not self.rerank:
                raise ValueError("refusal_gate=score_threshold requires rerank=true")
            if self.refusal_threshold is None:
                raise ValueError(
                    "refusal_threshold is required when refusal_gate=score_threshold"
                )
            if not math.isfinite(self.refusal_threshold):
                raise ValueError("refusal_threshold must be finite")
        return self


@dataclass(frozen=True)
class PresetMeta:
    """Preset metadata stored beside (never inside) the frozen config."""

    name: str
    description: str
    thesis_phase: bool
    tuned: bool


class RungRegistry(Mapping[str, RungConfig]):
    """``preset name -> RungConfig`` plus metadata.

    Values are the frozen configs, so ``registry["V3"].grounding`` works; the
    metadata is read with :meth:`meta` (the gate uses ``thesis_phase`` and
    ``tuned`` without putting them on ``RungConfig``).
    """

    def __init__(
        self,
        configs: Mapping[str, RungConfig],
        presets: Mapping[str, PresetMeta],
    ) -> None:
        self._configs = dict(configs)
        self._presets = dict(presets)

    def __getitem__(self, name: str) -> RungConfig:
        return self._configs[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self._configs)

    def __len__(self) -> int:
        return len(self._configs)

    def meta(self, name: str) -> PresetMeta:
        return self._presets[name]

    @property
    def presets(self) -> Mapping[str, PresetMeta]:
        return MappingProxyType(self._presets)


_CONFIG_KEYS = frozenset(RungConfig.model_fields) - {"models", "prompt_set_hash"}
_METADATA_KEYS = frozenset({"description", "thesis_phase", "tuned"})
_ALIAS_KEYS = _METADATA_KEYS | {"alias_of"}
_RUNG_NAMES = frozenset(member.value for member in Rung)


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys instead of keeping the last."""


def _construct_unique_mapping(
    loader: _UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


def _read_yaml(path: str | Path) -> dict[str, Any]:
    try:
        text = Path(path).read_text(encoding="utf-8")
        data = yaml.load(text, Loader=_UniqueKeyLoader)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read rungs config {str(path)!r}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"rungs config {str(path)!r} is not a mapping")
    return data


def _metadata(name: str, entry: Mapping[str, Any]) -> PresetMeta:
    missing = sorted(_METADATA_KEYS - set(entry))
    if missing:
        raise ConfigError(f"rung preset {name!r} is missing key(s): {', '.join(missing)}")
    description = entry["description"]
    if not isinstance(description, str) or not description.strip():
        raise ConfigError(f"rung preset {name!r} description must be a non-empty string")
    for key in ("thesis_phase", "tuned"):
        if not isinstance(entry[key], bool):
            raise ConfigError(f"rung preset {name!r} key {key!r} must be a boolean")
    return PresetMeta(
        name=name,
        description=description,
        thesis_phase=entry["thesis_phase"],
        tuned=entry["tuned"],
    )


def _config_fields(
    name: str, defaults: Mapping[str, Any], entry: Mapping[str, Any]
) -> dict[str, Any]:
    fields: dict[str, Any] = dict(defaults)
    for key, value in entry.items():
        if key in _METADATA_KEYS or key == "alias_of":
            continue
        if key == "features":
            if not isinstance(value, dict):
                raise ConfigError(f"rung preset {name!r} features must be a mapping")
            merged = dict(fields.get("features") or {})
            merged.update(value)
            fields["features"] = merged
        else:
            fields[key] = value
    unknown = sorted(str(key) for key in fields if key not in _CONFIG_KEYS)
    if unknown:
        raise ConfigError(f"rung preset {name!r} has unknown key(s): {', '.join(unknown)}")
    return fields


def _build_config(
    name: str,
    fields: Mapping[str, Any],
    *,
    models: ModelIds,
    prompts_dir: str | Path,
) -> RungConfig:
    raw_features = fields.get("features") or {}
    if not isinstance(raw_features, Mapping):
        raise ConfigError(f"rung preset {name!r} features must be a mapping")
    try:
        features = Features(**dict(raw_features))
    except ValidationError as exc:
        raise ConfigError(f"rung preset {name!r} features are invalid: {exc}") from exc
    try:
        names = rung_prompt_names(
            split_parts=features.split_parts,
            exceptions_prompt=features.exceptions_prompt,
            grounding=str(fields.get("grounding", "off")),
            abstain_prompt=bool(fields.get("abstain_prompt", False)),
            layout=str(fields.get("layout", "")),
        )
        digest = prompt_set_hash(names, directory=prompts_dir)
    except PromptError as exc:
        raise ConfigError(f"rung preset {name!r} prompt set is invalid: {exc}") from exc
    payload = dict(fields)
    payload["features"] = features.model_dump()
    payload["models"] = models
    payload["prompt_set_hash"] = digest
    try:
        return RungConfig(**payload)
    except ValidationError as exc:
        raise ConfigError(f"rung preset {name!r} is invalid: {exc}") from exc


def load_rungs(
    path: str | Path = DEFAULT_RUNGS_PATH,
    *,
    models_path: str | Path = DEFAULT_MODELS_PATH,
    prompts_dir: str | Path = DEFAULT_PROMPTS_DIR,
) -> RungRegistry:
    """Load and validate every preset; any problem is a :class:`ConfigError`."""
    data = _read_yaml(path)
    if "defaults" not in data:
        raise ConfigError(f"rungs config {str(path)!r} is missing the 'defaults' mapping")
    defaults = data["defaults"]
    if not isinstance(defaults, dict):
        raise ConfigError(f"rungs config {str(path)!r} 'defaults' must be a mapping")
    unknown_defaults = sorted(str(key) for key in defaults if key not in _CONFIG_KEYS)
    if unknown_defaults:
        raise ConfigError(
            f"rungs config defaults has unknown key(s): {', '.join(unknown_defaults)}"
        )
    if "features" in defaults and not isinstance(defaults["features"], Mapping):
        raise ConfigError("rungs config 'defaults.features' must be a mapping")

    entries = {str(key): value for key, value in data.items() if key != "defaults"}
    missing = sorted(_RUNG_NAMES - set(entries))
    extra = sorted(set(entries) - _RUNG_NAMES)
    if missing or extra:
        parts = []
        if missing:
            parts.append(f"missing preset(s): {', '.join(missing)}")
        if extra:
            parts.append(f"unknown preset(s): {', '.join(extra)}")
        raise ConfigError(f"rungs config must name exactly the Rung presets; {'; '.join(parts)}")

    roles = load_model_roles(models_path)
    models = ModelIds(
        embedding=roles.embedding.model,
        embedding_provider=roles.embedding.provider,
        embedding_query_prefix=load_models_config(models_path).query_prefix,
        generator=roles.generator.model,
        checker=roles.checker.model,
        reranker=roles.reranker.model,
        generator_thinking=roles.generator.thinking,
    )

    configs: dict[str, RungConfig] = {}
    metas: dict[str, PresetMeta] = {}
    aliases: dict[str, tuple[str, PresetMeta]] = {}
    for name, raw_entry in entries.items():
        if not isinstance(raw_entry, dict):
            raise ConfigError(f"rung preset {name!r} must be a mapping")
        meta = _metadata(name, raw_entry)
        if "alias_of" in raw_entry:
            unknown = sorted(str(key) for key in raw_entry if key not in _ALIAS_KEYS)
            if unknown:
                raise ConfigError(
                    f"rung alias {name!r} has key(s) that are not allowed on an alias: "
                    f"{', '.join(unknown)}"
                )
            target = raw_entry["alias_of"]
            if not isinstance(target, str) or not target.strip():
                raise ConfigError(f"rung alias {name!r} alias_of must be a non-empty string")
            aliases[name] = (target, meta)
            continue
        fields = _config_fields(name, defaults, raw_entry)
        configs[name] = _build_config(
            name, fields, models=models, prompts_dir=prompts_dir
        )
        metas[name] = meta

    if "prod" not in aliases:
        raise ConfigError("the 'prod' preset must be an alias of V6")
    for name, (target, meta) in aliases.items():
        if name != "prod":
            raise ConfigError(
                f"rung preset {name!r} may not be an alias; only 'prod' is an alias"
            )
        if target != "V6":
            raise ConfigError(
                f"rung alias 'prod' must target 'V6', got {target!r}"
            )
        config = configs.get(target)
        if config is None:
            raise ConfigError(
                f"rung alias {name!r} targets {target!r}, which is not an explicit preset"
            )
        if config.grounding != "off" or not config.abstain_prompt:
            raise ConfigError(
                f"rung alias {name!r} targets {target!r} with grounding="
                f"{config.grounding!r}, abstain_prompt={config.abstain_prompt!r}; "
                "an alias target must have grounding='off' and abstain_prompt=true"
            )
        configs[name] = config
        metas[name] = meta

    return RungRegistry(configs, metas)


def _normalize_value(value: Any) -> Any:
    if isinstance(value, str):
        return nfc(value)
    if isinstance(value, Mapping):
        return {nfc(str(key)): _normalize_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_value(item) for item in value]
    return value


def _reject_non_finite(value: Any, where: str = "$") -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, float) and not math.isfinite(value):
        raise ConfigError(f"non-finite number at {where}; config_hash requires finite JSON")
    if isinstance(value, Mapping):
        for key, item in value.items():
            _reject_non_finite(item, f"{where}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_non_finite(item, f"{where}[{index}]")


def canonical_config(config: RungConfig | Mapping[str, Any]) -> bytes:
    """RFC 8785 JCS bytes of the AD-7-normalized resolved config.

    AD-7 normalization is ``rag.text.nfc``: NFC, ``Ð``/``ð`` to ``Đ``/``đ``,
    no-break space to a normal space and zero-width space removed.
    """
    if isinstance(config, RungConfig):
        data: Mapping[str, Any] = config.model_dump(mode="json")
    elif isinstance(config, Mapping):
        data = config
    else:
        raise TypeError("config must be a RungConfig or a mapping")
    normalized = _normalize_value(data)
    _reject_non_finite(normalized)
    return rfc8785.dumps(normalized)


def config_hash(config: RungConfig | Mapping[str, Any]) -> str:
    """SHA-256 hex of :func:`canonical_config` (64 lowercase hex characters)."""
    return hashlib.sha256(canonical_config(config)).hexdigest()
