"""超轮次对话自动压缩与历史摘要管理。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from mini_react.llm import chat
from mini_react.memory.profile import DEFAULT_PROFILE_PATH, reset_profile
from mini_react.models import Message

DEFAULT_HISTORY_PATH = Path(".mini_react/history.json")
SUMMARY_PREFIX = "[历史对话摘要]"


def split_recent_turns(
    messages: list[Message],
    keep_turns: int = 6,
) -> tuple[list[Message], list[Message]]:
    """按 user 轮次切分历史消息，返回 (旧消息列表, 最近 keep_turns 轮原文)。

    按 user 消息边界切分，确保 assistant(tool_calls) 与对应的 tool 回执不会被拆散。
    """
    if keep_turns <= 0:
        return list(messages), []

    user_indices = [i for i, msg in enumerate(messages) if msg.role == "user"]
    if len(user_indices) <= keep_turns:
        return [], list(messages)

    cutoff = user_indices[-keep_turns]
    return list(messages[:cutoff]), list(messages[cutoff:])


def build_local_summary(
    messages: list[Message],
    *,
    existing_summary: str = "",
    max_chars: int = 500,
) -> str:
    """离线规则压缩：提取旧对话中的 user 诉求与 assistant 关键结论。"""
    parts: list[str] = []
    if existing_summary.strip():
        parts.append(existing_summary.strip())

    for msg in messages:
        text = (msg.content or "").strip()
        if not text:
            continue
        if msg.role == "user":
            parts.append(f"用户问: {text[:80]}")
        elif msg.role == "assistant" and not msg.tool_calls:
            parts.append(f"助手答: {text[:100]}")

    combined = " | ".join(parts) if parts else "（早期对话已归档）"
    if len(combined) <= max_chars:
        return combined
    return combined[:max_chars] + "..."


async def summarize_with_llm(
    messages: list[Message],
    *,
    existing_summary: str = "",
    base_url: str = "https://api.deepseek.com/v1",
    api_key: str = "",
    model: str = "deepseek-chat",
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """调用大模型将旧对话提炼为紧凑摘要（失败时降级为本地摘要）。"""
    transcript_lines: list[str] = []
    if existing_summary.strip():
        transcript_lines.append(f"已有摘要：{existing_summary.strip()}")
    for msg in messages:
        if msg.content:
            transcript_lines.append(f"{msg.role}: {msg.content[:200]}")

    prompt = (
        "请将以下历史对话压缩成一段不超过 200 字的中文摘要，保留用户需求、关键结论与未完成事项：\n"
        + "\n".join(transcript_lines)
    )
    try:
        data = await chat(
            [Message(role="user", content=prompt)],
            base_url=base_url,
            api_key=api_key,
            model=model,
            transport=transport,
        )
        content = (data["choices"][0]["message"].get("content") or "").strip()
        return content or build_local_summary(messages, existing_summary=existing_summary)
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return build_local_summary(messages, existing_summary=existing_summary)


async def compress_history(
    messages: list[Message],
    *,
    keep_turns: int = 6,
    existing_summary: str = "",
    use_llm: bool = False,
    **llm_kwargs: Any,
) -> tuple[list[Message], str]:
    """若非系统消息超过 keep_turns 轮，将更早消息压缩为摘要并保留最近原文。"""
    system_msgs = [
        m for m in messages if m.role == "system" and not (m.content or "").startswith(SUMMARY_PREFIX)
    ]
    dialog_msgs = [m for m in messages if m.role != "system"]

    older, recent = split_recent_turns(dialog_msgs, keep_turns=keep_turns)
    if not older:
        if existing_summary.strip():
            summary_msg = Message(role="system", content=f"{SUMMARY_PREFIX}\n{existing_summary.strip()}")
            return [*system_msgs, summary_msg, *recent], existing_summary.strip()
        return list(messages), existing_summary

    if use_llm:
        new_summary = await summarize_with_llm(
            older,
            existing_summary=existing_summary,
            **llm_kwargs,
        )
    else:
        new_summary = build_local_summary(older, existing_summary=existing_summary)

    summary_msg = Message(role="system", content=f"{SUMMARY_PREFIX}\n{new_summary}")
    return [*system_msgs, summary_msg, *recent], new_summary


def load_history(path: Path = DEFAULT_HISTORY_PATH) -> tuple[list[Message], str]:
    """从本地 JSON 读取历史对话与当前摘要。"""
    if not path.exists():
        return [], ""
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return [], ""
    data = json.loads(raw)
    msgs = [Message.model_validate(item) for item in data.get("messages", [])]
    summary = str(data.get("summary", ""))
    return msgs, summary


def save_history(
    messages: list[Message],
    summary: str,
    path: Path = DEFAULT_HISTORY_PATH,
) -> None:
    """将压缩后的对话历史与摘要落盘。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "summary": summary,
        "messages": [m.model_dump(exclude_none=True) for m in messages],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_memory(
    *,
    profile_path: Path = DEFAULT_PROFILE_PATH,
    history_path: Path = DEFAULT_HISTORY_PATH,
) -> None:
    """清空长期用户偏好与历史对话摘要。"""
    reset_profile(profile_path)
    history_path.unlink(missing_ok=True)
