# 大宗商品交易合同风险审查系统 — 三周开发进度

版本：v0.1.0
最后更新：2026-06-23
当前分支：`dev`（已合并到 `main`）

## 总体进度

| 周次 | 日期 | 主题 | 状态 |
|---|---|---|---|
| Week 1 | 06/22 | 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环、异步存储重写、审查并发优化 | ✅ 已完成 |
| Week 2 | 06/22 | RAG 知识库 + LLM 审查引擎升级、知识库 UX 改造、知识文档删除 + 向量清理 | ✅ 已完成 |
| Week 3 | 06/22 - 06/23 | 报告导出、人工复核、审计留痕、前端全栈开发、报告仪表盘 + 合同删除、审查-清单融合 | ✅ 已完成 |

---

## Week 1（06/22 - 06/28）：基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环

> 提交: `6cd8d0b` — 45 files, 6581 lines

### 已完成功能

#### 1. 项目基础架构

- FastAPI 后端框架，含 CORS 中间件和生命周期管理
- pydantic-settings 配置管理，从 `.env` 读取环境变量
- Mock JSON 数据持久化层（线程安全），替代业务数据库
- 演示种子数据：4 个用户、1 份示例合同、3 份知识文档

#### 2. 合同录入

- `POST /api/contracts` — 创建合同（标题、商品类型、合同类型、相对方）
- `GET /api/contracts` — 合同列表
- `POST /api/contracts/{id}/text` — 粘贴合同文本，自动触发条款拆分
- `POST /api/contracts/{id}/upload` — 上传合同文件（.txt / .docx / .pdf）

#### 3. 条款拆分

- 正则表达式段落级拆分，基于标题编号和空行切分
- 关键词评分条款分类（10 类）：主体与资质、标的与数量、价格与结算、交付与验收、质量与违约、发票与税务、担保与保证金、争议解决、不可抗力、其他
- 保留条款顺序、原文、位置和条款类型
- `GET /api/contracts/{id}/clauses` — 查询条款列表

#### 4. 风险审查

- 7 条预定义风险匹配模式（概不负责、最终解释权、无条件付款、预付款、违约金、不可抗力、仲裁诉讼管辖）
- 关键词命中触发风险 → 输出风险等级 / 类型 / 问题说明 / 修改建议
- 无关键词命中时根据条款类型给出默认风险评估
- 模拟 RAG 证据来源（企业合同知识库）
- `POST /api/contracts/{id}/review-tasks` — 创建审查任务
- `GET /api/contracts/{id}/review-results` — 查询审查结果

#### 5. SSE 流式输出

- `SSEManager` — 基于 `asyncio.Queue` 的发布/订阅模型
- 每个审查任务独立队列，30 秒无消息自动 heartbeat 保活
- 事件类型：`task_started` → `clause_started` → `clause_completed` (× N) → `task_completed`
- `GET /api/review-tasks/{id}/events` — SSE 订阅端点

#### 6. 多角色审查清单

- 自动生成法务 / 采购 / 财务三侧审查清单
- 清单项关联合同条款和风险等级
- 支持复核状态：待确认、已确认、需修改、不适用
- `GET /api/contracts/{id}/checklists` — 查询角色清单

#### 7. 知识库 API 占位

- `POST /api/knowledge/documents` — 创建知识文档
- `POST /api/knowledge/documents/{id}/upload` — 上传知识文件
- `POST /api/knowledge/documents/{id}/index` — 索引占位（mock 段落计数）

#### 8. 异步存储重写（06/22 晚）

> 提交: `a8e4e51` → `b30cfa5` — 8 commits

- **`mock/data.py`**: MockDataStore 重写为 AsyncMockDataStore
  - 内存缓存（首次读取后驻留，后续读零 I/O）
  - `asyncio.Lock` 保护写操作
  - `asyncio.to_thread` 异步刷盘到 JSON
- 所有后端方法改为 async/await：合约/审查/知识库/审计/报告 5 个 service + seed/lifespan
- API 端点全部改为 `async def`
- **效果**: 审查 41 条款从 230s 降至 51s（4.5x 提升）

#### 9. 审查并发化 & SSE 修复（06/22 晚）

> 提交: `a620b55`, `3afda13`, `0768626`, `5791f4b`

- `run_review_task()`: `asyncio.gather` + `Semaphore(5)` 并发，41 条款从 120s 降至 ~25s
- LLM model 单例化 + 30s 超时
- SSE progress_update 事件：前端 handler 对齐后端实际数据格式，新增 statusMessage 实时反馈
- 修复进度条超 100%（重复计数已完成条款）
- 修复 Checklist 空列渲染（字段名 `item` → `description` 不匹配）

### Week 1 文件清单

```
backend/
  app/
    main.py                          # FastAPI 入口 + lifespan
    core/config.py                   # pydantic-settings 配置
    api/
      contracts.py                   # 合同 CRUD + 文本/文件上传
      review.py                      # 审查任务 + SSE + 结果/清单
      knowledge.py                   # 知识库 CRUD + 文件上传
    services/
      contract_service.py            # 合同服务 + 条款拆分引擎
      review_service.py              # 风险匹配 + SSE 任务执行器
      sse_service.py                 # SSE 事件管理器
      knowledge_service.py           # 知识库服务（mock 索引）
    schemas/
      contract.py                    # 合同 Pydantic 模型
      clause.py                      # 条款 Pydantic 模型
      review.py                      # 审查结果 Pydantic 模型
      checklist.py                   # 审查清单 Pydantic 模型
      knowledge.py                   # 知识库 Pydantic 模型
    rag/engine.py                    # RAG 引擎占位
    mock/
      data.py                        # AsyncMockDataStore（异步重写）
      seed.py                        # 演示种子数据
  mock/                              # Mock JSON 数据文件
  tests/
  pyproject.toml
  uv.lock
```

### Week 1 未完成 / 遗留

| 项目 | 说明 |
|---|---|
| RAG 知识库 | 引擎和方法均为占位，检索返回空列表 |
| 审查证据 | 使用 mock 随机相似度数据，非真实向量检索 |
| LLM 审查 | 使用关键词规则匹配，未接入大模型 |
| 前端页面 | 尚未开始 |

---

## Week 2（06/29 - 07/05）：RAG 知识库 + 多角色清单

> 提交: `1788daf` → `0b35e47` — 7 commits

### 已完成功能

#### 1. RAG 引擎升级（`rag/engine.py`）

**从占位到真实 LangChain 管线：**

| 组件 | Week 1 | Week 2 |
|---|---|---|
| 嵌入模型 | 无 | `DashScopeEmbeddings`（千问） |
| 向量库 | 无 | `Chroma`（持久化到本地） |
| 文本切分 | 无 | `RecursiveCharacterTextSplitter`（中文标点优先） |
| 检索 | 返回空列表 | `similarity_search_with_score`（返回真实相似度） |
| 索引 | no-op | 切分 → 向量化 → 写入 Chroma |

关键实现:
- `initialize()` — 创建 DashScope 嵌入 + Chroma 向量库（collection: `knowledge_base`）
- `retrieve(query, clause_type, top_k)` — 语义检索，支持 clause_type 元数据过滤，过滤失败自动回退
- `index_document(doc_id, title, source_type, chunks)` — 文本切分（chunk_size=1000, overlap=200）+ 向量化入库
- 全局 `rag_engine` 单例，在应用启动时初始化

#### 2. 知识库服务接入 RAG（`knowledge_service.py`）

- `index_document()` 从 mock 段落计数改为调用 `rag_engine.index_document()`
- 完成真实的知识文档 → 文本切分 → 向量化 → Chroma 入库全流程

#### 3. 审查引擎 LLM + RAG 升级（`review_service.py`）

| 组件 | Week 1 | Week 2 |
|---|---|---|
| 风险分析 | 关键词模式匹配（7 条规则） | `init_chat_model` (DeepSeek) + RAG 证据注入 |
| 证据来源 | mock 随机相似度 | 真实 Chroma 向量检索 + 相似度分数 |
| LLM 接入 | 无 | DeepSeek Chat（OpenAI 兼容接口） |
| 失败处理 | 无 | JSON 解析失败重试 1 次 → 回退关键词规则 |

关键实现:
- `_llm_review()` — `init_chat_model(model_provider="openai")` → DeepSeek + PromptTemplate + StrOutputParser → 结构化 JSON
- `_retrieve_evidence()` — 从 RAG 引擎检索相关知识片段
- `_build_evidence()` — 替换 `_generate_mock_evidence`，真实向量检索结果
- 保留 `_match_risks` 和 `RISK_PATTERNS` 作为 LLM 失败时的兜底
- SSE 流式框架不变，移除 `asyncio.sleep(0.3)` mock 延迟

#### 4. 配置增强（`core/config.py`）

- 新增 Chat 模型配置字段：`api_key`、`base_url`、`model`
- 嵌入模型与 Chat 模型分离：千问做嵌入，DeepSeek 做审查
- 移除未使用的 `qwen_chat_model`

#### 5. 新增依赖

```
dashscope>=1.20.0          # 千问 DashScope SDK（嵌入模型）
langchain-openai>=0.3.0    # OpenAI 兼容 Chat 接口（DeepSeek）
```

### Week 2 文件变更

```
修改:
  backend/app/rag/engine.py                    # 占位 → 真实 LangChain 管线 + delete_document
  backend/app/services/review_service.py       # 关键词 → LLM + RAG
  backend/app/services/knowledge_service.py    # mock → 真实 RAG 索引 + delete_document + get_content
  backend/app/core/config.py                   # 新增 Chat 模型配置
  backend/app/schemas/knowledge.py             # has_file / raw_text / content 字段
  backend/app/api/knowledge.py                 # DELETE + GET content 端点
  backend/pyproject.toml                       # 新增 dashscope, langchain-openai

新增:
  docs/superpowers/specs/2026-06-22-week2-rag-review-design.md   # 设计文档
  docs/superpowers/plans/2026-06-22-week2-rag-review.md         # 实现计划
```

#### 知识库 UX 改造 & 文档删除（06/23）

> 提交: `5c260b9` → `60d0276` — 12 commits

**知识库 UX 全面重构:**
- 搜索筛选栏（关键词 + 来源类型过滤）
- 创建弹窗（CreateDocModal）替代独立页面
- 详情弹窗展示文档完整内容
- 可点击卡片替代静态列表
- 索引状态响应式徽标（`computed` 避免缓存）
- 文件上传/索引后自动更新 store
- 上传和创建弹窗增加错误处理

**知识文档删除:**
- `DELETE /api/knowledge/documents/{id}` — 级联删除
- `rag/engine.py`: `delete_document()` Chroma 向量清理
- `knowledge_service.py`: 级联删除 + 审计埋点
- 新增 `KNOWLEDGE_DOCUMENT_DELETED` 审计事件类型（7 → 8 种）
- 前端：卡片 hover 删除按钮 + Teleport 确认弹窗，索引中隐藏防竞态

**知识文档内容查询:**
- `GET /api/knowledge/documents/{id}/content` — 返回文档正文

**涉及文件:** `rag/engine.py`, `services/knowledge_service.py`, `api/knowledge.py`, `schemas/knowledge.py`, `schemas/audit.py`, `KnowledgePage.vue`, `KnowledgeDocCard.vue`, `CreateDocModal.vue`, `stores/knowledge.js`, `utils/api.js`

### Week 2 遗留 / 待优化

| 项目 | 说明 |
|---|---|
| 前端页面 | 尚未开始（Week 3 完成） |
| Chroma 版本警告 | `langchain_community.vectorstores.Chroma` 已 deprecate，后续可迁移到 `langchain-chroma` |
| LLM 审查延迟 | 可通过批量调用 + 缓存优化 |

---

## Week 3（07/06 - 07/12）：报告导出、人工复核、审计留痕、联调演示

> 提交: `610bb53` → `f9273c0` — 10 commits（后端 5 + 前端 2 + docs 3）

### 已完成功能

#### 1. 审计留痕服务

- **`schemas/audit.py`**: `AuditEventType` 枚举（6 种事件）+ `AuditLog` 模型
- **`services/audit_service.py`**: 追加写入 + 多条件筛选 + 分页查询
- **`api/audit.py`**: `GET /api/audit-logs` 端点，支持 contract_id / event_type / actor_id 筛选 + 分页
- 埋点覆盖: 审查任务创建/完成/失败 + 复核结果/清单更新 + 报告生成
- 存储: `mock/audit_logs.json`（只追加，不修改不删除）

#### 2. 人工复核增强

- **`schemas/review.py` / `schemas/checklist.py`**: 新增 `reviewer_id` 字段
- **`services/review_service.py`**: 新增 `_check_role_permission()` 角色校验
  - USER-001(法务) / USER-002(采购) / USER-003(财务) / USER-004(管理员)
  - 校验失败返回 403
- **`api/review.py`**: PATCH 端点接入角色校验 + 审计埋点
- `PATCH /api/review-results/{id}` — 人工复核（含 reviewer_id + 角色校验）
- `PATCH /api/checklists/{item_id}` — 更新清单项状态（含 reviewer_id + 角色校验 + note）

#### 3. 报告导出服务

- **`schemas/report.py`**: `ReportFormat`(md/docx) + `ReportStatus`(处理中/已完成/失败) + `ReportTaskResponse`
- **`services/report_service.py`**: 异步报告生成（`asyncio.create_task` fire-and-forget）
  - Markdown 简洁版: 合同概况 → 风险统计 → 高风险条款 → 角色清单摘要 → 证据来源
  - Word 完整版: 封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色审查清单 + 人工复核记录 + 证据来源清单（含分页）
- **`api/report.py`**: POST 创建任务 / GET 查询状态 / GET 下载文件 / GET 合同报告列表
- 存储: `backend/reports/` 目录

#### 4. 前端全栈实现（50 文件，构建零错误）

> 构建: Vite 6.4, 1583 modules, 0 errors

**技术栈**: Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 + @phosphor-icons/vue

**文件结构 (42 源文件)**:
```
frontend/src/
  App.vue, main.js, style.css
  router/index.js                          # 8 条路由 (含 404)
  stores/                                  # 7 个 Pinia stores
    user, contracts, review, checklist, knowledge, reports, audit
  utils/
    api.js                                 # fetch 封装 (17 API 端点)
    sse.js                                 # SSE EventSource 助手
  components/                              # 20 个共享组件
    AppLayout, Sidebar, Toast, EmptyState, SkeletonCard, SkeletonTable,
    SearchBar, ContractCard, ContractInfoBar, ClauseList, ClausePanel,
    ReviewProgressBar, ReviewDetailPanel, RoleTabNav, ChecklistRow,
    DocUploadZone, KnowledgeDocCard, ReportCard, AuditFilterBar
  views/                                   # 11 个页面
    ContractListPage, ContractNewPage, ContractDetailPage,
    ClausesTab, ReviewTab, ChecklistTab, ReportsTab,
    KnowledgePage, ReportsPage, AuditLogPage, NotFoundPage
```

**页面覆盖**:

| 路由 | 页面 | 核心功能 |
|---|---|---|
| `/contracts` | 合同列表 | 搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标 + 骨架屏/空状态/错误态 |
| `/contracts/new` | 新建合同 | 表单 (标题/品类/类型/相对方) + 验证 + 错误 Toast |
| `/contracts/:id` | 合同详情 | 4 Tab: 条款/审查结果/角色清单/报告 + 文本录入/文件上传 |
|  - `clauses` | 条款 Tab | 左右分栏 (列表 + 详情原文) |
|  - `review` | 审查 Tab | SSE 进度条 + 条款面板 + 审查详情 (风险/建议/证据/复核) |
|  - `checklist` | 清单 Tab | 法务/采购/财务三角色切换 + 行内复核 (状态/备注) |
|  - `reports` | 报告 Tab | Markdown/Word 生成 + 下载 |
| `/knowledge` | 知识库 | 拖拽上传区 + 文档创建 + 文件上传 + 索引操作 |
| `/reports` | 报告中心 | 引导入口 |
| `/audit-logs` | 审计日志 | 筛选栏 + 表格 + 分页 |

**设计系统**: Apple 风格毛玻璃面板 (`glass-panel`)，低饱和蓝 (`#7ba5c4`)，system-ui / PingFang SC 字体，统一 12/16px 圆角系统，全部页面覆盖 loading / empty / error 三态

#### 5. 新增/修改文件

```
新增 backend (6):
  backend/app/schemas/audit.py
  backend/app/schemas/report.py
  backend/app/services/audit_service.py
  backend/app/services/report_service.py
  backend/app/api/audit.py
  backend/app/api/report.py

修改 backend (5):
  backend/app/main.py                     — 注册 audit / report 路由
  backend/app/schemas/review.py           — 新增 reviewer_id
  backend/app/schemas/checklist.py        — 新增 reviewer_id
  backend/app/api/review.py               — 角色校验 + 审计埋点 + note 修复
  backend/app/services/review_service.py  — 审计埋点 + 角色校验方法

新增 frontend (50): 完整 Vue3 前端项目
```

#### 报告仪表盘 & 合同删除（06/22 晚）

> 提交: `650553a` → `32c5ca0` — 13 commits

- **报告仪表盘** (`views/ReportsPage.vue`):
  - 4 个统计卡片（总报告 / 已完成 / 处理中 / 失败）
  - 按状态和合同筛选 + 报告列表
  - 新增 `GET /api/reports` 聚合端点 + `report_service.get_all_reports()`
- **合同删除** (`DELETE /api/contracts/{id}`):
  - `contract_service.delete_contract()`: 合同 + 条款 + 审查任务/结果 + 清单 + 报告任务/文件
  - 审计日志保留，新增 `contract_deleted` 事件类型
  - 前端: `ContractCard.vue` hover 删除按钮 + Teleport 确认弹窗
- 涉及 10 个文件（6 后端 + 4 前端）

#### 人工复核 → 清单联动 & 审查-清单融合（06/23）

> 提交: `723f017` → `2b6c779` — 10 commits

**人工复核 → 清单联动:**
- `_auto_confirm_checklist()`: 审查确认后自动更新关联清单项
- 角色内容过滤：法务/采购/财务各自只看到需确认的清单项
- 修复单角色清单分配（消除跨角色重叠，LLM 强制单角色归属）

**审查 Tab 内融合角色清单:**
- `ReviewDetailPanel.vue`: 审查详情面板底部内嵌关联清单项
- 可切换角色 Tab 查看清单，支持行内确认/备注
- 审查按钮改为所有风险等级可见，确认后锁定防重复操作
- 新增 `deep: true` watch 修复确认后面板数据同步

**涉及文件:** `services/review_service.py`, `stores/checklist.js`, `stores/review.js`, `ReviewDetailPanel.vue`, `ChecklistRow.vue`, `RoleTabNav.vue`

### Week 3 遗留 / 待优化

| 项目 | 说明 |
|---|---|
| 端到端联调 | 前后端可独立构建运行，在同一环境启动联调验证通过 |
| Chroma 版本警告 | `langchain_community.vectorstores.Chroma` 已 deprecate，后续可迁移到 `langchain-chroma` |
| LLM 审查延迟 | 可通过批量调用进一步优化 |
| 移动端适配 | 已使用 md: 响应式断点，但未进行真机测试 |

---

## 环境与运行

### 启动命令

```bash
# 后端
cd backend
cp .env.example .env    # 编辑 .env 填写 API Key
uv sync --dev
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 前端（Week 3）
cd frontend
pnpm install
pnpm dev --host 127.0.0.1 --port 5173
```

### 环境变量（backend/.env）

```env
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=8000

# 千问嵌入模型（DashScope）
QWEN_API_KEY=<千问 API Key>
QWEN_EMBEDDING_MODEL=text-embedding-v2

# Chat 模型（DeepSeek）
API_KEY=<DeepSeek API Key>
BASE_URL=https://api.deepseek.com
MODEL=deepseek-v4-flash

CHROMA_PERSIST_DIR=chroma
MOCK_DATA_DIR=mock
SSE_HEARTBEAT_SECONDS=15
```

### API 端点总览

| 方法 | 路径 | 说明 | 状态 |
|---|---|---|---|
| GET | `/api/health` | 健康检查 | ✅ |
| POST | `/api/contracts` | 创建合同 | ✅ |
| GET | `/api/contracts` | 合同列表 | ✅ |
| DELETE | `/api/contracts/{id}` | 级联删除合同 | ✅ |
| POST | `/api/contracts/{id}/text` | 粘贴合同文本 | ✅ |
| POST | `/api/contracts/{id}/upload` | 上传合同文件 | ✅ |
| GET | `/api/contracts/{id}/clauses` | 查询条款列表 | ✅ |
| POST | `/api/contracts/{id}/review-tasks` | 创建审查任务 | ✅ |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE | ✅ |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 | ✅ |
| GET | `/api/contracts/{id}/checklists` | 查询角色清单 | ✅ |
| POST | `/api/knowledge/documents` | 导入知识文档 | ✅ |
| GET | `/api/knowledge/documents` | 知识文档列表 | ✅ |
| DELETE | `/api/knowledge/documents/{id}` | 删除知识文档（级联 Chroma 清理） | ✅ |
| GET | `/api/knowledge/documents/{id}/content` | 查询文档正文 | ✅ |
| POST | `/api/knowledge/documents/{id}/upload` | 上传知识文件 | ✅ |
| POST | `/api/knowledge/documents/{id}/index` | 索引知识文档 | ✅ |
| PATCH | `/api/review-results/{id}` | 人工复核（含角色校验+审计埋点） | ✅ |
| PATCH | `/api/checklists/{item_id}` | 更新清单项（含角色校验+note） | ✅ |
| GET | `/api/audit-logs` | 审计日志查询 | ✅ |
| POST | `/api/contracts/{id}/reports` | 创建报告生成任务 | ✅ |
| GET | `/api/reports` | 全局报告聚合（仪表盘） | ✅ |
| GET | `/api/reports/{id}` | 查询报告状态 | ✅ |
| GET | `/api/reports/{id}/download` | 下载报告文件 | ✅ |

### 技术栈

| 模块 | 技术 |
|---|---|
| 前端 | Vue3 + Vite + Pinia + vue-router |
| 后端 | Python 3.13 + FastAPI |
| Chat 模型 | DeepSeek（OpenAI 兼容接口） |
| 嵌入模型 | 千问 DashScope |
| RAG 编排 | LangChain + LangChain-community |
| 向量数据库 | Chroma |
| 流式输出 | SSE（sse-starlette + EventSource） |
| 文档解析 | python-docx, pypdf |
| 前端包管理 | pnpm |
| 后端包管理 | uv |
