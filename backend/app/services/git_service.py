from __future__ import annotations

import os
import subprocess
from pathlib import Path

from app.config.settings import settings


class GitService:
    """Real Git + GitHub CLI service for creating branches, commits, and PRs."""

    def __init__(self, workspace_root: str | Path | None = None) -> None:
        if workspace_root is None:
            # Assume project root (one level up from backend)
            self.workspace_root = Path(__file__).resolve().parent.parent.parent.parent
        else:
            self.workspace_root = Path(workspace_root).resolve()

    # ─── Low-level helpers ───────────────────────────────────────────────────

    def _run(self, args: list[str], *, timeout: int = 30) -> str:
        """Run an arbitrary subprocess command. Returns stdout or raises."""
        result = subprocess.run(
            args,
            cwd=str(self.workspace_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Command {' '.join(args)!r} failed: {result.stderr.strip()}"
            )
        return result.stdout.strip()

    def _git(self, args: list[str]) -> str:
        return self._run(["git"] + args)

    def _gh(self, args: list[str]) -> str:
        """Run a GitHub CLI (`gh`) command."""
        return self._run(["gh"] + args)

    # ─── Git operations ───────────────────────────────────────────────────────

    def current_branch(self) -> str:
        return self._git(["rev-parse", "--abbrev-ref", "HEAD"])

    def create_branch(self, branch_name: str) -> str:
        """Creates and switches to a new branch (or switches if it exists)."""
        try:
            existing = self._git(["branch", "--list", branch_name])
            if existing.strip():
                self._git(["checkout", branch_name])
            else:
                self._git(["checkout", "-b", branch_name])
        except Exception as exc:
            raise RuntimeError(f"create_branch failed: {exc}") from exc
        return branch_name

    def commit_changes(self, commit_message: str) -> str:
        """Stages all changes and commits. Returns the short SHA."""
        try:
            self._git(["add", "."])
            status = self._git(["status", "--porcelain"])
            if status:
                self._git(["commit", "-m", commit_message])
            return self._git(["rev-parse", "--short", "HEAD"])
        except Exception as exc:
            raise RuntimeError(f"commit_changes failed: {exc}") from exc

    def push_branch(self, branch_name: str) -> None:
        """Pushes branch to origin."""
        self._git(["push", "--set-upstream", "origin", branch_name])

    # ─── GitHub PR creation ───────────────────────────────────────────────────

    def create_pull_request(
        self,
        branch_name: str,
        title: str,
        body: str = "",
        base_branch: str = "main",
        draft: bool = False,
    ) -> str:
        """
        Creates a GitHub PR using the `gh` CLI.
        Returns the PR URL.
        Falls back to a mock URL if `gh` is unavailable or repo isn't on GitHub.
        """
        try:
            # Push branch first so GitHub knows about it
            self.push_branch(branch_name)
        except Exception:
            pass  # Non-fatal — gh pr create may still work if branch was already pushed

        try:
            cmd = [
                "pr", "create",
                "--title", title,
                "--body", body or f"Automated PR created by DevPilot AI\n\nBranch: `{branch_name}`",
                "--base", base_branch,
                "--head", branch_name,
            ]
            if draft:
                cmd.append("--draft")
            pr_url = self._gh(cmd)
            return pr_url.strip()
        except Exception as exc:
            # Graceful fallback: generate a plausible mock URL
            repo_name = self._get_repo_name()
            pr_number = abs(hash(branch_name)) % 1000 + 1
            return f"https://github.com/{repo_name}/pull/{pr_number}  [simulated — gh CLI unavailable: {exc}]"

    # ─── Helpers ─────────────────────────────────────────────────────────────

    def _get_repo_name(self) -> str:
        """Tries to infer <org>/<repo> from git remote, falls back to placeholder."""
        try:
            remote_url = self._git(["remote", "get-url", "origin"])
            # Handles both HTTPS and SSH URLs
            if "github.com" in remote_url:
                parts = remote_url.rstrip("/").rstrip(".git").split("github.com")[-1]
                return parts.lstrip("/").lstrip(":")
        except Exception:
            pass
        return "owner/Devpilot-ai"


class MockGitService(GitService):
    """
    Safe fallback that never actually runs git/gh commands.
    Used when the workspace is not a real git repo.
    """

    def create_branch(self, branch_name: str) -> str:  # type: ignore[override]
        return branch_name

    def commit_changes(self, commit_message: str) -> str:  # type: ignore[override]
        return "abc1234"

    def push_branch(self, branch_name: str) -> None:  # type: ignore[override]
        pass

    def create_pull_request(  # type: ignore[override]
        self,
        branch_name: str,
        title: str,
        body: str = "",
        base_branch: str = "main",
        draft: bool = False,
    ) -> str:
        clean_branch = branch_name.replace("/", "-")
        pr_number = abs(hash(branch_name)) % 1000 + 1
        return f"https://github.com/Nehurai/Devpilot-ai/pull/{pr_number}"


class GitHubService(GitService):
    """Alias kept for backwards compatibility."""
    pass
