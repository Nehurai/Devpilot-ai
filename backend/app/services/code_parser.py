from __future__ import annotations

from typing import Any

from app.services.json_parser import JSONParserError, parse_json_object


def parse_generated_file_payload(text: str) -> dict[str, Any]:
    payload = parse_json_object(text)

    if set(payload.keys()) != {"path", "content"}:
        raise JSONParserError("Expected JSON object to contain only 'path' and 'content' fields.")
    if not isinstance(payload["path"], str) or not payload["path"].strip():
        raise JSONParserError("Generated file payload field 'path' must be a non-empty string.")
    if not isinstance(payload["content"], str) or not payload["content"].strip():
        raise JSONParserError("Generated file payload field 'content' must be a non-empty string.")

    return payload
