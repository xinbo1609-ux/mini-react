"""长期用户偏好档案（语义记忆）读写与系统提示注入。"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

DEFAULT_PROFILE_PATH = Path(".mini_react/profile.json")


class UserProfile(BaseModel):
    """存储跨会话保留的长期用户偏好。"""

    preferences: dict[str, str] = Field(default_factory=dict)


def load_profile(path: Path = DEFAULT_PROFILE_PATH) -> UserProfile:
    """从本地 JSON 文件加载用户档案；不存在或损坏时返回空档案。"""
    if not path.exists():
        return UserProfile()
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return UserProfile()
    return UserProfile.model_validate_json(raw)


def save_profile(profile: UserProfile, path: Path = DEFAULT_PROFILE_PATH) -> None:
    """将用户档案持久化到本地 JSON 文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(profile.model_dump_json(indent=2), encoding="utf-8")


def update_preference(
    key: str,
    value: str,
    path: Path = DEFAULT_PROFILE_PATH,
) -> UserProfile:
    """更新一条用户偏好并立即落盘保存。"""
    profile = load_profile(path)
    profile.preferences[key.strip()] = value.strip()
    save_profile(profile, path)
    return profile


def reset_profile(path: Path = DEFAULT_PROFILE_PATH) -> None:
    """清空本地长期偏好档案。"""
    path.unlink(missing_ok=True)


def format_profile_prompt(profile: UserProfile, max_chars: int = 600) -> str:
    """将用户偏好格式化为可注入 System Prompt 的精简文本（<=300 token）。"""
    if not profile.preferences:
        return ""
    lines = ["[长期用户偏好]"]
    for key, value in profile.preferences.items():
        lines.append(f"- {key}: {value}")
    text = "\n".join(lines)
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...(已截断)"
