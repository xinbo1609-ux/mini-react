# mini-react

不依赖任何 Agent 框架，从零手写的最小 ReAct Agent（W1 工程骨架阶段）。

## 架构图

```mermaid
flowchart LR
    U["用户命令行输入"] --> CLI["cli.py (argparse)"]
    CLI -->|"封装 list[Message]"| LLM["llm.py (async chat)"]
    LLM -->|"HTTP POST / MockTransport"| API["大模型 API / Mock 响应"]
    API -->|"返回 JSON 字典"| CLI
    CLI -->|"打印回答"| U
```

## 目录结构

```text
mini-react/
├─ pyproject.toml          # 项目配置、依赖清单与构建入口
├─ uv.lock                 # 精确锁定依赖版本
├─ src/mini_react/
│  ├─ models.py            # Message / ToolDef / ToolResult 数据校验模型
│  ├─ llm.py               # httpx 异步客户端（支持超时与自动重试）
│  └─ cli.py               # 命令行入口（默认离线 Mock，支持 --live）
└─ tests/
   ├─ test_models.py       # 模型校验单测（5 用例）
   └─ test_llm.py          # 异步客户端离线单测（2 用例）
```

## 快速运行

```powershell
# 1. 同步虚拟环境
uv sync

# 2. 运行离线命令行演示
uv run python -m mini_react.cli "你好"

# 3. 运行测试与代码检查
uv run pytest -q
uv run ruff check .
```