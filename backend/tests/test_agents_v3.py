import unittest
from pathlib import Path
from uuid import uuid4

from app.agents.testing_engineer import TestingEngineerAgent
from app.agents.security_engineer import SecurityEngineerAgent
from app.agents.reviewer import ReviewerAgent
from app.agents.documentation_engineer import DocumentationEngineerAgent
from app.models.context import AgentContext
from app.models.state import AgentState, GeneratedFile
from app.services.filesystem_service import FilesystemService
from app.workflows.planning_graph import PlanningWorkflow


class MockGeminiService:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text

    def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
        return self.response_text


class MockTerminalService:
    def __init__(self, success: bool = True) -> None:
        self.success = success

    def run_pytest(self) -> dict:
        return {
            "success": self.success,
            "passed_count": 5,
            "failed_count": 0 if self.success else 1,
            "output": "mock pytest run output text",
            "exit_code": 0 if self.success else 1,
        }


class AgentsV3Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.output_root = Path.cwd() / ".test-output" / f"{self._testMethodName}-{uuid4().hex}"
        self.output_root.mkdir(parents=True)
        self.filesystem = FilesystemService(self.output_root)

    def test_testing_engineer(self) -> None:
        gemini_mock = MockGeminiService("""
        {
          "path": "tests/test_mock.py",
          "content": "def test_mock():\\n    assert True"
        }
        """)
        terminal_mock = MockTerminalService(success=True)
        
        agent = TestingEngineerAgent(
            gemini_service=gemini_mock,
            filesystem_service=self.filesystem,
            terminal_service=terminal_mock,
        )
        
        state = AgentState(
            issue="Test Issue",
            context=AgentContext(output_directory=str(self.output_root)),
        )
        # Add a generated file to satisfy build prompt
        state.generated_files.append(
            GeneratedFile(path="src/dummy.py", status="CREATED", agent="BackendEngineer")
        )
        
        result = agent.run(state)
        
        self.assertEqual(result.current_agent, "TestingEngineer")
        self.assertIsNotNone(result.test_report)
        self.assertTrue(result.test_report.success)
        self.assertEqual(result.test_report.passed_count, 5)
        self.assertEqual(result.test_report.failed_count, 0)
        self.assertIn("mock pytest run output", result.test_report.output)

    def test_security_engineer(self) -> None:
        gemini_mock = MockGeminiService("""
        {
          "score": 95,
          "findings": ["No hardcoded secrets found."],
          "risk_level": "LOW"
        }
        """)
        
        agent = SecurityEngineerAgent(
            gemini_service=gemini_mock,
            filesystem_service=self.filesystem,
        )
        
        state = AgentState(
            issue="Test Issue",
            context=AgentContext(output_directory=str(self.output_root)),
        )
        
        result = agent.run(state)
        
        self.assertEqual(result.current_agent, "SecurityEngineer")
        self.assertIsNotNone(result.security_report)
        self.assertEqual(result.security_report.score, 95)
        self.assertEqual(result.security_report.risk_level, "LOW")
        self.assertIn("No hardcoded secrets found.", result.security_report.findings)

    def test_reviewer(self) -> None:
        gemini_mock = MockGeminiService("""
        {
          "score": 88,
          "issues": ["Minor formatting issue"],
          "recommendations": ["Format using black"],
          "decision": "APPROVED"
        }
        """)
        
        agent = ReviewerAgent(
            gemini_service=gemini_mock,
            filesystem_service=self.filesystem,
        )
        
        state = AgentState(
            issue="Test Issue",
            context=AgentContext(output_directory=str(self.output_root)),
        )
        
        result = agent.run(state)
        
        self.assertEqual(result.current_agent, "Reviewer")
        self.assertIsNotNone(result.review_report)
        self.assertEqual(result.review_report.score, 88)
        self.assertEqual(result.review_report.decision, "APPROVED")
        self.assertIn("Minor formatting issue", result.review_report.issues)

    def test_documentation_engineer(self) -> None:
        gemini_mock = MockGeminiService("""
        {
          "path": "README.md",
          "content": "# Test System Documentation\\nSetup details..."
        }
        """)
        
        agent = DocumentationEngineerAgent(
            gemini_service=gemini_mock,
            filesystem_service=self.filesystem,
        )
        
        state = AgentState(
            issue="Test Issue",
            context=AgentContext(output_directory=str(self.output_root)),
        )
        
        result = agent.run(state)
        
        self.assertEqual(result.current_agent, "DocumentationEngineer")
        self.assertEqual(len(result.generated_files), 1)
        doc_file = Path(result.generated_files[0].path)
        self.assertTrue(doc_file.exists())
        self.assertEqual(doc_file.name, "README.md")
        self.assertIn("Test System Documentation", doc_file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
