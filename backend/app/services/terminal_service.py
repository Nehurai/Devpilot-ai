from __future__ import annotations

import subprocess
import sys
from pathlib import Path


class TerminalService:
    def __init__(self, workspace_root: str | Path | None = None) -> None:
        if workspace_root is None:
            # Assume backend directory
            self.workspace_root = Path(__file__).resolve().parent.parent.parent
        else:
            self.workspace_root = Path(workspace_root).resolve()

    def run_pytest(self) -> dict:
        """Runs pytest on the test suite using the virtual environment."""
        # Find Python executable in .venv
        venv_dir = self.workspace_root.parent / ".venv"
        
        # On Windows, Scripts contains python.exe
        python_exe = venv_dir / "Scripts" / "python.exe"
        if not python_exe.exists():
            # Fallback to current sys.executable
            python_exe = Path(sys.executable)

        cmd = [str(python_exe), "-m", "pytest", "tests"]
        generated_dir = self.workspace_root / "generated"

        try:
            result = subprocess.run(
                cmd,
                cwd=str(generated_dir) if generated_dir.exists() else str(self.workspace_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            
            # Parse output for count of passed/failed
            output = result.stdout
            passed_count = 0
            failed_count = 0
            
            # Look for e.g. "19 passed in 3.22s" or "4 failed, 15 passed in 1.2s"
            # Simple regex search
            import re
            passed_match = re.search(r"(\d+)\s+passed", output)
            failed_match = re.search(r"(\d+)\s+failed", output)
            
            if passed_match:
                passed_count = int(passed_match.group(1))
            if failed_match:
                failed_count = int(failed_match.group(1))
            
            # Check if there were collection errors
            if "ERRORS" in output or "collection failed" in output:
                failed_count = max(failed_count, 1)

            return {
                "success": result.returncode == 0,
                "passed_count": passed_count,
                "failed_count": failed_count,
                "output": output,
                "exit_code": result.returncode,
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "passed_count": 0,
                "failed_count": 1,
                "output": "Pytest execution timed out after 30 seconds.",
                "exit_code": -1,
            }
        except Exception as exc:
            return {
                "success": False,
                "passed_count": 0,
                "failed_count": 1,
                "output": f"Failed to run pytest: {str(exc)}",
                "exit_code": -2,
            }
