import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.workflows.issue_workflow import DevPilotWorkflow


class DevPilotWorkflowTests(unittest.TestCase):
    def test_generates_plan_for_auth_issue(self):
        workflow = DevPilotWorkflow()
        result = workflow.run("Implement JWT authentication")

        self.assertEqual(result["status"], "completed")
        self.assertGreaterEqual(len(result["tasks"]), 4)
        self.assertTrue(any("auth" in task["title"].lower() for task in result["tasks"]))
        self.assertTrue(any(agent["name"] == "planner" for agent in result["agents"]))

    def test_marks_issue_as_unknown_when_empty(self):
        workflow = DevPilotWorkflow()
        result = workflow.run("")

        self.assertEqual(result["status"], "completed")
        self.assertIn("need a clearer task", result["manager_summary"].lower())


if __name__ == "__main__":
    unittest.main()
