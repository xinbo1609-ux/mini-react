import httpx
import pytest

from mini_react.llm import chat
from mini_react.models import Message, ToolDef


async def test_chat_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://mock.api/v1/chat/completions"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"role": "assistant", "content": "你好！"}}
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    result = await chat(
        messages=[Message(role="user", content="hi")],
        tools=[ToolDef(name="calc", description="计算器")],
        base_url="https://mock.api/v1",
        api_key="test-key",
        transport=transport,
    )

    assert result["choices"][0]["message"]["content"] == "你好！"


async def test_chat_timeout_retries_once():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("mock timeout", request=request)

    transport = httpx.MockTransport(handler)
    with pytest.raises(httpx.TimeoutException):
        await chat(
            messages=[Message(role="user", content="hi")],
            base_url="https://mock.api/v1",
            api_key="test-key",
            transport=transport,
        )

    assert calls == 2