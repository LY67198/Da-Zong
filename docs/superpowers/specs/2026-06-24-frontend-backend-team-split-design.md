# 三人团队前后端分离拆分设计方案

## 背景

大宗商品交易合同风险审查系统，面向答辩展示，将项目按前后端分离方式拆分三人工作安排。两人负责后端和 RAG 逻辑，一人负责前端全栈体验。

拆分策略与原始全栈切片不同：原始方案按业务能力纵向拆分（A 合同生命周期 → B 智能审查引擎 → C 审查闭环），每人全栈覆盖；本方案按技术层级横向拆分，后端按"智能管线 vs 业务基础设施"再分为两个对等模块。

## 整体架构

```
┌─────────────────────────────────────────────────────┐
│                 后端 1: 智能审查管线                    │
│  RAG 双路检索 → RRF 融合 → Rerank → LLM 审查 → SSE    │
│  产出: review_results.json + checklists.json          │
│  依赖: 后端 2 提供的合同/条款数据 + Chroma 向量库       │
│  行数: ~1,941 行                                       │
└──────────────────┬──────────────────────────────────┘
                   │ 审查结果 + 清单数据
                   ▼
┌─────────────────────────────────────────────────────┐
│               后端 2: 业务基础设施                      │
│  合同CRUD + 条款拆分 + 报告导出 + 审计 + 知识库          │
│  产出: contracts.json + clauses.json + 报告 + 审计日志  │
│  行数: ~1,943 行                                       │
└─────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────┐
│                    前端: 全栈体验                       │
│  全部 11 页面 + 20+ 组件 + 7 stores + SSE 客户端       │
│  行数: ~2,477 行                                       │
│  依赖: 后端 1 SSE 事件 + 后端 2 REST API               │
└─────────────────────────────────────────────────────┘
```

## 协作接口（硬约定）

| 接口 | 提供方 | 消费方 | 形式 |
|---|---|---|---|
| 合同+条款数据 | 后端 2 | 后端 1、前端 | REST API `GET /api/contracts/{id}` + `GET /api/contracts/{id}/clauses` |
| 审查结果+清单 | 后端 1 | 后端 2（报告生成）、前端 | REST API `GET /api/contracts/{id}/review-results` + `GET /api/contracts/{id}/checklists` |
| SSE 事件流 | 后端 1 | 前端 | event 类型：state_sync, progress_update, clause_completed, task_completed |
| Pydantic Schema | 共享（两人 Review） | 全员 | `schemas/` 目录共享，修改需两人 Review |
| Mock 数据格式 | 共享 | 全员 | 统一 AsyncMockDataStore 接口，`model_dump(mode="json")` |

## 后端 1 — 智能审查管线

**角色定位**：审查系统的"大脑"，从 RAG 检索到 LLM 审查到 SSE 实时推送的完整智能管线。

### 文件清单（~1,941 行）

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

### 答辩要点

| 答辩点 | 内容 |
|---|---|
| RAG 管线 | 双路检索（BM25 精确匹配 + Chroma 语义相似度）→ RRF 融合（k=60）→ qwen3-rerank 重排序 → top-3 证据 |
| LLM 审查 | DeepSeek Chat + PromptTemplate + StrOutputParser，结构化 JSON 输出，失败自动回退规则引擎 |
| SSE 流式 | asyncio.Queue 发布/订阅模型，心跳保活，断线重连后 state_sync 恢复完整状态 |
| 并发优化 | asyncio.gather + Semaphore(5)，41 条款从 230s → 51s → 25s |
| 审查-清单融合 | LLM 同时生成三角色（法务/采购/财务）审查清单，审查确认后自动联动清单项 |

## 后端 2 — 业务基础设施

**角色定位**：数据入口的守护者 + 合规闭环的构建者，覆盖合同全生命周期管理和报告审计输出。

### 文件清单（~1,943 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `api/contracts.py` | 169 | 合同 REST API（CRUD + 文本/文件上传） |
| `api/report.py` | 111 | 报告 API（创建任务、查询状态、下载、聚合） |
| `api/audit.py` | 30 | 审计日志 API（筛选 + 分页） |
| `api/knowledge.py` | 115 | 知识库 API（CRUD + 文件上传 + 索引） |
| `services/contract_service.py` | 334 | 条款拆分引擎（正则 + 关键词评分） |
| `services/report_service.py` | 455 | 报告生成（md 简洁版 + docx 完整版） |
| `services/audit_service.py` | 100 | 审计日志服务（追加写入 + 多条件筛选） |
| `services/knowledge_service.py` | 153 | 知识库服务（级联 Chroma 清理） |
| `schemas/contract.py` | 83 | 合同/品类枚举模型 |
| `schemas/clause.py` | 34 | 条款模型 |
| `schemas/report.py` | 38 | 报告任务模型 |
| `schemas/audit.py` | 36 | 审计事件类型枚举（8 种） |
| `schemas/knowledge.py` | 55 | 知识文档模型 |
| `mock/data.py` | 173 | AsyncMockDataStore（内存缓存 + asyncio.Lock + 异步刷盘） |
| `mock/seed.py` | 59 | Mock 种子数据 |

### 答辩要点

| 答辩点 | 内容 |
|---|---|
| 条款拆分引擎 | 正则分段 + 关键词评分的混合拆分算法，支持 7 个品类，369 条条款 |
| 异步存储 | AsyncMockDataStore 重写：内存缓存 + asyncio.Lock + 异步刷盘，4.5x 性能提升 |
| 报告导出 | 异步生成，md（简洁版）+ docx（完整版含封面/分页/明细），fire-and-forget 模式 |
| 审计留痕 | 8 种事件类型，只追加不删除，支持多条件筛选 + 分页查询 |
| 级联删除 | 合同删除自动清理 6 种关联数据，审计日志保留可追溯 |
| 知识库管理 | 13 份文档、68 chunks，一键索引脚本，与 Chroma 级联同步 |

## 前端 — 全栈体验

**角色定位**：用户交互的全栈构建者，从页面路由到 SSE 实时流到权限控制的完整前端体验。

### 文件清单（~2,477 行）

| 文件 | 行数 | 职责 |
|---|---|---|
| `views/ContractListPage.vue` | 64 | 合同列表页（搜索 + 筛选 + 卡片网格） |
| `views/ContractNewPage.vue` | 131 | 新建合同页（表单验证） |
| `views/ContractDetailPage.vue` | 131 | 合同详情页（Tab 容器） |
| `views/ClausesTab.vue` | 57 | 条款拆分展示 |
| `views/ReviewTab.vue` | 104 | 审查页面（发起、进度、重审） |
| `views/ChecklistTab.vue` | 44 | 角色清单展示 |
| `views/ReportsTab.vue` | 78 | 合同内报告管理 |
| `views/ReportsPage.vue` | 140 | 报告仪表盘（统计卡片 + 筛选 + 列表） |
| `views/AuditLogPage.vue` | 122 | 审计日志页（筛选 + 表格 + 分页） |
| `views/KnowledgePage.vue` | 91 | 知识库管理页 |
| `components/ContractCard.vue` | 130 | 合同卡片（毛玻璃 + 风险徽标） |
| `components/ContractInfoBar.vue` | 40 | 合同信息栏 |
| `components/ClauseList.vue` | 28 | 条款列表 |
| `components/ClausePanel.vue` | 135 | 条款列表面板（角色过滤、证据徽标） |
| `components/ReviewProgressBar.vue` | 33 | 审查进度条（SSE 实时更新） |
| `components/ReviewDetailPanel.vue` | 149 | 审查详情面板（风险等级、建议、证据） |
| `components/ChecklistRow.vue` | 100 | 清单项行组件 |
| `components/RoleTabNav.vue` | 27 | 角色 Tab 导航 |
| `components/SearchBar.vue` | 55 | 搜索筛选栏 |
| `components/ReportCard.vue` | 59 | 报告卡片 |
| `components/AuditFilterBar.vue` | 43 | 审计筛选栏 |
| `components/CreateDocModal.vue` | 141 | 创建知识文档弹窗 |
| `components/DocDetailModal.vue` | 75 | 知识文档详情弹窗 |
| `components/KnowledgeDocCard.vue` | 156 | 知识文档卡片 |
| `stores/review.js` | 168 | 审查状态管理（SSE 事件处理、state_sync） |
| `stores/checklist.js` | 28 | 清单状态管理 |
| `stores/reports.js` | 35 | 报告状态管理 |
| `stores/audit.js` | 22 | 审计状态管理 |
| `stores/knowledge.js` | 46 | 知识库状态管理 |
| `stores/contracts.js` | — | 合同状态管理 |
| `stores/user.js` | — | 用户/权限状态管理 |
| `utils/api.js` | — | fetch 封装（base URL、错误处理） |
| `utils/sse.js` | 45 | EventSource 封装（重连、心跳） |

### 答辩要点

| 答辩点 | 内容 |
|---|---|
| 技术栈 | Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 + Phosphor Icons |
| SSE 实时流 | EventSource 封装，心跳保活，state_sync 断线恢复，role_checklist 实时推送 |
| 角色权限 | 管理员/法务/采购/财务四角色，前端灰化 + tooltip 提示，非管理员按钮禁用 |
| 构建质量 | 50+ 源文件，Vite 6.4 构建零错误，1583+ modules |
| 页面覆盖 | 11 页面 7 路由：合同管理 → 智能审查 → 报告导出 → 审计日志 → 知识库 |

## 工作量统计

| | 行数 | 占比 |
|---|---|---|
| 后端 1 — 智能审查管线 | ~1,941 | 30% |
| 后端 2 — 业务基础设施 | ~1,943 | 30% |
| 前端 — 全栈体验 | ~2,477 | 40% |
| **总计** | **~6,361** | 100% |

注：前端行数最多（40%），因其覆盖 11 页面 + 20+ 组件 + 7 stores + 工具函数，且 Vue SFC 模板计入行数。两个后端行数几乎对等（各 30%），但后端 1 的复杂度更高（RAG 管线 + LLM + SSE），后端 2 的覆盖面更广（合同 + 报告 + 审计 + 知识库）。

## 答辩叙事建议

**弧线**：后端 2 打好数据地基 → 后端 1 构建智能核心 → 前端串联全栈体验。三步展示从数据入口到智能处理到用户交互的完整链路。

**时间分配**（假设 15 分钟）：
- 项目概述 + 后端 2（业务基础设施）：5 分钟
- 后端 1（智能审查管线，技术核心重点）：5 分钟
- 前端（全栈体验）+ 总结：5 分钟

**一张图讲清协作**：画数据流图，后端 2 产出合同数据 → 后端 1 智能审查 → 前端 SSE 实时展示 + 报告审计，中间标出 REST API 和 SSE 两个关键协作接口。
