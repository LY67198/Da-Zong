# CLAUDE.md

本文件为 Claude Code 在本项目的开发提供上下文和约束。

## 项目概述

大宗商品交易合同风险审查系统。对大宗商品交易合同进行段落级拆分、RAG 增强检索、条款风险审查、修改建议生成、多角色审查清单生成、审查报告导出和审计留痕。

## 技术栈

| 模块 | 技术 |
|---|---|
| 前端 | Vue3 + Vite + Pinia + vue-router |
| 后端 | Python 3.13 + FastAPI |
| RAG 编排 | LangChain + LangChain-community |
| 向量数据库 | Chroma |
| 嵌入模型 | 千问 DashScope |
| 对话模型 | DeepSeek（OpenAI 兼容接口） |
| 流式输出 | SSE（后端 sse-starlette，前端 EventSource） |
| 文档解析 | python-docx, pypdf |
| 前端包管理 | npm（pnpm 不可用时回退 npm） |
| 后端包管理 | uv |

## 目录结构

```
da-zong-project/          # 仓库根目录
  .venv/                  # 根虚拟环境（仅 fastapi，IDE 勿选）
  pyproject.toml          # 根配置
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
      review/       # 审查引擎
      schemas/      # Pydantic 模型
      services/     # 业务逻辑层
    mock/           # Mock JSON 数据文件（10 张"表"）
    chroma/         # Chroma 持久化目录
    reports/        # 导出的审查报告文件
    sample_contracts/  # 可上传的示例合同文件
    tests/
    .env

docs/
  DEVELOPMENT_DOCUMENT.md
  WEEKLY_PROGRESS.md
```

## 核心约束

1. MVP 阶段不接入业务数据库，所有业务数据使用 mock JSON 文件
2. Chroma 只用于 RAG 知识库向量检索，不承担业务数据存储
3. 审查任务必须支持 SSE 流式输出
4. RAG 必须使用 LangChain 组织 DocumentLoader、TextSplitter、Embedding、VectorStore、Retriever、Prompt 和 OutputParser
5. 风险审查结果必须包含：风险等级、问题说明、修改建议、证据来源或人工复核标记
6. 法务、采购、财务三类角色清单必须和条款审查结果关联
7. 不要引入 PostgreSQL、pgvector 或其他业务数据库
8. 默认在 `dev` 分支操作，禁止主动推送或合并到 `main`，除非用户明确要求

## 环境变量 (backend/.env)

```
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=8000

# 千问嵌入模型（DashScope）
QWEN_API_KEY=<千问 API Key>
QWEN_EMBEDDING_MODEL=<千问嵌入模型>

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
| GET | `/api/knowledge/documents/{id}/content` | 获取文档完整正文 |
| PATCH | `/api/review-results/{id}` | 人工复核结果（含 reviewer_id + 角色校验） |
| PATCH | `/api/checklists/{item_id}` | 更新清单项状态（含 reviewer_id + 角色校验 + note） |
| GET | `/api/audit-logs` | 查询审计日志（支持 contract_id / event_type / actor_id 筛选 + 分页） |
| DELETE | `/api/knowledge/documents/{id}` | 级联删除知识文档（Mock 记录 + Chroma 向量） |
| POST | `/api/contracts/{id}/reports` | 创建报告异步生成任务（md / docx） |
| GET | `/api/reports/{id}` | 查询报告任务状态 |
| GET | `/api/reports/{id}/download` | 下载报告文件 |
| GET | `/api/contracts/{id}/reports` | 该合同的所有报告记录 |
| DELETE | `/api/contracts/{id}` | 级联删除合同 |
| GET | `/api/reports` | 全局报告聚合（仪表盘） |

## 三周开发计划

- **Week 1** (06/22-06/28): 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环 ✅ 已完成
- **Week 2** (06/29-07/05): RAG 知识库 + LLM 审查引擎升级 ✅ 已完成
- **Week 3** (07/06-07/12): 报告导出、人工复核、审计留痕、前端全栈开发 ✅ 已完成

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

### 后端 Week 2（✅ 已完成 — 2026-06-22）
- **RAG 引擎** (`rag/engine.py`): `DashScopeEmbeddings`（千问）+ `Chroma` 向量库 + `RecursiveCharacterTextSplitter`
  - `retrieve()` 使用 `similarity_search_with_score` 返回真实相似度
  - `index_document()` 完成切分 → 向量化 → 入库全流程
- **审查引擎** (`services/review_service.py`): `init_chat_model`（DeepSeek）+ RAG 证据注入
  - `_llm_review()`: DeepSeek Chat + PromptTemplate + StrOutputParser → 结构化 JSON（异步 `ainvoke`）
  - `_retrieve_evidence()`: 从 Chroma 检索相关知识片段
  - `_build_evidence()`: 真实向量检索结果替换 mock 随机数据
  - `run_review_task()`: 并发审查 — `asyncio.gather` + `Semaphore(5)` 控制同时最多 5 条 LLM 调用
  - LLM/JSON 解析失败自动重试 1 次 → 回退 Week 1 关键词规则
- **知识库服务** (`services/knowledge_service.py`): 接入真实 RAG 索引管线
- **配置** (`core/config.py`): Chat 模型字段 `api_key`/`base_url`/`model`
- 新增依赖: `dashscope`, `langchain-openai`

### 后端 Week 3（✅ 已完成 — 2026-06-22）

#### 审计留痕服务
- **`schemas/audit.py`**: `AuditEventType` 枚举（8 种事件）+ `AuditLog` 模型
- **`services/audit_service.py`**: 追加写入 + 多条件筛选 + 分页查询
- **`api/audit.py`**: `GET /api/audit-logs` 端点
- 埋点覆盖: 审查任务创建/完成/失败 + 复核结果/清单更新 + 报告生成 + 合同删除 + 知识文档删除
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

### 前端（✅ 已完成 — 2026-06-22）

**50 个源文件，构建零错误 (Vite 6.4, 1584 modules)**

- 设计文档: `docs/superpowers/specs/2026-06-22-frontend-design.md`
- 实现计划: `docs/superpowers/plans/2026-06-22-frontend.md`

#### 技术实现
- **框架:** Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4
- **图标:** @phosphor-icons/vue
- **包管理:** npm（pnpm 权限不足时回退）

#### 文件结构 (42 源文件)
```
frontend/src/
  App.vue, main.js, style.css
  router/index.js
  stores/    — user, contracts, review, checklist, knowledge, reports, audit (7)
  utils/     — api.js (fetch wrapper), sse.js (EventSource helper)
  components/ — 21 组件: AppLayout, Sidebar, Toast, EmptyState, SkeletonCard/Table,
                SearchBar, ContractCard, ContractInfoBar, ClauseList, ClausePanel,
                ReviewProgressBar, ReviewDetailPanel, RoleTabNav, ChecklistRow,
                CreateDocModal, DocDetailModal, KnowledgeDocCard, ReportCard, AuditFilterBar
  views/     — 11 页面: ContractListPage, ContractNewPage, ContractDetailPage,
                ClausesTab, ReviewTab, ChecklistTab, ReportsTab,
                KnowledgePage, ReportsPage, AuditLogPage, NotFoundPage
```

#### 页面覆盖
| 路由 | 页面 | 功能 |
|---|---|---|
| `/contracts` | 合同列表 | 搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标 + 删除 |
| `/contracts/new` | 新建合同 | 表单 (标题/品类/类型/相对方) + 验证 |
| `/contracts/:id` | 合同详情 | Tab: 条款/审查结果/报告 |
| `/knowledge` | 知识库 | 拖拽上传 + 文档卡片 + 索引操作 |
| `/reports` | 报告仪表盘 | 统计卡片 + 筛选 + 报告列表 + 下载 |
| `/audit-logs` | 审计日志 | 筛选 + 表格 + 分页 |

#### 下次启动步骤
```bash
cd frontend
npm install
npm run dev
```
前端运行在 `http://127.0.0.1:5173`（端口被占用时自动递增到 5174），后端需运行在 `http://127.0.0.1:8000`。

### Mock 数据完整清单（2026-06-22）

**10 张"表" + 2 个报告目录 = 完整 demo 数据集**

```
backend/
  mock/
    contracts.json          — 3 份合同（CT-0001 审查完成 + CT-0002 待解析 + 大唐电力 审查中）
    clauses.json            — CT-0001(10条) + 大唐电力合约(41条) 的条款拆分
    review_tasks.json       — 2 个审查任务（1 完成 + 1 审查中）
    review_results.json     — 10 条预置 + LLM 实时生成的审查结果（含合规证据）
    checklists.json         — 17 项预置 + LLM 实时生成的角色清单
    audit_logs.json         — 6 条预置 + 运行时追加的审计日志
    report_tasks.json       — 2 个预置 + 运行时创建的报告任务
    users.json              — 4 个演示用户（法务/采购/财务/管理员）
    knowledge_documents.json — 3 份知识文档，含完整正文，已索引
  chroma/
    chroma.sqlite3          — 385KB，4 个向量块（Qwen embedding → Chroma）
  reports/
    RP-001.md / RP-002.docx — 预生成的审查报告
  sample_contracts/
    钢材销售合同_宝钢热轧卷板.txt     — 可上传的钢材合同样例（含 3 高风险点）
    铜精矿进口采购合同_江西铜业.txt   — 可上传的有色金属合同样例（含 2 高风险点）
    煤炭采购合同_大唐电力.txt         — 可上传的煤炭合同样例（含 3 高风险点）
```

### 仓库信息
- 远程仓库: `https://gitee.com/lingering-yesterday/da-zong-project.git`
- 主分支: `main`（生产就绪代码）
- 开发分支: `dev`（日常开发在此进行）
- 分支策略: 默认在 `dev` 操作，仅用户明确要求时才推送到或合并到 `main`
- 最新提交: `b30cfa5` — docs: update CLAUDE.md and README — async store rewrite, 230s → 51s（2026-06-22）
- 所有后端方法已改为 async/await，MockDataStore 重写为 AsyncMockDataStore（内存缓存 + asyncio.Lock + 异步刷盘）
- `.gitignore` 已排除 `.env`、`chroma/`、`.venv/`，克隆后按下方步骤即可运行

### 知识库升级（2026-06-23）

Mock 知识库种子数据已从手写 demo 内容替换为真实法律条文和行业实务资料：

| ID | 标题 | 来源类型 | 分块数 | 内容说明 |
|---|---|---|---|---|
| KD-0001 | 大宗商品贸易合同审查实务手册 | 企业合同知识库 | 4 | 10 章系统化指引：主体资质→质量标准→价格结算→交付验收→违约责任→不可抗力→争议解决→担保→国资委"十不准"→三流闭环穿透式审查 |
| KD-0002 | 中华人民共和国民法典（合同编）核心审查条文 | 法规 | 5 | 格式条款(496-498)、免责条款(506)、合同履行(509/525-527)、违约责任全章(577-594)、2023 司法解释格式条款细化 |
| KD-0003 | 大宗商品合同纠纷典型案例与裁判要旨 | 行业案例 | 6 | 违约金过高调整/格式免责无效/最终解释权无效/无条件付款/融资性贸易刑案/不可抗力通知义务 + 高频风险信号附录 |

原始 txt 文件备份在 `backend/knowledge_imports/`，可重新编辑后再次上传。

### 知识库 UX 重构（2026-06-23）

- **搜索框** — 顶部搜索框实时过滤文档标题，替换原有内联创建表单
- **创建文档模态框** (`CreateDocModal.vue`) — 标题 + 来源类型 + 拖拽上传 + 文本粘贴，创建→上传→索引一键完成
- **文档详情模态框** (`DocDetailModal.vue`) — 点击卡片查看完整正文 + 下载 TXT 文件，新增 `GET /api/knowledge/documents/{id}/content` 端点
- **has_file 修复** — `KnowledgeDocumentResponse` 新增 `has_file` 字段，修复上传后卡片不显示"索引"按钮导致重复上传的 bug
- **粘贴文本入库** — `KnowledgeDocumentCreate` 新增 `raw_text` 参数，支持直接粘贴正文创建文档
- **移除** `DocUploadZone.vue` — 功能整合进 CreateDocModal

### 知识库删除功能（2026-06-23）

- **级联删除** — `DELETE /api/knowledge/documents/{id}` 同步删除 Mock 记录 + Chroma 向量分块
- **RAG 引擎** (`rag/engine.py`): 新增 `delete_document()` 方法，通过 `collection.delete(where={"document_id": doc_id})` 精确删除
- **审计埋点** — 新增 `KNOWLEDGE_DOCUMENT_DELETED` 事件类型（第 8 种），记录每次删除操作
- **前端交互** — 复用 ContractCard 模式：卡片 hover 显示删除按钮 → Teleport 确认弹窗 → Toast 反馈
- **涉及文件** — 3 后端（api/knowledge.py, services/knowledge_service.py, rag/engine.py）+ 4 前端（api.js, stores/knowledge.js, KnowledgeDocCard.vue, schemas/audit.py）

### 人工复核联动与角色切换（2026-06-23）

- **复核确认联动清单** — 审查结果人工复核点击"确认"时，后端 `_auto_confirm_checklist_items()` 自动将该角色对应的清单项从"待确认"置为"已确认"，无需二次操作。`review_service.py:update_review_result()` 在审计埋点后触发联动。
- **角色切换内容过滤** — 侧边栏切换用户角色（法务/采购/财务/管理员）驱动页面内容变化：
  - 审查结果左侧列表：只显示当前角色关联的条款（`ClausePanel.vue` 按 `role_checklist[roleKey]` 过滤，管理员看全部），每条显示角色徽标 + 核验状态指示器（●已核验 / ○未核验）
  - 人工复核按钮：仅对关联当前角色的审查结果显示（`ReviewDetailPanel.vue` — `canReview` 计算属性）
- **`user.js` store** — 新增 `currentRoleKey` 计算属性（法务→legal, 采购→procurement, 财务→finance）
- **涉及文件** — 1 后端（review_service.py）+ 4 前端（user.js, ClausePanel.vue, ReviewDetailPanel.vue, ChecklistTab.vue）

### 审查结果整合角色清单（2026-06-23）

- **目标**：消除"角色清单"独立 Tab，将角色归属和核验状态直接显示在审查结果视图中
- **方案**：左侧条款列表每条新增角色徽标（法务/采购/财务）+ 核验状态指示器（●已核验 / ○未核验），右侧详情面板头部新增角色标签
- **效果**：合同详情从 4 Tab 减为 3 Tab（条款 / 审查结果 / 报告），用户无需来回切换即可在同一视图完成角色感知的审查核验
- **核验交互**：所有风险等级均可核验；点击按钮后状态实时刷新（deep watch 同步 selected ref）；已核验按钮蓝色高亮 + 下方显示"已核验 — xxx"
- **涉及文件**：3 前端文件（`ClausePanel.vue` + `ReviewDetailPanel.vue` + `ContractDetailPage.vue` + `ReviewTab.vue`），后端无变更
- **保留不删**：`ChecklistTab.vue` 和 `RoleTabNav.vue` 保留在仓库中

### 2026-06-23 修复的 Bug

| Bug | 文件 | 修复 |
|---|---|---|
| 角色清单"审查项"列空白 | `ChecklistRow.vue:4` | `item.description` → `item.item`（前端字段名对齐后端 schema `ChecklistItemResponse.item`） |
| 审查进度条超过 100%（如 111%） | `review.js:33` | 删除 `onClauseCompleted` 中 `progress.value.completed += 1`（`onProgressUpdate` 已设绝对值，重复自增导致翻倍） |
| 角色切换后审查结果无明显差异（法务/采购 90% 重叠） | `review_service.py:361-399` | 重写 `_build_role_checklist`：新增 `_classify_risk_role` + `_classify_clause_role`，每条审查结果强制单角色归属（风险类型关键词优先，条款类型兜底），消除交叉分配 |

### 角色清单单归属重构（2026-06-23）

- **问题**：旧 `_build_role_checklist` 把每条中/高风险同时加到法务和采购清单，导致 169 条结果中 143 条同时有 legal + procurement（90% 重叠），切换角色后视图几乎相同
- **方案**：新增 `_classify_risk_role()` 按关键词（财务→采购→法务优先级）判定风险归属角色，新增 `_classify_clause_role()` 按条款类型兜底，`_build_role_checklist()` 先确定主角色再统一分配，条款类型项仅当与主角色匹配时才添加
- **效果**：169 条结果中 83 仅法务 / 46 仅采购 / 29 仅财务 / 11 无，**零交叉**（法务+采购同时出现从 143 降至 0）
- **涉及文件**：`review_service.py`（+ 2 函数，重构 1 函数），`review_results.json` / `checklists.json`（重新生成）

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
> **代码修改后务必重启后端** — `--reload` 检测文件变化有时会遗漏（特别是 Windows）。若前端调用 API 返回 405 Method Not Allowed，通常意味着运行中的后端是旧版本，重启即可。

## 端到端测试（2026-06-22）

- **后端**: 20+ API 端点全部通过，LLM 审查引擎输出结构化结果（风险等级/建议/改写），三角色清单自动生成，报告 md/docx 双格式导出，合同级联删除 + 审计埋点
- **前端**: Vite 构建零错误（1584 modules），7 条路由全部返回 200，API 代理正常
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
