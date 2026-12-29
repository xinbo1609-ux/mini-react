import time
from typing import Any

import httpx

from mini_react.llm import chat
from mini_react.models import Message, ToolResult, parse_tool_calls
from mini_react.tools import (
    CALCULATOR_TOOL,
    ToolRegistry,
    calculate,
    create_default_registry,
)


def _run_tool(name: str, arguments: dict[str, Any]) -> str:
    if name == "calculator":
        expr = arguments.get("expression")
        if not isinstance(expr, str):
            return "Error: 'expression' must be a string"
        try:
            return calculate(expr)
        except (ValueError, ZeroDivisionError) as e:
            return f"Error: {e}"
    return f"Error: unknown tool '{name}'"


def _truncate_output(text: str, max_chars: int = 2000) -> str:
    if len(text) <= max_chars:
        return text
    omitted = len(text) - max_chars
    return f"{text[:max_chars]}\n...[已截断 {omitted} 字符]"


async def run_once_with_tools(
    query: str,
    *,
    base_url: str,
    api_key: str,
    model: str,
    transport: httpx.AsyncBaseTransport | None = None,
    verbose: bool = False,
) -> str:
    messages = [Message(role="user", content=query)]
    tools = [CALCULATOR_TOOL]

    first_resp = await chat(
        messages,
        tools,
        base_url=base_url,
        api_key=api_key,
        model=model,
        transport=transport,
    )
    assistant_msg = first_resp["choices"][0]["message"]
    calls = parse_tool_calls(assistant_msg.get("tool_calls"))
    if not calls:
        return assistant_msg.get("content") or ""

    messages.append(
        Message(
            role="assistant",
            content=assistant_msg.get("content"),
            tool_calls=assistant_msg.get("tool_calls"),
        )
    )

    for call in calls:
        output = _run_tool(call.name, call.arguments)
        if verbose:
            print(f"[工具调用] {call.name}({call.arguments}) -> {output}")
        res = ToolResult(tool_call_id=call.id, content=output)
        messages.append(
            Message(
                role="tool",
                tool_call_id=res.tool_call_id,
                content=res.content,
            )
        )

    second_resp = await chat(
        messages,
        tools,
        base_url=base_url,
        api_key=api_key,
        model=model,
        transport=transport,
    )
    return second_resp["choices"][0]["message"].get("content") or ""


async def run_agent(
    query: str,
    *,
    base_url: str,
    api_key: str,
    model: str,
    registry: ToolRegistry | None = None,
    max_steps: int = 8,
    max_obs_chars: int = 2000,
    transport: httpx.AsyncBaseTransport | None = None,
    verbose: bool = False,
) -> str:
    active_registry = registry or create_default_registry()
    tools = active_registry.definitions()
    messages: list[Message] = [Message(role="user", content=query)]

    for step in range(1, max_steps + 1):
        resp = await chat(
            messages,
            tools,
            base_url=base_url,
            api_key=api_key,
            model=model,
            transport=transport,
        )
        assistant_msg = resp["choices"][0]["message"]
        thought = assistant_msg.get("content")
        calls = parse_tool_calls(assistant_msg.get("tool_calls"))

        if not calls:
            if verbose:
                print(f"[Step {step}] 已得到最终答案，结束循环。")
            return thought or ""

        # 1. 先记账：把模型返回的 assistant 派工单原样存入历史
        messages.append(
            Message(
                role="assistant",
                content=thought,
                tool_calls=assistant_msg.get("tool_calls"),
            )
        )

        if verbose and thought:
            print(f"[Step {step} Thought] {thought}")

        # 2. 再干活 + 截断保护 + 贴回执
        for call in calls:
            t0 = time.perf_counter()
            raw_output = active_registry.execute(call.name, call.arguments)
            output = _truncate_output(raw_output, max_chars=max_obs_chars)
            elapsed_ms = (time.perf_counter() - t0) * 1000

            if verbose:
                preview = output.replace("\n", " ")
                if len(preview) > 120:
                    preview = preview[:120] + "..."
                print(
                    f"[Step {step} Tool] {call.name}({call.arguments}) "
                    f"-> {preview} ({elapsed_ms:.1f}ms)"
                )

            res = ToolResult(tool_call_id=call.id, content=output)
            messages.append(
                Message(
                    role="tool",
                    tool_call_id=res.tool_call_id,
                    content=res.content,
                )
            )

    return f"已达到最大推理步数上限（{max_steps} 步），任务已安全终止。"
