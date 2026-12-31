# 论文精读笔记：MemGPT (`arXiv:2310.08560`)

> **论文标题**：*MemGPT: Towards LLMs as Operating Systems*  
> **核心一句话**：把大模型当成操作系统的 CPU，把有限的上下文窗口当成**内存（RAM）**，把外部数据库当成**硬盘（Disk）**，通过工具调用实现“虚拟上下文分页调度”，让 Agent 拥有看似无限的长期记忆。

---

## 1. 核心痛点（Problem）

- 大模型的上下文窗口（Main Context）长度有限（如 8k / 32k / 128k），聊久了必然溢出或被截断；
- 简单粗暴地丢掉旧消息会导致“跨会话失忆”，但把所有历史和几百页文档全塞进 Prompt 又会导致费用爆炸与注意力稀释。

---

## 2. 核心架构：借鉴操作系统的两级记忆（Method）

MemGPT 把记忆分成 **主上下文（Main Context，相当于内存）** 和 **外部上下文（External Context，相当于硬盘）**：

```text
┌───────────────────────────────────────────────────────────┐
│              Main Context（主上下文 = 内存 RAM）             │
│  1. System Instructions（只读系统指令）                    │
│  2. Working / Core Context（可读写核心记忆：用户偏好/人设） │
│  3. FIFO Queue（先进先出的近期对话流水队列）                 │
└───────────────▲───────────────────────────┬───────────────┘
                │ 检索拉回（Page In）         │ 超限逐出/归档（Evict）
┌───────────────┴───────────────────────────▼───────────────┐
│             External Context（外部存储 = 硬盘 Disk）         │
│  1. Recall Storage（全量历史对话库：按时间/关键词检索）      │
│  2. Archival Storage（长期知识库/向量库：存大文档与溢出事实）│
└───────────────────────────────────────────────────────────┘
```

- **Working / Core Context**：常驻内存里最重要的少量信息（例如用户偏好、当前目标），模型可通过工具自主读写更新。
- **Memory Pressure（内存压力预警）**：当近期对话队列快装满上下文窗口时，系统提醒模型把重要事实写入外部存储，并把旧对话压缩/逐出到 Recall Storage。
- **自驱动调度**：模型像操作系统内核一样，发现当前内存里找不到某条信息时，主动通过 **Function Calling** 去查 Recall / Archival Storage，把相关片段“换页”拉回主上下文。

---

## 3. 与 `hello-agents` 第 8 章 & 我们 `mini-react (W5)` 的工程映射

| 概念 | MemGPT 论文 | `hello-agents` 第 8 章 | 我们的 `mini-react`（W5 实战规划） |
|---|---|---|---|
| **核心长期档案** | Working / Core Context | 语义记忆（用户偏好/长期事实） | `memory/profile.py`（`profile.json` 读写，注入 System Prompt ≤ 300 token） |
| **近期对话窗口** | FIFO Queue + Memory Pressure | 工作记忆（临时上下文，容量有限） | `memory/summarize.py`（保留最近 6 轮原文，超 6 轮自动压缩旧对话为摘要） |
| **外部大文档库** | Archival Storage | 情景/语义知识 + RAG 向量库 | 第 6 周 `rag/`（PDF 切块 + BM25 + 向量混合检索） |
