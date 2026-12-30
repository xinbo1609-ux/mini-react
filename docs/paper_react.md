# 论文精读笔记：ReAct (`arXiv:2210.03629`)

> **论文标题**：*ReAct: Synergizing Reasoning and Acting in Language Models*（ICLR 2023）  
> **核心一句话**：把**内部推理（Reasoning / Thought）**与**外部行动（Acting / Action + Observation）**交错放进同一个循环里，让大模型“边想边做、边看结果边改”。

---

## 1. 论文要解决什么问题？（Problem）

在 ReAct 之前，大模型做复杂任务主要有两条路，但各有硬伤：

1. **纯推理路线（CoT, Chain-of-Thought）**：“闭门造车”
   - 只在模型内部一步步想，不查外部资料、不调用工具。
   - **致命缺陷**：一旦遇到模型不知道的实时事实或需要精确计算的任务，只能靠记忆“硬编”，极易产生**事实幻觉（Hallucination）**，且错误会在推理链中一路放大。
2. **纯行动路线（Act-only）**：“盲人摸象”
   - 只输出动作去交互（比如直接调接口、点网页），不写出思考过程。
   - **致命缺陷**：缺乏显式的工作记忆与子目标拆解，不知道自己“为什么做这一步”，遇到报错或长链路任务时很难自我纠偏。

---

## 2. 核心方法：Thought → Action → Observation 交错循环（Method）

ReAct 的做法非常简洁：把智能体的动作空间扩展为 **语言空间（Thought） + 外部动作空间（Action）**，形成闭环：

```text
User Question
   │
   ▼
Thought 1（分析现状、拆解子目标、决定下一步干嘛）
   │
   ▼
Action 1（调用外部工具 / 查询环境）
   │
   ▼
Observation 1（环境/工具返回的真实结果）
   │
   ▼
Thought 2（结合真实结果更新判断，发现不对就换思路）
   │
   ...（循环直到信息足够）
   │
   ▼
Final Answer（给出最终答案）
```

**为什么“交错”比单独用更强？**
- **Reason 帮 Act**：`Thought` 负责规划子目标、处理异常、把大问题拆小（相当于先写草稿再动手）。
- **Act 帮 Reason**：`Observation` 把外部世界的**真实反馈**喂回上下文，打破“闭门造车”，从根源压低幻觉。

---

## 3. 实验结论与论文局限（Experiments & Limitations）

### 核心实验结论
- **知识密集型问答（HotpotQA / FEVER）**：ReAct 借助检索工具大幅减少 CoT 的事实幻觉；同时发现 **ReAct + CoT-SC（自洽性投票）** 互补效果最好——外部查不到时靠内部推理兜底，内部拿不准时靠外部检索验证。
- **交互式决策环境（ALFWorld / WebShop）**：在需要多步试错的环境中，ReAct 显著超越纯行动（Act-only）和纯模仿学习方法，因为 `Thought` 能帮模型记住目标、总结失败原因。

### 原论文的局限性（工程落地要重点补齐的地方）
1. **依赖 Few-shot Prompt 与脆弱的文本解析**：原论文在 2022 年通过提示词让模型吐出 `Thought 1:` / `Action 1:` 纯文本，再用字符串解析，模型一旦格式跑偏就会解析失败。
2. **上下文窗口膨胀**：每多一轮 `Thought + Action + Observation`，历史消息就变长，如果工具返回大段网页或长文件，会快速吃满上下文并拉高费用。
3. **可能陷入死循环**：遇到重复报错或拿不到答案时，模型可能反复尝试同一个失败动作。

---

## 4. 与我们 `mini-react (v0.1.0)` 的映射与工程升级

结合「AI 跑腿公司」的架构，对照我们自己写的 `mini-react` 代码：

| 维度 | ReAct 原论文（2022 学术原型） | 我们的 `mini-react`（v0.1.0 工程实现） | 对应文件 |
|---|---|---|---|
| **派工协议** | 纯文本 Prompt 拼接 + 字符串正则解析 `Action` | 原生 **Function Calling**（`tools` 参数 + 结构化 `tool_calls` + `role="tool"`） | [models.py](../src/mini_react/models.py) / [llm.py](../src/mini_react/llm.py) |
| **推理与行动循环** | 提示词示范 `Thought -> Action -> Observation` | 代码级 `for step in range(1, max_steps + 1)` 主循环，原样记录 `assistant` 与 `tool` 历史 | [agent.py](../src/mini_react/agent.py) |
| **防死循环** | 依赖模型自觉输出 `Finish[...]` | 硬限制 `max_steps=8` 安全阀，超步数强制兜底退出 | [agent.py](../src/mini_react/agent.py) |
| **防上下文爆炸** | 无截断保护 | `_truncate_output()` 限制单次 Observation 最多 `2000` 字符 | [agent.py](../src/mini_react/agent.py) |
| **异常自愈与安全** | 较少讨论工程沙箱 | 工具异常统一转为 `"Error: ..."` 喂回给模型自愈；`read_file` 用 `Path.resolve()` + `is_relative_to()` 锁死沙箱 | [tools.py](../src/mini_react/tools.py) |
