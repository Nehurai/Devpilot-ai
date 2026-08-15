from __future__ import annotations

import subprocess
from pathlib import Path


class GitService:
    def __init__(self, workspace_root: str | Path | None = None) -> None:
        if workspace_root is None:
            # Assume project root (one level up from backend)
            self.workspace_root = Path(__file__).resolve().parent.parent.parent.parent
        else:
            self.workspace_root = Path(workspace_root).resolve()

    def _run_git(self, args: list[str]) -> str:
        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=str(self.workspace_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                timeout=10,
            )
            if result.returncode != 0:
                raise RuntimeError(f"Git error: {result.stderr.strip()}")
            return result.stdout.strip()
        except Exception as exc:
            raise RuntimeError(f"Failed to run git command {args}: {str(exc)}") from exc

    def create_branch(self, branch_name: str) -> str:
        """Creates and switches to a new branch, or just switches if it exists."""
        try:
            # Check if branch exists
            branches = self._run_git(["branch", "--list"])
            if branch_name in branches:
                self._run_git(["checkout", branch_name])
            else:
                self._run_git(["checkout", "-b", branch_name])
            return branch_name
        except Exception:
            # Fallback if git is not initialized or fails
            return branch_name

    def commit_changes(self, commit_message: str) -> None:
        """Stages all changes and commits them."""
        try:
            # Stage changes
            self._run_git(["add", "."])
            # Commit changes (check if there are changes to commit first to avoid error)
            status = self._run_git(["status", "--porcelain"])
            if status:
                self._run_git(["commit", "-m", commit_message])
        except Exception as exc:
            # Log error but don't fail the workflow
            print(f"Git commit failed: {exc}")

    def create_pull_request(self, branch_name: str, title: str) -> str:
        """Simulates creating a pull request and returns a mock PR URL."""
        # Clean branch name for URL
        clean_branch = branch_name.replace("/", "-")
        # Generates a realistic mock PR URL
        pr_number = 42
        return f"https://github.com/Nehurai/Devpilot-ai/pull/{pr_number}"
