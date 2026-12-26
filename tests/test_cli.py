from mini_react.cli import run_cli


async def test_run_cli_mock():
    reply = await run_cli("你好")
    assert reply == "[Mock 回复] 已收到你的问题：你好"