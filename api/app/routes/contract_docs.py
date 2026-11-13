"""Documentation-only ``POST /v1/ask``: exists so OpenAPI describes the stream.

The served app never mounts this router (Story 3.9 serves the real route);
``scripts/export_openapi.py`` includes it and hoists the ``AskEvent`` schema
into ``components.schemas``.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from rag.contracts import AskEvent, AskRequest

COMPONENT_REF = "#/components/schemas/{model}"

router = APIRouter(prefix="/v1", tags=["ask"])



@router.post(
    "/ask",
    summary="Ask a question (server-sent events)",
    responses={
        200: {
            "description": "Server-sent events; each `data:` is one AskEvent.",
            "content": {
                "text/event-stream": {"schema": {"$ref": "#/components/schemas/AskEvent"}}
            },
        }
    },
)
async def ask_docs(body: AskRequest) -> None:  # pragma: no cover - never served
    raise NotImplementedError("documentation-only route")


def _without_null_defaults(node: Any) -> Any:
    """FastAPI drops ``"default": null`` from component schemas that Pydantic keeps."""
    if isinstance(node, dict):
        return {
            key: _without_null_defaults(value)
            for key, value in node.items()
            if not (key == "default" and value is None)
        }
    if isinstance(node, list):
        return [_without_null_defaults(value) for value in node]
    return node


def hoist_event_schemas(openapi: dict[str, Any]) -> dict[str, Any]:
    """Add ``AskEvent`` and its ``$defs`` to ``components.schemas``."""
    schema = AskEvent.model_json_schema(ref_template=COMPONENT_REF)
    defs = schema.pop("$defs", {})
    components = openapi.setdefault("components", {}).setdefault("schemas", {})
    for name, definition in {**defs, "AskEvent": schema}.items():
        if name in components and _without_null_defaults(
            components[name]
        ) != _without_null_defaults(definition):
            raise ValueError(f"components.schemas.{name} collides with a different schema")
        components[name] = definition
    # FastAPI adds an empty application/json entry next to the declared stream.
    response = openapi["paths"]["/v1/ask"]["post"]["responses"]["200"]
    response["content"] = {"text/event-stream": response["content"]["text/event-stream"]}
    return openapi
