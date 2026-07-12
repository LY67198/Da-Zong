# 大宗商品交易合同风险审查系统 — 三周开发进度

版本：v0.2.0
最后更新：2026-06-24
当前分支：`dev`（已合并到 `main`）

## 总体进度

| 周次 | 日期 | 主题 | 状态 |
|---|---|---|---|
| Week 1 | 06/22 - 06/28 | 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环、异步存储重写、审查并发优化 | ✅ 已完成 |
| Week 2 | 06/29 - 07/05 | RAG 知识库 + LLM 审查引擎升级、RAG 管线升级（BM25+RRF+Rerank+Ragas）、前端全栈开发、审查-清单融合 | ✅ 已完成 |
| Week 3 | 07/06 - 07/12 | 报告导出、人工复核、审计留痕、SSE 弹性恢复、RAG 证据修复、角色权限控制、失败重审、项目清理与数据扩充 | ✅ 已完成 |

---

## Week 1（06/22 - 06/28）：基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环

> 提交: `6cd8d0b` 起 — 45+ files, 6581+ lines
> 全部 13 个 Python 文件已添加中文注释和完整类型注解

### 1. 项目基础架构

- FastAPI 后端框架，含 CORS 中间件和生命周期管理
- pydantic-settings 配置管理，从 `.env` 读取环境变量
- Mock JSON 数据持久化层，替代业务数据库
- 演示种子数据：4 个用户（法务/采购/财务/管理员）、1 份示例合同、3 份知识文档

### 2. 合同录入

- `POST /api/contracts` — 创建合同（标题、商品类型、合同类型、相对方）
- `GET /api/contracts` — 合同列表
- `POST /api/contracts/{id}/text` — 粘贴合同文本，自动触发条款拆分
- `POST /api/contracts/{id}/upload` — 上传合同文件（.txt / .docx / .pdf）

### 3. 条款拆分引擎

- 正则表达式段落级拆分，基于标题编号和空行切分
- 关键词评分条款分类（10 类）：主体与资质、标的与数量、价格与结算、交付与验收、质量与违约、发票与税务、担保与保证金、争议解决、不可抗力、其他
- 保留条款顺序、原文、位置和条款类型
- `GET /api/contracts/{id}/clauses` — 查询条款列表

### 4. 初版风险审查

- 7 条预定义风险匹配模式（概不负责、最终解释权、无条件付款、预付款、违约金、不可抗力、仲裁诉讼管辖）
- 关键词命中触发风险 → 输出风险等级 / 类型 / 问题说明 / 修改建议
- 无关键词命中时根据条款类型给出默认风险评估
- 模拟 RAG 证据来源
- `POST /api/contracts/{id}/review-tasks` — 创建审查任务
- `GET /api/contracts/{id}/review-results` — 查询审查结果

### 5. SSE 流式输出

- `SSEManager` — 基于 `asyncio.Queue` 的发布/订阅模型
- 每个审查任务独立队列，30 秒无消息自动 heartbeat 保活
- 事件类型：`task_started` → `clause_started` → `clause_completed` (× N) → `task_completed`
- `GET /api/review-tasks/{id}/events` — SSE 订阅端点

### 6. 多角色审查清单

- 自动生成法务 / 采购 / 财务三侧审查清单
- 清单项关联合同条款和风险等级
- 支持复核状态：待确认、已确认、需修改、不适用
- `GET /api/contracts/{id}/checklists` — 查询角色清单

### 7. 知识库 API 占位

- `POST /api/knowledge/documents` — 创建知识文档
- `POST /api/knowledge/documents/{id}/upload` — 上传知识文件
- `POST /api/knowledge/documents/{id}/index` — 索引占位（mock 段落计数）

### 8. 异步存储重写

- **`mock/data.py`**: MockDataStore 重写为 AsyncMockDataStore
  - 内存缓存（首次读取后驻留，后续读零 I/O）
  - `asyncio.Lock` 保护写操作
  - `asyncio.to_thread` 异步刷盘到 JSON
- 所有后端方法改为 async/await：合约/审查/知识库/审计/报告 5 个 service + seed/lifespan
- API 端点全部改为 `async def`
- **效果**: 审查 41 条款从 230s 降至 51s（4.5x 提升）

### 9. 审查并发化 & SSE 修复

- `run_review_task()`: `asyncio.gather` + `Semaphore(5)` 并发，41 条款从 120s 降至 ~25s
- LLM model 单例化 + 30s 超时
- SSE progress_update 事件：前端 handler 对齐后端实际数据格式，新增 statusMessage 实时反馈
- 修复进度条超 100%（重复计数已完成条款）
- 修复 Checklist 空列渲染（字段名不匹配）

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
```

### Week 1 遗留 → Week 2 承接

| 项目 | 说明 |
|---|---|
| RAG 知识库 | 引擎和方法均为占位，检索返回空列表 |
| 审查证据 | 使用 mock 随机相似度数据，非真实向量检索 |
| LLM 审查 | 使用关键词规则匹配，未接入大模型 |
| 前端页面 | 尚未开始 |

---

## Week 2（06/29 - 07/05）：RAG 知识库 + LLM 审查引擎升级、RAG 管线升级、前端全栈、审查-清单融合

### 1. RAG 引擎升级（`rag/engine.py`）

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
- `retrieve(query, top_k)` — 语义检索，无过滤全量检索
- `index_document(doc_id, title, source_type, chunks)` — 文本切分（chunk_size=1000, overlap=200）+ 向量化入库
- `delete_document(doc_id)` — Chroma 向量级联清理
- 全局 `rag_engine` 单例，在应用启动时初始化

### 2. 审查引擎 LLM + RAG 升级（`review_service.py`）

| 组件 | Week 1 | Week 2 |
|---|---|---|
| 风险分析 | 关键词模式匹配（7 条规则） | `init_chat_model` (DeepSeek) + RAG 证据注入 |
| 证据来源 | mock 随机相似度 | 真实 Chroma 向量检索 + 相似度分数 |
| LLM 接入 | 无 | DeepSeek Chat（OpenAI 兼容接口） |
| 失败处理 | 无 | JSON 解析失败重试 1 次 → 回退关键词规则 |

关键实现:
- `_llm_review()` — `init_chat_model(model_provider="openai")` → DeepSeek + PromptTemplate + StrOutputParser → 结构化 JSON（异步 `ainvoke`）
- `_retrieve_evidence()` — 从 RAG 引擎异步检索（`asyncio.to_thread`）
- `_build_evidence()` — 替换 mock 随机数据，真实向量检索结果
- 保留 `_match_risks` 和 `RISK_PATTERNS` 作为 LLM 失败时的兜底
- `run_review_task()`: 并发审查 — `asyncio.gather` + `Semaphore(5)` 控制同时最多 5 条 LLM 调用

### 3. 知识库服务升级 & UX 改造

**服务层接入真实 RAG：**
- `index_document()` 从 mock 段落计数改为调用 `rag_engine.index_document()`
- `delete_document()`: 级联删除 Chroma 向量 + 审计埋点
- `get_document_content()`: 文档正文查询（`GET /api/knowledge/documents/{id}/content`）
- 新增 `KNOWLEDGE_DOCUMENT_DELETED` 审计事件类型（7 → 8 种）

**前端知识库 UX 全面重构：**
- 搜索筛选栏（关键词 + 来源类型过滤）
- 创建弹窗（CreateDocModal）替代独立页面
- 详情弹窗展示文档完整内容
- 可点击卡片替代静态列表
- 索引状态响应式徽标（`computed` 避免缓存）
- 文件上传/索引后自动更新 store，新增 `has_file` 计算字段
- 卡片 hover 删除按钮 + Teleport 确认弹窗，索引中隐藏防竞态
- 上传和创建弹窗增加错误处理

**涉及文件:** `rag/engine.py`, `services/knowledge_service.py`, `api/knowledge.py`, `schemas/knowledge.py`, `schemas/audit.py`, `KnowledgePage.vue`, `KnowledgeDocCard.vue`, `CreateDocModal.vue`, `stores/knowledge.js`, `utils/api.js`

### 4. RAG 检索管线升级：BM25 + RRF + DashScope 重排序 + Ragas 评估

**将 `rag/engine.py` 拆分为 4 个模块：**

| 模块 | 文件 | 职责 |
|---|---|---|
| Chroma 检索器 | `rag/retrievers.py` | Chroma 稠密检索（语义相似度），统一 `RetrievalHit` 输出 |
| BM25 检索器 | `rag/retrievers.py` | BM25 稀疏检索（关键词匹配），直接使用 `rank_bm25.BM25Okapi` + 中文按字符分词 |
| RRF 融合 | `rag/fusion.py` | k=60 Reciprocal Rank Fusion 去重合并双路结果 |
| DashScope 重排序 | `rag/reranker.py` | `qwen3-rerank` 模型对融合候选集精排，截断 top_k=3 |
| 管线协调器 | `rag/engine.py` | 串联双路检索 → RRF → 重排序，统一对外接口 |

**关键特性：**
- **双路检索：** BM25 稀疏检索（关键词匹配）+ Chroma 稠密检索（语义相似度），各召回 10 条
- **向后兼容：** `retrieve()` 签名和返回格式不变，`review_service.py` 零改动
- **优雅降级：** BM25/Chroma/Rerank 任一环节失败不影响审查，回退到可用结果
- **Ragas 评估：** 12 条手写评测数据 + 对比脚本（Chroma-Only vs 升级后管线），计算 MRR/Hit@3

**评估结果（34 chunks / 7 docs）：**

| | Chroma-Only | BM25+RRF+Rerank |
|---|---|---|
| 平均 MRR | 0.569 | 0.542 |
| Hit@3 | 8/12 (66.7%) | 7/12 (58.3%) |

- 升级管线胜 2 场（银行承兑汇票关键词命中、违约金精确匹配），负 2 场，平 8 场
- BM25 在小 KB 下噪声与收益相抵，管线在大规模 KB 下才能充分体现互补优势

**新增依赖：** `rank-bm25`、`ragas>=0.3.0`（dev）

**新增文件：**
```
backend/app/rag/retrievers.py              — ChromaRetriever + BM25Retriever
backend/app/rag/fusion.py                  — RetrievalHit + rrf_fusion()
backend/app/rag/reranker.py                — DashScopeReranker
backend/tests/eval_data.json               — 12 条 Ragas 评测数据
backend/tests/test_rag_evaluation.py       — 升级前后对比评测脚本
```

**修改文件：**
```
backend/app/rag/engine.py                  — 重构为管线协调器
backend/pyproject.toml                     — 新增 rank-bm25, ragas 依赖
```

### 5. RAG 管线修复与知识库扩充

**修复 1 — Reranker 模型不可用：**
- **根因**: `gte-rerank` 模型在 DashScope API 中不可用，12/12 评测样本触发降级
- **修复**: 模型切换为 `qwen3-rerank`，从 `settings.qwen_rank_model` 读取；降级日志改为输出异常详情

**修复 2 — BM25 分数全为零：**
- **根因**: LangChain `BM25Retriever` 封装不返回 `bm25_score`
- **修复**: 重写 `BM25Retriever`，直接使用 `rank_bm25.BM25Okapi` + `get_scores()` 计算真实 BM25 分数；新增 `_tokenize()` 中文按字符 + 连续字母数字混合分词

**修复 3 — 相似度分数显示异常（145%）：**
- **根因**: Chroma 返回 L2 距离但前端当余弦相似度显示
- **修复**: `rag/engine.py:85` — L2 距离转为 0-1 相似度：`1/(1+distance)`

**知识库扩充：**
- 新增 6 份基于真实官方来源的知识文档（KD-0004 ~ KD-0013）：
  - KD-0004: 钢材产品质量标准与验收规范汇编（GB/T 14977 等）
  - KD-0005: 大宗商品支付结算与票据管理合规指引
  - KD-0006: 大宗商品定价机制与价格风险管理实务
  - KD-0007: 合同担保与履约保证金制度法律适用指引
  - KD-0008: 合同违约责任与解除法律适用实务
  - KD-0009: 大宗商品货物交付与运输风险管控指引
  - KD-0010: 国资委"十不准"贸易合规解读与实操指南（国资发财评规〔2023〕74号）
  - KD-0011: 国内贸易交易指引（2026）核心审查要点（商务部+17家协会联合发布）
  - KD-0012: 大宗商品贸易仓单管理与货权风险防控实务（民法典+GB/T 30332+真实案例）
  - KD-0013: 大宗商品合同风险全生命周期管理规范（T/GXDSL 233-2025）
- KB 从 34 chunks / 7 份文档扩展至 **68 chunks / 13 份文档**
- `expand_kb.py` 一键索引全部文档并同步到 `knowledge_documents.json`，前端直接可见

**评测数据更新：**
- `tests/eval_data.json`: 12 条 reference 全部替换为 KB 中实际存在的文本，消除"查不到"导致的虚假低分

### 6. 前端全栈实现（50+ 源文件，构建零错误）

> 构建: Vite 6.4, 1583+ modules, 0 errors
> 设计文档: `docs/superpowers/specs/2026-06-22-frontend-design.md`
> 实现计划: `docs/superpowers/plans/2026-06-22-frontend.md`

**技术栈**: Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 + @phosphor-icons/vue

**文件结构:**
```
frontend/src/
  App.vue, main.js, style.css
  router/index.js                          # 8 条路由 (含 404)
  stores/                                  # 7 个 Pinia stores
    user, contracts, review, checklist, knowledge, reports, audit
  utils/
    api.js                                 # fetch 封装 (20+ API 端点)
    sse.js                                 # SSE EventSource 助手（含 state_sync 事件）
  components/                              # 20+ 个共享组件
    AppLayout, Sidebar, Toast, EmptyState, SkeletonCard, SkeletonTable,
    SearchBar, ContractCard, ContractInfoBar, ClauseList, ClausePanel,
    ReviewProgressBar, ReviewDetailPanel, RoleTabNav, ChecklistRow,
    KnowledgeDocCard, CreateDocModal, ReportCard, AuditFilterBar
  views/                                   # 11 个页面
    ContractListPage, ContractNewPage, ContractDetailPage,
    ClausesTab, ReviewTab, ChecklistTab, ReportsTab,
    KnowledgePage, ReportsPage, AuditLogPage, NotFoundPage
```

**页面覆盖:**

| 路由 | 页面 | 核心功能 |
|---|---|---|
| `/contracts` | 合同列表 | 搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标 + 删除 + 骨架屏/空状态/错误态 |
| `/contracts/new` | 新建合同 | 表单 (标题/品类/类型/相对方) + 验证 + 错误 Toast |
| `/contracts/:id` | 合同详情 | 4 Tab: 条款/审查结果（含清单）/角色清单/报告 + 文本录入/文件上传 |
| `/knowledge` | 知识库 | 搜索筛选 + 创建弹窗 + 详情弹窗 + 卡片操作（上传/索引/删除） |
| `/reports` | 报告仪表盘 | 统计卡片 + 筛选 + 报告列表 + 下载 |
| `/audit-logs` | 审计日志 | 筛选 + 表格 + 分页 |

**设计系统**: Apple 风格毛玻璃面板 (`glass-panel`)，低饱和蓝 (`#7ba5c4`)，system-ui / PingFang SC 字体，统一 12/16px 圆角系统，全部页面覆盖 loading / empty / error 三态

### 7. RAG 证据 SSE 实时展示

- **`clause_completed` SSE 事件新增 `compliance_basis` 字段**: RAG 检索证据随审查结果实时推送
  - 后端 `review_service.py`: SSE 事件负载包含 `compliance_basis` 和 `role_checklist`
  - 前端 `stores/review.js`: `onClauseCompleted` 从 SSE 数据解析证据和清单
  - 前端 `ClausePanel.vue`: 条款列表项新增证据数量徽标（"N条依据"），点击在 ReviewDetailPanel 查看详情
- 设计文档: `docs/superpowers/specs/2026-06-23-rag-evidence-sse-design.md`
- 实现计划: `docs/superpowers/plans/2026-06-23-rag-evidence-sse.md`

### 8. 审查-清单融合

- **人工复核 → 清单联动**: 审查确认后自动更新关联清单项状态
  - `_auto_confirm_checklist()`: 角色内容过滤，法务/采购/财务各自只看到需确认的清单项
- **单角色清单分配修复**: 消除跨角色清单项重叠，LLM 生成时强制单角色归属
- **审查 Tab 内融合清单** (`ReviewDetailPanel.vue`):
  - 审查详情面板底部内嵌关联清单项
  - 可切换角色 Tab 查看，支持行内确认/备注
  - 审查按钮改为所有风险等级可见，确认后锁定防止重复操作
  - 新增 `deep: true` watch 修复审查确认后面板数据同步

### 9. 配置增强

- 新增 Chat 模型配置字段：`api_key`、`base_url`、`model`
- 新增 `qwen_rank_model` 配置项，默认值 `qwen3-rerank`
- 嵌入模型与 Chat 模型分离：千问做嵌入，DeepSeek 做审查

### Week 2 遗留 → Week 3 承接

| 项目 | 说明 |
|---|---|
| 审计留痕 | 服务尚未实现 |
| 人工复核 | reviewer_id 和角色校验尚未接入 |
| 报告导出 | md/docx 双格式尚未实现 |
| SSE 稳定性 | 断线重连、服务器重启后状态恢复待解决 |
| RAG 证据稳定性 | clause_type 过滤无效、RAG/LLM 异常株连待修复 |
| 权限控制 | 角色用户操作按钮尚未限制 |

---

## Week 3（07/06 - 07/12）：报告导出、人工复核、审计留痕、稳定修复、权限控制、项目收尾

### 1. 审计留痕服务

- **`schemas/audit.py`**: `AuditEventType` 枚举（8 种事件）+ `AuditLog` 模型
- **`services/audit_service.py`**: 追加写入 + 多条件筛选 + 分页查询
- **`api/audit.py`**: `GET /api/audit-logs` 端点，支持 contract_id / event_type / actor_id 筛选 + 分页
- 埋点覆盖: 审查任务创建/完成/失败 + 复核结果/清单更新 + 报告生成 + 合同删除 + 知识文档删除
- 存储: `mock/audit_logs.json`（只追加，不修改不删除）— 当前 68 条记录

### 2. 人工复核增强

- **`schemas/review.py` / `schemas/checklist.py`**: 新增 `reviewer_id` 字段
- **`services/review_service.py`**: 新增 `_check_role_permission()` 角色校验
  - USER-001(法务) / USER-002(采购) / USER-003(财务) / USER-004(管理员)
  - 校验失败返回 403
- **`api/review.py`**: PATCH 端点接入角色校验 + 审计埋点 + checklist note 修复
- `PATCH /api/review-results/{id}` — 人工复核（含 reviewer_id + 角色校验）
- `PATCH /api/checklists/{item_id}` — 更新清单项状态（含 reviewer_id + 角色校验 + note）

### 3. 报告导出服务

- **`schemas/report.py`**: `ReportFormat`(md/docx) + `ReportStatus`(处理中/已完成/失败) + `ReportTaskResponse`
- **`services/report_service.py`**: 异步报告生成（`asyncio.create_task` fire-and-forget）
  - Markdown 简洁版: 合同概况 → 风险统计 → 高风险条款 → 角色清单摘要 → 证据来源
  - Word 完整版: 封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色审查清单 + 人工复核记录 + 证据来源清单（含分页）
- **`api/report.py`**: POST 创建任务 / GET 查询状态 / GET 下载文件 / GET 合同报告列表 / GET 全局聚合
- 存储: `backend/reports/` 目录

**新增文件：**
```
backend/app/schemas/audit.py
backend/app/schemas/report.py
backend/app/services/audit_service.py
backend/app/services/report_service.py
backend/app/api/audit.py
backend/app/api/report.py
```

**修改文件：**
```
backend/app/main.py                     — 注册 audit / report 路由
backend/app/schemas/review.py           — 新增 reviewer_id
backend/app/schemas/checklist.py        — 新增 reviewer_id
backend/app/api/review.py               — 角色校验 + 审计埋点 + note 修复
backend/app/services/review_service.py  — 审计埋点 + 角色校验方法
```

### 4. 报告仪表盘 & 合同删除

- **报告仪表盘** (`views/ReportsPage.vue`):
  - 4 个统计卡片（总报告 / 已完成 / 处理中 / 失败）
  - 按状态和合同筛选 + 报告列表
  - 新增 `GET /api/reports` 聚合端点（`report_service.get_all_reports()`）
- **合同删除** (`DELETE /api/contracts/{id}`):
  - `contract_service.delete_contract()`: 合同 + 条款 + 审查任务/结果 + 清单 + 报告任务/文件
  - 审计日志保留，新增 `contract_deleted` 事件类型
  - 前端: `ContractCard.vue` hover 删除按钮 + Teleport 确认弹窗
- 涉及 10 个文件（6 后端 + 4 前端）

### 5. SSE 弹性恢复 & 重复任务防护

**Bug 1 — 审查任务卡在"审查中"状态：**
- **根因**: `asyncio.create_task` fire-and-forget 在服务器重启后丢失 + SSE 重连后前端状态丢失
- **修复**:
  - SSE 订阅时先推送 `state_sync` 事件（含当前进度 + 已完成结果），前端重连后恢复完整状态
  - 新增 `POST /api/contracts/{id}/review-tasks/ensure` 幂等端点，页面刷新时复用现有任务
  - `main.py`: lifespan startup 调用 `recover_orphaned_tasks()` 将遗留的"审查中"任务标记为失败
  - 前端 `utils/sse.js`: 新增 `state_sync` 事件监听
  - 前端 `stores/review.js`: `onStateSync` 从服务端恢复进度和结果列表，含去重逻辑

**Bug 2 — 同一合同重复创建审查任务导致计数器错乱：**
- **根因**: `create_review_task` 不检查是否有已运行任务，多个并发任务操作同一批条款
- **修复**:
  - `create_review_task` 创建前检查活跃任务，有则返回 None
  - 原端点返回 409（冲突），新增 `/ensure` 端点复用现有任务
  - 前端 `stores/review.js`: 处理 409 状态码 + 回退到 ensure 端点

**Bug 3 — ensure 端点自动创建任务导致审查数据丢失 + 自动审查：**
- **根因**: `ensure_review_task` 在没有活跃任务时自动创建新任务 → `create_review_task` 先删除所有旧审查结果 → 数据丢失；同时自动触发审查
- **修复**: `ensure` 不再创建新任务，返回 404；前端 `resumeIfRunning` 捕获错误，只调 `fetchResults` 加载已有数据

### 6. RAG 证据修复

**Bug 1 — RAG 证据来源不显示：**
- **根因**: `retrieve()` 按 `clause_type` 过滤 Chroma 元数据，但知识文档索引时不含该字段 → 0 结果
- **修复**: 移除无效的 `clause_type` 过滤，统一使用无过滤语义检索；RAG 检索异常时记录 `logging.getLogger("review").warning()` 而非静默吞掉

**Bug 2 — RAG 证据全为空（169 条全 0）：**
- **根因**: `_retrieve_evidence` 与 `_llm_review` 共用一个 try/except，LLM 异常时 `rag_results = []` 清空了证据
- **修复**:
  - `_retrieve_evidence` 改为 async + `asyncio.to_thread` 执行同步 Chroma 检索，不阻塞事件循环
  - RAG 检索和 LLM 审查异常处理分离，各自独立 try/except，互不株连

### 7. 前端状态一致性修复

**Bug 1 — 切换合同时审查状态残留：**
- **根因**: `fetchResults` 只更新 `results`，不重置 `progress`/`statusMessage`/`currentTask`
- **表现**: 从已审查合同切换到未审查合同时，进度条仍显示旧合同的风险统计和 100%
- **修复**: `fetchResults` 返回空结果时重置全部 store 状态

**Bug 2 — SSE 断线后页面切换回来进度卡住：**
- **根因**: `ReviewTab.vue` 离开时 `stopSSE()` 关闭连接，回来时只调 REST `fetchResults`，不重连 SSE
- **修复**:
  - 新增 `resumeIfRunning()` — 通过 ensure 端点检查活跃任务，运行中则重连 SSE
  - `ReviewTab.vue`: `onMounted` 改为调 `resumeIfRunning` 而非仅 `fetchResults`

**Bug 3 — SSE 实时推送缺少 role_checklist 导致角色过滤失效：**
- **根因**: SSE `clause_completed` 事件只传了 `compliance_basis`，没传 `role_checklist`
- **表现**: 审查中 `ClausePanel` 按角色过滤时全部条款被隐藏；审查结束重新拉取才出现
- **修复**: SSE `clause_completed` 新增 `role_checklist` 字段；前端 `onClauseCompleted` 解析时包含 `role_checklist`

### 8. 数据清理与修复

**Mock 数据清理（06/24）：**
- 清理引用已删除合同的孤儿数据：`review_tasks.json` 6→0、`review_results.json` 248→0、`checklists.json` 152→0
- 保留 2 份合同 + 79 条条款，重新发起审查即可重新生成
- 审计日志按"只追加不修改不删除"原则保留

**项目文件清理：**
- 删除根目录 `main.py`、`pyproject.toml`、`uv.lock` — 冗余桩代码和配置
- 删除 `backend/app/review/` — 空目录
- 删除 `backend/da_zong_backend.egg-info/` — pip 安装残留
- 删除 `backend/storage/` — 废弃 Chroma 路径
- 删除 `frontend/dist/` — 构建产物
- 删除全部 `__pycache__/`、`.pytest_cache/`、`.superpowers/brainstorm/`、`.agents/` — 缓存和旧会话数据

**Enum Schema 修复：**
- `CommodityType`: 新增 `铁矿`、`农产品`（6 品类覆盖）
- `KnowledgeSourceType`: 新增 `行业指引`、`标准`
- `ContractStatus`: 新增 `FAILED = "审查失败"`
- 合同数据: `化工` → `化工品`、`购销合同` → `销售合同`（对齐已有 enum 值）

**chunk_count 修正：**
- **根因**: `expand_kb.py` 写死 `"chunk_count": -1`
- **修复**: 新增 `doc_counts` 参数，从 Chroma 元数据统计各文档真实分块数
- 13 份文档 chunk_count 已修正为 3~10

**无明显风险条款不再附带 RAG 证据：**
- `risk_level == "无明显风险"` 时 `evidence = []`，减少前端噪音

**合同样本扩充：**
- 新增 4 份真实合同模板（电解铜/铁矿石/PTA/大豆），覆盖至 7 个品类
- 合同从 2 份扩展至 6 份（79 条 → 369 条条款），覆盖 6 品类

### 9. 角色权限控制

**简化审查流程权限模型：管理员发起审查 + 导出报告，角色用户只管核验。**

| 操作 | 管理员 | 法务/采购/财务 |
|---|---|---|
| 发起审查 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 查看审查结果 | ✅ 全部条款 | ✅ 仅自己角色的条款 |
| 确认/误报/备注 | ✅ | ✅ 仅自己角色的条款 |
| 导出报告 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 新建合同 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 删除合同 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 知识库创建/上传/索引/删除 | ✅ | 灰掉 + tooltip "仅管理员可操作" |
| 知识库查看/下载 | ✅ | ✅ |

**涉及文件（8 个前端组件）：**
```
frontend/src/views/ReviewTab.vue              — "开始审查"按钮
frontend/src/views/ReportsTab.vue             — "生成报告"按钮
frontend/src/views/KnowledgePage.vue          — "+ 创建文档"按钮
frontend/src/views/ContractListPage.vue       — "新建合同"按钮
frontend/src/views/ContractNewPage.vue        — "创建合同"提交按钮
frontend/src/components/KnowledgeDocCard.vue  — 上传/索引/删除按钮
frontend/src/components/ContractCard.vue      — "删除合同"按钮
frontend/src/components/SearchBar.vue          — "新建合同"按钮
```

- 设计文档: `docs/superpowers/specs/2026-06-24-role-based-permission-design.md`
- 实现计划: `docs/superpowers/plans/2026-06-24-role-based-permission.md`

### 10. 审查失败合同重新审查

审查失败的合同（`status === "审查失败"`）现在可以重新审查：
- **无结果时**：显示"审查任务失败，可重新发起审查" + "重新审查"按钮
- **有部分结果时**：结果上方显示琥珀色提示条 + "重新审查"按钮
- 点击后创建新审查任务，清理旧数据和失败状态
- 涉及文件: `frontend/src/views/ReviewTab.vue`

### Week 3 遗留 / 待优化

| 项目 | 说明 |
|---|---|
| Chroma 版本迁移 | `langchain_community.vectorstores.Chroma` 已 deprecate，后续可迁移到 `langchain-chroma` |
| LLM 审查延迟 | 可通过批量调用 + 缓存进一步优化 |
| 移动端适配 | 已使用 md: 响应式断点，但未进行真机测试 |
| 大规模 KB 评测 | 当前 68 chunks 规模下 BM25+RRF 与 Chroma-Only 基本持平，需在更大规模 KB 下重新评估 |
| 生产部署 | 容器化、CI/CD、监控告警等尚未开始 |

---

## 端到端测试

- **后端**: 20+ API 端点全部通过，LLM 审查引擎输出结构化结果（风险等级/建议/改写），三角色清单自动生成，报告 md/docx 双格式导出，合同级联删除 + 审计埋点
- **前端**: Vite 构建零错误（1583+ modules），8 条路由全部返回 200，API 代理正常
- **测试覆盖**: 合同创建 → 文本录入 → 条款拆分 → LLM 审查 → SSE 流式 → 复核 + 角色校验 → 报告生成/下载 → 报告仪表盘 → 合同删除 → 审计日志

### 测试中修复的 Bug 汇总

| Bug | 文件 | 修复 |
|---|---|---|
| `create_contract` 未设置 `status` 默认值，POST 500 | `contract_service.py` | 插入时补齐 `status`、`raw_text` 字段 |
| Word 报告 `dict.get(key, default)` 在值为 `None` 时不生效 | `report_service.py` | 改用 `or` 运算符确保非空字符串 |
| `model_dump()` 未用 `mode="json"` | 4 处 | 统一改为 `model_dump(mode="json")` |
| `.env` 相对路径从 `backend/app/` 启动时找不到 | `core/config.py` | 改用 `Path(__file__).resolve()` 计算绝对路径 |
| 前端报告导出 422 — 请求体缺 `generated_by` | `api.js`, `stores/reports.js`, `ReportsTab.vue` | `createReport` 链路补齐 `generated_by` 参数 |
| 审查串行太慢 — 41 条款约 120s | `review_service.py` | 改为 `asyncio.gather` + `Semaphore(5)` 并发，降到 ~25s |
| SSE 进度始终显示 0/0 — 事件字段名前后端不匹配 | `stores/review.js`, `sse.js`, `ReviewProgressBar.vue` | 前端 handler 对齐后端 SSE 数据格式，新增 statusMessage |
| MockDataStore 同步 I/O 阻塞事件循环 — 41 条款审查 230s | `mock/data.py`（全局） | 重写为 AsyncMockDataStore，降至 51s（4.5x） |
| 审查任务卡在"审查中" — SSE disconnected + 服务器重启 | `api/review.py`, `main.py`, `stores/review.js` 等 | state_sync + ensure 端点 + 孤儿任务恢复 |
| RAG 证据来源不显示 — `clause_type` 过滤无效 | `rag/engine.py`, `services/review_service.py` | 移除过滤，异常记录 warning |
| 重复创建审查任务导致计数器错乱 | `review_service.py`, `api/review.py`, `stores/review.js` | 活跃任务检查 → 409 → ensure 回退 |
| RAG 证据全为空（169 条全 0）— RAG/LLM 异常株连 | `review_service.py` | RAG 异步化 + RAG/LLM 独立 try/except |
| `ContractStatus` 缺少 "审查失败" → 合同列表 500 | `schemas/contract.py` | 新增 `FAILED = "审查失败"` |
| Chroma 残留测试文档 `test-1` 污染证据 | Chroma 向量库 | `rag_engine.delete_document("test-1")` 清理 |
| 相似度分数显示异常（145%）— L2 距离当余弦相似度 | `rag/engine.py`, `ReviewDetailPanel.vue` | L2 → 0-1 相似度转换 |
| Reranker API 不可用 — `gte-rerank` 模型不存在 | `reranker.py`, `config.py` | 切换为 `qwen3-rerank` |
| BM25 分数全为零 — LangChain 封装不返回分数 | `retrievers.py` | 直接使用 `rank_bm25.BM25Okapi` + `get_scores()` |
| 切换合同时审查状态残留 | `stores/review.js` | fetchResults 空结果时重置全部状态 |
| SSE 断线后页面切换回来进度卡住 | `stores/review.js`, `ReviewTab.vue` | resumeIfRunning + SSE 重连 |
| SSE 实时推送缺少 role_checklist 导致角色过滤失效 | `review_service.py`, `stores/review.js` | SSE 事件新增 role_checklist |
| chunk_count 写死 -1 | `expand_kb.py` | Chroma 元数据统计真实分块数 |
| ensure 端点自动创建任务导致数据丢失 | `api/review.py` | ensure 不再自动创建，返回 404 |
| 无明显风险条款附带多余 RAG 证据 | `review_service.py` | risk_level == "无明显风险" 时 evidence = [] |

---

## Mock 数据现状（2026-06-24）

```
backend/
  mock/
    contracts.json          — 6 份合同（覆盖 6 品类，状态"已解析"）
    clauses.json            — 369 条条款
    review_tasks.json       — 运行时生成
    review_results.json     — 运行时生成
    checklists.json         — 运行时生成
    audit_logs.json         — 68 条审计记录（只追加，不修改不删除）
    report_tasks.json       — 运行时生成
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
    PTA购销合同_恒力石化_桐昆集团.txt   — 化工品（ZCE点价+保质期约束）
    大豆进口采购合同_中粮_嘉吉.txt     — 农产品（CBOT点价+FOSFA仲裁）
  knowledge_imports/        — 13 份知识文档源文件 + expand_kb.py 一键索引脚本
```

---

## 环境与运行

### 启动命令

```bash
# 后端
cd backend
cp .env.example .env    # 编辑 .env 填写 API Key
uv sync --dev
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 前端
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
QWEN_RANK_MODEL=qwen3-rerank

# Chat 模型（DeepSeek / OpenAI 兼容接口）
API_KEY=<Chat API Key>
BASE_URL=<Chat Base URL>
MODEL=<Chat Model Name>

CHROMA_PERSIST_DIR=chroma
MOCK_DATA_DIR=mock
SSE_HEARTBEAT_SECONDS=15
```

### 技术栈

| 模块 | 技术 |
|---|---|
| 前端 | Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 |
| 后端 | Python 3.13 + FastAPI |
| Chat 模型 | DeepSeek（OpenAI 兼容接口） |
| 嵌入模型 | 千问 DashScope (text-embedding-v2) |
| 重排序模型 | 千问 DashScope (qwen3-rerank) |
| RAG 编排 | LangChain + LangChain-community + rank-bm25 |
| 向量数据库 | Chroma |
| 流式输出 | SSE（sse-starlette + EventSource） |
| 文档解析 | python-docx, pypdf |
| 前端包管理 | pnpm |
| 后端包管理 | uv |

### API 端点总览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| POST | `/api/contracts` | 创建合同 |
| GET | `/api/contracts` | 合同列表 |
| DELETE | `/api/contracts/{id}` | 级联删除合同 |
| POST | `/api/contracts/{id}/text` | 粘贴合同文本 |
| POST | `/api/contracts/{id}/upload` | 上传合同文件 |
| GET | `/api/contracts/{id}/clauses` | 查询条款列表 |
| POST | `/api/contracts/{id}/review-tasks` | 创建审查任务 |
| POST | `/api/contracts/{id}/review-tasks/ensure` | 幂等查询/复用现有任务 |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE（含 state_sync） |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 |
| GET | `/api/contracts/{id}/checklists` | 查询角色清单 |
| PATCH | `/api/review-results/{id}` | 人工复核（含角色校验） |
| PATCH | `/api/checklists/{item_id}` | 更新清单项（含角色校验 + note） |
| POST | `/api/knowledge/documents` | 创建知识文档 |
| GET | `/api/knowledge/documents` | 知识文档列表 |
| DELETE | `/api/knowledge/documents/{id}` | 删除知识文档（级联 Chroma 清理） |
| GET | `/api/knowledge/documents/{id}/content` | 查询文档正文 |
| POST | `/api/knowledge/documents/{id}/upload` | 上传知识文件 |
| POST | `/api/knowledge/documents/{id}/index` | 索引知识文档 |
| GET | `/api/audit-logs` | 查询审计日志 |
| POST | `/api/contracts/{id}/reports` | 创建报告生成任务 |
| GET | `/api/reports` | 全局报告聚合（仪表盘） |
| GET | `/api/reports/{id}` | 查询报告状态 |
| GET | `/api/reports/{id}/download` | 下载报告文件 |
| GET | `/api/contracts/{id}/reports` | 该合同的所有报告记录 |

### 仓库信息

- 远程仓库: `https://gitee.com/lingering-yesterday/da-zong-project.git`
- 当前分支: `dev`
- 最新提交: `27f7d9f` — feat: add re-review button for failed review contracts（2026-06-24）
- dev 已合并到 main，main 含全部功能
- `.gitignore` 已排除 `.env`、`chroma/`、`.venv/`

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
> 或运行 `cd backend && uv run python knowledge_imports/expand_kb.py` 一键索引全部 13 份文档。

---

## 后续计划

| 优先级 | 项目 | 说明 |
|---|---|---|
| 高 | Chroma 版本迁移 | `langchain_community.vectorstores.Chroma` → `langchain-chroma` |
| 高 | 生产部署准备 | 容器化（Docker）、环境变量管理、构建脚本 |
| 中 | 大规模 KB 评测 | 在更大规模 KB 下重新评估 BM25+RRF+Rerank 管线收益 |
| 中 | 性能优化 | LLM 批量调用、缓存策略、前端 bundle 优化 |
| 低 | 移动端适配 | 真机测试 + 响应式优化 |
| 低 | 安全加固 | API 鉴权、输入验证、速率限制 |
