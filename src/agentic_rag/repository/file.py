from pathlib import Path


class FileRepository:
    """Reads files confined to a single configured root directory.

    All reads are sandboxed: a resolved target outside the root is rejected,
    so the agent cannot escape via "../" segments or absolute paths.
    """

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root).resolve()

    def read(self, relative_path: str) -> str:
        target = (self._root / relative_path).resolve()
        if not target.is_relative_to(self._root):
            raise ValueError(f"path escapes the sandbox root: {relative_path}")
        return target.read_text(encoding="utf-8")
