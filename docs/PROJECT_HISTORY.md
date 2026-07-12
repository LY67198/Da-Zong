# 大宗商品交易合同风险审查系统 — Project History

> **Auto-generated** by `/claude-md-slim` on 2026-06-27.
> This file archives process-level information removed from CLAUDE.md.
> CLAUDE.md now contains only the current, essential project context.
>
> To restore any section back to CLAUDE.md, copy it over and wrap it in:
> `<!-- keep -->` ... `<!-- /keep -->`

---

## 三周开发计划

- **Week 1** (06/22-06/28): 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环、异步存储重写、审查并发优化 ✅ 已完成
- **Week 2** (06/29-07/05): RAG 知识库 + LLM 审查引擎升级、BM25+RRF+Rerank 管线 + Ragas 评估、前端全栈开发、审查-清单融合、知识库扩充 ✅ 已完成
- **Week 3** (07/06-07/12): 报告导出、人工复核、审计留痕、SSE 弹性恢复、RAG 证据修复、角色权限控制、项目清理与数据扩充、失败重审 ✅ 已完成
- **后续**: 生产部署准备、性能优化、大规模 KB 评测、安全加固

---

## 后端 Week 1（✅ 已完成）

- 功能完整可用，运行在 `http://127.0.0.1:8000`
- API 文档: `http://127.0.0.1:8000/docs`
- 合同 CRUD、条款拆分（正则 + 关键词评分）、风险审查（规则模式库 + SSE 流式）
- 全部 13 个 Python 文件已添加中文注释和完整类型注解

### 异步存储重写（2026-06-22）
- `mock/data.py`: MockDataStore 重写为 AsyncMockDataStore
  - 内存缓存 + `asyncio.Lock` + `asyncio.to_thread` 异步刷盘
  - 所有后端方法改为 async/await
  - 审查 41 条款从 230s 降至 51s（4.5x 提升）
- 全局 seed/lifespan 改为异步，合约/审查/知识库/审计/报告 5 个 service 全部异步化

### 审查并发化 & SSE 修复（2026-06-22）
- `run_review_task()`: `asyncio.gather` + `Semaphore(5)` 并发，41 条款从 120s 降到 ~25s
- LLM model 单例化 + 30s 超时
- SSE progress_update 事件：前端 handler 对齐后端数据格式，新增 statusMessage 实时反馈
- 修复进度条超 100%（重复计数已完成条款）
- 修复 Checklist 空列渲染（字段名不匹配）

---

## 后端 Week 2（✅ 已完成 — 2026-06-22）

- **RAG 引擎** (`rag/engine.py`): `DashScopeEmbeddings`（千问）+ `Chroma` 向量库 + `RecursiveCharacterTextSplitter`
- **审查引擎** (`services/review_service.py`): `init_chat_model`（DeepSeek）+ RAG 证据注入
  - `_llm_review()`: DeepSeek Chat + PromptTemplate + StrOutputParser → 结构化 JSON（异步 `ainvoke`）
  - `_retrieve_evidence()`: 从 Chroma 检索相关知识片段
  - `_build_evidence()`: 真实向量检索结果替换 mock 随机数据
  - `run_review_task()`: 并发审查 — `asyncio.gather` + `Semaphore(5)` 控制同时最多 5 条 LLM 调用
  - LLM/JSON 解析失败自动重试 1 次 → 回退 Week 1 关键词规则
- **知识库服务** (`services/knowledge_service.py`): 接入真实 RAG 索引管线
- 新增依赖: `dashscope`, `langchain-openai`

### 知识库 UX 改造（2026-06-23）
- 知识库页面全面重构：搜索筛选栏 + 创建弹窗（CreateDocModal）+ 详情弹窗 + 可点击卡片
- 知识文档卡片支持索引/删除操作，索引中隐藏删除按钮防竞态
- 响应式索引状态徽标（`computed` 替代缓存值）
- 文件上传/索引后自动更新本地 store，新增 `has_file` 计算字段

### 知识文档删除（2026-06-23）
- `DELETE /api/knowledge/documents/{id}` — 级联删除知识文档
- 新增 `KNOWLEDGE_DOCUMENT_DELETED` 审计事件类型（7 → 8 种）
- 前端：卡片 hover 删除按钮 + Teleport 确认弹窗

---

## 后端 Week 3（✅ 已完成 — 2026-06-22）

### 审计留痕服务
- `schemas/audit.py`: `AuditEventType` 枚举（7 种事件）+ `AuditLog` 模型
- `services/audit_service.py`: 追加写入 + 多条件筛选 + 分页查询
- `api/audit.py`: `GET /api/audit-logs` 端点
- 埋点覆盖: 审查任务创建/完成/失败 + 复核结果/清单更新 + 报告生成 + 合同删除
- 存储: `mock/audit_logs.json`（只追加，不修改不删除）

### 人工复核增强
- `schemas/review.py` / `schemas/checklist.py`: 新增 `reviewer_id` 字段
- `services/review_service.py`: 新增 `_check_role_permission()` 角色校验
  - USER-001(法务) / USER-002(采购) / USER-003(财务) / USER-004(管理员)
  - 校验失败返回 403

### 报告导出服务
- `schemas/report.py`: `ReportFormat`(md/docx) + `ReportStatus`(处理中/已完成/失败) + `ReportTaskResponse`
- `services/report_service.py`: 异步报告生成（`asyncio.create_task` fire-and-forget）
  - Markdown 简洁版: 合同概况 → 风险统计 → 高风险条款 → 角色清单摘要 → 证据来源
  - Word 完整版: 封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色审查清单 + 人工复核记录 + 证据来源清单（含分页）
- `api/report.py`: POST 创建任务 / GET 查询状态 / GET 下载文件 / GET 合同报告列表 / GET 全局聚合
- 存储: `backend/reports/` 目录

### 报告仪表盘 & 合同删除（✅ 已完成 — 2026-06-22）
- **报告仪表盘** (`views/ReportsPage.vue`): 全局报告统计 + 筛选 + 列表
  - 4 个统计卡片（总报告 / 已完成 / 处理中 / 失败），按状态和合同筛选
- **合同删除** (`DELETE /api/contracts/{id}`): 级联删除合同及所有关联数据
  - 删除范围：合同 + 条款 + 审查任务/结果 + 清单 + 报告任务/文件
  - 审计日志保留 + 记录 `contract_deleted` 事件

### 审查-清单融合（✅ 已完成 — 2026-06-23）
- **人工复核 → 清单联动**: 审查确认后自动更新关联清单项状态
  - `_auto_confirm_checklist()`: 角色内容过滤，法务/采购/财务各自只看到需确认的清单项
- **单角色清单分配修复**: 消除跨角色清单项重叠，LLM 生成时强制单角色归属
- **审查 Tab 内融合清单** (`ReviewDetailPanel.vue`):
  - 审查详情面板底部内嵌关联清单项
  - 可切换角色 Tab 查看，支持行内确认/备注
  - 审查按钮改为所有风险等级可见，确认后锁定防止重复操作
  - 新增 `deep: true` watch 修复审查确认后面板数据同步

### RAG 证据 SSE 实时展示（✅ 已完成 — 2026-06-23）
- `clause_completed` SSE 事件新增 `compliance_basis` 字段: RAG 检索证据随审查结果实时推送
- 前端 `ClausePanel.vue`: 条款列表项新增证据数量徽标（"N条依据"），点击查看详情

---

## SSE 弹性恢复 + RAG 证据修复 + 重复任务防护（✅ 已完成 — 2026-06-23）

**Bug 1 — 审查任务卡在"审查中"状态：**
- 根因: `asyncio.create_task` fire-and-forget 在服务器重启后丢失 + SSE 重连后前端状态丢失
- 修复: SSE 订阅时先推送 `state_sync` 事件；新增 `/ensure` 幂等端点；启动时恢复孤儿任务

**Bug 2 — RAG 证据来源不显示：**
- 根因: `rag/engine.py:retrieve()` 按 `clause_type` 过滤 Chroma 元数据，但知识文档索引时不含该字段 → 0 结果
- 修复: 移除无效的 `clause_type` 过滤，统一无过滤语义检索
- 二次修复: RAG/LLM 独立 try/except，互不株连

**Bug 3 — 同一合同重复创建审查任务导致计数器错乱：**
- 根因: `create_review_task` 不检查是否有已运行任务
- 修复: 创建前检查活跃任务，API 返回 409，前端回退到 `/ensure`

---

## 前端（✅ 已完成 — 2026-06-23）

**50+ 个源文件，构建零错误 (Vite 6.4, 1583+ modules)**

### 文件结构
```
frontend/src/
  App.vue, main.js, style.css
  router/index.js
  stores/    — user, contracts, review, checklist, knowledge, reports, audit (7)
  utils/     — api.js (fetch wrapper), sse.js (EventSource helper)
  components/ — 20+ 组件
  views/     — 11 页面
```

### 页面覆盖
| 路由 | 页面 | 功能 |
|---|---|---|
| `/contracts` | 合同列表 | 搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标 + 删除 |
| `/contracts/new` | 新建合同 | 表单 (标题/品类/类型/相对方) + 验证 |
| `/contracts/:id` | 合同详情 | Tab: 条款/审查结果（含清单）/角色清单/报告 |
| `/knowledge` | 知识库 | 搜索筛选 + 创建弹窗 + 详情弹窗 + 删除 + 索引 |
| `/reports` | 报告仪表盘 | 统计卡片 + 筛选 + 报告列表 + 下载 |
| `/audit-logs` | 审计日志 | 筛选 + 表格 + 分页 |

---

## Mock 数据（2026-06-24 已清理孤儿数据）

```
backend/
  mock/
    contracts.json          — 6 份合同（覆盖 6 品类，状态"已解析"）
    clauses.json            — 369 条条款
    review_tasks.json       — 运行时生成
    review_results.json     — 运行时生成
    checklists.json         — 重新发起审查即生成
    audit_logs.json         — 68 条审计记录（只追加，不修改不删除）
    report_tasks.json       — 空
    users.json              — 4 个演示用户（法务/采购/财务/管理员）
    knowledge_documents.json — 13 份知识文档
  chroma/
    chroma.sqlite3          — 68 chunks（Qwen embedding → Chroma，13 份文档）
  sample_contracts/         — 7 份示例合同，覆盖 7 品类
  knowledge_imports/        — 知识库文档源文件和扩充脚本
```

---

## 端到端测试（2026-06-22）

- **后端**: 20+ API 端点全部通过，LLM 审查引擎输出结构化结果
- **前端**: Vite 构建零错误（1583 modules），7 条路由全部返回 200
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
| SSE 进度始终显示 0/0 | `stores/review.js`, `sse.js`, `ReviewProgressBar.vue` | 前端 handler 对齐后端实际 SSE 数据格式 |
| MockDataStore 同步 I/O 阻塞事件循环 — 230s | `mock/data.py`（全局） | 重写为 AsyncMockDataStore，降至 51s（4.5x） |
| 审查任务卡在"审查中" | `api/review.py`, `main.py`, `services/review_service.py` | SSE `state_sync` + `/ensure` + 孤儿恢复 |
| RAG 证据来源不显示 | `rag/engine.py`, `services/review_service.py` | 移除 `clause_type` 过滤；RAG/LLM 独立 try/except |
| 重复创建审查任务 | `services/review_service.py`, `api/review.py`, `stores/review.js` | 活跃任务检查 + 409 + `/ensure` 回退 |
| RAG 证据全为空（169 条全 0） | `review_service.py:221-234, 721-742` | `_retrieve_evidence` 异步化；RAG/LLM 独立异常处理 |
| `ContractStatus` 缺少 "审查失败" | `schemas/contract.py:32` | 新增 `FAILED = "审查失败"` |
| Chroma 残留测试文档 `test-1` 污染证据 | Chroma 向量库 | 调用 `rag_engine.delete_document("test-1")` 清理 |
| 相似度分数显示异常（145%） | `rag/engine.py:85`, `ReviewDetailPanel.vue:50` | L2 距离转为 0-1 相似度：`1/(1+distance)` |

---

## RAG 检索管线升级（2026-06-23）

**BM25 + RRF 融合 + DashScope 重排序 + Ragas 评估体系**

- 将 `rag/engine.py` 拆分为 4 个模块：`retrievers.py`、`fusion.py`、`reranker.py`、`engine.py`
- 双路检索：BM25（关键词）+ Chroma（语义），各召回 10 条
- RRF 融合：k=60 Reciprocal Rank Fusion 去重合并
- DashScope 重排序：`qwen3-rerank` 精排，截断 top_k=3
- 向后兼容：`retrieve()` 签名和返回格式不变
- 优雅降级：任一环节失败回退到可用结果
- Ragas 评估：12 条手写评测数据 + 对比脚本

**评估结果（34 chunks / 7 docs）：**
| | Chroma-Only | BM25+RRF+Rerank |
|---|---|---|
| 平均 MRR | 0.569 | 0.542 |
| Hit@3 | 8/12 (66.7%) | 7/12 (58.3%) |

---

## RAG 管线修复与知识库扩充（2026-06-23）

### Reranker 模型修复
- 根因: `gte-rerank` 在 DashScope API 中不可用
- 修复: 模型切换为 `qwen3-rerank`

### BM25 分数全为零
- 根因: LangChain `BM25Retriever` 不返回 `bm25_score`
- 修复: 直接使用 `rank_bm25.BM25Okapi` + `get_scores()`，中文按字符 + 连续字母数字分词

### 知识库扩充
- 新增 4 份文档，KB 从 34 chunks / 7 docs 扩展至 68 chunks / 13 docs
- KD-0010: 国资委"十不准"贸易合规解读（国资发财评规〔2023〕74号）
- KD-0011: 国内贸易交易指引（2026）核心审查要点（商务部+17家协会）
- KD-0012: 大宗商品贸易仓单管理与货权风险防控实务（民法典+GB/T 30332+真实案例）
- KD-0013: 大宗商品合同风险全生命周期管理规范（T/GXDSL 233-2025）
- `expand_kb.py` 一键索引全部文档并同步到 `knowledge_documents.json`

---

## 项目清理与数据扩充（2026-06-24）

### 文件清理
废弃文件和目录已删除：根目录 `main.py`、`pyproject.toml`；`backend/app/review/`；`backend/da_zong_backend.egg-info/`；`backend/storage/`；`frontend/dist/`；全部缓存目录。

### Mock 数据清理
- `review_tasks.json`: 6→0（全部为孤儿）
- `review_results.json`: 248→0（全部为孤儿）
- `checklists.json`: 152→0（全部为孤儿）
- 保留 2 份合同 + 79 条条款，重新发起审查即可重新生成

### 合同样本扩充
新增 4 份真实合同模板，覆盖至 7 个品类：
- 电解铜（SHFE期货点价+升贴水+LME品牌注册）
- 铁矿石（Platts指数月均价+品位扣款公式+CFR+滞期费）
- PTA化工（ZCE期货点价+4-CBA品质指标+保质期约束）
- 大豆进口（CBOT点价+FOSFA仲裁+GMO证书+黄曲霉毒素）

---

## 2026-06-24 各项修复

### chunk_count -1 修正
- 根因: `expand_kb.py:_sync_to_mock_store()` 写死 `"chunk_count": -1`
- 修复: 新增 `doc_counts` 参数，从 Chroma 元数据统计各文档真实分块数

### 合同导入
- 根因: 4 份新合同仅存在于 `sample_contracts/`，未导入 `contracts.json`
- 修复: 读取 TXT → 创建合同记录 → 条款拆分 → 持久化，合同从 2 份扩展至 6 份

### Enum Schema 修复
- `CommodityType`: 新增 `铁矿`、`农产品`（6 品类覆盖）
- `KnowledgeSourceType`: 新增 `行业指引`、`标准`

### 无明显风险条款不再附带 RAG 证据
- `risk_level == "无明显风险"` 时 `evidence = []`，减少前端噪音

### 切换合同时审查状态残留
- `fetchResults` 返回空结果时重置全部 store 状态

### SSE 断线后页面切换回来进度卡住
- `resumeIfRunning()` 通过 ensure 端点检查活跃任务，运行中则重连 SSE

### SSE 实时推送缺少 role_checklist
- SSE `clause_completed` 新增 `role_checklist` 字段

### ensure 端点自动创建任务导致数据丢失
- `ensure` 不再创建新任务，返回 404

### 审查失败合同重新审查
- 审查失败的合同可重新审查，清理旧数据和失败状态

### 角色权限控制
- 管理员发起审查 + 导出报告，角色用户只管核验
- 非管理员按钮灰掉 + tooltip "仅管理员可操作"

---

## 三人团队前后端分离拆分（2026-06-24）

答辩展示用，将项目按技术层级横向拆分为三人：

| 角色 | 范围 | 行数 | 占比 |
|---|---|---|---|
| 后端 1 — 智能审查管线 | RAG 双路检索 + RRF 融合 + Rerank + LLM 审查 + SSE 推送 | ~1,941 | 30% |
| 后端 2 — 业务基础设施 | 合同 CRUD + 条款拆分 + 报告导出 + 审计 + 知识库 | ~1,943 | 30% |
| 前端 — 全栈体验 | 全部 11 页面 + 20+ 组件 + 7 stores + SSE 客户端 | ~2,477 | 40% |
