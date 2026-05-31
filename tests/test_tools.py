from datetime import datetime
from pathlib import Path

import pytest

from agentic_rag.repository.file import FileRepository
from agentic_rag.service.tools import (
    CalculatorTool,
    GetTimeTool,
    ReadFileTool,
    ToolRegistry,
    _safe_eval,
)


def test_calculator_evaluates_basic_expression() -> None:
    tool = CalculatorTool()
    assert tool.run({"expression": "17*23"}) == str(float(391))


def test_calculator_division_by_zero_raises() -> None:
    with pytest.raises(ZeroDivisionError):
        _safe_eval("1/0")


def test_calculator_rejects_unsafe_expression() -> None:
    with pytest.raises(ValueError):
        _safe_eval("__import__('os').system('echo hi')")
    with pytest.raises(ValueError):
        _safe_eval("(1).__class__")


def test_get_time_returns_parseable_iso_timestamp() -> None:
    tool = GetTimeTool()
    parsed = datetime.fromisoformat(tool.run({}))
    assert parsed.tzinfo is not None


def test_read_file_reads_within_root(tmp_path: Path) -> None:
    (tmp_path / "note.txt").write_text("hello sandbox", encoding="utf-8")
    tool = ReadFileTool(FileRepository(tmp_path))
    assert tool.run({"path": "note.txt"}) == "hello sandbox"


def test_read_file_rejects_relative_escape(tmp_path: Path) -> None:
    tool = ReadFileTool(FileRepository(tmp_path))
    with pytest.raises(ValueError):
        tool.run({"path": "../escape.txt"})


def test_read_file_rejects_absolute_path_outside_root(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    tool = ReadFileTool(FileRepository(tmp_path / "root"))
    with pytest.raises(ValueError):
        tool.run({"path": str(outside)})


def test_registry_specs_shape_and_dispatch(tmp_path: Path) -> None:
    registry = ToolRegistry([GetTimeTool(), CalculatorTool()])
    specs = registry.specs()

    for spec in specs:
        assert set(spec) == {"name", "description", "input_schema"}

    assert registry.dispatch("calculator", {"expression": "2+2"}) == str(float(4))
    with pytest.raises(KeyError):
        registry.dispatch("does_not_exist", {})
