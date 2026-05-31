import ast
from datetime import UTC, datetime
from typing import Any, Protocol

from agentic_rag.domain.agent import CalculatorInput, GetTimeInput, ReadFileInput
from agentic_rag.repository.file import FileRepository

_ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod)
_ALLOWED_UNARYOPS = (ast.USub, ast.UAdd)


class Tool(Protocol):
    name: str
    description: str

    def input_schema(self) -> dict[str, Any]: ...

    def run(self, tool_input: dict[str, Any]) -> str: ...


class GetTimeTool:
    name = "get_time"
    description = "Return the current time in UTC as an ISO-8601 timestamp."

    def input_schema(self) -> dict[str, Any]:
        return GetTimeInput.tool_input_schema()

    def run(self, tool_input: dict[str, Any]) -> str:
        GetTimeInput.model_validate(tool_input)
        return datetime.now(UTC).isoformat()


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("only numeric constants are allowed")
        return float(node.value)
    if isinstance(node, ast.BinOp) and isinstance(node.op, _ALLOWED_BINOPS):
        return _apply_binop(node.op, _eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, _ALLOWED_UNARYOPS):
        operand = _eval_node(node.operand)
        return -operand if isinstance(node.op, ast.USub) else +operand
    raise ValueError(f"disallowed expression element: {type(node).__name__}")


def _apply_binop(op: ast.operator, left: float, right: float) -> float:
    if isinstance(op, ast.Add):
        return left + right
    if isinstance(op, ast.Sub):
        return left - right
    if isinstance(op, ast.Mult):
        return left * right
    if isinstance(op, ast.Div):
        return left / right
    if isinstance(op, ast.Pow):
        # float.__pow__ is typed to return Any (it can yield complex); we only
        # admit real operands, so the result is always a float here.
        return float(left**right)
    return left % right


def _safe_eval(expr: str) -> float:
    tree = ast.parse(expr, mode="eval")
    if not isinstance(tree, ast.Expression):
        raise ValueError("expression did not parse to a single expression")
    return _eval_node(tree.body)


class CalculatorTool:
    name = "calculator"
    description = (
        "Evaluate a basic arithmetic expression (+, -, *, /, **, %) over numbers "
        "and return the numeric result. Does not support variables or function calls."
    )

    def input_schema(self) -> dict[str, Any]:
        return CalculatorInput.tool_input_schema()

    def run(self, tool_input: dict[str, Any]) -> str:
        validated = CalculatorInput.model_validate(tool_input)
        return str(_safe_eval(validated.expression))


class ReadFileTool:
    name = "read_file"
    description = (
        "Read a UTF-8 text file by its path relative to the configured data root "
        "and return its contents."
    )

    def __init__(self, file_repository: FileRepository) -> None:
        self._file_repository = file_repository

    def input_schema(self) -> dict[str, Any]:
        return ReadFileInput.tool_input_schema()

    def run(self, tool_input: dict[str, Any]) -> str:
        validated = ReadFileInput.model_validate(tool_input)
        return self._file_repository.read(validated.path)


class ToolRegistry:
    def __init__(self, tools: list[Tool]) -> None:
        self._tools = {tool.name: tool for tool in tools}

    def specs(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema(),
            }
            for tool in self._tools.values()
        ]

    def dispatch(self, name: str, tool_input: dict[str, Any]) -> str:
        if name not in self._tools:
            raise KeyError(f"unknown tool: {name}")
        return self._tools[name].run(tool_input)
