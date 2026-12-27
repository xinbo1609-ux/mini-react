import json

import httpx
import pytest

from mini_react.agent import run_once_with_tools
from mini_react.tools import calculate


def test_calculate_valid_and_blocks_injection():
    assert calculate("37 * 49") == "1813"
    assert calculate("(10 + 5) / 2") == "7.5"
    with pytest.raises(ValueError):
        calculate("__import__('os').system('echo hi')")


async def test_run_once_with_tools_roundtrip():
    step = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal step
        step += 1
        body = json.loads(request.content.decode("utf-8"))

        if step == 1:
            assert len(body["tools"]) == 1
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_calc_1",
                                        "type": "function",
                                        "function": {
                                            "name": "calculator",
                                            "arguments": '{"expression": "37 * 49"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                },
            )

        msgs = body["messages"]
        assert msgs[-2]["role"] == "assistant"
        assert msgs[-1]["role"] == "tool"
        assert msgs[-1]["tool_call_id"] == "call_calc_1"
        assert msgs[-1]["content"] == "1813"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "37 乘以 49 等于 1813。",
                        }
                    }
                ]
            },
        )

    reply = await run_once_with_tools(
        "请帮我计算 37 * 49",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )
    assert reply == "37 乘以 49 等于 1813。"
    assert step == 2