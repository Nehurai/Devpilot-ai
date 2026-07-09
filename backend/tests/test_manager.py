import unittest

from app.agents.manager import ManagerAgent
from app.models.task import Task


class FakePlannerAgent:
    def plan(self, issue: str, logs: list[str] | None = None) -> list[Task]:
        if logs is not None:
            logs.append("[Planner] Generated 2 Tasks...")
        return [
            Task(id=1, title="User Model", priority="HIGH", owner="BackendEngineer", estimated_minutes=45, depends_on=[]),
            Task(id=2, title="Tests", priority="MEDIUM", owner="TestingEngineer", estimated_minutes=60, depends_on=[1]),
        ]


class ManagerAgentTests(unittest.TestCase):
    def test_start_project_creates_state_and_decides_next_agent(self) -> None:
        manager = ManagerAgent(planner_agent=FakePlannerAgent())

        state = manager.start_project("Build JWT Authentication")

        self.assertEqual(state.issue, "Build JWT Authentication")
        self.assertEqual(state.status, "planned")
        self.assertEqual(state.current_agent, "Manager")
        self.assertEqual(state.next_agent, "BackendEngineer")
        self.assertEqual(len(state.tasks), 2)
        self.assertEqual([event.agent for event in state.timeline], ["Planner", "Manager"])
        self.assertTrue(all(event.status == "completed" for event in state.timeline))
        self.assertTrue(all(event.duration_ms >= 0 for event in state.timeline))
        self.assertTrue(any("[Manager] Delegating to Planner..." in log for log in state.logs))
        self.assertTrue(any("[Planner] Generated 2 Tasks..." in log for log in state.logs))


if __name__ == "__main__":
    unittest.main()
