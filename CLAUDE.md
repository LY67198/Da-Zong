# CLAUDE.md

本文件为 Claude Code 在本项目的开发提供上下文和约束。

## 项目概述

大宗商品交易合同风险审查系统。对大宗商品交易合同进行段落级拆分、RAG 增强检索、条款风险审查、修改建议生成、多角色审查清单生成、审查报告导出和审计留痕。

## 技术栈

| 模块 | 技术 |
|---|---|
| 前端 | Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 |
| 后端 | Python 3.13 + FastAPI |
| RAG 编排 | LangChain + LangChain-community + rank-bm25 |
| 向量数据库 | Chroma |
| 嵌入模型 | 千问 DashScope (text-embedding-v2) |
| 重排序模型 | 千问 DashScope (qwen3-rerank) |
| 对话模型 | DeepSeek（OpenAI 兼容接口） |
| 流式输出 | SSE（sse-starlette + EventSource） |
| 文档解析 | python-docx, pypdf |
| 前端包管理 | npm（pnpm 不可用时回退 npm） |
| 后端包管理 | uv |

## 目录结构

```
da-zong-project/          # 仓库根目录
  .venv/                  # 根虚拟环境（仅 fastapi，IDE 勿选）
  frontend/
    ...
  backend/                # 后端项目目录（所有开发在这进行）
    .venv/                # 后端虚拟环境（完整依赖，IDE 选这个）
    pyproject.toml        # 后端依赖配置（uv sync 在这执行）
    app/
      api/          # FastAPI 路由
      core/         # 配置 (pydantic-settings)
      mock/         # Mock 数据存储和种子数据
      rag/          # RAG 引擎 (LangChain + Chroma)
      schemas/      # Pydantic 模型
      services/     # 业务逻辑层
    mock/           # Mock JSON 数据文件
    chroma/         # Chroma 持久化目录
    reports/        # 导出的审查报告文件
    sample_contracts/  # 可上传的示例合同文件（7 份，覆盖 7 品类）
    knowledge_imports/  # 知识库扩充文档和脚本
    tests/
    .env

docs/
  DEVELOPMENT_DOCUMENT.md
  WEEKLY_PROGRESS.md
  superpowers/    # 设计文档与实现计划
```

## 核心约束

1. MVP 阶段不接入业务数据库，所有业务数据使用 mock JSON 文件
2. Chroma 只用于 RAG 知识库向量检索，不承担业务数据存储
3. 审查任务必须支持 SSE 流式输出
4. RAG 必须使用 LangChain 组织 DocumentLoader、TextSplitter、Embedding、VectorStore、Retriever、Prompt 和 OutputParser
5. 风险审查结果必须包含：风险等级、问题说明、修改建议、证据来源或人工复核标记
6. 法务、采购、财务三类角色清单必须和条款审查结果关联
7. 不要引入 PostgreSQL、pgvector 或其他业务数据库
8. 修 Bug 改功能优先在原有代码基础上优化，精简改动，实在不行再加新代码

## 环境变量 (backend/.env)

```
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=8000

# 千问嵌入模型（DashScope）
QWEN_API_KEY=<千问 API Key>
QWEN_EMBEDDING_MODEL=<千问嵌入模型名称>
QWEN_RANK_MODEL=qwen3-rerank

# Chat 对话模型（DeepSeek / OpenAI 兼容接口）
API_KEY=<Chat API Key>
BASE_URL=<Chat Base URL>
MODEL=<Chat Model Name>

CHROMA_PERSIST_DIR=chroma
MOCK_DATA_DIR=mock
SSE_HEARTBEAT_SECONDS=15
```

## 常用命令

> **IDE 设置:** 本项目有两个 `.venv`（根目录和 `backend/`），所有依赖装在 `backend/.venv`。
> VS Code: `Ctrl+Shift+P` → `Python: Select Interpreter` → 选择 `backend\.venv\Scripts\python.exe`

### 后端

```bash
cd backend
uv sync --dev                          # 安装依赖
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000  # 启动
pytest                                 # 运行测试
```

### 前端

```bash
cd frontend
pnpm install                           # 安装依赖
pnpm dev --host 127.0.0.1 --port 5173 # 启动
```

## API 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/contracts` | 创建合同 |
| GET | `/api/contracts` | 合同列表 |
| POST | `/api/contracts/{id}/text` | 粘贴合同文本 |
| POST | `/api/contracts/{id}/upload` | 上传合同文件 |
| GET | `/api/contracts/{id}/clauses` | 查询条款列表 |
| POST | `/api/contracts/{id}/review-tasks` | 创建审查任务 |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 |
| GET | `/api/contracts/{id}/checklists` | 查询角色清单 |
| POST | `/api/knowledge/documents` | 创建知识文档 |
| GET | `/api/knowledge/documents` | 知识文档列表 |
| POST | `/api/knowledge/documents/{id}/upload` | 上传知识文件 |
| POST | `/api/knowledge/documents/{id}/index` | 索引知识文档 |
| DELETE | `/api/knowledge/documents/{id}` | 删除知识文档（级联 Chroma 清理） |
| GET | `/api/knowledge/documents/{id}/content` | 查询文档正文 |
| PATCH | `/api/review-results/{id}` | 人工复核结果（含 reviewer_id + 角色校验） |
| PATCH | `/api/checklists/{item_id}` | 更新清单项状态（含 reviewer_id + 角色校验 + note） |
| GET | `/api/audit-logs` | 查询审计日志（支持 contract_id / event_type / actor_id 筛选 + 分页） |
| POST | `/api/contracts/{id}/reports` | 创建报告异步生成任务（md / docx） |
| GET | `/api/reports/{id}` | 查询报告任务状态 |
| GET | `/api/reports/{id}/download` | 下载报告文件 |
| GET | `/api/contracts/{id}/reports` | 该合同的所有报告记录 |
| DELETE | `/api/contracts/{id}` | 级联删除合同 |
| GET | `/api/reports` | 全局报告聚合（仪表盘） |

## 三周开发计划

- **Week 1** (06/22): 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环、异步存储重写、审查并发优化 ✅ 已完成
- **Week 2** (06/22): RAG 知识库 + LLM 审查引擎升级、知识库 UX 改造、知识文档删除 + 向量清理 ✅ 已完成
- **Week 3** (06/22-06/23): 报告导出、人工复核、审计留痕、前端全栈开发、报告仪表盘 + 合同删除、审查-清单融合 ✅ 已完成
- **06/24**: 知识库与合同数据扩充、enum schema 修复、chunk_count 修正、Chroma 数据同步 ✅ 已完成
- **后续**: 生产部署准备、性能优化、大规模 KB 评测、安全加固

## 当前状态

### 后端 Week 1（✅ 已完成）
- 功能完整可用，运行在 `http://127.0.0.1:8000`
- API 文档: `http://127.0.0.1:8000/docs`
- 合同 CRUD、条款拆分（正则 + 关键词评分）、风险审查（规则模式库 + SSE 流式）
- 全部 13 个 Python 文件已添加中文注释和完整类型注解（2026-06-22）:
  - `main.py`, `core/config.py`
  - `api/contracts.py`, `api/review.py`
  - `schemas/contract.py`, `schemas/clause.py`, `schemas/review.py`, `schemas/checklist.py`
  - `services/contract_service.py`, `services/review_service.py`, `services/sse_service.py`
  - `mock/data.py`, `mock/seed.py`

#### 异步存储重写（2026-06-22）
- **`mock/data.py`**: MockDataStore 重写为 AsyncMockDataStore
  - 内存缓存 + `asyncio.Lock` + `asyncio.to_thread` 异步刷盘
  - 所有后端方法改为 async/await
  - 审查 41 条款从 230s 降至 51s（4.5x 提升）
- 全局 seed/lifespan 改为异步，合约/审查/知识库/审计/报告 5 个 service 全部异步化

#### 审查并发化 & SSE 修复（2026-06-22）
- `run_review_task()`: `asyncio.gather` + `Semaphore(5)` 并发，41 条款从 120s 降到 ~25s
- LLM model 单例化 + 30s 超时
- SSE progress_update 事件：前端 handler 对齐后端数据格式，新增 statusMessage 实时反馈
- 修复进度条超 100%（重复计数已完成条款）
- 修复 Checklist 空列渲染（字段名不匹配）

### 后端 Week 2（✅ 已完成 — 2026-06-22）
- **RAG 引擎** (`rag/engine.py`): `DashScopeEmbeddings`（千问）+ `Chroma` 向量库 + `RecursiveCharacterTextSplitter`
  - `retrieve()` 使用 `similarity_search_with_score` 返回真实相似度
  - `index_document()` 完成切分 → 向量化 → 入库全流程
  - `delete_document()`: Chroma 向量清理（按 doc_id 级联删除）
- **审查引擎** (`services/review_service.py`): `init_chat_model`（DeepSeek）+ RAG 证据注入
  - `_llm_review()`: DeepSeek Chat + PromptTemplate + StrOutputParser → 结构化 JSON（异步 `ainvoke`）
  - `_retrieve_evidence()`: 从 Chroma 检索相关知识片段
  - `_build_evidence()`: 真实向量检索结果替换 mock 随机数据
  - `run_review_task()`: 并发审查 — `asyncio.gather` + `Semaphore(5)` 控制同时最多 5 条 LLM 调用
  - LLM/JSON 解析失败自动重试 1 次 → 回退 Week 1 关键词规则
- **知识库服务** (`services/knowledge_service.py`): 接入真实 RAG 索引管线
  - `delete_document()`: 级联删除 Chroma 向量 + 审计埋点
  - `get_document_content()`: 文档正文查询（`GET /api/knowledge/documents/{id}/content`）
- **配置** (`core/config.py`): Chat 模型字段 `api_key`/`base_url`/`model`
- 新增依赖: `dashscope`, `langchain-openai`

#### 知识库 UX 改造（2026-06-23）
- 知识库页面全面重构：搜索筛选栏 + 创建弹窗（CreateDocModal）+ 详情弹窗 + 可点击卡片
- 知识文档卡片支持索引/删除操作，索引中隐藏删除按钮防竞态
- 响应式索引状态徽标（`computed` 替代缓存值）
- 文件上传/索引后自动更新本地 store，新增 `has_file` 计算字段
- 上传和创建弹窗增加错误处理
- **涉及文件**: `KnowledgePage.vue`, `KnowledgeDocCard.vue`, `CreateDocModal.vue`, `stores/knowledge.js`, `utils/api.js`, `knowledge_service.py`, `api/knowledge.py`, `schemas/knowledge.py`

#### 知识文档删除（2026-06-23）
- `DELETE /api/knowledge/documents/{id}` — 级联删除知识文档
- 新增 `KNOWLEDGE_DOCUMENT_DELETED` 审计事件类型（7 → 8 种）
- 前端：卡片 hover 删除按钮 + Teleport 确认弹窗
- **涉及文件**: `rag/engine.py`, `services/knowledge_service.py`, `api/knowledge.py`, `stores/knowledge.js`, `utils/api.js`, `KnowledgeDocCard.vue`, `schemas/audit.py`

### 后端 Week 3（✅ 已完成 — 2026-06-22）

#### 审计留痕服务
- **`schemas/audit.py`**: `AuditEventType` 枚举（7 种事件）+ `AuditLog` 模型
- **`services/audit_service.py`**: 追加写入 + 多条件筛选 + 分页查询
- **`api/audit.py`**: `GET /api/audit-logs` 端点
- 埋点覆盖: 审查任务创建/完成/失败 + 复核结果/清单更新 + 报告生成 + 合同删除
- 存储: `mock/audit_logs.json`（只追加，不修改不删除）

#### 人工复核增强
- **`schemas/review.py` / `schemas/checklist.py`**: 新增 `reviewer_id` 字段
- **`services/review_service.py`**: 新增 `_check_role_permission()` 角色校验
  - USER-001(法务) / USER-002(采购) / USER-003(财务) / USER-004(管理员)
  - 校验失败返回 403
- **`api/review.py`**: PATCH 端点接入角色校验 + 审计埋点 + checklist note 修复

#### 报告导出服务
- **`schemas/report.py`**: `ReportFormat`(md/docx) + `ReportStatus`(处理中/已完成/失败) + `ReportTaskResponse`
- **`services/report_service.py`**: 异步报告生成（`asyncio.create_task` fire-and-forget）
  - Markdown 简洁版: 合同概况 → 风险统计 → 高风险条款 → 角色清单摘要 → 证据来源
  - Word 完整版: 封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色审查清单 + 人工复核记录 + 证据来源清单（含分页）
- **`api/report.py`**: POST 创建任务 / GET 查询状态 / GET 下载文件 / GET 合同报告列表 / GET 全局聚合
- 存储: `backend/reports/` 目录

#### 新增/修改文件
```
新增:
  backend/app/schemas/audit.py
  backend/app/schemas/report.py
  backend/app/services/audit_service.py
  backend/app/services/report_service.py
  backend/app/api/audit.py
  backend/app/api/report.py
修改:
  backend/app/main.py              — 注册 audit / report 路由
  backend/app/schemas/review.py    — 新增 reviewer_id
  backend/app/schemas/checklist.py — 新增 reviewer_id
  backend/app/api/review.py        — 角色校验 + 审计埋点 + note 修复
  backend/app/services/review_service.py — 审计埋点 + 角色校验方法
```

#### 报告仪表盘 & 合同删除（✅ 已完成 — 2026-06-22）

- **报告仪表盘** (`views/ReportsPage.vue`): 全局报告统计 + 筛选 + 列表
  - 4 个统计卡片（总报告 / 已完成 / 处理中 / 失败），按状态和合同筛选
  - 新增 `GET /api/reports` 聚合端点（`report_service.get_all_reports()`）
- **合同删除** (`DELETE /api/contracts/{id}`): 级联删除合同及所有关联数据
  - 删除范围：合同 + 条款 + 审查任务/结果 + 清单 + 报告任务/文件
  - 审计日志保留 + 记录 `contract_deleted` 事件
  - 前端：卡片 hover 删除按钮 + Teleport 确认弹窗
- 涉及 10 个文件（6 后端 + 4 前端）

#### 审查-清单融合（✅ 已完成 — 2026-06-23）

- **人工复核 → 清单联动**: 审查确认后自动更新关联清单项状态
  - `_auto_confirm_checklist()`: 角色内容过滤，法务/采购/财务各自只看到需确认的清单项
- **单角色清单分配修复**: 消除跨角色清单项重叠，LLM 生成时强制单角色归属
- **审查 Tab 内融合清单** (`ReviewDetailPanel.vue`):
  - 审查详情面板底部内嵌关联清单项
  - 可切换角色 Tab 查看，支持行内确认/备注
  - 审查按钮改为所有风险等级可见，确认后锁定防止重复操作
  - 新增 `deep: true` watch 修复审查确认后面板数据同步
- 涉及 9 个 commit: `723f017` → `2b6c779`

#### RAG 证据 SSE 实时展示（✅ 已完成 — 2026-06-23）

- **`clause_completed` SSE 事件新增 `compliance_basis` 字段**: RAG 检索证据随审查结果实时推送
  - 后端 `review_service.py:751`: SSE 事件负载加 `"compliance_basis": [e.model_dump(mode="json") for e in evidence]`
  - 前端 `stores/review.js:43`: `onClauseCompleted` 从 SSE 数据读取 `compliance_basis`，不再写死空数组
  - 前端 `ClausePanel.vue:44-51`: 条款列表项新增证据数量徽标（"N条依据"），点击在 ReviewDetailPanel 查看详情
- 涉及 3 个 commit: `b7e2728` → `9c43088`
- 设计文档: `docs/superpowers/specs/2026-06-23-rag-evidence-sse-design.md`
- 实现计划: `docs/superpowers/plans/2026-06-23-rag-evidence-sse.md`

#### SSE 弹性恢复 + RAG 证据修复 + 重复任务防护（✅ 已完成 — 2026-06-23）

三个关联 Bug 修复，涉及 7 个文件：

**Bug 1 — 审查任务卡在"审查中"状态：**
- **根因**: `asyncio.create_task` fire-and-forget 在服务器重启后丢失 + SSE 重连后前端状态丢失
- **修复**:
  - `api/review.py`: SSE 订阅时先推送 `state_sync` 事件（含当前进度 + 已完成结果），前端重连后恢复完整状态
  - `api/review.py`: 新增 `POST /api/contracts/{id}/review-tasks/ensure` 幂等端点，页面刷新时复用现有任务
  - `main.py`: lifespan startup 调用 `recover_orphaned_tasks()` 将遗留的"审查中"任务标记为失败
  - `services/review_service.py`: 新增 `find_active_tasks()` 和 `recover_orphaned_tasks()` 方法
  - `utils/sse.js`: 新增 `state_sync` 事件监听
  - `stores/review.js`: `onStateSync` 从服务端恢复进度和结果列表，含去重逻辑；SSE 断线不再设 `isRunning=false`

**Bug 2 — RAG 证据来源不显示：**
- **根因**: `rag/engine.py:retrieve()` 按 `clause_type` 过滤 Chroma 元数据，但知识文档索引时不含该字段 → 0 结果
- **修复**:
  - `rag/engine.py`: 移除无效的 `clause_type` 过滤，统一使用无过滤语义检索
  - `services/review_service.py`: RAG 检索异常时记录 `logging.getLogger("review").warning()` 而非静默吞掉
- **二次修复 (2026-06-23)**: 证据仍为空（169 条结果全 0）。根因：`_retrieve_evidence` 与 `_llm_review` 共用一个 try/except，LLM 异常时 `rag_results = []` 清空了证据
  - `review_service.py:221-234`: `_retrieve_evidence` 改为 async + `asyncio.to_thread` 执行同步 Chroma 检索，不阻塞事件循环
  - `review_service.py:721-742`: RAG 检索和 LLM 审查异常处理分离，各自独立 try/except，互不株连

**Bug 3 — 同一合同重复创建审查任务导致计数器错乱：**
- **根因**: `create_review_task` 不检查是否有已运行任务，多个并发任务操作同一批条款
- **修复**:
  - `services/review_service.py`: `create_review_task` 创建前检查活跃任务，有则返回 None
  - `api/review.py`: 原端点返回 409（冲突），新增 `/ensure` 端点复用现有任务
  - `stores/review.js`: 处理 409 状态码 + 回退到 ensure 端点

### 前端（✅ 已完成 — 2026-06-23）

**50+ 个源文件，构建零错误 (Vite 6.4, 1583+ modules)**

- 设计文档: `docs/superpowers/specs/2026-06-22-frontend-design.md`
- 实现计划: `docs/superpowers/plans/2026-06-22-frontend.md`

#### 技术实现
- **框架:** Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4
- **图标:** @phosphor-icons/vue
- **包管理:** npm（pnpm 权限不足时回退）

#### 文件结构
```
frontend/src/
  App.vue, main.js, style.css
  router/index.js
  stores/    — user, contracts, review, checklist, knowledge, reports, audit (7)
  utils/     — api.js (fetch wrapper), sse.js (EventSource helper)
  components/ — 20+ 组件: AppLayout, Sidebar, Toast, EmptyState, SkeletonCard/Table,
                SearchBar, ContractCard, ContractInfoBar, ClauseList, ClausePanel,
                ReviewProgressBar, ReviewDetailPanel, RoleTabNav, ChecklistRow,
                CreateDocModal, KnowledgeDocCard, ReportCard, AuditFilterBar
  views/     — 11 页面: ContractListPage, ContractNewPage, ContractDetailPage,
                ClausesTab, ReviewTab, ChecklistTab, ReportsTab,
                KnowledgePage, ReportsPage, AuditLogPage, NotFoundPage
```

#### 页面覆盖
| 路由 | 页面 | 功能 |
|---|---|---|
| `/contracts` | 合同列表 | 搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标 + 删除 |
| `/contracts/new` | 新建合同 | 表单 (标题/品类/类型/相对方) + 验证 |
| `/contracts/:id` | 合同详情 | Tab: 条款/审查结果（含清单）/角色清单/报告 |
| `/knowledge` | 知识库 | 搜索筛选 + 创建弹窗 + 详情弹窗 + 删除 + 索引 |
| `/reports` | 报告仪表盘 | 统计卡片 + 筛选 + 报告列表 + 下载 |
| `/audit-logs` | 审计日志 | 筛选 + 表格 + 分页 |

#### 下次启动步骤
```bash
cd frontend
npm install
npm run dev
```
前端运行在 `http://127.0.0.1:5173`（端口被占用时自动递增到 5174），后端需运行在 `http://127.0.0.1:8000`。

### Mock 数据（2026-06-24 已清理孤儿数据）

```
backend/
  mock/
    contracts.json          — 6 份合同（覆盖 6 品类，状态"已解析"）
    clauses.json            — 369 条条款
    review_tasks.json       — 含审查任务记录（运行时生成，清空后重新审查即重新生成）
    review_results.json     — 含审查结果记录（运行时生成，清空后重新审查即重新生成）
    checklists.json         — 空（重新发起审查即生成）
    audit_logs.json         — 68 条审计记录（只追加，不修改不删除）
    report_tasks.json       — 空
    users.json              — 4 个演示用户（法务/采购/财务/管理员）
    knowledge_documents.json — 13 份知识文档（通过 expand_kb.py 一键同步）
  chroma/
    chroma.sqlite3          — 68 chunks（Qwen embedding → Chroma，13 份文档）
  reports/                  — 运行时生成报告目录
  sample_contracts/         — 7 份示例合同，覆盖 7 品类：
    钢材销售合同_宝钢热轧卷板.txt       — 钢材
    铜精矿进口采购合同_江西铜业.txt     — 有色金属（铜精矿）
    煤炭采购合同_大唐电力.txt           — 煤炭
    电解铜现货买卖合同_江西铜业.txt     — 有色金属（电解铜，SHFE点价）
    铁矿石采购合同_宝钢力拓.txt         — 铁矿（Platts指数+品位扣款+CFR）
    PTA购销合同_恒力石化_桐昆集团.txt   — 化工（ZCE点价+保质期约束）
    大豆进口采购合同_中粮_嘉吉.txt     — 农产品（CBOT点价+FOSFA仲裁）
  knowledge_imports/        — 知识库文档源文件和扩充脚本
    大宗商品贸易合同审查实务手册.txt
    民法典合同编核心审查条文.txt
    大宗商品合同纠纷典型案例与裁判要旨.txt
    国资委十不准贸易合规解读与实操指南.txt        — 国资发财评规〔2023〕74号
    国内贸易交易指引2026核心要点.txt              — 商务部+17家协会联合发布
    大宗商品贸易仓单管理与货权风险防控实务.txt    — 民法典+GB/T 30332+真实案例
    大宗商品合同风险全生命周期管理规范.txt        — T/GXDSL 233-2025
    expand_kb.py             — 一键索引全部文档并同步到 knowledge_documents.json
```

### 仓库信息
- 远程仓库: `https://gitee.com/lingering-yesterday/da-zong-project.git`
- 当前分支: `dev`
- 最新提交: `27f7d9f` — feat: add re-review button for failed review contracts（2026-06-24）
- dev 已合并到 main，main 含全部功能
- 所有后端方法已改为 async/await，MockDataStore 重写为 AsyncMockDataStore（内存缓存 + asyncio.Lock + 异步刷盘）
- `.gitignore` 已排除 `.env`、`chroma/`、`.venv/`，克隆后按下方步骤即可运行

### 他人拉取后启动步骤

```bash
git clone https://gitee.com/lingering-yesterday/da-zong-project.git
cd da-zong-project && git checkout dev
cd backend
cp .env.example .env                        # 编辑 .env 填写千问和 DeepSeek API Key
uv sync --dev
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> **注意:** 后端必须从 `backend/` 目录启动，否则 `.env` 文件无法加载。`config.py` 已使用绝对路径加载 `.env`。
> 知识文档在首次启动后需通过 API `POST /api/knowledge/documents/{id}/index` 索引才能用于 RAG 检索。

## 端到端测试（2026-06-22）

- **后端**: 20+ API 端点全部通过，LLM 审查引擎输出结构化结果（风险等级/建议/改写），三角色清单自动生成，报告 md/docx 双格式导出，合同级联删除 + 审计埋点
- **前端**: Vite 构建零错误（1583 modules），7 条路由全部返回 200，API 代理正常
- **测试覆盖**: 合同创建 → 文本录入 → 条款拆分 → LLM 审查 → SSE 流式 → 复核 + 角色校验 → 报告生成/下载 → 报告仪表盘 → 合同删除 → 审计日志

### 测试中修复的 Bug

| Bug | 文件 | 修复 |
|---|---|---|
| `create_contract` 未设置 `status` 默认值，POST 500 | `contract_service.py:32` | 插入时补齐 `status`、`raw_text` 字段 |
| Word 报告 `dict.get(key, default)` 在值为 `None` 时不生效 | `report_service.py:321-328` | 改用 `or` 运算符确保非空字符串 |
| `model_dump()` 未用 `mode="json"` | `contract_service.py`, `knowledge_service.py`, `review_service.py` (4 处) | 统一改为 `model_dump(mode="json")` |
| `.env` 相对路径从 `backend/app/` 启动时找不到 | `core/config.py:33` | 改用 `Path(__file__).resolve()` 计算 `.env` 绝对路径 |
| 前端报告导出 422 — 请求体缺 `generated_by` | `api.js:50`, `stores/reports.js:15`, `ReportsTab.vue:57-60` | `createReport` 链路补齐 `generated_by` 参数 |
| 审查串行太慢 — 41 条款约 120s | `review_service.py:560` | 改为 `asyncio.gather` + `Semaphore(5)` 并发，降到 ~25s |
| SSE 进度始终显示 0/0 — 事件字段名前后端不匹配 | `stores/review.js`, `sse.js`, `ReviewProgressBar.vue` | 前端 handler 对齐后端实际 SSE 数据格式，新增 statusMessage 实时反馈 |
| MockDataStore 同步 I/O 阻塞事件循环 — 41 条款审查 230s | `mock/data.py`（全局） | 重写为 AsyncMockDataStore：内存缓存 + asyncio.Lock + asyncio.to_thread 异步刷盘，降至 51s（4.5x）；LLM model 单例化 + 30s 超时 |
| 审查任务卡在"审查中" — SSE disconnected + 服务器重启后 fire-and-forget 任务丢失 | `api/review.py`, `main.py`, `services/review_service.py`, `utils/sse.js`, `stores/review.js` | SSE 订阅时先推送 `state_sync` 完整状态；新增 `/ensure` 幂等端点；启动时恢复孤儿任务 |
| RAG 证据来源不显示 — `retrieve()` 按 `clause_type` 过滤但知识文档无此元数据 | `rag/engine.py`, `services/review_service.py` | 移除无效的 `clause_type` 过滤，统一无过滤语义检索；异常时记录 warning 日志 |
| 重复创建审查任务导致 `completed_clauses` 远超 `total_clauses` | `services/review_service.py`, `api/review.py`, `stores/review.js` | `create_review_task` 检查活跃任务防重复；API 返回 409；前端回退到 `/ensure` |
| RAG 证据全为空（169 条全 0）— RAG/LLM 共用一个 try/except，LLM 异常时 `rag_results = []` | `review_service.py:221-234, 721-742` | `_retrieve_evidence` 异步化 `asyncio.to_thread`；RAG 与 LLM 独立 try/except |
| `ContractStatus` 缺少 "审查失败" → 合同列表 500 | `schemas/contract.py:32` | 新增 `FAILED = "审查失败"` |
| Chroma 残留测试文档 `test-1` 污染证据来源 | Chroma 向量库 | 调用 `rag_engine.delete_document("test-1")` 清理 |
| 相似度分数显示异常（145%）— Chroma 返回 L2 距离但前端当余弦相似度显示 | `rag/engine.py:85`, `ReviewDetailPanel.vue:50` | L2 距离转为 0-1 相似度：`1/(1+distance)` |

#### RAG 检索管线升级（2026-06-23）

**BM25 + RRF 融合 + DashScope 重排序 + Ragas 评估体系**

- **将 `rag/engine.py` 拆分为 4 个模块：** `retrievers.py`（BM25 + Chroma 检索器）、`fusion.py`（RRF 融合）、`reranker.py`（DashScope TextReRank 重排序）、`engine.py`（管线协调器）
- **双路检索：** BM25 稀疏检索（关键词匹配）+ Chroma 稠密检索（语义相似度），各召回 10 条
- **RRF 融合：** k=60 Reciprocal Rank Fusion 去重合并双路结果
- **DashScope 重排序：** `qwen3-rerank` 模型对融合候选集精排，截断 top_k=3
- **向后兼容：** `retrieve()` 签名和返回格式不变，`review_service.py` 零改动
- **优雅降级：** BM25/Chroma/Rerank 任一环节失败不影响审查，回退到可用结果
- **Ragas 评估：** 12 条手写评测数据 + 对比脚本（Chroma-Only vs 升级后管线），计算 MRR/Hit@3
- **新增依赖：** `rank-bm25`（LangChain BM25Retriever 依赖）、`ragas>=0.3.0`（dev）
- **涉及文件：** 新增 5 个 + 修改 2 个
  ```
  新增:
    backend/app/rag/retrievers.py     — ChromaRetriever + BM25Retriever
    backend/app/rag/fusion.py         — RetrievalHit + rrf_fusion()
    backend/app/rag/reranker.py       — DashScopeReranker
    backend/tests/eval_data.json      — 12 条 Ragas 评测数据
    backend/tests/test_rag_evaluation.py  — 升级前后对比评测脚本
  修改:
    backend/app/rag/engine.py         — 重构为管线协调器
    backend/pyproject.toml            — 新增 rank-bm25, ragas 依赖
  ```
- 设计文档: `docs/superpowers/specs/2026-06-23-bm25-rrf-rerank-ragas-design.md`
- 实现计划: `docs/superpowers/plans/2026-06-23-bm25-rrf-rerank-ragas.md`

#### RAG 管线修复与知识库扩充（2026-06-23）

**Reranker 模型修复 + BM25 真实分数 + 知识库扩充脚本**

**修复 1 — Reranker API 不可用：**
- **根因**: `gte-rerank` 模型在 DashScope API 中不可用，12/12 评测样本触发降级
- **修复**:
  - `reranker.py`: 模型切换为 `qwen3-rerank`，从 `settings.qwen_rank_model` 读取
  - `config.py`: 新增 `qwen_rank_model` 配置项，默认值 `qwen3-rerank`
  - 降级日志改为输出异常详情，便于排查

**修复 2 — BM25 分数全为零：**
- **根因**: LangChain `BM25Retriever` 封装不返回 `bm25_score`，`doc.metadata.get("bm25_score", 0.0)` 始终为 0
- **修复**:
  - `retrievers.py`: 重写 `BM25Retriever`，直接使用 `rank_bm25.BM25Okapi` + `get_scores()` 计算真实 BM25 分数
  - 新增 `_tokenize()`: 中文按字符 + 连续字母数字混合分词，无需 sklearn 依赖
  - 索引构建/增删改为直接操作 tokenized corpus + BM25Okapi 模型

**知识库扩充脚本（2026-06-24 更新）：**
- `backend/knowledge_imports/expand_kb.py`: 一键索引全部 10 份文档（6 硬编码 + 4 TXT）到 Chroma 并同步 knowledge_documents.json
  - KD-0004: 钢材产品质量标准与验收规范汇编（GB/T 14977、HRB400E 等）
  - KD-0005: 大宗商品支付结算与票据管理合规指引（银行承兑汇票、增值税发票等）
  - KD-0006: 大宗商品定价机制与价格风险管理实务（我的钢铁网、指数联动等）
  - KD-0007: 合同担保与履约保证金制度法律适用指引（保证金、定金、保函等）
  - KD-0008: 合同违约责任与解除法律适用实务（违约金、合同解除等）
  - KD-0009: 大宗商品货物交付与运输风险管控指引（交货方式、风险转移、保险等）
  - KD-0010: 国资委"十不准"贸易合规解读与实操指南（国资发财评规〔2023〕74号）
  - KD-0011: 国内贸易交易指引（2026）核心审查要点（商务部+17家协会联合发布）
  - KD-0012: 大宗商品贸易仓单管理与货权风险防控实务（民法典+GB/T 30332+真实案例）
  - KD-0013: 大宗商品合同风险全生命周期管理规范（T/GXDSL 233-2025）
- KB 从 34 chunks / 7 份文档扩展至 68 chunks / 13 份文档
- 运行方式: `cd backend && uv run python knowledge_imports/expand_kb.py`

**评测数据更新：**
- `tests/eval_data.json`: 12 条 reference 全部替换为 KB 中实际存在的文本，消除"查不到"导致的虚假低分
- 新增 reference 覆盖所有 6 份新文档，每条查询对应其领域专业文档

**评估结果（34 chunks / 7 docs）：**
| | Chroma-Only | BM25+RRF+Rerank |
|---|---|---|
| 平均 MRR | 0.569 | 0.542 |
| Hit@3 | 8/12 (66.7%) | 7/12 (58.3%) |
- 升级管线胜 2 场（银行承兑汇票关键词命中、违约金精确匹配），负 2 场，平 8 场
- BM25 在小 KB 下噪声与收益相抵，管线在大规模 KB 下才能充分体现互补优势

**涉及文件：**
```
修改:
  backend/app/core/config.py         — 新增 qwen_rank_model
  backend/app/rag/reranker.py        — gte-rerank → qwen3-rerank
  backend/app/rag/retrievers.py      — rank_bm25 直接调用，真实分数 + 中文分词
  backend/tests/eval_data.json       — 匹配 KB 实际内容的 reference
新增:
  backend/knowledge_imports/         — 知识库扩充脚本 + 示例文档
```

## 代码注释与类型注解规范

所有 Python 代码必须遵循以下注释和类型注解风格。

### 1. 模块级文档字符串

每个 `.py` 文件开头必须有中文 `"""模块简要说明"""`，描述该模块在系统中的职责。

```python
"""合同服务层 — 合同 CRUD 和条款拆分引擎。

Week 1 MVP: 基于正则表达式的段落级拆分 + 关键词匹配条款分类。
Week 2 将引入 LangChain TextSplitter 替代正则拆分。
"""
```

### 2. 类文档字符串

所有类必须有中文文档字符串，说明类的用途和关键设计点。

```python
class SSEManager:
    """SSE 事件管理器 — 基于 asyncio.Queue 的发布/订阅模型。

    每个审查任务 (task_id) 对应一个独立的队列：
    - create_queue: 审查任务开始时创建
    - subscribe: 前端连接 SSE 端点时开始消费
    - publish: 后端审查进度推进时推送事件
    - remove_queue: 连接断开或任务完成后清理
    """
```

### 3. 函数/方法文档字符串

所有函数必须有中文文档字符串，复杂函数需包含 `Args:` 和 `Returns:` 块。

```python
def set_contract_text(contract_id: str, text: str) -> Optional[ContractResponse]:
    """设置合同原文并立即触发条款拆分流水线。

    执行流程：
    1. 保存 raw_text，状态置为"待解析"
    2. 调用 _split_clauses 进行正则分段 → 关键词分类 → 持久化
    3. 返回更新后的合同

    Args:
        contract_id: 合同唯一标识
        text: 合同全文

    Returns:
        更新后的合同对象，失败返回 None
    """
```

### 4. 类型注解

- **所有函数必须有显式返回类型注解**（包括 `-> None`）
- **所有函数参数必须有类型注解**
- 内部辅助函数（`_` 前缀）同样遵循上述规则
- 使用 `Optional[...]` 而非 `... | None`（保持 3.10 兼容，统一风格）

### 5. Pydantic 模型 & Enum 注解

- 每个 Enum 类必须有中文单行文档字符串
- 每个 BaseModel 子类必须有中文文档字符串
- 所有 Field 必须包含 `description=` 参数

```python
class CommodityType(str, Enum):
    """大宗商品品类枚举。"""
    COAL = "煤炭"
    STEEL = "钢材"

class ContractCreate(BaseModel):
    """创建合同请求体。"""
    title: str = Field(..., description="合同名称")
```

### 6. 行内注释

- 行内注释使用中文
- 使用 `# ──` 分隔符对相关逻辑进行分组，如 `# ── 合同 CRUD ──`
- 使用 `# startup:` / `# shutdown:` 标记生命周期相关操作

### 7. API 路由函数

- 路由函数文档字符串不需要 Args/Returns（FastAPI 自动生成文档），但需有中文说明
- 有非平凡参数（如文件上传、路径参数）的路由函数应包含 Args 说明

### 8. 全局单例注释

```python
# 全局 SSE 管理器单例
sse_manager = SSEManager()
```

## 项目清理与数据扩充（2026-06-24）

### 文件清理
废弃文件和目录已删除，不影响项目运行：
- 根目录 `main.py`、`pyproject.toml`、`uv.lock` — 冗余桩代码和配置
- `backend/app/review/` — 空目录，审查逻辑在 `services/review_service.py`
- `backend/da_zong_backend.egg-info/` — pip 安装残留
- `backend/storage/` — 废弃 Chroma 路径（实际路径为 `backend/chroma/`）
- `frontend/dist/` — 构建产物，随时可重新生成
- 全部 `__pycache__/`、`.pytest_cache/`、`.superpowers/brainstorm/`、`.agents/` — 缓存和旧会话数据

### Mock 数据清理
清理引用已删除合同的孤儿数据：
- `review_tasks.json`: 6→0（全部为孤儿，引用不存在的合同）
- `review_results.json`: 248→0（全部为孤儿）
- `checklists.json`: 152→0（全部为孤儿）
- 保留 2 份合同 + 79 条条款，重新发起审查即可重新生成
- 审计日志按"只追加不修改不删除"原则保留

### 知识库扩充
新增 4 份基于真实官方来源的知识文档，KB 从 34 chunks/7 docs 扩展至 68 chunks/13 docs：
- KD-0010: 国资委"十不准"贸易合规解读（国资发财评规〔2023〕74号）— 7 chunks
- KD-0011: 国内贸易交易指引（2026）（商务部+17家协会）— 9 chunks
- KD-0012: 仓单管理与货权风险防控（民法典+GB/T 30332+真实案例）— 8 chunks
- KD-0013: 合同风险全生命周期管理（T/GXDSL 233-2025）— 10 chunks
- `expand_kb.py` 已更新：索引后自动同步到 `knowledge_documents.json`，前端直接可见

### 合同样本扩充
新增 4 份真实合同模板，覆盖至 7 个品类：
- 电解铜（SHFE期货点价+升贴水+LME品牌注册）
- 铁矿石（Platts指数月均价+品位扣款公式+CFR+滞期费）
- PTA化工（ZCE期货点价+4-CBA品质指标+保质期约束）
- 大豆进口（CBOT点价+FOSFA仲裁+GMO证书+黄曲霉毒素）

## 2026-06-24 修复

### chunk_count -1 修正
- **根因**: `expand_kb.py:_sync_to_mock_store()` 写死 `"chunk_count": -1`
- **修复**: 新增 `doc_counts` 参数，从 Chroma 元数据统计各文档真实分块数
- 13 份文档 chunk_count 已修正为 3~10（KD-0001/KD-0003 各 4 chunks 保留）

### 合同导入
- **根因**: 4 份新合同仅存在于 `sample_contracts/`，未导入 `contracts.json`
- **修复**: 读取 TXT → 创建合同记录 → 条款拆分 → 持久化
- 合同从 2 份扩展至 6 份（79 条 → 369 条条款），覆盖 6 品类

### Enum Schema 修复
- **`CommodityType`**: 新增 `铁矿`、`农产品`（6 品类覆盖）
- **`KnowledgeSourceType`**: 新增 `行业指引`、`标准`（KD-0012/KD-0013）
- **合同数据**: `化工` → `化工品`、`购销合同` → `销售合同`（对齐已有 enum 值）

### 无明显风险条款不再附带 RAG 证据（2026-06-24）
- **根因**: `_build_evidence` 对所有条款无条件执行，无明显风险条款也附带 RAG 来源
- **修复**: `review_service.py:752` — `risk_level == "无明显风险"` 时 `evidence = []`
- 减少前端噪音，审查人员只看到有风险条款的证据来源

### 切换合同时审查状态残留（2026-06-24）
- **根因**: `stores/review.js:fetchResults` 只更新 `results`，不重置 `progress`/`statusMessage`/`currentTask`
- **表现**: 从已审查合同切换到未审查合同时，进度条仍显示旧合同的风险统计和 100%
- **修复**: `fetchResults` 返回空结果时重置全部 store 状态，进度条不再显示

### SSE 断线后页面切换回来进度卡住（2026-06-24）
- **根因**: `ReviewTab.vue` 离开时 `stopSSE()` 关闭连接，回来时只调 REST `fetchResults`，不重连 SSE
- **表现**: 审查中途切到其他 Tab 再回来，进度条不再更新，停在旧的百分比
- **修复**:
  - `stores/review.js`: 新增 `resumeIfRunning()` — 通过 ensure 端点检查活跃任务，运行中则重连 SSE；提取 `_createSSECallbacks()` 消除重复
  - `ReviewTab.vue`: `onMounted` 改为调 `resumeIfRunning` 而非仅 `fetchResults`

### SSE 实时推送缺少 role_checklist 导致角色过滤失效（2026-06-24）
- **根因**: SSE `clause_completed` 事件只传了 `compliance_basis`，没传 `role_checklist`
- **表现**: 审查中 `ClausePanel` 按角色过滤时 `r.role_checklist?.[roleKey]` → `undefined`，全部条款被过滤隐藏；审查结束后 `fetchResults` 重新拉取完整数据才突然全部出现
- **修复**:
  - `review_service.py:809`: SSE `clause_completed` 新增 `role_checklist` 字段
  - `stores/review.js:onClauseCompleted`: 解析结果对象时包含 `role_checklist`

### 涉及文件
```
修改:
  backend/app/schemas/contract.py          — CommodityType 新增 铁矿/农产品
  backend/app/schemas/knowledge.py         — KnowledgeSourceType 新增 行业指引/标准
  backend/knowledge_imports/expand_kb.py   — _sync_to_mock_store 传入真实 chunk_count
  backend/mock/contracts.json              — 2→6 份合同
  backend/mock/clauses.json                — 79→369 条条款
  backend/mock/knowledge_documents.json    — chunk_count -1→真实值
  backend/app/services/review_service.py   — 无明显风险不附带 RAG 证据；SSE 推送 role_checklist
  frontend/src/stores/review.js            — 切换合同重置状态；resumeIfRunning SSE 恢复；role_checklist 解析
  frontend/src/views/ReviewTab.vue         — onMounted resumeIfRunning 替代 fetchResults
```

### ensure 端点自动创建任务导致审查数据丢失 + 自动审查（2026-06-24）

**两个 Bug 同一根因：`ensure_review_task` 在没有活跃任务时自动创建新任务。**

- **Bug 1 — 已审查合同退出后记录丢失**:
  - **根因**: `ensure_review_task` 找不到活跃任务（已完成的不算活跃）→ 创建新任务 → `create_review_task` 先删除所有旧审查结果 → 数据丢失
  - **修复**: `api/review.py:63-64` — `ensure` 不再创建新任务，返回 404
- **Bug 2 — 切换 Tab 自动触发审查**:
  - **根因**: `ReviewTab.onMounted` → `resumeIfRunning` → `ensure` 自动创建任务并启动审查
  - **修复**: 同上，`ensure` 返回 404 后前端 `resumeIfRunning` 捕获错误，只调 `fetchResults` 加载已有数据

**涉及文件：**
```
修改:
  backend/app/api/review.py  — ensure 端点去掉自动创建逻辑，返回 404
```

### 审查失败合同重新审查（2026-06-24）

审查失败的合同（`status === "审查失败"`）现在可以重新审查：

- **无结果时**：显示"审查任务失败，可重新发起审查" + "重新审查"按钮
- **有部分结果时**：结果上方显示琥珀色提示条 + "重新审查"按钮
- 点击后创建新审查任务，清理旧数据和失败状态

**涉及文件：**
```
修改:
  frontend/src/views/ReviewTab.vue  — 新增 contractFailed 计算属性 + 重新审查按钮
```

### 角色权限控制（2026-06-24）

**简化审查流程权限模型：管理员发起审查 + 导出报告，角色用户只管核验。**

| 操作 | 管理员 | 法务/采购/财务 |
|---|---|---|
| 发起审查 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 查看审查结果 | ✅ 全部条款 | ✅ 仅自己角色的条款 |
| 确认/误报/备注 | ✅ | ✅ 仅自己角色的条款 |
| 导出报告 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 知识库创建/删除 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 知识库查看/下载 | ✅ | ✅ |

- **设计文档**: `docs/superpowers/specs/2026-06-24-role-based-permission-design.md`
- **实现计划**: `docs/superpowers/plans/2026-06-24-role-based-permission.md`

**涉及文件：**
```
修改:
  frontend/src/views/ReviewTab.vue          — "开始审查"按钮非管理员禁用
  frontend/src/views/ReportsTab.vue         — "生成报告"按钮非管理员禁用
  frontend/src/views/KnowledgePage.vue      — "+ 创建文档"按钮非管理员禁用
  frontend/src/components/KnowledgeDocCard.vue — 上传/索引/删除按钮非管理员禁用
  frontend/src/views/ContractListPage.vue   — "新建合同"按钮非管理员禁用
  frontend/src/views/ContractNewPage.vue    — "创建合同"提交按钮非管理员禁用
  frontend/src/components/ContractCard.vue  — "删除合同"按钮非管理员禁用
  frontend/src/components/SearchBar.vue      — "新建合同"按钮非管理员禁用
```
