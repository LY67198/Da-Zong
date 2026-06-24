# 三人团队工作拆分设计方案

## 背景

大宗商品交易合同风险审查系统，面向答辩展示，将项目按三人团队拆分工作安排。拆分目标是：每人职责清晰、工作量均衡、有独立的技术亮点可讲，且体现真实协作模式。

## 拆分策略

**按业务能力纵向拆分（全栈切片式）**：每人负责一个端到端的业务领域，同时包含后端 API 和前端页面。这最符合业界敏捷团队实际，答辩时能展示团队协作的真实感。

数据流向：**A 合同生命周期 → B 智能审查引擎 → C 审查闭环与合规**

```
┌─────────────────────────────────────────────────────┐
│                    A: 合同生命周期                     │
│  合同 CRUD → 文件解析 → 条款拆分 → 条款存储            │
│  产出: contracts.json + clauses.json                 │
└──────────────────┬──────────────────────────────────┘
                   │ 合同ID + 条款列表
                   ▼
┌─────────────────────────────────────────────────────┐
│                   B: 智能审查引擎                      │
│  RAG检索 → LLM审查 → SSE推送 → 结果+清单生成          │
│  产出: review_results.json + checklists.json         │
│  依赖知识库: C 维护的 Chroma 向量库                   │
└──────────────────┬──────────────────────────────────┘
                   │ 审查结果 + 清单数据
                   ▼
┌─────────────────────────────────────────────────────┐
│                  C: 审查闭环与合规                     │
│  报告导出(md/docx) + 审计日志 + 权限控制 + 知识库管理   │
│  产出: 报告文件 + audit_logs.json                     │
│  提供: Chroma 知识库向量索引（B 的 RAG 依赖）          │
└─────────────────────────────────────────────────────┘
```

## 协作接口（硬约定）

| 接口 | 提供方 | 消费方 | 形式 |
|---|---|---|---|
| 合同+条款数据 | A | B, C | REST API `GET /api/contracts/{id}` + `GET /api/contracts/{id}/clauses` |
| 审查结果+清单 | B | C | REST API `GET /api/contracts/{id}/review-results` + `GET /api/contracts/{id}/checklists` |
| 知识库向量 | C | B | C 索引文档到 Chroma，B 的 RAG 管线通过 `rag/engine.py` 检索 |
| Pydantic Schema | A, B, C | 全员 | `schemas/` 目录共享，修改需三人 Review |
| Mock 数据格式 | A, B, C | 全员 | 统一 AsyncMockDataStore 接口，`model_dump(mode="json")` |
| SSE 事件协议 | B | 前端 | event 类型：state_sync, progress_update, clause_completed, task_completed |

## A — 合同生命周期管理

**角色定位**：项目脚手架搭建者，数据入口的守护者。

### 后端（~850 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/contracts.py` | 169 | 合同 REST API（CRUD + 文本/文件上传） |
| `services/contract_service.py` | 334 | 条款拆分引擎（正则 + 关键词评分） |
| `schemas/contract.py` | 83 | 合同/品类枚举模型 |
| `schemas/clause.py` | 34 | 条款模型 |
| `mock/data.py` | 173 | AsyncMockDataStore（内存缓存 + asyncio.Lock + 异步刷盘） |
| `mock/seed.py` | 59 | Mock 种子数据 |

### 前端（~636 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ContractListPage.vue` | 64 | 合同列表页 |
| `views/ContractNewPage.vue` | 131 | 新建合同页 |
| `views/ContractDetailPage.vue` | 131 | 合同详情页（Tab 容器） |
| `views/ClausesTab.vue` | 57 | 条款拆分展示 |
| `components/ContractCard.vue` | 130 | 合同卡片（毛玻璃 + 风险徽标） |
| `components/ContractInfoBar.vue` | 40 | 合同信息栏 |
| `components/ClauseList.vue` | 28 | 条款列表 |
| `components/SearchBar.vue` | 55 | 搜索筛选栏 |

### 基础设施（答辩亮点）

- FastAPI + Vue 3 项目骨架搭建
- 路由设计、通用组件库（EmptyState, SkeletonCard, SkeletonTable, Toast）
- `utils/api.js` fetch 封装
- `core/config.py` pydantic-settings 配置

### 答辩要点

| 答辩点 | 内容 |
|---|---|
| 工程基础 | 搭建 FastAPI + Vue 3 项目骨架、路由设计、通用组件库 |
| 条款拆分引擎 | 正则分段 + 关键词评分的混合拆分算法，支持 7 个品类，369 条条款 |
| 文件解析 | python-docx + pypdf 双格式上传解析，异步存储 |
| 技术难点 | AsyncMockDataStore 重写：内存缓存 + asyncio.Lock + 异步刷盘，4.5x 性能提升 |
| 协作贡献 | 定义 Pydantic Schema 规范，为 B/C 提供稳定的数据接口 |

## B — 智能审查引擎

**角色定位**：审查系统的"大脑"，从关键词规则到 LLM 智能审查的完整演进。

### 后端（~1,941 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/review.py` | 187 | 审查任务 API（创建、SSE 订阅、ensure 幂等） |
| `services/review_service.py` | 963 | LLM 审查主逻辑（并发、证据检索、角色校验） |
| `services/sse_service.py` | 94 | SSE 事件管理器（asyncio.Queue 发布/订阅） |
| `rag/engine.py` | 223 | RAG 管线协调器 |
| `rag/retrievers.py` | 175 | ChromaRetriever + BM25Retriever（双路检索） |
| `rag/fusion.py` | 61 | RRF 融合算法（k=60） |
| `rag/reranker.py` | 110 | DashScope qwen3-rerank 重排序 |
| `schemas/review.py` | 83 | 审查结果/任务模型 |
| `schemas/checklist.py` | 45 | 审查清单模型 |

### 前端（~789 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ReviewTab.vue` | 104 | 审查页面（发起审查、进度展示） |
| `components/ReviewProgressBar.vue` | 33 | 审查进度条（SSE 实时更新） |
| `components/ReviewDetailPanel.vue` | 149 | 审查详情面板（风险等级、建议、证据） |
| `components/ClausePanel.vue` | 135 | 条款列表面板（角色过滤、证据徽标） |
| `components/ChecklistRow.vue` | 100 | 清单项行组件 |
| `components/RoleTabNav.vue` | 27 | 角色 Tab 导航 |
| `stores/review.js` | 168 | 审查状态管理（SSE 事件处理、state_sync 恢复） |
| `stores/checklist.js` | 28 | 清单状态管理 |
| `utils/sse.js` | 45 | EventSource 封装（重连、心跳） |

### 答辩要点

| 答辩点 | 内容 |
|---|---|
| RAG 管线 | 双路检索（BM25 精确匹配 + Chroma 语义相似度）→ RRF 融合（k=60）→ qwen3-rerank 重排序 → top-3 证据 |
| LLM 审查 | DeepSeek Chat + PromptTemplate + StrOutputParser，结构化 JSON 输出，失败自动回退规则引擎 |
| SSE 流式 | asyncio.Queue 发布/订阅模型，心跳保活，断线重连后 state_sync 恢复完整状态 |
| 并发优化 | asyncio.gather + Semaphore(5)，41 条款从 230s → 51s → 25s |
| 审查-清单融合 | LLM 同时生成三角色（法务/采购/财务）审查清单，审查确认后自动联动清单项 |

## C — 审查闭环与合规保障

**角色定位**：让审查结果可追溯、可导出、可问责，封装修缮闭环。

### 后端（~1,093 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/report.py` | 111 | 报告 API（创建任务、查询状态、下载、聚合） |
| `api/audit.py` | 30 | 审计日志 API（筛选 + 分页） |
| `api/knowledge.py` | 115 | 知识库 API（CRUD + 文件上传 + 索引） |
| `services/report_service.py` | 455 | 报告生成（md 简洁版 + docx 完整版） |
| `services/audit_service.py` | 100 | 审计日志服务（追加写入 + 多条件筛选） |
| `services/knowledge_service.py` | 153 | 知识库服务（级联 Chroma 清理） |
| `schemas/report.py` | 38 | 报告任务模型 |
| `schemas/audit.py` | 36 | 审计事件类型枚举（8 种） |
| `schemas/knowledge.py` | 55 | 知识文档模型 |

### 前端（~1,052 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ReportsPage.vue` | 140 | 报告仪表盘（统计卡片 + 筛选 + 列表） |
| `views/ReportsTab.vue` | 78 | 合同内报告管理 |
| `views/AuditLogPage.vue` | 122 | 审计日志页 |
| `views/KnowledgePage.vue` | 91 | 知识库管理页 |
| `views/ChecklistTab.vue` | 44 | 角色清单展示页 |
| `components/ReportCard.vue` | 59 | 报告卡片 |
| `components/AuditFilterBar.vue` | 43 | 审计筛选栏 |
| `components/CreateDocModal.vue` | 141 | 创建知识文档弹窗 |
| `components/DocDetailModal.vue` | 75 | 知识文档详情弹窗 |
| `components/KnowledgeDocCard.vue` | 156 | 知识文档卡片 |
| `stores/reports.js` | 35 | 报告状态管理 |
| `stores/audit.js` | 22 | 审计状态管理 |
| `stores/knowledge.js` | 46 | 知识库状态管理 |

### 答辩要点

| 答辩点 | 内容 |
|---|---|
| 报告导出 | 异步生成，md（简洁版）+ docx（完整版含封面/分页/明细），fire-and-forget 模式 |
| 审计留痕 | 8 种事件类型，只追加不删除，支持多条件筛选 + 分页查询 |
| 角色权限 | 4 种角色（管理员/法务/采购/财务），前端灰化 + 后端 403 双重保障 |
| 知识库管理 | 13 份文档、68 chunks，一键索引脚本，与 Chroma 级联同步 |
| 级联删除 | 合同删除自动清理 6 种关联数据，审计日志保留可追溯 |

## 工作量统计

| | 后端 | 前端 | 合计 |
|---|---|---|---|
| A — 合同生命周期 | ~850 行 | ~636 行 | ~1,486 行 |
| B — 智能审查引擎 | ~1,941 行 | ~789 行 | ~2,730 行 |
| C — 审查闭环与合规 | ~1,093 行 | ~1,052 行 | ~2,145 行 |
| **总计** | **~3,884 行** | **~2,477 行** | **~6,361 行** |

注：A 除上表列出的业务代码外，还承担项目基础设施搭建（main.py、AppLayout.vue、router、Sidebar 等），实际贡献与其他两人均衡。B 的工作量看似最大，但其核心在于算法复杂度和技术深度（RAG 管线 + LLM + SSE），代码量反映其技术含量。C 前后端最均衡（接近 1:1），体现全面的全栈能力。

## 答辩叙事建议

**弧线**：A 打好地基 → B 构建智能核心 → C 封装修缮闭环。三步递进展示一个完整的 SaaS 产品从数据入口到智能处理再到合规输出的完整链路。

**时间分配**（假设 15 分钟）：
- 项目概述 + A 部分：4 分钟
- B 部分（技术核心重点）：6 分钟
- C 部分 + 总结：5 分钟

**一张图讲清协作**：画数据流图，A 产出合同数据 → B 智能审查 → C 报告+审计，中间标出 REST API 和 SSE 两个关键协作接口。
