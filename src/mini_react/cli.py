import argparse
import asyncio

import httpx

from mini_react.agent import run_agent
from mini_react.config import load_config
from mini_react.llm import chat
from mini_react.memory import reset_memory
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


async def run_cli(
    query: str,
    live: bool = False,
    *,
    max_steps: int = 8,
    verbose: bool = True,
) -> str:
    messages = [Message(role="user", content=query)]
    if live:
        cfg = load_config()
        return await run_agent(
            query,
            base_url=cfg.base_url,
            api_key=cfg.api_key,
            model=cfg.model,
            max_steps=max_steps,
            use_memory=True,
            verbose=verbose,
        )
    data = await chat(
        messages,
        base_url="https://mock.api/v1",
        api_key="mock-key",
        transport=_build_mock_transport(query),
    )
    return data["choices"][0]["message"]["content"] or ""


def main() -> None:
    parser = argparse.ArgumentParser(description="mini-react CLI")
    parser.add_argument("query", nargs="?", default="", help="要提问的内容（或输入 reset memory 清空记忆）")
    parser.add_argument("--live", action="store_true", help="使用 .env 里的真实 API")
    parser.add_argument("--max-steps", type=int, default=8, help="最大推理步数上限")
    parser.add_argument("--quiet", action="store_true", help="隐藏每步工具执行日志")
    parser.add_argument("--reset-memory", action="store_true", help="清空长期记忆与对话摘要")
    args = parser.parse_args()

    if args.reset_memory or args.query.strip().lower() == "reset memory":
        reset_memory()
        print("已清空长期偏好与历史对话摘要。")
        return

    if not args.query.strip():
        parser.error("请提供提问内容，或使用 --reset-memory 清空记忆")

    reply = asyncio.run(
        run_cli(
            args.query,
            live=args.live,
            max_steps=args.max_steps,
            verbose=not args.quiet,
        )
    )
    print(reply)


if __name__ == "__main__":
    main()
