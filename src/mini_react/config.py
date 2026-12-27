import os

from dotenv import load_dotenv
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    base_url: str = Field(default="https://api.deepseek.com/v1", min_length=1)
    api_key: str = ""
    model: str = Field(default="deepseek-chat", min_length=1)


def load_config() -> LLMConfig:
    load_dotenv()
    return LLMConfig(
        base_url=os.getenv("OPENAI_BASE_URL") or "https://api.deepseek.com/v1",
        api_key=os.getenv("OPENAI_API_KEY") or "",
        model=os.getenv("OPENAI_MODEL") or "deepseek-chat",
    )