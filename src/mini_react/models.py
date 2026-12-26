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