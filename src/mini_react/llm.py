from typing import Any

import httpx

from mini_react.models import Message, ToolDef


async def chat(
    messages: list[Message],
    tools: list[ToolDef] | None = None,
    *,
    base_url: str = "https://api.deepseek.com/v1",
    api_key: str = "",
    model: str = "deepseek-chat",
    timeout: float = 30.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": model,
        "messages": [m.model_dump(exclude_none=True) for m in messages],
    }
    if tools:
        payload["tools"] = [
            {"type": "function", "function": t.model_dump()} for t in tools
        ]

    async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
        for attempt in range(2):
            try:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                return resp.json()
            except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError):
                if attempt == 1:
                    raise
    raise RuntimeError("Unreachable")