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



## W2（2026-12-29 → 2027-01-04）Function Calling 协议打通复盘（提前于 12.27 完成）

### 1. 本周真实产出
- `src/mini_react/config.py` + `.env.example`：用 Pydantic 集中管理 `.env` 配置，真密钥不入 Git。
- `src/mini_react/models.py`：新增 `ToolCall` 与 `parse_tool_calls()`，完成 `arguments` JSON 字符串安全解析（区分 `TypeError` 与 `ValueError`）。
- `src/mini_react/tools.py`：基于 `ast` 抽象语法树手写安全四则计算器 `calculate()`（拦截恶意代码注入）与 `CALCULATOR_TOOL` JSON Schema。
- `src/mini_react/agent.py`：实现单轮工具调用闭环 `run_once_with_tools()`，接入 `cli.py --live`，已通过真实 DeepSeek 跑通 `37 * 49 -> 1813`。
- 测试与体检：`uv run ruff check .` 全过，`uv run pytest -q` 13 passed。

### 2. 本周关键收获
- 彻底打通 Function Calling 两轮通信协议：存 `assistant(tool_calls)` → 本地执行工具 → 填 `role="tool"` 带 `tool_call_id` 回传。
- 工具报错不崩程序，而是转成可读错误字符串还给模型。

### 3. 下周（W3）唯一最重要的目标
- 在 `agent.py` 中把单轮调用升级为带 `max_steps` 上限的多轮 ReAct 循环，并配齐 `ToolRegistry`（`calculator` + `read_file` + `get_weather` 三个工具）。


## W3（2026-12-29 提前完成）手写 `mini-react` 核心多轮循环复盘

### 1. 本周真实产出
- `src/mini_react/tools.py` + `tests/test_tools.py`：实现 `ToolRegistry` 统一工具注册表，配齐 `calculator`、`read_file`（`resolve()` + `is_relative_to()` 沙箱防路径穿越）、`get_weather` 三把工具。
- `src/mini_react/agent.py` + `src/mini_react/cli.py`：实现多轮 ReAct 状态机 `run_agent()`，内置 `max_steps=8` 熔断上限、异常捕获转字符串回传、超 2000 字符截断保护、步骤与毫秒耗时日志。
- `tests/test_agent.py`：新增多步串联、除零报错自纠、未知工具与截断、超步数熔断 4 组离线集成测试。
- 测试与实测：`uv run ruff check .` 全过，`uv run pytest -q` 21 passed；`--live` 真实跑通 `read_file(bill.txt) + get_weather(北京) -> calculator(37*49)` 3 步串联。

### 2. 本周关键收获
- 彻底理解 ReAct 循环底层本质：没有框架魔法，就是 `for step in range(1, max_steps + 1)` 配合 `role="assistant"` 派工单与 `role="tool"` 回执的不断追加与重问。
- 建立了真实工程的 4 道护城河思维：沙箱防越权、异常不崩溃、超长结果截断、步数上限熔断。

### 3. 下周（W4）唯一最重要的目标
- 精读 ReAct 原论文（`arXiv:2210.03629`），写 1 页 `docs/paper_react.md` 对比笔记，完善 `README.md`，完成阶段 0 面试 5 题脱稿口述验收。


## W4（阶段 0 收官）ReAct 论文精读与门面完善复盘

### 1. 本周真实产出
- `docs/paper_react.md`：精读 ReAct（`arXiv:2210.03629`），梳理 CoT vs Act-only vs ReAct 对比、$\hat{\mathcal{A}} = \mathcal{A} \cup \mathcal{L}$ 与上下文账本 $c_t$，总结工程升级点（原生 Function Calling、`max_steps=8`、`2000` 字符截断、沙箱隔离）。
- `README.md`：升级为 `v0.1.0` 完整工程说明，补齐 Mermaid 架构图、运行示例与 Known Limitations。
- 阶段 0 自测面试 5 题通关（修正了 `eval()` 防代码注入原因与 `tool_call_id` 并发对账细节）。


## W5（阶段 1 起步）记忆系统 `memory/` 开发复盘

### 1. 本周真实产出
- `docs/paper_memgpt.md`：精读 MemGPT（`arXiv:2310.08560`）与 `hello-agents` 第 4 / 8 章，建立「Main Context（内存） vs External Context（硬盘）」两级记忆模型。
- `src/mini_react/memory/profile.py`：实现 `UserProfile`、`profile.json` 读写与 `format_profile_prompt()` 系统提示注入（`max_chars=600` 限制）。
- `src/mini_react/memory/summarize.py`：实现按 `user` 轮次边界切分的 `compress_history()`（保留最近 6 轮，超轮次自动压缩摘要并支持在线 LLM / 离线规则降级）与 `reset_memory()`。
- `src/mini_react/tools.py` + `agent.py` + `cli.py`：新增 `remember_preference` 工具、`use_memory` 跨会话持久化接入以及 `--reset-memory` 命令。
- `tests/test_memory.py` + `tests/test_agent.py`：新增记忆单测与跨会话集成测试，`uv run ruff check .` 全过，`uv run pytest -q` **29 passed**。

### 2. 下周（W6）唯一最重要的目标
- 切分支 `feat/rag`，实现 PDF 按页切块、`BM25 + 向量余弦 + RRF` 混合检索、结构化 `Citation` 与 `cite_check` 引用防幻觉核验。