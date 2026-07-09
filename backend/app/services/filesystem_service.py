from __future__ import annotations

from pathlib import Path


class FilesystemServiceError(ValueError):
    """Raised when a requested filesystem operation is outside the workspace boundary."""


class FilesystemService:
    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_inside_root(self, relative_path: str) -> Path:
        if not relative_path or Path(relative_path).is_absolute():
            raise FilesystemServiceError("Generated file path must be a relative path.")

        target_path = (self.root_dir / relative_path).resolve()
        if self.root_dir != target_path and self.root_dir not in target_path.parents:
            raise FilesystemServiceError("Generated file path escapes the output directory.")
        return target_path

    def write_file(self, relative_path: str, content: str) -> str:
        target_path = self._resolve_inside_root(relative_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(content, encoding="utf-8")
        return str(target_path)

    def read_file(self, relative_path: str) -> str:
        return self._resolve_inside_root(relative_path).read_text(encoding="utf-8")
