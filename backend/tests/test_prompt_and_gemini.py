import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.gemini_service import GeminiService
from app.utils.prompt_loader import load_prompt


class PromptLoaderTests(unittest.TestCase):
    def test_load_prompt_reads_versioned_prompt_file(self) -> None:
        prompt = load_prompt("planner", "v1")

        self.assertIn("Principal Software Architect", prompt)
        self.assertIn("Return ONLY valid JSON", prompt)


class GeminiServiceTests(unittest.TestCase):
    @patch("app.services.gemini_service.genai.Client")
    def test_generate_json_parses_json_payload(self, client_cls) -> None:
        mock_client = client_cls.return_value
        mock_client.models.generate_content.return_value = type(
            "Response",
            (),
            {"text": '{"tasks": [{"id": 1, "title": "Create User Model", "priority": "HIGH", "owner": "BackendEngineer"}]}'},
        )()

        service = GeminiService(api_key="fake-key", model="fake-model")
        payload = service.generate_json("Create the user model")

        self.assertEqual(payload["tasks"][0]["title"], "Create User Model")
        self.assertEqual(payload["tasks"][0]["owner"], "BackendEngineer")


if __name__ == "__main__":
    unittest.main()
