import unittest

from app.services.json_parser import JSONParserError, parse_json_object, parse_task_payload


class JSONParserTests(unittest.TestCase):
    def test_extracts_json_from_fenced_response(self) -> None:
        payload = parse_json_object(
            """```json
{"tasks": []}
```"""
        )

        self.assertEqual(payload, {"tasks": []})

    def test_rejects_conversational_preamble(self) -> None:
        with self.assertRaisesRegex(JSONParserError, "only a JSON object"):
            parse_task_payload('Hello! Here is your answer: {"tasks": []}')

    def test_requires_tasks_list(self) -> None:
        with self.assertRaisesRegex(JSONParserError, "tasks"):
            parse_task_payload('{"items": []}')

    def test_requires_dependency_graph_fields(self) -> None:
        with self.assertRaisesRegex(JSONParserError, "depends_on"):
            parse_task_payload(
                '{"tasks":[{"id":1,"title":"Create User Model","priority":"HIGH","owner":"BackendEngineer","estimated_minutes":45}]}'
            )

    def test_rejects_unknown_owner(self) -> None:
        with self.assertRaisesRegex(JSONParserError, "known agent owner"):
            parse_task_payload(
                '{"tasks":[{"id":1,"title":"User Model","priority":"HIGH","owner":"Intern","estimated_minutes":45,"depends_on":[]}]}'
            )

    def test_rejects_unknown_dependency(self) -> None:
        with self.assertRaisesRegex(JSONParserError, "earlier task ids|unknown task id"):
            parse_task_payload(
                '{"tasks":[{"id":1,"title":"User Model","priority":"HIGH","owner":"BackendEngineer","estimated_minutes":45,"depends_on":[99]}]}'
            )


if __name__ == "__main__":
    unittest.main()
