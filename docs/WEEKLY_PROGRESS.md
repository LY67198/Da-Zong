# 大宗商品交易合同风险审查系统 — 三周开发进度

版本：v0.1.0
最后更新：2026-06-22
当前分支：`dev`

## 总体进度

| 周次 | 日期 | 主题 | 状态 |
|---|---|---|---|
| Week 1 | 06/22 - 06/28 | 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环 | ✅ 已完成 |
| Week 2 | 06/29 - 07/05 | RAG 知识库 + 多角色清单 | ✅ 已完成 |
| Week 3 | 07/06 - 07/12 | 报告导出、人工复核、审计留痕、联调演示 | ⬜ 待开始 |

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
      data.py                        # Mock JSON 数据持久化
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
  backend/app/rag/engine.py                    # 占位 → 真实 LangChain 管线
  backend/app/services/review_service.py       # 关键词 → LLM + RAG
  backend/app/services/knowledge_service.py    # mock → 真实 RAG 索引
  backend/app/core/config.py                   # 新增 Chat 模型配置
  backend/pyproject.toml                       # 新增 dashscope, langchain-openai

新增:
  docs/superpowers/specs/2026-06-22-week2-rag-review-design.md   # 设计文档
  docs/superpowers/plans/2026-06-22-week2-rag-review.md         # 实现计划
```

### Week 2 遗留 / 待优化

| 项目 | 说明 |
|---|---|
| 前端页面 | 尚未开始 |
| 知识库中文文档 | 已准备 3 份种子文档标题，但未上传实际文本内容 |
| Chroma 版本警告 | `langchain_community.vectorstores.Chroma` 已 deprecate，后续可迁移到 `langchain-chroma` |
| LLM 审查延迟 | 每次审查调用 DeepSeek API，3 条款约 10-15 秒，可后续优化为批量调用 |

---

## Week 3（07/06 - 07/12）：报告导出、人工复核、审计留痕、联调演示

> ⬜ 待开始

### 计划工作

1. **审查报告导出**
   - 总体风险统计和重点风险概览
   - 按角色、风险等级、条款类型筛选
   - Markdown / Word 报告导出

2. **人工复核**
   - 审查结果复核状态：已确认、误报、需修改、已修改
   - 复核备注和复核人记录

3. **审计留痕**
   - 记录知识来源、检索结果、模型输出、用户复核动作
   - Mock 审计日志持久化

4. **前端联调**
   - Vue3 合同列表、上传、条款展示页面
   - SSE 流式审查进度实时展示
   - 审查结果和角色清单页面
   - 知识库管理页面

5. **端到端测试**
   - 至少 1 份样例合同完整走通审查流程
   - 3 份知识文档可被 RAG 检索引用
   - 系统稳定演示 10 分钟以上

6. **演示材料**
   - 演示数据、演示脚本、项目说明

### 待解决的前端任务

| 页面 | 功能 |
|---|---|
| 合同列表页 | 展示合同名称、类型、状态、风险数量、创建时间 |
| 合同上传页 | 文件上传、文本粘贴、基础信息填写 |
| 条款拆分页 | 条款列表展示、条款类型人工调整 |
| 审查结果页 | 左侧条款 + 右侧风险结论，SSE 实时进度，按角色/等级/类型筛选 |
| 角色清单页 | 法务/采购/财务三视角切换，确认/需修改/不适用 |
| 报告页 | 风险概览、重点问题、引用来源、导出 |
| 知识库管理页 | 上传知识文档、查看切分/索引状态 |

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
| POST | `/api/contracts/{id}/text` | 粘贴合同文本 | ✅ |
| POST | `/api/contracts/{id}/upload` | 上传合同文件 | ✅ |
| GET | `/api/contracts/{id}/clauses` | 查询条款列表 | ✅ |
| POST | `/api/contracts/{id}/review-tasks` | 创建审查任务 | ✅ |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE | ✅ |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 | ✅ |
| GET | `/api/contracts/{id}/checklists` | 查询角色清单 | ✅ |
| POST | `/api/knowledge/documents` | 导入知识文档 | ✅ |
| GET | `/api/knowledge/documents` | 知识文档列表 | ✅ |
| POST | `/api/knowledge/documents/{id}/upload` | 上传知识文件 | ✅ |
| POST | `/api/knowledge/documents/{id}/index` | 索引知识文档 | ✅ |
| PATCH | `/api/review-results/{id}` | 人工复核 | ⬜ |
| GET | `/api/contracts/{id}/report` | 导出报告 | ⬜ |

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
