import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class Message(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None


class ToolDef(BaseModel):
    name: str
    description: str = Field(min_length=1)
    parameters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        # TODO 1:
        v = v.strip()
        if not v:
            raise ValueError("tool name cannot be empty")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", v):
            raise ValueError("tool name must contain only letters, digits, '_' or '-'")
        return v



class ToolResult(BaseModel):
    # TODO 2:
    tool_call_id: str = Field(min_length=1)
    content: str

class ToolCall(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


def parse_tool_calls(raw_tool_calls: list[dict[str, Any]] | None) -> list[ToolCall]:
    if not raw_tool_calls:
        return []

    parsed: list[ToolCall] = []
    for item in raw_tool_calls:
        func = item.get("function")
        if not isinstance(func, dict):
            raise TypeError("tool call missing 'function' dict")

        raw_args = func.get("arguments", "{}")
        if isinstance(raw_args, str):
            try:
                args = json.loads(raw_args or "{}")
            except json.JSONDecodeError as e:
                raise ValueError(f"invalid JSON in tool arguments: {raw_args}") from e
        else:
            args = raw_args

        if not isinstance(args, dict):
            raise TypeError("tool arguments must decode to a JSON object")

        parsed.append(
            ToolCall(
                id=item.get("id", ""),
                name=func.get("name", ""),
                arguments=args,
            )
        )
    return parsed