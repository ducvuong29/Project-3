"""``documents.source_kind`` values: how a document's text reached the corpus."""

from __future__ import annotations

from typing import Final, Literal

SourceKind = Literal["pdf", "html"]
SOURCE_KIND_PDF: Final = "pdf"  # uploaded PDF, stored as documents/{doc_id}.pdf
SOURCE_KIND_HTML: Final = "html"  # crawled portal page, stored as documents/{doc_id}.html
