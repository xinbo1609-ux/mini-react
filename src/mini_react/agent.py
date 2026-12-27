from typing import Any

import httpx

from mini_react.llm import chat
from mini_react.models import Message, ToolResult, parse_tool_calls
from mini_react.tools import CALCULATOR_TOOL, calculate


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

    # 1. 先记账：把模型刚返回的 assistant 派工单原样存进对话历史
    messages.append(
        Message(
            role="assistant",
            content=assistant_msg.get("content"),
            tool_calls=assistant_msg.get("tool_calls"),
        )
    )

    # 2. 再干活 + 贴回执：逐个执行工具并把 role="tool" 结果塞回历史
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

    # 3. 拿着回执再问一次，拿到模型最终的人话回答
    second_resp = await chat(
        messages,
        tools,
        base_url=base_url,
        api_key=api_key,
        model=model,
        transport=transport,
    )
    return second_resp["choices"][0]["message"].get("content") or ""