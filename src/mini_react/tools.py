import ast
import operator
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mini_react.memory.profile import DEFAULT_PROFILE_PATH, update_preference
from mini_react.models import ToolDef

_BIN_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}

_WEATHER_DATA: dict[str, str] = {
    "北京": "晴，12°C，微风",
    "上海": "多云，16°C，东南风 3 级",
    "深圳": "阵雨，24°C，湿度 78%",
    "杭州": "晴转多云，15°C，微风",
    "成都": "阴，14°C，无持续风向",
}


def _eval_node(node: ast.AST) -> float:
    if (
        isinstance(node, ast.Constant)
        and isinstance(node.value, int | float)
        and not isinstance(node.value, bool)
    ):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval_node(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        return _BIN_OPS[type(node.op)](left, right)
    raise ValueError("unsupported expression")


def calculate(expression: str) -> str:
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"invalid expression: {expression}") from e
    value = _eval_node(tree.body)
    if value.is_integer():
        return str(int(value))
    return str(value)


def read_file(path: str, sandbox_dir: Path | str = "sandbox") -> str:
    raw_path = path.strip()
    if not raw_path:
        raise ValueError("file path cannot be empty")

    root = Path(sandbox_dir).resolve()
    target = (root / raw_path).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"access denied: '{path}' is outside sandbox")
    if not target.exists():
        raise ValueError(f"file not found: '{path}'")
    if not target.is_file():
        raise ValueError(f"not a file: '{path}'")
    return target.read_text(encoding="utf-8")


def get_weather(city: str) -> str:
    name = city.strip()
    if not name:
        raise ValueError("city cannot be empty")
    if name in _WEATHER_DATA:
        return f"{name}天气：{_WEATHER_DATA[name]}"
    return f"{name}天气：晴转多云，20°C（模拟参考数据）"


CALCULATOR_TOOL = ToolDef(
    name="calculator",
    description="计算四则运算数学表达式，支持加减乘除和括号，例如 '37 * 49'。",
    parameters={
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "要计算的算术表达式，例如 '(12 + 8) * 3'",
            }
        },
        "required": ["expression"],
    },
)

READ_FILE_TOOL = ToolDef(
    name="read_file",
    description="读取沙箱目录内的文本文件内容，只支持相对路径（例如 'notes.txt'）。",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "沙箱内的相对文件路径，例如 'bill.txt'",
            }
        },
        "required": ["path"],
    },
)

WEATHER_TOOL = ToolDef(
    name="get_weather",
    description="查询指定城市的当前天气情况。",
    parameters={
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "城市名称，例如 '北京'、'上海'",
            }
        },
        "required": ["city"],
    },
)

SAVE_PREFERENCE_TOOL = ToolDef(
    name="remember_preference",
    description=(
        "保存用户的长期偏好或习惯（如输出格式、语言风格），以便跨会话记住。"
        "当用户表达'以后都...'、'请记住...'、'我偏好...'时调用。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "key": {
                "type": "string",
                "description": "偏好类别，例如 '输出格式'、'语言风格'",
            },
            "value": {
                "type": "string",
                "description": "偏好内容，例如 '使用 Markdown 表格输出'",
            },
        },
        "required": ["key", "value"],
    },
)


class ToolRegistry:
    def __init__(self) -> None:
        self._defs: dict[str, ToolDef] = {}
        self._handlers: dict[str, Callable[..., str]] = {}

    def register(self, tool_def: ToolDef, handler: Callable[..., str]) -> None:
        self._defs[tool_def.name] = tool_def
        self._handlers[tool_def.name] = handler

    def definitions(self) -> list[ToolDef]:
        return list(self._defs.values())

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        handler = self._handlers.get(name)
        if handler is None:
            return f"Error: unknown tool '{name}'"
        try:
            return str(handler(**arguments))
        except (TypeError, ValueError, ZeroDivisionError, OSError) as e:
            return f"Error: {e}"


def create_default_registry(
    sandbox_dir: Path | str = "sandbox",
    profile_path: Path = DEFAULT_PROFILE_PATH,
) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CALCULATOR_TOOL, calculate)

    def _read_from_sandbox(path: str) -> str:
        return read_file(path, sandbox_dir=sandbox_dir)

    def _remember_preference(key: str, value: str) -> str:
        update_preference(key, value, path=profile_path)
        return f"已记住长期偏好：{key} = {value}"

    registry.register(READ_FILE_TOOL, _read_from_sandbox)
    registry.register(WEATHER_TOOL, get_weather)
    registry.register(SAVE_PREFERENCE_TOOL, _remember_preference)
    return registry
