# 大宗商品交易合同风险审查系统 — 完整架构拆解

> 用途：帮助团队成员理解整个项目的模块划分和职责，方便讲解/答辩。

---

## 一、系统定位

一句话：**上传一份大宗商品交易合同 → 自动拆分成条款 → AI 逐条审查风险 → 生成多角色（法务/采购/财务）审查清单 → 导出审查报告 → 所有操作留审计痕迹。**

---

## 二、技术分层全景图

```
┌─────────────────────────────────────────────────┐
│  前端 (Vue 3.5 + Vite 6 + Tailwind 3.4)          │
│  11 个页面 + 20 个组件 + 7 个 Pinia Store         │
│  浏览器运行在 127.0.0.1:5173                      │
├─────────────────────────────────────────────────┤
│  HTTP REST + SSE (EventSource)                   │
├─────────────────────────────────────────────────┤
│  后端 (Python 3.13 + FastAPI)                    │
│  运行在 127.0.0.1:8000                            │
│  ┌───────────────────────────────────────────┐  │
│  │  API 路由层 (5 个 Router)                   │  │
│  │  contracts / review / knowledge /          │  │
│  │  audit / report                            │  │
│  ├───────────────────────────────────────────┤  │
│  │  业务服务层 (6 个 Service)                  │  │
│  │  contract / review / knowledge /           │  │
│  │  report / audit + sse_service              │  │
│  ├───────────────────────────────────────────┤  │
│  │  RAG 检索引擎 (4 个模块)                    │  │
│  │  engine / retrievers / fusion / reranker   │  │
│  ├───────────────────────────────────────────┤  │
│  │  数据持久化层                               │  │
│  │  AsyncMockDataStore (内存 + JSON 文件)      │  │
│  │  Chroma 向量库 (langchain-community)        │  │
│  └───────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

## 三、技术栈

| 模块 | 技术 |
|---|---|
| 前端框架 | Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 |
| 图标 | @phosphor-icons/vue |
| 后端框架 | Python 3.13 + FastAPI |
| RAG 编排 | LangChain + LangChain-community + rank-bm25 |
| 向量数据库 | Chroma (langchain-community 封装) |
| 嵌入模型 | 千问 DashScope (text-embedding-v2) |
| 重排序模型 | 千问 DashScope (qwen3-rerank) |
| 对话模型 | DeepSeek Chat (OpenAI 兼容接口) |
| 流式输出 | SSE (sse-starlette + 浏览器 EventSource) |
| 文档解析 | python-docx, pypdf |
| 后端包管理 | uv |
| 前端包管理 | pnpm / npm |

---

## 四、目录结构

```
da-zong-project/
├── backend/                        # 后端项目根目录
│   ├── .env                        # 环境变量 (API Key 等)
│   ├── pyproject.toml              # 依赖配置 (uv sync)
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口 + 生命周期
│   │   ├── api/                    # 路由层 (5 个 Router)
│   │   │   ├── contracts.py        #   合同 CRUD + 条款查询
│   │   │   ├── review.py           #   审查任务 + SSE + 人工复核
│   │   │   ├── knowledge.py        #   知识库管理
│   │   │   ├── report.py           #   报告任务 + 下载
│   │   │   └── audit.py            #   审计日志查询
│   │   ├── services/               # 业务服务层 (6 个 Service)
│   │   │   ├── contract_service.py #   合同 CRUD + 条款拆分引擎
│   │   │   ├── review_service.py   #   审查引擎 (核心, ~900 行)
│   │   │   ├── knowledge_service.py#   知识库管理
│   │   │   ├── report_service.py   #   报告异步生成
│   │   │   ├── audit_service.py    #   审计日志
│   │   │   └── sse_service.py      #   SSE 事件发布/订阅
│   │   ├── rag/                    # RAG 检索引擎 (4 个模块)
│   │   │   ├── engine.py           #   管线协调器 (统一入口)
│   │   │   ├── retrievers.py       #   双路检索器 (BM25 + Chroma)
│   │   │   ├── fusion.py           #   RRF 融合算法
│   │   │   └── reranker.py         #   DashScope 重排序
│   │   ├── schemas/                # Pydantic 数据模型 (7 个文件)
│   │   │   ├── contract.py         #   合同枚举与模型
│   │   │   ├── clause.py           #   条款枚举与模型
│   │   │   ├── review.py           #   审查枚举与模型
│   │   │   ├── checklist.py        #   清单枚举与模型
│   │   │   ├── knowledge.py        #   知识库枚举与模型
│   │   │   ├── report.py           #   报告枚举与模型
│   │   │   └── audit.py            #   审计枚举与模型
│   │   ├── core/config.py          # pydantic-settings 配置管理
│   │   └── mock/
│   │       ├── data.py             # AsyncMockDataStore (内存+JSON)
│   │       └── seed.py             # 种子数据填充
│   ├── mock/                       # JSON 数据文件
│   ├── chroma/                     # Chroma 向量持久化
│   ├── reports/                    # 导出报告文件
│   ├── sample_contracts/           # 7 份示例合同
│   ├── knowledge_imports/          # 知识库源文件 + 扩充脚本
│   └── tests/                      # 测试
├── frontend/
│   └── src/
│       ├── main.js                 # Vue 应用入口
│       ├── App.vue                 # 根组件
│       ├── style.css               # Tailwind 全局样式
│       ├── router/index.js         # 路由配置 (7 条路由)
│       ├── utils/
│       │   ├── api.js              # fetch 统一封装 (26 个 API 方法)
│       │   └── sse.js              # EventSource SSE 客户端
│       ├── stores/                 # Pinia 状态管理 (7 个 Store)
│       │   ├── user.js             #   用户角色 + 权限
│       │   ├── contracts.js        #   合同列表/详情
│       │   ├── review.js           #   审查结果 + 进度 + SSE
│       │   ├── checklist.js        #   角色审查清单
│       │   ├── knowledge.js        #   知识文档
│       │   ├── reports.js          #   报告任务
│       │   └── audit.js            #   审计日志
│       ├── components/             # 可复用组件 (20 个)
│       └── views/                  # 页面组件 (11 个)
└── docs/
    ├── WEEKLY_PROGRESS.md
    └── superpowers/specs/          # 设计文档
```

---

## 五、后端逐模块详拆

### 5.1 入口：`app/main.py`

FastAPI 应用组装 + 生命周期管理。

**启动时 (`startup`)：**
1. `store.load_all()` — 把所有 JSON 一次性加载到内存
2. `seed_demo_data()` — 首次启动填充种子数据（演示用户、示例合同、知识文档）
3. `rag_engine.initialize()` — 初始化千问嵌入模型 + Chroma + 重建 BM25 索引
4. `recover_orphaned_tasks()` — 把服务器上次崩溃遗留的"审查中"任务标记为失败

**关闭时 (`shutdown`)：** `store.flush_all()` 所有脏数据刷回磁盘。

注册 5 个路由模块 + CORS 中间件（允许前端跨域）。

---

### 5.2 配置：`app/core/config.py`

用 `pydantic-settings` 从 `backend/.env` 读取环境变量，提供全局 `settings` 单例。

| 配置项 | 作用 |
|---|---|
| `qwen_api_key` / `qwen_embedding_model` | 千问 DashScope，文本 → 向量嵌入 |
| `qwen_rank_model` | 千问重排序模型 (`qwen3-rerank`) |
| `api_key` / `base_url` / `model` | DeepSeek Chat（OpenAI 兼容接口） |
| `chroma_persist_dir` | Chroma 向量文件存放路径 |
| `mock_data_dir` | Mock JSON 数据目录 |
| `sse_heartbeat_seconds` | SSE 心跳间隔 (15s) |

---

### 5.3 数据持久化：`app/mock/data.py`

MVP 阶段替代数据库，提供 `AsyncMockDataStore` 全局单例 `store`。

**核心设计：**

| 操作 | 机制 |
|---|---|
| 启动 | 一次性读全部 JSON → 内存 dict |
| 读 | 直接读内存，O(1)，无锁 |
| 写 | `asyncio.Lock` 加锁 → 改内存 → 标记 dirty → 后台 `asyncio.to_thread` 异步刷 JSON |
| 关停 | 强制刷新所有 dirty 表到磁盘 |

**存储的表：** `contracts`、`clauses`、`review_tasks`、`review_results`、`checklists`、`audit_logs`、`report_tasks`、`knowledge_documents`、`users`

**重要原则：** 审计日志 (`audit_logs`) "只追加，不修改不删除"。

---

### 5.4 RAG 检索引擎：`app/rag/`（4 个模块，~500 行）

> 这是系统的"大脑"——从知识库中检索与当前条款最相关的法律依据，注入 LLM 审查 Prompt。

#### 5.4.1 `engine.py` — 管线协调器

全局单例 `rag_engine`，对外暴露三个核心方法：

| 方法 | 功能 |
|---|---|
| `initialize()` | 启动时创建 DashScope 嵌入模型 + 连接 Chroma + 从 Chroma 数据重建 BM25 索引 |
| `retrieve(query, top_k=3)` | **四步检索管道**：BM25(10条) + Chroma(10条) → RRF 融合 → qwen3-rerank 重排序取 top 3 |
| `index_document(doc_id, title, source_type, chunks)` | RecursiveCharacterTextSplitter 切分 → 千问向量化 → Chroma 写入 → BM25 索引更新 |
| `delete_document(doc_id)` | Chroma 级联删除 + BM25 同步删除 |

#### 5.4.2 `retrievers.py` — 双路检索器

- **`ChromaRetriever`**：封装 LangChain `Chroma` 向量库，L2 距离用 `1/(1+distance)` 转为 0-1 相似度
- **`BM25Retriever`**：直接用 `rank_bm25.BM25Okapi` 计算真实 BM25 分数。中文按字符 + 连续字母数字混合分词，无需 sklearn 依赖

#### 5.4.3 `fusion.py` — RRF 融合

`RetrievalHit` 数据类 + `rrf_fusion()` 纯函数：

```
score = Σ 1/(k + rank)   (k=60, rank 从 1 开始)
```

按 `chunk_id` 去重取并集，两路分数相加。单边为空时直接返回另一边。

#### 5.4.4 `reranker.py` — DashScope 重排序

调用 DashScope `TextReRank` API，用 `qwen3-rerank` 对融合候选集做语义精排。失败时优雅降级回退原排序结果。

---

### 5.5 业务服务层：`app/services/`（6 个模块）

#### 5.5.1 `review_service.py` — 审查引擎（核心，~900 行）

**职责：** 把一份合同的所有条款并发送给 AI 审查，实时推送进度。

**关键函数：**

- **`create_review_task(contract_id)`** — 创建审查任务。先检查是否有活跃任务，有则返回 None（防重复），没有则创建新任务 + 异步启动 `run_review_task`

- **`run_review_task(task_id)`** — 主审查流程：
  1. 取合同全部条款，状态 → "审查中"
  2. `asyncio.gather` 并发处理所有条款，`Semaphore(5)` 控制最多 5 条同时调 LLM
  3. 每条条款：RAG 检索 → LLM 审查 → 取最高风险为结论 → 持久化 → SSE 推送
  4. 全部完成后：生成多角色审查清单 → 审计埋点 → 标记完成

- **`_llm_review(clause_text, clause_type, evidence)`** — 用 DeepSeek Chat + RAG 证据生成结构化审查 JSON。Prompt 模板包含条款原文 + RAG 证据 + 输出格式约束。30s 超时，失败重试 1 次，仍失败回退关键词匹配

- **`_match_risks(clause_text)`** — 关键词模式匹配（7 条 `RISK_PATTERNS`），LLM 不可用时的第一层兜底

- **`_classify_default_risk(clause_type)`** — 根据条款类型给保守默认判定（如"价格结算"→中风险），最终兜底

- **`_retrieve_evidence(clause_text, clause_type)`** — 调 `rag_engine.retrieve()`，用 `asyncio.to_thread` 在线程池执行避免阻塞事件循环

**三层容错设计：** LLM 审查 → 关键词规则 → 默认判定，任何一层失败都不影响其他条款继续审查。

**SSE 事件推送：** `clause_started` → `clause_completed` → `progress_update` → `task_completed`/`task_failed`

**并发与性能：**
- 41 条条款串行审查 ~120s → 并发审查 ~25s（5x 提升）
- LLM 单例化避免重复创建 `init_chat_model`（每条条款节省 ~0.5s）

#### 5.5.2 `contract_service.py` — 合同 CRUD + 条款拆分引擎

- **`create_contract(data)`** — 创建合同，状态初始"待解析"
- **`set_contract_text(contract_id, text)`** — 触发条款拆分流水线：
  1. 保存原文，状态 → "待解析"
  2. `_split_clauses()`：正则按"第X条/第X款/第X节"分段
  3. `_classify_clause()`：关键词评分匹配条款类型（15 种：价格条款、交付条款、质量条款、违约责任、争议解决等）
  4. 持久化到 `clauses` 表，状态 → "已解析"
- **`delete_contract(contract_id)`** — 级联删除：合同 + 条款 + 审查任务/结果 + 清单 + 报告任务/文件
- **`list_contracts()`** — 合同列表，每项附带风险统计（高/中/低风险数量）
- **`update_clause_type(clause_id, new_type)`** — 人工修正条款分类
- **`upload_and_parse_file(contract_id, file_content, filename)`** — 文件上传解析（.txt 直接读 / .docx python-docx 提取 / .pdf pypdf 提取）

#### 5.5.3 `sse_service.py` — SSE 实时推送

`SSEManager` 全局单例 `sse_manager`，基于 `asyncio.Queue` 的发布/订阅模型：

| 方法 | 作用 |
|---|---|
| `create_queue(task_id)` | 审查开始时创建专属消息队列 |
| `publish(task_id, event, data)` | 推送 JSON 序列化的 SSE 事件 |
| `subscribe(task_id)` | 前端 EventSource 连接时的异步消费生成器，30s 无消息发 heartbeat |
| `remove_queue(task_id)` | 任务结束或前端断开后清理队列 |

#### 5.5.4 `knowledge_service.py` — 知识库管理

- `create_document` / `upload_file` — 创建知识文档 + 上传文件
- `index_document(doc_id)` — 调 `rag_engine.index_document()` 完成切分→向量化→入库
- `delete_document(doc_id)` — 调 `rag_engine.delete_document()` 级联清理 Chroma + BM25
- `get_document_content(doc_id)` — 查询文档正文
- `list_documents()` — 知识文档列表（带 has_file 计算字段）

#### 5.5.5 `report_service.py` — 报告异步生成

`ReportService`：
- `create_report_task(contract_id, format, generated_by)` — 创建报告任务（状态=处理中），后台 `asyncio.create_task` 异步执行：
  - **Markdown (~2 页)：** 合同概况 → 风险统计 → 高风险条款列表 → 角色清单摘要 → 证据来源
  - **Word/docx (含封面分页)：** 封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色审查清单 + 人工复核记录 + 证据来源清单
- `get_report_task(id)` / `get_file_path(id)` — 状态查询 + 文件路径
- `get_all_reports()` — 全局聚合（仪表盘用）

#### 5.5.6 `audit_service.py` — 审计日志

`AuditService` 全局单例 `audit_service`。关键操作调用 `log_event()` 追加一条记录。8 种事件类型：

| 事件 | 触发位置 |
|---|---|
| `TASK_CREATED` | `create_review_task` |
| `TASK_COMPLETED` | `run_review_task` 正常结束 |
| `TASK_FAILED` | `run_review_task` 异常结束 |
| `REVIEW_RESULT_UPDATED` | PATCH 人工复核 |
| `CHECKLIST_ITEM_UPDATED` | PATCH 清单项 |
| `REPORT_GENERATED` | 报告任务完成 |
| `CONTRACT_DELETED` | 合同级联删除 |
| `KNOWLEDGE_DOCUMENT_DELETED` | 知识文档删除 |

支持按 `contract_id` / `event_type` / `actor_id` 筛选 + 分页。

---

### 5.6 API 路由层：`app/api/`（5 个 Router）

每个 Router 都是薄层 — 只做参数校验 + 调 service + 返回响应，不写业务逻辑。

| 路由文件 | 前缀 | 主要端点 |
|---|---|---|
| `contracts.py` | `/api/contracts` | POST 创建 / GET 列表 / GET 详情 / POST 文本 / POST 文件上传 / GET 条款列表 / PATCH 条款类型 / DELETE 级联删除 |
| `review.py` | `/api/review-tasks` | POST 创建审查 / POST ensure 幂等 / GET SSE 订阅 / PATCH 复核结果 / PATCH 清单项 |
| `knowledge.py` | `/api/knowledge` | POST 创建文档 / GET 列表 / POST 上传 / POST 索引 / GET 内容 / DELETE 级联删除 |
| `report.py` | `/api/reports` | POST 创建报告 / GET 状态 / GET 下载 / GET 合同报告 / GET 全局聚合 |
| `audit.py` | `/api/audit-logs` | GET 审计日志（支持筛选 + 分页） |

---

### 5.7 数据模型：`app/schemas/`（7 个 Pydantic 文件）

| 文件 | 核心枚举与模型 |
|---|---|
| `contract.py` | `ContractStatus`（待解析→已解析→审查中→审查完成→审查失败），`CommodityType`（6 品类：煤炭/钢材/有色金属/铁矿/化工品/农产品） |
| `clause.py` | `ClauseType`（15 种条款类型：定义与解释、价格条款、交付条款、质量条款、违约责任、争议解决等） |
| `review.py` | `RiskLevel`（高/中/低/无明显风险），`ReviewTaskStatus`（待处理/审查中/已完成/失败），`EvidenceSource`（证据来源结构） |
| `checklist.py` | `Role`（法务/采购/财务），`ChecklistStatus`（待确认/已确认/已驳回） |
| `knowledge.py` | `KnowledgeSourceType`（法规/企业合同知识库/行业案例/行业指引/标准） |
| `report.py` | `ReportFormat`（md/docx），`ReportStatus`（处理中/已完成/失败） |
| `audit.py` | `AuditEventType`（8 种审计事件类型），`AuditLog` |

---

## 六、前端逐模块详拆

### 6.1 路由表：`router/index.js`（7 条路由）

| 路由 | 页面组件 | 功能 |
|---|---|---|
| `/` | — | 重定向到 `/contracts` |
| `/contracts` | `ContractListPage` | 合同列表（搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标） |
| `/contracts/new` | `ContractNewPage` | 新建合同表单 |
| `/contracts/:id` | `ContractDetailPage` | 合同详情页（内含 4 个 Tab） |
| `/knowledge` | `KnowledgePage` | 知识库管理（搜索筛选 + 创建/详情弹窗 + 索引/删除） |
| `/reports` | `ReportsPage` | 报告仪表盘（4 个统计卡片 + 筛选 + 下载） |
| `/audit-logs` | `AuditLogPage` | 审计日志（筛选 + 表格 + 分页） |

**合同详情页内嵌 4 个 Tab：**

| Tab | 组件 | 功能 |
|---|---|---|
| 条款 | `ClausesTab` | 查看拆分后的条款列表 |
| 审查结果 | `ReviewTab` | 发起审查 + 实时进度 + 逐条结果 + 证据来源 + 内嵌清单 |
| 角色清单 | `ChecklistTab` | 三角色独立清单，行内确认/备注 |
| 报告 | `ReportsTab` | 生成报告 + 下载 |

### 6.2 状态管理：`stores/`（7 个 Pinia Store）

| Store | 管理的数据 | 关键方法 |
|---|---|---|
| `user.js` | 当前用户角色（管理员/法务/采购/财务），角色权限判断 | `hasRole(role)`, `isAdmin` |
| `contracts.js` | 合同列表 + 当前合同详情 | CRUD 操作，筛选搜索 |
| `review.js` | 审查结果列表 + 进度 + SSE 连接管理（最复杂的 Store） | `fetchResults`, `startSSE`, `stopSSE`, `resumeIfRunning`, `onClauseCompleted`, `onStateSync` |
| `checklist.js` | 角色审查清单，清单项确认/备注 | `fetchChecklists`, `updateItem` |
| `knowledge.js` | 知识文档列表，上传/索引/删除 | CRUD + 文件操作 |
| `reports.js` | 报告任务 CRUD，下载 | `createReport`, `fetchReports` |
| `audit.js` | 审计日志查询 + 筛选 + 分页 | `fetchLogs`, 筛选/分页参数 |

### 6.3 网络层：`utils/`

- **`api.js`** — `fetch` 包装器，所有 API 调用的统一入口。自动拼接 `/api` 前缀 + JSON Content-Type + 统一错误处理。涵盖全部 26 个 API 端点对应方法
- **`sse.js`** — `EventSource` 封装。连接 SSE 端点，解析 6 种事件类型（`state_sync`/`task_started`/`clause_started`/`clause_completed`/`progress_update`/`task_completed`/`task_failed`），支持自动重连

### 6.4 组件层：`components/`（20 个 Vue 组件）

按功能分组：

| 分组 | 组件 | 用途 |
|---|---|---|
| 布局 | `AppLayout.vue` | 侧边栏 + 主内容区布局 |
| 布局 | `Sidebar.vue` | 左侧导航菜单 |
| 合同 | `ContractCard.vue` | 合同毛玻璃卡片（品类标签 + 风险徽标 + 删除按钮） |
| 合同 | `ContractInfoBar.vue` | 合同详情页信息栏 |
| 合同 | `SearchBar.vue` | 搜索框 + 品类筛选 + 新建按钮 |
| 审查 | `ClausePanel.vue` | 左侧条款列表面板（点击切换 + 证据数量徽标） |
| 审查 | `ClauseList.vue` | 条款列表渲染 |
| 审查 | `ReviewProgressBar.vue` | 审查进度条 + 实时风险统计 |
| 审查 | `ReviewDetailPanel.vue` | 右侧审查详情面板（风险判定 + 证据来源 + 内嵌清单） |
| 清单 | `RoleTabNav.vue` | 三角色 Tab 导航 |
| 清单 | `ChecklistRow.vue` | 单条清单项行（确认/误报/备注） |
| 知识库 | `KnowledgeDocCard.vue` | 知识文档卡片（hover 操作按钮 + 索引徽标） |
| 知识库 | `CreateDocModal.vue` | 创建知识文档弹窗 |
| 知识库 | `DocDetailModal.vue` | 知识文档详情弹窗 |
| 报告 | `ReportCard.vue` | 报告记录卡片 |
| 审计 | `AuditFilterBar.vue` | 审计日志筛选条件栏 |
| 通用 | `Toast.vue` | 全局 toast 通知 |
| 通用 | `EmptyState.vue` | 空状态占位图 |
| 通用 | `SkeletonCard.vue` | 卡片骨架屏 loading |
| 通用 | `SkeletonTable.vue` | 表格骨架屏 loading |

---

## 七、核心数据流

### 7.1 一次完整审查流程

```
用户上传合同文件(.docx)
        │
        ▼
contract_service.set_contract_text()
  正则拆分 → 关键词分类 → 持久化 clauses (369 条)
        │
        ▼
用户点击"开始审查"
        │
        ▼
review_service.create_review_task()
  创建 task → SSE create_queue → 异步 fire-and-forget
        │
        ▼
review_service.run_review_task()
  ├─ 取全部条款，Semaphore(5) 并发
  ├─ 每条条款：
  │   1. _retrieve_evidence() → RAG 四步检索 (BM25+Chroma→RRF→Rerank)
  │   2. _llm_review() → DeepSeek Chat 审查 → JSON 解析
  │      ├─ 成功 → 结构化风险结果
  │      ├─ 失败 → 重试一次
  │      └─ 仍失败 → _match_risks() 关键词兜底
  │   3. 持久化结果到 review_results
  │   4. SSE 推送 progress_update + clause_completed
  │   5. 无明显风险 → 不附带 RAG 证据 (降噪)
  ├─ 全部完成 → _generate_checklists() 三角色清单
  ├─ 审计埋点 (TASK_COMPLETED)
  └─ SSE 推送 task_completed
        │
        ▼
前端 SSE EventSource 实时接收 (浏览器)
  进度条实时更新 + 条款逐条出现 + 证据来源显示
        │
        ▼
角色用户人工复核 (法务/采购/财务)
  PATCH review-results → 确认/误报 → 联动更新关联清单项
        │
        ▼
管理员导出报告 (md / docx)
  POST 创建报告任务 → 后台异步生成 → 轮询 → 下载
```

### 7.2 SSE 弹性恢复

```
前端页面刷新 / SSE 断开重连
        │
        ▼
POST /ensure 端点 (幂等)
  ├─ 有活跃任务 → 返回 task_id → 重连 SSE → 收到 state_sync 事件
  │   (state_sync 包含当前完成进度 + 已完成结果列表，前端恢复完整状态)
  ├─ 无活跃任务 → 返回 404 → 前端调 fetchResults 加载已有数据
  └─ 孤儿任务 (服务器重启遗留) → lifespan startup 自动标记为失败
```

### 7.3 角色权限控制

| 操作 | 管理员 | 法务/采购/财务 |
|---|---|---|
| 发起审查 | ✅ | 灰掉 + tooltip |
| 查看审查结果 | ✅ 全部 | ✅ 仅自己角色的条款 |
| 确认/误报/备注 | ✅ | ✅ 仅自己角色的条款 |
| 导出报告 | ✅ | 灰掉 + tooltip |
| 知识库创建/删除 | ✅ | 灰掉 + tooltip |
| 知识库查看/下载 | ✅ | ✅ |

---

## 八、数据量一览

| 数据类型 | 数量 |
|---|---|
| 合同 | 6 份（覆盖 6 大宗商品品类） |
| 条款 | 369 条 |
| 知识文档 | 13 份（法规/案例/行业指引/标准/实务手册） |
| Chroma 向量分块 | 68 chunks |
| 示例合同文件 | 7 份（.txt，覆盖 7 品类） |
| 演示用户 | 4 个（管理员/法务/采购/财务） |
| 审计日志 | ~70 条（只追加不删除） |

**7 个大宗商品品类：** 煤炭、钢材、有色金属、铁矿、化工品、农产品

**示例合同覆盖场景：** 宝钢热轧卷板(钢材)、江西铜业铜精矿进口(有色金属)、大唐电力煤炭采购(煤炭)、江西铜业电解铜SHFE点价(有色金属)、宝钢力拓铁矿石Platts指数(铁矿)、恒力石化PTA购销ZCE点价(化工)、中粮嘉吉大豆进口CBOT点价(农产品)

---

## 九、给老师讲解时的记忆要点

### 系统价值
传统律师审一份 40 页大宗商品合同需要 2-3 小时，本系统 AI 辅助后几分钟完成初筛，每条风险都有法律依据（RAG 检索证据），多角色清单覆盖法务/采购/财务三方关注点。

### 技术亮点
- **RAG 检索不是简单的关键词搜索**，而是 BM25 稀疏检索 + Chroma 向量语义检索 → RRF 融合 → AI 重排序，四步精排确保找到最相关的法律依据
- **三层容错设计**：AI 审查 → 关键词规则 → 保守默认判定，任何一层故障都不影响整体审查进度
- **SSE 实时推送 + 弹性恢复**：用户刷新页面或断网重连后能恢复完整审查状态，不丢进度
- **全链路审计**：从合同创建到报告导出，8 种事件类型，只追加不修改，满足合规要求

### 答辩用团队分工

| 角色 | 范围 | 行数 | 占比 |
|---|---|---|---|
| 后端 1 — 智能审查管线 | RAG 双路检索 + RRF 融合 + Rerank + LLM 审查 + SSE 推送 | ~1,941 | 30% |
| 后端 2 — 业务基础设施 | 合同 CRUD + 条款拆分 + 报告导出 + 审计 + 知识库 | ~1,943 | 30% |
| 前端 — 全栈体验 | 11 页面 + 20 组件 + 7 Store + SSE 客户端 | ~2,477 | 40% |

### 技术栈一句话
前端 Vue 3 + Tailwind，后端 FastAPI + LangChain RAG，AI 用 DeepSeek 审合同 + 千问做嵌入和重排序，SSE 实时推送进度，JSON 文件替代数据库。
