# mini-react 学习与开发日志

## W1（2026-12-22 → 2026-12-28）工程骨架周复盘

### 1. 本周真实产出
- 仓库：https://github.com/xinbo1609-ux/mini-react
- PR 记录：
  - PR #1（核心模型 + 异步 httpx 客户端 + 离线单测）：https://github.com/xinbo1609-ux/mini-react/pull/1 （已合并，tag `v0.0.1`）
  - PR #2（打包配置 + CLI 入口 + README Mermaid 架构图）：https://github.com/xinbo1609-ux/mini-react/pull/2 （已合并）
- 当前状态：`uv run ruff check .` 全过，`uv run pytest -q` 8 passed（全离线可测），`uv run python -m mini_react.cli "你好"` 跑通。

### 2. 本周卡最久 / 收获最大的地方
- 【一开始觉得 Pydantic / MockTransport / 列表推导式很陌生、甚至不小心删过 `.AsyncClient`，逐行拆解并自己补了 `test_cli.py` 后才真正搞明白原因。】

### 3. 下周（W2）唯一最重要的目标
- 配好真实大模型 API（`.env`），用原生 HTTP 调通带 `tools` 的 Function Calling 请求，看懂并解析模型返回的 `tool_calls`。

### 4. W2–W3 准备实现的 3 个工具雏形
1. `calculator(expression: str) -> str`：安全四则计算器（禁止裸 `eval`，防止代码注入）
2. `get_weather(city: str) -> str`：查城市天气（先用模拟字典或免费公开接口）
3. `read_file(path: str) -> str`：读取本地指定目录下的文本文件（限制沙箱路径，防止越权读系统敏感文件）