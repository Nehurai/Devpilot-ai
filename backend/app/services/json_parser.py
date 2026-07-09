from __future__ import annotations

import json
import re
from typing import Any

from app.models.task import Priority

ALLOWED_TASK_OWNERS = {
    "BackendEngineer",
    "FrontendEngineer",
    "TestingEngineer",
    "Reviewer",
    "DocumentationEngineer",
    "SecurityEngineer",
}


class JSONParserError(ValueError):
    """Raised when an LLM response cannot be converted into valid JSON."""


def extract_json(text: str) -> str:
    if not text or not text.strip():
        raise JSONParserError("LLM response was empty; expected a JSON object.")

    stripped = text.strip()
    fenced_match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if fenced_match:
        stripped = fenced_match.group(1).strip()

    if not stripped.startswith("{") or not stripped.endswith("}"):
        raise JSONParserError("Expected the LLM response to contain only a JSON object.")

    return stripped


def parse_json_object(text: str) -> dict[str, Any]:
    json_text = extract_json(text)
    try:
        payload = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise JSONParserError(f"Invalid JSON from LLM response: {exc.msg} at line {exc.lineno}, column {exc.colno}.") from exc

    if not isinstance(payload, dict):
        raise JSONParserError("Expected a JSON object at the top level.")
    return payload


def parse_task_payload(text: str) -> dict[str, Any]:
    payload = parse_json_object(text)

    if set(payload.keys()) != {"tasks"}:
        raise JSONParserError("Expected JSON object to contain only a 'tasks' field.")

    tasks = payload.get("tasks")
    if not isinstance(tasks, list):
        raise JSONParserError("Expected JSON object to contain a 'tasks' list.")

    allowed_priorities = {priority.value for priority in Priority}
    seen_ids: set[int] = set()
    for index, task in enumerate(tasks, start=1):
        if not isinstance(task, dict):
            raise JSONParserError(f"Task at position {index} must be an object.")
        for field in ("id", "title", "priority", "owner", "estimated_minutes", "depends_on"):
            if field not in task:
                raise JSONParserError(f"Task at position {index} is missing required field '{field}'.")
        if not isinstance(task["id"], int):
            raise JSONParserError(f"Task at position {index} field 'id' must be an integer.")
        if task["id"] != index:
            raise JSONParserError(f"Task at position {index} field 'id' must match its sequence position.")
        if not isinstance(task["title"], str) or not task["title"].strip():
            raise JSONParserError(f"Task at position {index} field 'title' must be a non-empty string.")
        if task["priority"] not in allowed_priorities:
            raise JSONParserError(f"Task at position {index} field 'priority' must be LOW, MEDIUM, or HIGH.")
        if not isinstance(task["owner"], str) or not task["owner"].strip():
            raise JSONParserError(f"Task at position {index} field 'owner' must be a non-empty string.")
        if task["owner"] not in ALLOWED_TASK_OWNERS:
            raise JSONParserError(f"Task at position {index} field 'owner' is not a known agent owner.")
        if not isinstance(task["estimated_minutes"], int) or task["estimated_minutes"] <= 0:
            raise JSONParserError(f"Task at position {index} field 'estimated_minutes' must be a positive integer.")
        if not isinstance(task["depends_on"], list):
            raise JSONParserError(f"Task at position {index} field 'depends_on' must be a list.")
        if not all(isinstance(task_id, int) for task_id in task["depends_on"]):
            raise JSONParserError(f"Task at position {index} field 'depends_on' must contain only integers.")
        if any(task_id >= task["id"] for task_id in task["depends_on"]):
            raise JSONParserError(f"Task at position {index} dependencies must reference earlier task ids.")
        if task["id"] in seen_ids:
            raise JSONParserError(f"Task id {task['id']} is duplicated.")
        if any(task_id not in seen_ids for task_id in task["depends_on"]):
            raise JSONParserError(f"Task at position {index} depends on an unknown task id.")
        seen_ids.add(task["id"])

    return payload
