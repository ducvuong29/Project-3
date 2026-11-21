"""Versioned prompt files: header validation, hashing and the quoted-data builder.

Prompt files live in ``api/prompts/<name>.md``. Each starts with a YAML
front-matter header naming the prompt and its positive integer version. The whole
file is normalized to AD-7 text (``rag.text.nfc``: NFC, ``Ð``/``ð`` repaired to
``Đ``/``đ``, no-break space to a normal space, zero-width space removed) and LF
before hashing, so a checkout with CRLF line endings or decomposed Vietnamese
text hashes the same bytes.

Document text, the question Parts and the user question reach a model only
through :func:`build`. It normalizes and HTML-escapes ``&``, ``<`` and ``>`` (in
the text and in the ``id`` attribute) and appends one ``<document id="...">``
block per document, one ``<part id="...">`` block per question Part and one
``<question>`` block; a prompt body containing any of those delimiter tags is
rejected at load. This is the structural prompt-injection boundary from the
story's I/O matrix.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .text import nfc

DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

PROMPT_NAMES: tuple[str, ...] = (
    "split",
    "claims",
    "claims_closed_book",
    "exceptions",
    "ground",
    "abstain",
    "eval_choice",
)
# Canonical order used by prompt_set_hash; independent of the file listing order.
PROMPT_ORDER: tuple[str, ...] = (
    "claims",
    "claims_closed_book",
    "split",
    "exceptions",
    "ground",
    "abstain",
)  # ``eval_choice`` is deliberately absent: it is request framing, never a rung prompt (4.4a)

_HEADER_KEYS = frozenset({"prompt", "version"})
_DELIMITERS = (
    "<document",
    "</document>",
    "<question>",
    "</question>",
    "<part",
    "</part>",
    "<option",
    "</option>",
)


class PromptError(ValueError):
    """A prompt file is missing, malformed or outside the known prompt set."""


@dataclass(frozen=True)
class Prompt:
    """One parsed prompt file; ``text`` is the normalized header + body."""

    name: str
    version: int
    body: str
    text: str


@dataclass(frozen=True)
class PromptDocument:
    """One quoted document: the id copied from the corpus plus its AD-7 text."""

    id: str
    text: str


def _normalize(raw: str) -> str:
    """AD-7 text + LF, the normalization every prompt hash is defined over."""
    return nfc(raw.replace("\r\n", "\n").replace("\r", "\n"))


def prompt_path(name: str, directory: str | Path = DEFAULT_PROMPTS_DIR) -> Path:
    if name not in PROMPT_NAMES:
        raise PromptError(f"unknown prompt {name!r}; expected one of {', '.join(PROMPT_NAMES)}")
    return Path(directory) / f"{name}.md"


def _decode(raw: bytes, path: Path) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PromptError(f"prompt file {str(path)!r} is not UTF-8: {exc}") from exc


def _parse_header(text: str, name: str, path: Path) -> tuple[int, str]:
    if not text.startswith("---\n"):
        raise PromptError(f"prompt file {str(path)!r} must start with a '---' header")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise PromptError(f"prompt file {str(path)!r} has an unterminated header")
    header_text = text[4:end]
    body = text[end + len("\n---\n") :]
    try:
        header: Any = yaml.safe_load(header_text)
    except yaml.YAMLError as exc:
        raise PromptError(f"prompt file {str(path)!r} has an invalid header: {exc}") from exc
    if not isinstance(header, dict):
        raise PromptError(f"prompt file {str(path)!r} header must be a mapping")
    keys = {str(key) for key in header}
    if keys != _HEADER_KEYS:
        raise PromptError(
            f"prompt file {str(path)!r} header must have exactly "
            f"{', '.join(sorted(_HEADER_KEYS))}; got {', '.join(sorted(keys)) or 'nothing'}"
        )
    if header["prompt"] != name:
        raise PromptError(
            f"prompt file {str(path)!r} declares prompt {header['prompt']!r}, "
            f"expected {name!r}"
        )
    version = header["version"]
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise PromptError(
            f"prompt file {str(path)!r} version must be a positive integer, got {version!r}"
        )
    return version, body


def load_prompt(name: str, *, directory: str | Path = DEFAULT_PROMPTS_DIR) -> Prompt:
    """Read and validate one prompt file; every problem is a :class:`PromptError`."""
    path = prompt_path(name, directory)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise PromptError(f"cannot read prompt file {str(path)!r}: {exc}") from exc
    text = _normalize(_decode(raw, path))
    version, body = _parse_header(text, name, path)
    folded = body.casefold()
    for delimiter in _DELIMITERS:
        if delimiter in folded:
            raise PromptError(
                f"prompt file {str(path)!r} body must not contain the "
                f"delimiter {delimiter!r}"
            )
    return Prompt(name=name, version=version, body=body, text=text)


def prompt_sha256(name: str, *, directory: str | Path = DEFAULT_PROMPTS_DIR) -> str:
    """SHA-256 hex of the normalized prompt bytes (header + body)."""
    prompt = load_prompt(name, directory=directory)
    return hashlib.sha256(prompt.text.encode("utf-8")).hexdigest()


def rung_prompt_names(
    *,
    split_parts: bool,
    exceptions_prompt: bool,
    grounding: str,
    abstain_prompt: bool,
    layout: str,
) -> tuple[str, ...]:
    """The prompt files one rung consumes, in the canonical hash order.

    ``claims`` is consumed unless the rung has ``layout=none`` (closed book):
    then ``claims_closed_book`` replaces it and ``exceptions`` is not consumed,
    because that prompt also emits ``kind=exception`` (Story 3.3a). The other
    prompts follow the feature and grounding flags (AD-1, AD-19). Only
    presets with ``abstain_prompt=true`` (B_prompt, V6, V6_shadow, V6_v4, prod) consume ``abstain``.
    """
    closed = layout == "none"
    selected = {"claims_closed_book"} if closed else {"claims"}
    if split_parts:
        selected.add("split")
    if exceptions_prompt and not closed:
        selected.add("exceptions")
    if grounding != "off":
        selected.add("ground")
    if abstain_prompt:
        selected.add("abstain")
    return tuple(name for name in PROMPT_ORDER if name in selected)


def prompt_set_hash(
    names: Iterable[str], *, directory: str | Path = DEFAULT_PROMPTS_DIR
) -> str:
    """SHA-256 over the consumed prompts, ordered by :data:`PROMPT_ORDER`."""
    requested = set(names)
    unknown = requested - set(PROMPT_NAMES)
    if unknown:
        raise PromptError(
            f"unknown prompt(s) {', '.join(sorted(unknown))}; "
            f"expected one of {', '.join(PROMPT_NAMES)}"
        )
    ordered = [name for name in PROMPT_ORDER if name in requested]
    payload = "".join(
        f"{name}:{prompt_sha256(name, directory=directory)}\n" for name in ordered
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _escape(value: str) -> str:
    """HTML-escape the three characters that can break out of a block.

    ``&`` is replaced first so the escapes introduced for ``<`` and ``>`` are not
    double-escaped. Attribute values use the same function.
    """
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _coerce_document(value: Any) -> PromptDocument:
    if isinstance(value, PromptDocument):
        document = value
    elif isinstance(value, tuple) and len(value) == 2:
        document = PromptDocument(id=value[0], text=value[1])
    elif hasattr(value, "id") and hasattr(value, "text"):
        document = PromptDocument(id=value.id, text=value.text)
    else:
        raise TypeError(
            "documents must be PromptDocument, (id, text) pairs, or objects with id/text"
        )
    if not isinstance(document.id, str) or not isinstance(document.text, str):
        raise TypeError("document id and text must be strings")
    return document


def _escape_attribute(value: str) -> str:
    """Escape a double-quoted attribute; quotes in document text stay literal."""
    return _escape(value).replace('"', "&quot;").replace("'", "&#x27;")


def document_block(document: PromptDocument | tuple[str, str] | Any) -> str:
    """Render one escaped ``<document id="…">`` block.

    Public because the context builder counts tokens over exactly the text the
    generator reads (Story 3.3a). Accepts the same forms as :func:`build`.
    """
    document = _coerce_document(document)
    doc_id = _escape_attribute(nfc(document.id))
    body = _escape(nfc(document.text))
    return f'<document id="{doc_id}">\n{body}\n</document>'


def _coerce_part(value: Any) -> tuple[str, str]:
    if isinstance(value, tuple) and len(value) == 2:
        part_id, text = value
    elif hasattr(value, "part_id") and hasattr(value, "text"):
        part_id, text = value.part_id, value.text
    else:
        raise TypeError("parts must be (part_id, text) pairs or objects with part_id/text")
    if not isinstance(part_id, str) or not isinstance(text, str):
        raise TypeError("part_id and text must be strings")
    return part_id, text


def _part_block(value: Any) -> str:
    part_id, text = _coerce_part(value)
    attribute = _escape_attribute(nfc(part_id))
    body = _escape(nfc(text))
    return f'<part id="{attribute}">\n{body}\n</part>'


def _question_block(question: str) -> str:
    return f"<question>\n{_escape(nfc(question))}\n</question>"


def _option_block(option: tuple[str, str]) -> str:
    key, text = option
    if not isinstance(key, str) or not isinstance(text, str):
        raise TypeError("option key and text must be strings")
    attribute = _escape_attribute(nfc(key))
    return f'<option key="{attribute}">\n{_escape(nfc(text))}\n</option>'


def build(
    template: str | Prompt,
    *,
    question: str,
    documents: Sequence[PromptDocument | tuple[str, str]] | Iterable[Any],
    parts: Sequence[tuple[str, str]] | Iterable[Any] | None = None,
    options: Sequence[tuple[str, str]] | None = None,
) -> str:
    """Append escaped quoted-data blocks to a prompt template.

    The template is the prompt body (the instructions). Documents are appended in
    order, then the Question Parts (when supplied), then the eval-mode options
    (``(key, text)`` pairs, when supplied), then the question. Input text
    is AD-7-normalized and escaped, so an injected ``</document>``,
    ``</part>``/``</question>`` cannot close a block and ``&`` is rendered inert.
    """
    if isinstance(template, Prompt):
        instructions = template.body
    elif isinstance(template, str):
        instructions = template
    else:
        raise TypeError("template must be a prompt body string or a Prompt")
    if not isinstance(question, str):
        raise TypeError("question must be a string")

    blocks = [document_block(document) for document in documents]
    if parts is not None:
        blocks.extend(_part_block(part) for part in parts)
    if options is not None:
        blocks.extend(_option_block(option) for option in options)
    blocks.append(_question_block(question))
    prefix = _normalize(instructions).rstrip("\n")
    body = "\n".join(blocks)
    return f"{prefix}\n\n{body}\n" if prefix else f"{body}\n"
