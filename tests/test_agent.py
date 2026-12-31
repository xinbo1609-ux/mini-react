import json
from pathlib import Path

import httpx
import pytest

from mini_react.agent import run_agent, run_once_with_tools
from mini_react.tools import calculate, create_default_registry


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


async def test_run_agent_multi_step_read_and_calculate(tmp_path: Path):
    (tmp_path / "bill.txt").write_text("37 * 49", encoding="utf-8")
    registry = create_default_registry(sandbox_dir=tmp_path)
    step = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal step
        step += 1
        body = json.loads(request.content.decode("utf-8"))

        if step == 1:
            assert len(body["tools"]) == 4
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "先读取文件内容。",
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "read_file",
                                            "arguments": '{"path": "bill.txt"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                },
            )

        if step == 2:
            assert body["messages"][-1]["content"] == "37 * 49"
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
                                        "id": "call_2",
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

        assert body["messages"][-1]["content"] == "1813"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "bill.txt 算式结果是 1813。",
                        }
                    }
                ]
            },
        )

    reply = await run_agent(
        "读 bill.txt 并计算",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        registry=registry,
        transport=httpx.MockTransport(handler),
    )
    assert reply == "bill.txt 算式结果是 1813。"
    assert step == 3


async def test_run_agent_recovers_from_tool_error(tmp_path: Path):
    registry = create_default_registry(sandbox_dir=tmp_path)
    step = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal step
        step += 1
        body = json.loads(request.content.decode("utf-8"))

        if step == 1:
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
                                        "id": "call_err",
                                        "type": "function",
                                        "function": {
                                            "name": "calculator",
                                            "arguments": '{"expression": "1 / 0"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                },
            )

        if step == 2:
            assert body["messages"][-1]["content"].startswith("Error:")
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
                                        "id": "call_fix",
                                        "type": "function",
                                        "function": {
                                            "name": "calculator",
                                            "arguments": '{"expression": "10 / 2"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                },
            )

        assert body["messages"][-1]["content"] == "5"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "改算 10 / 2 的结果是 5。",
                        }
                    }
                ]
            },
        )

    reply = await run_agent(
        "测试除零自纠",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        registry=registry,
        transport=httpx.MockTransport(handler),
    )
    assert reply == "改算 10 / 2 的结果是 5。"
    assert step == 3


async def test_run_agent_unknown_tool_and_truncation(tmp_path: Path):
    (tmp_path / "long.txt").write_text("A" * 200, encoding="utf-8")
    registry = create_default_registry(sandbox_dir=tmp_path)
    step = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal step
        step += 1
        body = json.loads(request.content.decode("utf-8"))

        if step == 1:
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
                                        "id": "call_bad",
                                        "type": "function",
                                        "function": {
                                            "name": "fly_to_moon",
                                            "arguments": "{}",
                                        },
                                    },
                                    {
                                        "id": "call_long",
                                        "type": "function",
                                        "function": {
                                            "name": "read_file",
                                            "arguments": '{"path": "long.txt"}',
                                        },
                                    },
                                ],
                            }
                        }
                    ]
                },
            )

        msgs = body["messages"]
        assert msgs[-2]["content"] == "Error: unknown tool 'fly_to_moon'"
        assert "已截断 150 字符" in msgs[-1]["content"]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "已处理未知工具和超长内容。",
                        }
                    }
                ]
            },
        )

    reply = await run_agent(
        "测试未知工具与截断",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        registry=registry,
        max_obs_chars=50,
        transport=httpx.MockTransport(handler),
    )
    assert reply == "已处理未知工具和超长内容。"
    assert step == 2


async def test_run_agent_stops_at_max_steps(tmp_path: Path):
    registry = create_default_registry(sandbox_dir=tmp_path)
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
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
                                    "id": f"call_{calls}",
                                    "type": "function",
                                    "function": {
                                        "name": "calculator",
                                        "arguments": '{"expression": "1 + 1"}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    reply = await run_agent(
        "故意死循环",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        registry=registry,
        max_steps=3,
        transport=httpx.MockTransport(handler),
    )
    assert calls == 3
    assert "最大推理步数上限（3 步）" in reply


async def test_run_agent_persists_preference_and_history_across_sessions(tmp_path: Path):
    profile_path = tmp_path / "profile.json"
    history_path = tmp_path / "history.json"
    registry = create_default_registry(sandbox_dir=tmp_path, profile_path=profile_path)

    # 会话 1：用户告知偏好，模型调用 remember_preference 保存
    s1_step = 0

    def session1_handler(request: httpx.Request) -> httpx.Response:
        nonlocal s1_step
        s1_step += 1
        if s1_step == 1:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "我来记住你的输出偏好。",
                                "tool_calls": [
                                    {
                                        "id": "call_pref",
                                        "type": "function",
                                        "function": {
                                            "name": "remember_preference",
                                            "arguments": '{"key": "输出格式", "value": "偏好表格输出"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "好的，以后都会用表格输出。"}}]},
        )

    reply1 = await run_agent(
        "请记住以后回答都使用表格输出",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        registry=registry,
        use_memory=True,
        profile_path=profile_path,
        history_path=history_path,
        transport=httpx.MockTransport(session1_handler),
    )
    assert "表格输出" in reply1

    # 会话 2：模拟重启后重新调用 run_agent，验证偏好已自动注入 system prompt，且历史对话已带入
    captured_messages: list[dict] = []

    def session2_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_messages.extend(body["messages"])
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "| 城市 | 天气 |\n| 北京 | 晴 |"}}]},
        )

    reply2 = await run_agent(
        "汇报北京天气",
        base_url="https://mock.api/v1",
        api_key="test-key",
        model="deepseek-chat",
        registry=create_default_registry(sandbox_dir=tmp_path, profile_path=profile_path),
        use_memory=True,
        profile_path=profile_path,
        history_path=history_path,
        transport=httpx.MockTransport(session2_handler),
    )
    assert "| 城市 | 天气 |" in reply2
    system_prompts = [m["content"] for m in captured_messages if m["role"] == "system"]
    assert any("偏好表格输出" in text for text in system_prompts)
    user_history = [m["content"] for m in captured_messages if m["role"] == "user"]
    assert "请记住以后回答都使用表格输出" in user_history
    assert "汇报北京天气" in user_history
