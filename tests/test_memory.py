import httpx
import pytest

from mini_react.memory import (
    SUMMARY_PREFIX,
    compress_history,
    format_profile_prompt,
    load_history,
    load_profile,
    reset_memory,
    reset_profile,
    save_history,
    update_preference,
)
from mini_react.models import Message


def test_profile_roundtrip_and_reset(tmp_path) -> None:
    profile_path = tmp_path / "profile.json"
    assert load_profile(profile_path).preferences == {}
    assert format_profile_prompt(load_profile(profile_path)) == ""

    profile = update_preference("输出格式", "偏好表格输出", path=profile_path)
    assert profile.preferences == {"输出格式": "偏好表格输出"}

    reloaded = load_profile(profile_path)
    prompt = format_profile_prompt(reloaded)
    assert "[长期用户偏好]" in prompt
    assert "偏好表格输出" in prompt

    reset_profile(profile_path)
    assert load_profile(profile_path).preferences == {}


def test_profile_prompt_truncation(tmp_path) -> None:
    profile_path = tmp_path / "profile.json"
    update_preference("偏好", "A" * 200, path=profile_path)
    prompt = format_profile_prompt(load_profile(profile_path), max_chars=50)
    assert prompt.endswith("...(已截断)")
    assert len(prompt) <= 65


@pytest.mark.asyncio
async def test_compress_history_empty_and_under_limit() -> None:
    compressed_empty, summary_empty = await compress_history([])
    assert compressed_empty == []
    assert summary_empty == ""

    msgs = [
        Message(role="system", content="系统规则"),
        *[
            m
            for i in range(1, 5)
            for m in (
                Message(role="user", content=f"问{i}"),
                Message(role="assistant", content=f"答{i}"),
            )
        ],
    ]
    compressed, summary = await compress_history(msgs, keep_turns=6)
    assert len(compressed) == len(msgs)
    assert summary == ""


@pytest.mark.asyncio
async def test_compress_history_triggers_and_keeps_tool_pairs() -> None:
    msgs: list[Message] = [Message(role="system", content="系统规则")]
    for i in range(1, 9):
        msgs.append(Message(role="user", content=f"第{i}轮问题"))
        if i == 5:
            msgs.append(
                Message(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "calculator", "arguments": '{"expression":"1+1"}'},
                        }
                    ],
                )
            )
            msgs.append(Message(role="tool", content="2", tool_call_id="call_1"))
        msgs.append(Message(role="assistant", content=f"第{i}轮回答"))

    compressed, summary = await compress_history(msgs, keep_turns=6)
    assert compressed[0].role == "system" and compressed[0].content == "系统规则"
    assert compressed[1].role == "system" and compressed[1].content.startswith(SUMMARY_PREFIX)
    assert "第1轮问题" in summary and "第2轮问题" in summary
    assert "第3轮问题" not in summary

    recent_contents = [m.content for m in compressed[2:]]
    assert "第3轮问题" in recent_contents
    assert "2" in recent_contents
    assert any(m.role == "tool" and m.tool_call_id == "call_1" for m in compressed)


@pytest.mark.asyncio
async def test_compress_history_with_mock_llm_and_fallback() -> None:
    msgs = [
        m
        for i in range(1, 9)
        for m in (
            Message(role="user", content=f"用户需求{i}"),
            Message(role="assistant", content=f"处理完成{i}"),
        )
    ]

    def ok_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "前两轮摘要：完成需求1和2"}}]},
        )

    compressed, summary = await compress_history(
        msgs,
        keep_turns=6,
        use_llm=True,
        base_url="https://mock.api/v1",
        api_key="mock-key",
        transport=httpx.MockTransport(ok_handler),
    )
    assert summary == "前两轮摘要：完成需求1和2"
    assert len(compressed) == 13

    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "server error"})

    _, fallback_summary = await compress_history(
        msgs,
        keep_turns=6,
        use_llm=True,
        base_url="https://mock.api/v1",
        api_key="mock-key",
        transport=httpx.MockTransport(fail_handler),
    )
    assert "用户需求1" in fallback_summary


def test_history_persistence_and_reset_memory(tmp_path) -> None:
    profile_path = tmp_path / "profile.json"
    history_path = tmp_path / "history.json"
    update_preference("语言", "中文", path=profile_path)
    save_history([Message(role="user", content="你好")], "已有摘要", path=history_path)

    loaded_msgs, loaded_summary = load_history(history_path)
    assert len(loaded_msgs) == 1 and loaded_msgs[0].content == "你好"
    assert loaded_summary == "已有摘要"

    reset_memory(profile_path=profile_path, history_path=history_path)
    assert load_profile(profile_path).preferences == {}
    assert load_history(history_path) == ([], "")
