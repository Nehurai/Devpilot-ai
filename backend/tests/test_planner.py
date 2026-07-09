import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.planner import PlannerAgent
from app.models.state import AgentState


class FakeGeminiService:
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
        self.calls += 1
        return """
        {
          "tasks": [
            {
              "id": 1,
              "title": "User Model",
              "priority": "HIGH",
              "owner": "BackendEngineer",
              "estimated_minutes": 45,
              "depends_on": []
            },
            {
              "id": 2,
              "title": "JWT Utility",
              "priority": "HIGH",
              "owner": "BackendEngineer",
              "estimated_minutes": 60,
              "depends_on": [1]
            },
            {
              "id": 3,
              "title": "Login API",
              "priority": "HIGH",
              "owner": "BackendEngineer",
              "estimated_minutes": 75,
              "depends_on": [1, 2]
            },
            {
              "id": 4,
              "title": "Register API",
              "priority": "HIGH",
              "owner": "BackendEngineer",
              "estimated_minutes": 75,
              "depends_on": [1, 2]
            },
            {
              "id": 5,
              "title": "Middleware",
              "priority": "HIGH",
              "owner": "BackendEngineer",
              "estimated_minutes": 60,
              "depends_on": [2, 3, 4]
            },
            {
              "id": 6,
              "title": "Tests",
              "priority": "MEDIUM",
              "owner": "TestingEngineer",
              "estimated_minutes": 90,
              "depends_on": [3, 4, 5]
            },
            {
              "id": 7,
              "title": "Documentation",
              "priority": "LOW",
              "owner": "DocumentationEngineer",
              "estimated_minutes": 30,
              "depends_on": [6]
            }
          ]
        }
        """


class PlannerAgentTests(unittest.TestCase):
    def test_generates_tasks_with_owners_estimates_and_dependencies(self) -> None:
        state = AgentState(issue="Build JWT Authentication with Refresh Tokens")
        planner = PlannerAgent(gemini_service=FakeGeminiService())

        result = planner.run(state)

        self.assertEqual(result.status, "planned")
        self.assertEqual(result.current_agent, "Planner")
        self.assertEqual(len(result.tasks), 7)
        self.assertEqual(result.tasks[1].owner, "BackendEngineer")
        self.assertEqual(result.tasks[1].estimated_minutes, 60)
        self.assertEqual(result.tasks[1].depends_on, [1])
        self.assertEqual(
            [task.title for task in result.tasks],
            ["User Model", "JWT Utility", "Login API", "Register API", "Middleware", "Tests", "Documentation"],
        )
        self.assertTrue(any("[Planner] Loading Prompt..." in log for log in result.logs))
        self.assertTrue(any("[Planner] Generated 7 Tasks..." in log for log in result.logs))

    def test_plan_returns_task_list_directly(self) -> None:
        logs: list[str] = []
        planner = PlannerAgent(gemini_service=FakeGeminiService())

        tasks = planner.plan("Build JWT Authentication", logs=logs)

        self.assertEqual(len(tasks), 7)
        self.assertEqual(tasks[0].title, "User Model")
        self.assertEqual(logs[-1], "[Planner] Generated 7 Tasks...")

    def test_retries_once_when_gemini_returns_malformed_payload(self) -> None:
        class FlakyGeminiService(FakeGeminiService):
            def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
                self.calls += 1
                if self.calls == 1:
                    return "Hello! Here is your answer."
                return """
                {
                  "tasks": [
                    {"id": 1, "title": "User Model", "priority": "HIGH", "owner": "BackendEngineer", "estimated_minutes": 45, "depends_on": []},
                    {"id": 2, "title": "JWT Utility", "priority": "HIGH", "owner": "BackendEngineer", "estimated_minutes": 60, "depends_on": [1]},
                    {"id": 3, "title": "Login API", "priority": "HIGH", "owner": "BackendEngineer", "estimated_minutes": 75, "depends_on": [1, 2]},
                    {"id": 4, "title": "Register API", "priority": "HIGH", "owner": "BackendEngineer", "estimated_minutes": 75, "depends_on": [1, 2]},
                    {"id": 5, "title": "Middleware", "priority": "HIGH", "owner": "BackendEngineer", "estimated_minutes": 60, "depends_on": [2, 3, 4]},
                    {"id": 6, "title": "Tests", "priority": "MEDIUM", "owner": "TestingEngineer", "estimated_minutes": 90, "depends_on": [3, 4, 5]},
                    {"id": 7, "title": "Documentation", "priority": "LOW", "owner": "DocumentationEngineer", "estimated_minutes": 30, "depends_on": [6]}
                  ]
                }
                """

        logs: list[str] = []
        service = FlakyGeminiService()
        planner = PlannerAgent(gemini_service=service)

        tasks = planner.plan("Build JWT Authentication", logs=logs)

        self.assertEqual(len(tasks), 7)
        self.assertEqual(service.calls, 2)
        self.assertTrue(any("Retrying Gemini once..." in log for log in logs))


if __name__ == "__main__":
    unittest.main()
