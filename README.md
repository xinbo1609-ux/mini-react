# mini-react

不依赖任何 Agent 框架（无 LangChain / LangGraph），从零手写的最小可用 **ReAct Agent**（Phase 0 · `v0.1.0`）。

通过原生 **Function Calling** 协议实现 `Thought → Action → Observation` 多步闭环，内置安全工具箱、沙箱文件读取、异常自愈与离线 Mock 单测。

---

## 核心特性

- **原生 Function Calling 协议**：基于 Pydantic v2 强类型校验（`Message`、`ToolDef`、`ToolCall`、`ToolResult`），不依赖脆弱的纯文本正则解析。
- **多步 ReAct 主循环**：支持单轮多工具并发派工与跨轮接力推理，内置 `max_steps=8` 防死循环安全阀与 `2000` 字符输出截断保护。
- **统一工具注册中心（`ToolRegistry`）**：
  - `calculator`：基于 Python `ast` 安全解析四则运算与幂运算（拒绝 `eval()` 注入）。
  - `read_file`：基于 `Path.resolve()` + `is_relative_to()` 锁死 `sandbox/` 目录，阻断 `../.env` 等路径穿越。
  - `get_weather`：城市天气查询（Mock 工具示例）。
  - 统一将工具执行异常转为 `"Error: ..."` 回执喂回模型，支持模型自愈重试。
- **可观测性与双模式 CLI**：每步打印 Thought、工具参数、结果摘要与毫秒级耗时（支持 `--quiet` 静默模式）；支持离线 `MockTransport` 与真实 DeepSeek/OpenAI 兼容 API（`--live`）。

---

## 架构图

```mermaid
flowchart LR
    U["用户命令行输入"] --> CLI["cli.py (argparse)"]
    CLI -->|"读取 .env"| CFG["config.py (LLMConfig)"]
    CLI -->|"启动 run_agent"| AG["agent.py (ReAct 多步循环)"]
    AG <-->|"list[Message] / ToolCalls"| LLM["llm.py (httpx 异步客户端)"]
    LLM <-->|"HTTP POST / MockTransport"| API["大模型 API (DeepSeek / OpenAI)"]
    AG <-->|"派工与回执 (role='tool')"| REG["tools.py (ToolRegistry)"]
    REG --> T1["calculator (AST)"]
    REG --> T2["read_file (sandbox/)"]
    REG --> T3["get_weather (Mock)"]
    AG -->|"最终答案"| CLI
    CLI -->|"打印结果"| U
```

---

## 目录结构

```text
mini-react/
├─ pyproject.toml          # 项目配置、依赖清单与构建入口
├─ uv.lock                 # 精确锁定依赖版本
├─ README.md               # 项目主页与运行指南
├─ log.md                  # 周进度开发日志
├─ docs/
│  └─ paper_react.md       # ReAct 原论文 (arXiv:2210.03629) 精读笔记
├─ sandbox/
│  └─ bill.txt             # 示例沙箱文件（内容：37 * 49）
├─ src/mini_react/
│  ├─ models.py            # Message / ToolDef / ToolCall / ToolResult 数据校验模型
│  ├─ config.py            # .env 配置加载（base_url / api_key / model）
│  ├─ llm.py               # httpx 异步客户端（支持超时与自动重试）
│  ├─ tools.py             # ToolRegistry 与 3 个内置安全工具
│  ├─ agent.py             # 多步 ReAct 循环、输出截断与耗时观测
│  └─ cli.py               # 命令行入口（默认离线 Mock，支持 --live / --max-steps / --quiet）
└─ tests/
   ├─ test_models.py       # 模型校验单测
   ├─ test_llm.py          # 异步客户端离线单测
   ├─ test_tools.py        # 工具箱与沙箱越权阻断单测
   ├─ test_agent.py        # 多步循环、错误自愈与步数上限集成测试
   └─ test_cli.py          # CLI 离线模式单测
```

---

## 快速运行

### 1. 环境准备

```powershell
# 同步虚拟环境与依赖
uv sync
```

如需使用 `--live` 连接真实大模型，在项目根目录创建 `.env` 文件：

```env
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=your-api-key-here
LLM_MODEL=deepseek-chat
```

### 2. 运行命令

```powershell
# 离线 Mock 演示（无需 API Key）
uv run python -m mini_react.cli "你好"

# 实网多步工具链演示（读取沙箱文件 + 查天气 + 计算结果）
uv run python -m mini_react.cli "帮我读取 bill.txt 里的算式并计算结果，顺便查一下北京今天的天气" --live --max-steps 8

# 静默模式（仅输出最终答案）
uv run python -m mini_react.cli "计算 37 * 49" --live --quiet
```

实网 `--live` 运行输出示例：

```text
[Step 1 Thought] 我来帮你完成这两个任务。
[Step 1 Tool] read_file({'path': 'bill.txt'}) -> 37 * 49  (1.5ms)
[Step 1 Tool] get_weather({'city': '北京'}) -> 北京天气：晴，12°C，微风 (0.0ms)
[Step 2 Thought] 文件里的算式是 `37 * 49`，我来计算一下：
[Step 2 Tool] calculator({'expression': '37 * 49'}) -> 1813 (0.1ms)
[Step 3] 已得到最终答案，结束循环。
```

### 3. 测试与代码检查

```powershell
uv run ruff check .
uv run pytest -q
```

---

## 已知不足与后续演进（Known Limitations）

1. **无流式输出**：当前需等待整轮回复完成才打印，暂未接入 SSE Streaming。
2. **局部 Mock 工具**：`get_weather` 为本地 Mock 数据，后续可替换为真实外部 API。
3. **上下文管理较基础**：当前仅通过 `max_steps=8` 与单次 Observation 截断（2000 字符）控制成本，尚未引入长对话摘要压缩、RAG 记忆检索与 MCP 协议（将在下一阶段 `LitAgent` 中演进）。

---

## 相关笔记

- [ReAct 论文精读与工程对照笔记](docs/paper_react.md)
- [阶段 0 开发日志](log.md)
