import unittest
from uuid import uuid4
from pathlib import Path

from app.agents.backend_engineer import BackendEngineerAgent
from app.models.context import AgentContext
from app.models.state import AgentState
from app.models.task import Task
from app.services.filesystem_service import FilesystemService, FilesystemServiceError


class FakeGeminiService:
    def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
        return """
        {
          "path": "src/auth/jwt.py",
          "content": "from datetime import datetime\\n\\ndef create_token(subject: str) -> str:\\n    return f'token:{subject}'\\n"
        }
        """


class BackendEngineerAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.output_root = Path.cwd() / ".test-output" / f"{self._testMethodName}-{uuid4().hex}"
        self.output_root.mkdir(parents=True)

    def test_generates_one_file_for_backend_task(self) -> None:
        filesystem = FilesystemService(self.output_root)
        agent = BackendEngineerAgent(gemini_service=FakeGeminiService(), filesystem_service=filesystem)
        task = Task(
            id=2,
            title="JWT Utility",
            priority="HIGH",
            owner="BackendEngineer",
            estimated_minutes=60,
            depends_on=[1],
        )

        generated_file = agent.generate_file(task, AgentContext(output_directory=str(self.output_root)), logs=[])

        path = Path(generated_file.path)
        self.assertTrue(path.exists())
        self.assertEqual(path.name, "jwt.py")
        self.assertIn("create_token", path.read_text(encoding="utf-8"))
        self.assertEqual(generated_file.task_id, 2)

    def test_run_updates_state_generated_files_and_timeline(self) -> None:
        filesystem = FilesystemService(self.output_root)
        agent = BackendEngineerAgent(gemini_service=FakeGeminiService(), filesystem_service=filesystem)
        state = AgentState(
            issue="Build JWT Authentication",
            context=AgentContext(output_directory=str(self.output_root)),
            tasks=[
                Task(
                    id=2,
                    title="JWT Utility",
                    priority="HIGH",
                    owner="BackendEngineer",
                    estimated_minutes=60,
                    depends_on=[1],
                )
            ],
        )

        result = agent.run(state)

        self.assertEqual(result.status, "file_generated")
        self.assertEqual(result.current_agent, "BackendEngineer")
        self.assertEqual(len(result.generated_files), 1)
        self.assertEqual(result.timeline[-1].agent, "BackendEngineer")


class FilesystemServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.output_root = Path.cwd() / ".test-output" / f"{self._testMethodName}-{uuid4().hex}"
        self.output_root.mkdir(parents=True)

    def test_rejects_paths_outside_output_directory(self) -> None:
        filesystem = FilesystemService(self.output_root)

        with self.assertRaises(FilesystemServiceError):
            filesystem.write_file("../escape.py", "bad")


if __name__ == "__main__":
    unittest.main()
