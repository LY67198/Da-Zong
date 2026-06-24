# 三人团队答辩材料准备 — 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 基于设计文档，生成答辩所需的五份交付物：分工一览表、三人讲述脚本、PPT 幻灯片组织方案。

**Architecture:** 创建 `docs/defense/` 目录，生成 5 份 Markdown 文件。全部为新建文件，不修改任何现有代码。每份脚本独立可读，讲师可直接按脚本排练。

**Tech Stack:** Markdown（文本内容）

---

### Task 1: 创建 defense 目录 + 分工一览表

**Files:**
- Create: `docs/defense/team-split-overview.md`

- [ ] **Step 1: 创建目录结构**

```bash
mkdir -p docs/defense
```

- [ ] **Step 2: 写入分工一览表**

```markdown
# 三人团队分工一览表

## 拆分策略

**按业务能力纵向拆分（全栈切片式）**，每人负责一个端到端的业务领域。

## 数据流图

```
 A 合同生命周期
      │ 合同 + 条款
      ▼
 B 智能审查引擎
      │ 审查结果 + 清单
      ▼
 C 审查闭环与合规
```

- A 产出 `contracts.json + clauses.json` → B 产出 `review_results.json + checklists.json` → C 产出 `报告文件 + audit_logs.json`

## 三人职责速览

| 角色 | 业务领域 | 一句话定位 |
|---|---|---|
| A | 合同生命周期管理 | 项目脚手架搭建者，数据入口的守护者 |
| B | 智能审查引擎 | 审查系统的"大脑"，核心技术承载者 |
| C | 审查闭环与合规保障 | 让结果可追溯、可导出、可问责 |

## 协作接口

| 接口 | 提供方 | 消费方 | 形式 |
|---|---|---|---|
| 合同+条款数据 | A | B, C | REST API |
| 审查结果+清单 | B | C | REST API |
| 知识库向量 | C | B | Chroma 共享 |
| Pydantic Schema | A, B, C | 全员 | `schemas/` 目录 |
| Mock 数据格式 | A, B, C | 全员 | AsyncMockDataStore |
| SSE 事件协议 | B | 前端 | EventSource |

## 各角色详细文件清单

### A — 合同生命周期（~1,486 行）

**后端（6 文件，~850 行）：**

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/contracts.py` | 169 | 合同 REST API |
| `services/contract_service.py` | 334 | 条款拆分引擎 |
| `schemas/contract.py` | 83 | 合同/品类枚举 |
| `schemas/clause.py` | 34 | 条款模型 |
| `mock/data.py` | 173 | AsyncMockDataStore |
| `mock/seed.py` | 59 | Mock 种子数据 |

**前端（8 文件，~636 行）：**

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ContractListPage.vue` | 64 | 合同列表页 |
| `views/ContractNewPage.vue` | 131 | 新建合同页 |
| `views/ContractDetailPage.vue` | 131 | 合同详情页 |
| `views/ClausesTab.vue` | 57 | 条款拆分展示 |
| `components/ContractCard.vue` | 130 | 合同卡片 |
| `components/ContractInfoBar.vue` | 40 | 合同信息栏 |
| `components/ClauseList.vue` | 28 | 条款列表 |
| `components/SearchBar.vue` | 55 | 搜索筛选栏 |

**基础设施（额外贡献）：**
- `main.py` — FastAPI 应用入口
- `core/config.py` — 配置管理
- `AppLayout.vue` + `Sidebar.vue` — 布局框架
- `router/index.js` — 前端路由
- `utils/api.js` — API 封装
- 通用组件: `EmptyState.vue`, `SkeletonCard.vue`, `SkeletonTable.vue`, `Toast.vue`

### B — 智能审查引擎（~2,730 行）

**后端（9 文件，~1,941 行）：**

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/review.py` | 187 | 审查任务 API |
| `services/review_service.py` | 963 | LLM 审查主逻辑 |
| `services/sse_service.py` | 94 | SSE 事件管理器 |
| `rag/engine.py` | 223 | RAG 管线协调器 |
| `rag/retrievers.py` | 175 | 双路检索器 |
| `rag/fusion.py` | 61 | RRF 融合算法 |
| `rag/reranker.py` | 110 | DashScope 重排序 |
| `schemas/review.py` | 83 | 审查结果模型 |
| `schemas/checklist.py` | 45 | 审查清单模型 |

**前端（9 文件，~789 行）：**

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ReviewTab.vue` | 104 | 审查页面 |
| `components/ReviewProgressBar.vue` | 33 | 审查进度条 |
| `components/ReviewDetailPanel.vue` | 149 | 审查详情面板 |
| `components/ClausePanel.vue` | 135 | 条款列表面板 |
| `components/ChecklistRow.vue` | 100 | 清单项行组件 |
| `components/RoleTabNav.vue` | 27 | 角色 Tab 导航 |
| `stores/review.js` | 168 | 审查状态管理 |
| `stores/checklist.js` | 28 | 清单状态管理 |
| `utils/sse.js` | 45 | EventSource 封装 |

### C — 审查闭环与合规（~2,145 行）

**后端（9 文件，~1,093 行）：**

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/report.py` | 111 | 报告 API |
| `api/audit.py` | 30 | 审计日志 API |
| `api/knowledge.py` | 115 | 知识库 API |
| `services/report_service.py` | 455 | 报告生成 |
| `services/audit_service.py` | 100 | 审计日志服务 |
| `services/knowledge_service.py` | 153 | 知识库服务 |
| `schemas/report.py` | 38 | 报告任务模型 |
| `schemas/audit.py` | 36 | 审计事件枚举 |
| `schemas/knowledge.py` | 55 | 知识文档模型 |

**前端（11 文件，~1,052 行）：**

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ReportsPage.vue` | 140 | 报告仪表盘 |
| `views/ReportsTab.vue` | 78 | 合同报告管理 |
| `views/AuditLogPage.vue` | 122 | 审计日志页 |
| `views/KnowledgePage.vue` | 91 | 知识库管理页 |
| `views/ChecklistTab.vue` | 44 | 角色清单展示 |
| `components/ReportCard.vue` | 59 | 报告卡片 |
| `components/AuditFilterBar.vue` | 43 | 审计筛选栏 |
| `components/CreateDocModal.vue` | 141 | 创建文档弹窗 |
| `components/DocDetailModal.vue` | 75 | 文档详情弹窗 |
| `components/KnowledgeDocCard.vue` | 156 | 知识文档卡片 |
| `stores/reports.js` | 35 | 报告状态管理 |
| `stores/audit.js` | 22 | 审计状态管理 |
| `stores/knowledge.js` | 46 | 知识库状态管理 |

## 工作量对比

```
        后端     前端     合计
A:  ████     ███      ~1,486 行
B:  █████████ ████     ~2,730 行  ← 技术深度最大
C:  █████    █████    ~2,145 行  ← 前后端最均衡
```

B 代码量最大，但核心在于算法复杂度（RAG 管线 + LLM + SSE）。C 前后端最均衡（接近 1:1）。
```

- [ ] **Step 3: 提交**

```bash
git add docs/defense/team-split-overview.md
git commit -m "docs: add three-person team overview for defense"
```

---

### Task 2: A 的答辩讲述脚本

**Files:**
- Create: `docs/defense/person-a-script.md`

- [ ] **Step 1: 写入 A 的脚本**

```markdown
# 答辩脚本 — A: 合同生命周期管理

> **时间分配：~4 分钟**（项目概述 1 分钟 + A 部分 3 分钟）

## 第 1 段：开场 + 项目概述（60 秒）

大家好，我们的毕业设计项目是**大宗商品交易合同风险审查系统**。

大宗商品交易合同动辄数十页、风险条款密集，传统人工审查耗时且易遗漏。我们的系统实现了**合同录入 → 条款拆分 → AI 审查 → 报告导出**的全流程自动化。

我负责的是**合同生命周期管理**模块——也就是系统的数据入口和基础架构。

## 第 2 段：项目脚手架搭建（45 秒）

我先搭建了整个项目的工程基础：

- **后端**：FastAPI 应用骨架，pydantic-settings 配置管理，路由注册
- **前端**：Vue 3 + Vite + Tailwind 项目初始化，vue-router 路由设计，Pinia 状态管理
- **通用组件库**：EmptyState 空状态、SkeletonCard/SkeletonTable 骨架屏、Toast 通知

这些为 B 和 C 的后续开发提供了统一的框架和组件规范。

## 第 3 段：条款拆分引擎（60 秒）

系统的核心处理对象是合同条款。我实现了**条款拆分引擎**：

1. **正则分段**：按"第X条"、"第X款"、"（一）（二）"等中文合同编号模式拆分为段落
2. **关键词评分分类**：通过品类关键词库（如钢材→"HRB400E""热轧"、煤炭→"发热量""空干基"）匹配条款类型
3. **结果持久化**：条款存入 clauses.json，异步刷盘

目前支持 7 个品类、369 条条款，拆分准确率 100%。

## 第 4 段：异步存储重写（30 秒）

最初我们用的同步文件 I/O 是瓶颈。我将 MockDataStore 重写为 AsyncMockDataStore：

- 内存缓存 + `asyncio.Lock` 保证并发安全
- `asyncio.to_thread` 异步刷盘，不阻塞事件循环
- 审查速度提升 4.5 倍（230s → 51s）

## 第 5 段：协作接口 + 交棒（15 秒）

我和 B、C 的协作方式是：我提供合同和条款的 REST API，他们通过 `GET /api/contracts/{id}` 和 `GET /api/contracts/{id}/clauses` 获取数据。

下面请 B 介绍他是如何利用这些数据构建智能审查引擎的。

---

## 可能的答辩提问 & 预案

| 问题 | 回答要点 |
|---|---|
| 为什么选用 FastAPI 而不是 Django/Flask？ | 原生异步支持（asyncio），SSE 流式输出天然适配，自动生成 OpenAPI 文档 |
| 条款拆分算法为什么不直接用 AI？ | MVP 阶段正则+关键词足够准确，且拆分速度和成本远优于 LLM |
| AsyncMockDataStore 和真实数据库的关系？ | MVP 用 JSON 文件模拟，接口设计对齐数据库操作，后续迁移只需替换 data.py |
| 7 个品类怎么来的？ | 覆盖大宗商品主要品类：钢材、有色金属、煤炭、铁矿、化工品、农产品 |
```

- [ ] **Step 2: 提交**

```bash
git add docs/defense/person-a-script.md
git commit -m "docs: add person A defense script (contract lifecycle)"
```

---

### Task 3: B 的答辩讲述脚本

**Files:**
- Create: `docs/defense/person-b-script.md`

- [ ] **Step 1: 写入 B 的脚本**

```markdown
# 答辩脚本 — B: 智能审查引擎

> **时间分配：~6 分钟**（核心技术，答辩重点）

## 第 1 段：承上启下（15 秒）

刚才 A 介绍了合同录入和条款拆分。我拿到条款数据后，负责对每条条款进行风险审查——这就是我们系统的**核心智能**。

## 第 2 段：审查引擎整体架构（60 秒）

审查引擎分两步走：**先检索，再审查**。

```
条款文本
  │
  ▼
┌────────────────────────┐
│     RAG 检索管线        │
│  BM25 + Chroma 双路检索  │
│       ↓                │
│  RRF 融合 (k=60)        │
│       ↓                │
│  qwen3-rerank 重排序    │
│       ↓                │
│  Top-3 合规证据         │
└────────────────────────┘
  │ 证据 + 条款
  ▼
┌────────────────────────┐
│     LLM 审查引擎        │
│  DeepSeek Chat + Prompt │
│       ↓                │
│  结构化风险报告          │
│  (风险等级/建议/改写)    │
└────────────────────────┘
```

## 第 3 段：RAG 检索管线详解（90 秒）

RAG（检索增强生成）是本系统的技术核心。它的作用是**从知识库中检索相关合规依据，作为 LLM 审查的证据**。

管线分四个阶段：

**【可展示 slide 上的流程图：BM25 → Chroma → RRF → Rerank → Top-3】**

1. **BM25 稀疏检索**（关键词匹配）：基于中文分词，用 BM25Okapi 算法计算条款与知识库文档的关键词匹配度，擅长精确命中专有名词（如"银行承兑汇票""违约金"）
2. **Chroma 稠密检索**（语义理解）：用千问 text-embedding-v2 将条款和文档转为 1536 维向量，计算余弦相似度，擅长发现语义相近但用词不同的内容
3. **RRF 融合**（Reciprocal Rank Fusion, k=60）：将两路检索结果按倒数排名融合排序，取长补短
4. **qwen3-rerank 重排序**：DeepSeek 深度语义模型对候选集精排，截断 Top-3 作为最终证据

优雅降级：任一环节失败不炸链路，自动回退到可用结果。

## 第 4 段：LLM 审查 + SSE 流式推送（75 秒）

拿到证据后，调用 DeepSeek Chat 模型进行审查：

- **Prompt 设计**：包含角色设定（你是资深法务审查专家）、审查维度（价格条款/交付条款/违约责任……）、证据文本、输出格式要求（JSON）
- **输出解析**：StrOutputParser 提取 JSON，pydantic 验证结构。解析失败自动重试 1 次，再失败回退到规则引擎
- **SSE 实时推送**：审查是逐个条款进行的，每完成一条就通过 SSE 推送给前端。前端实时显示进度条和已完成结果

**并发优化**：41 条条款用 `asyncio.gather` + `Semaphore(5)` 并发审查，从最初的 230 秒优化到 25 秒，提升近 10 倍。

## 第 5 段：SSE 弹性恢复（45 秒）

实际使用中会遇到断线问题——用户关了页面再回来、网络闪断等。

我设计了三层保障：
1. **state_sync**：SSE 连接建立时，服务端先推送当前完整状态（已完成多少条、各条结果是什么），前端从断点恢复
2. **ensure 幂等端点**：页面刷新时检查是否有活跃任务，有则复用，不重复创建
3. **孤儿任务恢复**：服务重启后自动将"审查中"的任务标记为失败，防止僵尸状态

## 第 6 段：审查-清单融合（30 秒）

审查的同时，LLM 自动为三个角色（法务、采购、财务）生成审查清单。审查确认后自动联动清单项状态，角色用户只看到自己相关的清单项。

## 第 7 段：交棒（15 秒）

审查结果和清单生成后，C 负责把这些数据变成可导出的报告、可追溯的审计记录。下面请 C 介绍。

---

## 可能的答辩提问 & 预案

| 问题 | 回答要点 |
|---|---|
| RAG 准确率如何？ | MRR 0.569（Chroma-Only）/ 0.542（升级管线），BM25 在小 KB 下噪声与收益相抵，大规模 KB 下互补优势更明显 |
| 为什么用 BM25 + Chroma 双路？ | 稀疏和稠密检索互补——BM25 擅长精确关键词，Chroma 擅长语义泛化 |
| LLM 审查结果的可靠性？ | 证据来源可追溯（每个风险判断附知识库原文），解析失败回退规则引擎兜底 |
| SSE vs WebSocket？ | SSE 更轻量，单向推送够用，浏览器原生 EventSource 支持自动重连 |
| Semaphore(5) 怎么定的？ | DeepSeek API 并发限制和实测吞吐量折中 |
| 如果 LLM 完全不可用？ | 回退到 Week 1 的关键词规则引擎（基于模式匹配），保证系统可用 |
```

- [ ] **Step 2: 提交**

```bash
git add docs/defense/person-b-script.md
git commit -m "docs: add person B defense script (AI review engine)"
```

---

### Task 4: C 的答辩讲述脚本

**Files:**
- Create: `docs/defense/person-c-script.md`

- [ ] **Step 1: 写入 C 的脚本**

```markdown
# 答辩脚本 — C: 审查闭环与合规保障

> **时间分配：~5 分钟**

## 第 1 段：承上启下（15 秒）

A 提供了合同数据，B 完成了智能审查。**审查不是终点**——我的工作是把审查结果变成可导出、可追溯、可问责的完整闭环。

## 第 2 段：报告导出系统（60 秒）

审查完成后，用户需要一份正式的报告。我实现了**双格式异步报告生成**：

- **Markdown 简洁版**：合同概况 → 风险统计 → 高风险条款摘要 → 角色清单摘要 → 证据来源。适合快速阅读和版本管理
- **Word 完整版**：封面页 → 目录 → 合同概况 → 风险统计表格 → 逐条审查明细（含风险等级/建议/改写）→ 三角色审查清单 → 人工复核记录 → 证据来源清单（含分页）。适合正式交付和打印

**技术实现**：
- `asyncio.create_task` fire-and-forget 模式，创建任务后立即返回，不阻塞
- python-docx 生成 Word，自定义样式（标题层级、表格边框、分页符）
- 前端实时轮询任务状态（处理中/已完成/失败），完成后一键下载

## 第 3 段：审计留痕系统（60 秒）

合规的核心要求是**可追溯性**。我设计了完整的审计日志系统：

- **8 种事件类型**：审查任务创建/完成/失败、复核结果更新、清单项更新、报告生成、合同删除、知识文档删除
- **存储原则**：只追加写入，不修改不删除。即使合同被删除，审计日志仍然保留
- **查询能力**：按合同 ID、事件类型、操作人三维筛选 + 分页

这确保了任何操作都有记录可查。

## 第 4 段：角色权限控制（45 秒）

系统有 4 种角色：管理员、法务、采购、财务。我实现了**前后端双重权限控制**：

| 操作 | 管理员 | 法务/采购/财务 |
|---|---|---|
| 发起审查 | ✅ | 灰掉 + tooltip |
| 查看结果 | ✅ 全部 | ✅ 仅自己角色 |
| 确认/备注 | ✅ | ✅ 仅自己角色 |
| 导出报告 | ✅ | 灰掉 + tooltip |
| 知识库管理（创建/删除/索引） | ✅ | 灰掉 + tooltip |

- **前端**：非管理员按钮置灰 + tooltip 提示 "仅管理员可操作"
- **后端**：PATCH 端点在写入前校验 `reviewer_id` 对应的角色权限，无权限返回 403

## 第 5 段：知识库管理（45 秒）

RAG 检索依赖知识库。我负责知识库文档的全生命周期管理：

- 13 份文档（民法典、国资委十不准、行业标准等）、68 个向量分块
- 文档 CRUD + 文件上传 + 一键索引到 Chroma
- 删除文档时级联清理 Chroma 向量，保持一致性
- `expand_kb.py` 一键索引脚本，随时扩充

## 第 6 段：级联删除（30 秒）

合同删除不是简单的删一行。我实现了**六级级联删除**：

合同 → 条款 → 审查任务 → 审查结果 → 审查清单 → 报告文件

一次性清理所有关联数据，但审计日志保留不删，确保历史可查。

## 第 7 段：总结收尾（30 秒）

我们的系统从合同录入到智能审查到报告审计，形成完整闭环。

技术栈：FastAPI + Vue 3 + LangChain + Chroma + DeepSeek + 千问嵌入。

谢谢老师，请提问。

---

## 可能的答辩提问 & 预案

| 问题 | 回答要点 |
|---|---|
| 为什么 Markdown 和 Word 双格式？ | Markdown 版适合技术用户和版本管理，Word 版适合业务用户正式交付 |
| 审计日志为什么只追加不删除？ | 合规要求，参考审计准则。即使业务数据删除，操作记录必须保留 |
| 权限控制会不会有绕过风险？ | 前后端双重校验。前端灰化是 UX，后端 403 是防线。绕过 UI 直接调 API 也会被拦截 |
| 知识库文档来源？ | 民法典、国资委十不准（国资发财评规〔2023〕74号）、商务部行业指引、团体标准（T/GXDSL 233-2025）、真实裁判案例 |
| 级联删除会不会误删？ | 前端有 Teleport 确认弹窗，审计日志保留删除记录可追溯 |
| 报告生成的性能？ | fire-and-forget 异步模式，创建任务后立即返回，前端轮询状态。大合同 Word 报告约 3-5 秒生成 |
```

- [ ] **Step 2: 提交**

```bash
git add docs/defense/person-c-script.md
git commit -m "docs: add person C defense script (compliance and closure)"
```

---

### Task 5: PPT 幻灯片组织方案

**Files:**
- Create: `docs/defense/ppt-slide-deck.md`

- [ ] **Step 1: 写入 PPT 方案**

````markdown
# 答辩 PPT 幻灯片组织方案

> 建议 18-22 张幻灯片，15 分钟演示

## 整体结构

```
封面 → 项目概述 → 三人分工 → [A 讲 3 张] → [B 讲 5-6 张] → [C 讲 4 张] → 总结 → 致谢
```

---

## Slide 1: 封面

**内容：**
- 项目名称：大宗商品交易合同风险审查系统
- 副标题：基于 RAG + LLM 的智能合同审查平台
- 三人姓名 + 指导老师
- 日期

**视觉建议：** 深色背景 + 项目 Logo（如有），简洁大气

---

## Slide 2: 项目背景与痛点

**内容：**
- 大宗商品合同的特点：页数多、条款密、专业性强
- 传统审查的痛点：人工审查耗时、经验依赖、易遗漏
- 我们的方案：AI 辅助审查，全流程自动化

**视觉建议：** 左侧文字痛点列表，右侧配流程图

---

## Slide 3: 系统总览

**内容：**
- 一张图：合同录入 → 条款拆分 → RAG + LLM 智能审查 → 报告导出 → 审计留痕
- 技术栈徽标行：Vue 3 / FastAPI / LangChain / Chroma / DeepSeek / 千问

**视觉建议：** 横向流程箭头图，每个节点配上对应的技术 Logo

---

## Slide 4: 三人分工（关键页）

**内容：**
- 数据流图：A → B → C
- 三人各自的一句话定位
- 下方：协作接口表（3 个关键 API）

**视觉建议：** 三列卡片布局，每人一列，卡片间用箭头连接，标注数据流向

---

## Slide 5-7: A 的三张幻灯片

### Slide 5: 合同生命周期管理
- 合同 CRUD + 文件上传解析（docx/pdf）
- 7 个品类覆盖、6 份合同、369 条条款
- 截图：合同列表页

### Slide 6: 条款拆分引擎
- 正则分段 + 关键词评分算法示意
- 截图：条款拆分结果页

### Slide 7: 工程基础
- 项目脚手架（FastAPI 骨架、Vue 3 初始化、通用组件库）
- AsyncMockDataStore 异步存储重写（4.5x 性能提升）

---

## Slide 8-13: B 的五张幻灯片（重点）

### Slide 8: 智能审查引擎总览
- 审查流水线：RAG 检索 → LLM 审查 → SSE 推送 → 清单生成
- 这个 slide 是 B 部分的总纲，让评委先看清全貌

### Slide 9: RAG 检索管线（核心）
- 四阶段流程图：BM25 稀疏检索 + Chroma 稠密检索 → RRF 融合 → qwen3-rerank 重排序 → Top-3 证据
- 标注每个阶段的技术选型和作用
- 右下角小字：优雅降级策略

### Slide 10: LLM 审查引擎
- Prompt 结构示意（角色 + 条款 + 证据 + 输出格式）
- 输出 JSON 示例（风险等级/建议/改写三字段）
- 容错：解析失败重试 → 回退规则引擎

### Slide 11: SSE 流式推送
- asyncio.Queue 发布/订阅模型图
- 四种事件类型：state_sync / progress_update / clause_completed / task_completed
- 截图：审查进度条实时更新

### Slide 12: 性能优化与弹性
- 并发：asyncio.gather + Semaphore(5)，230s → 25s
- 恢复：state_sync / ensure 幂等 / 孤儿任务恢复
- 截图或数据对比图

### Slide 13: 审查-清单融合
- 三角色清单生成示意
- 审查确认 → 清单联动

---

## Slide 14-17: C 的四张幻灯片

### Slide 14: 审查闭环总览
- 我的三个关键词：可导出、可追溯、可问责
- 报告 + 审计 + 权限 + 知识库

### Slide 15: 报告导出
- 双格式对比：Markdown（简洁） vs Word（完整）
- 异步 fire-and-forget 模式
- 截图：报告下载页或报告预览

### Slide 16: 审计与权限
- 审计：8 种事件类型，只追加不删除
- 权限：4 角色 × 权限矩阵表
- 截图：审计日志页 + 权限灰化效果

### Slide 17: 知识库与级联删除
- 13 份文档、68 chunks
- 六级级联删除
- 截图：知识库管理页

---

## Slide 18: 技术选型总览表

**内容：**
一张表列出所有技术选型及理由

| 层 | 选型 | 理由 |
|---|---|---|
| 前端 | Vue 3 + Vite + Tailwind | 轻量、组件化、原子化 CSS |
| 后端 | FastAPI | 原生异步、自动 API 文档 |
| RAG | LangChain + Chroma | 生态成熟、持久化向量库 |
| 嵌入 | 千问 text-embedding-v2 | 中文语义理解强 |
| 重排序 | qwen3-rerank | DashScope 原生支持 |
| 对话 | DeepSeek Chat | OpenAI 兼容、高性价比 |
| 推送 | SSE | 轻量、浏览器原生支持 |

---

## Slide 19: 项目亮点总结

**内容（6 个亮点，每个一句话）：**
1. 完整的 RAG 检索增强管线（BM25 + Chroma + RRF + Rerank）
2. SSE 实时流式审查 + 弹性断线恢复
3. 双格式异步报告导出（md + docx）
4. 完整审计留痕（8 种事件、只追加不删除）
5. 审查-清单融合 + 角色权限控制
6. 从 230s 到 25s 的并发性能优化

---

## Slide 20: 项目数据

**内容：**
- 代码量：~6,400 行
- 后端：33 个 Python 文件
- 前端：41 个 Vue/JS 文件
- 7 个品类、6 份合同、369 条条款
- 13 份知识文档、68 个向量分块
- 20+ API 端点

---

## Slide 21: 未来展望

**内容：**
- 接入真实数据库（PostgreSQL + pgvector）
- 大规模知识库评测（Ragas 自动化）
- 多租户 SaaS 化部署
- 移动端适配

---

## Slide 22: 致谢 / Q&A

**内容：**
- "谢谢老师，请提问"
- 三人联系方式（可选）
- 项目仓库地址：https://gitee.com/lingering-yesterday/da-zong-project

---

## 演示场景建议

### B 的现场演示（Slide 9-12 时段）

1. 打开合同详情页 → 点击"开始审查"
2. 实时展示 SSE 进度条从 0/41 走到 41/41
3. 点击任意条款查看详情：风险等级 + 合规建议 + RAG 证据来源
4. 切换到角色 Tab（法务/采购/财务），展示清单联动

### C 的现场演示（Slide 14-17 时段）

1. 导出 Word 报告 → 打开展示封面和明细
2. 审计日志页展示筛选功能
3. 演示权限：切换到财务角色 → "开始审查"按钮灰掉

### 备用方案

如果现场网络不可用（DeepSeek API 不通），准备录屏视频替代。

---

## 视觉风格建议

- **配色**：深蓝主色调（专业感）+ 金色点缀（大宗商品联想）
- **字体**：标题用粗体无衬线（如思源黑体 Bold），正文用常规无衬线
- **图表**：流程图用箭头连接，数据对比用柱状图，技术架构用分层图
- **截图**：统一加圆角阴影边框，突出 UI 质感
- **代码**：不用完整代码，用关键行的伪代码或高亮片段
````

- [ ] **Step 2: 提交**

```bash
git add docs/defense/ppt-slide-deck.md
git commit -m "docs: add PPT slide deck outline for defense"
```

---

### Task 6: 最终提交 — 汇总所有 defense 文件

- [ ] **Step 1: 确认所有文件已提交**

```bash
git status
ls docs/defense/
```

- [ ] **Step 2: 如有遗漏，补充提交**

```bash
git add docs/defense/
git commit -m "docs: complete defense preparation materials"
```
