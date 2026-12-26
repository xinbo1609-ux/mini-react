import argparse
import asyncio
import os

import httpx
from dotenv import load_dotenv

from mini_react.llm import chat
from mini_react.models import Message


def _build_mock_transport(query: str) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": f"[Mock 回复] 已收到你的问题：{query}",
                        }
                    }
                ]
            },
        )

    return httpx.MockTransport(handler)


async def run_cli(query: str, live: bool = False) -> str:
    messages = [Message(role="user", content=query)]
    if live:
        load_dotenv()
        data = await chat(
            messages,
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1"),
            api_key=os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("OPENAI_MODEL", "deepseek-chat"),
        )
    else:
        data = await chat(
            messages,
            base_url="https://mock.api/v1",
            api_key="mock-key",
            transport=_build_mock_transport(query),
        )
    return data["choices"][0]["message"]["content"] or ""


def main() -> None:
    parser = argparse.ArgumentParser(description="mini-react CLI")
    parser.add_argument("query", help="要提问的内容")
    parser.add_argument("--live", action="store_true", help="使用 .env 里的真实 API")
    args = parser.parse_args()

    reply = asyncio.run(run_cli(args.query, live=args.live))
    print(reply)


if __name__ == "__main__":
    main()