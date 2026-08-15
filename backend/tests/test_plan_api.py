import unittest

from fastapi.testclient import TestClient

from app import main as app_module
from app.models.state import GeneratedFile
from app.models.task import Task
from app.workflows.planning_graph import PlanningWorkflow


class FakePlannerAgent:
    def plan(self, issue: str, logs: list[str] | None = None) -> list[Task]:
        if logs is not None:
            logs.append("[Planner] Generated 7 Tasks...")
        return [
            Task(id=1, title="User Model", priority="HIGH", owner="BackendEngineer", estimated_minutes=45, depends_on=[]),
            Task(id=2, title="JWT Utility", priority="HIGH", owner="BackendEngineer", estimated_minutes=60, depends_on=[1]),
            Task(id=3, title="Login API", priority="HIGH", owner="BackendEngineer", estimated_minutes=75, depends_on=[1, 2]),
            Task(id=4, title="Register API", priority="HIGH", owner="BackendEngineer", estimated_minutes=75, depends_on=[1, 2]),
            Task(id=5, title="Middleware", priority="HIGH", owner="BackendEngineer", estimated_minutes=60, depends_on=[2, 3, 4]),
            Task(id=6, title="Tests", priority="MEDIUM", owner="TestingEngineer", estimated_minutes=90, depends_on=[3, 4, 5]),
            Task(id=7, title="Documentation", priority="LOW", owner="DocumentationEngineer", estimated_minutes=30, depends_on=[6]),
        ]


class FakeBackendEngineerAgent:
    def run(self, state):
        state.generated_files.append(
            GeneratedFile(
                path="C:\\generated\\src\\auth\\jwt.py",
                status="CREATED",
                agent="BackendEngineer",
                task_id=state.tasks[0].id,
            )
        )
        state.logs.append("[BackendEngineer] Wrote File: C:\\generated\\src\\auth\\jwt.py")
        state.status = "file_generated"
        state.current_agent = "BackendEngineer"
        return state


class PlanEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_workflow = app_module.planning_workflow
        from unittest.mock import MagicMock
        testing_mock = MagicMock()
        testing_mock.run.side_effect = lambda state: state
        
        security_mock = MagicMock()
        security_mock.run.side_effect = lambda state: state
        
        reviewer_mock = MagicMock()
        reviewer_mock.run.side_effect = lambda state: state
        
        doc_mock = MagicMock()
        doc_mock.run.side_effect = lambda state: state
        
        app_module.planning_workflow = PlanningWorkflow(
            planner_agent=FakePlannerAgent(),
            backend_engineer_agent=FakeBackendEngineerAgent(),
            testing_engineer_agent=testing_mock,
            security_engineer_agent=security_mock,
            reviewer_agent=reviewer_mock,
            documentation_engineer_agent=doc_mock,
        )
        self.client = TestClient(app_module.app)

    def tearDown(self) -> None:
        app_module.planning_workflow = self.original_workflow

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
        self.assertEqual(payload["next_agent"], "BackendEngineer")
        self.assertEqual(len(payload["tasks"]), 7)
        self.assertEqual(payload["tasks"][0]["title"], "User Model")
        self.assertEqual([event["agent"] for event in payload["timeline"]], ["Planner", "Manager"])
        self.assertIn("duration_ms", payload["timeline"][0])
        self.assertTrue(any(log.startswith("[Manager]") for log in payload["logs"]))
        self.assertTrue(any(log.startswith("[Planner]") for log in payload["logs"]))

    def test_generate_file_endpoint_returns_generated_files(self) -> None:
        task = {
            "id": 2,
            "title": "JWT Utility",
            "priority": "HIGH",
            "status": "PENDING",
            "owner": "BackendEngineer",
            "estimated_minutes": 60,
            "depends_on": [1],
        }

        response = self.client.post(
            "/generate-file",
            json={
                "issue": "Build JWT Authentication",
                "task": task,
                "context": {
                    "project_type": "FastAPI REST API",
                    "language": "Python",
                    "framework": "FastAPI",
                    "output_directory": "generated",
                },
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "file_generated")
        self.assertEqual(payload["next_agent"], "END")
        self.assertEqual(payload["generated_files"][0]["task_id"], 2)
        self.assertTrue(any(log.startswith("[BackendEngineer]") for log in payload["logs"]))


if __name__ == "__main__":
    unittest.main()
