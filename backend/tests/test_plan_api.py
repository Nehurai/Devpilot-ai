import unittest

from fastapi.testclient import TestClient

from app.main import app


class PlanEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_plan_endpoint_returns_structured_tasks(self) -> None:
        response = self.client.post(
            "/plan",
            json={"issue": "Build JWT Authentication with Refresh Tokens"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["issue"], "Build JWT Authentication with Refresh Tokens")
        self.assertEqual(payload["current_agent"], "Manager")
        self.assertEqual(payload["status"], "planned")
        self.assertIn("next_agent", payload)
        self.assertGreaterEqual(len(payload["tasks"]), 4)
        self.assertTrue(any(task["title"].lower().startswith("create") for task in payload["tasks"]))
        self.assertTrue(any(task["priority"] for task in payload["tasks"]))


if __name__ == "__main__":
    unittest.main()
