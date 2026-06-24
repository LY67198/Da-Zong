# 大宗商品交易合同风险审查系统

对大宗商品交易合同进行段落级拆分、RAG 增强检索、条款风险审查、修改建议生成、多角色审查清单生成、审查报告导出和审计留痕。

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

## 项目结构

```
da-zong-project/
├── README.md
├── CLAUDE.md                         # AI 开发上下文与约束
├── AGENT.MD                          # 开发代理约束
├── .venv/                            # 根虚拟环境（IDE 勿选）
│
├── backend/                          # 后端项目目录
│   ├── .venv/                        # 后端虚拟环境（IDE 选这个）
│   ├── pyproject.toml                # 后端依赖配置
│   ├── .env                          # 环境变量（API Key 等）
│   ├── app/
│   │   ├── main.py                   # FastAPI 入口 + lifespan
│   │   ├── core/config.py            # pydantic-settings 配置
│   │   ├── api/                      # 路由层
│   │   │   ├── contracts.py          # 合同 CRUD + 文本/文件上传
│   │   │   ├── review.py             # 审查任务 + SSE + 结果/清单
│   │   │   ├── knowledge.py          # 知识库 CRUD + 文件上传
│   │   │   ├── audit.py              # 审计日志查询
│   │   │   └── report.py             # 报告生成/状态/下载
│   │   ├── services/                 # 业务逻辑层
│   │   │   ├── contract_service.py   # 合同服务 + 条款拆分引擎
│   │   │   ├── review_service.py     # LLM 审查 + SSE 任务执行
│   │   │   ├── sse_service.py        # SSE 事件管理器
│   │   │   ├── knowledge_service.py  # 知识库 + RAG 索引
│   │   │   ├── audit_service.py      # 审计留痕服务
│   │   │   └── report_service.py     # 报告导出服务 (md/docx)
│   │   ├── schemas/                  # Pydantic 数据模型
│   │   │   ├── contract.py
│   │   │   ├── clause.py
│   │   │   ├── review.py
│   │   │   ├── checklist.py
│   │   │   ├── knowledge.py
│   │   │   ├── audit.py
│   │   │   └── report.py
│   │   ├── rag/                     # RAG 检索引擎
│   │   │   ├── engine.py             # 管线协调器（BM25 + Chroma → RRF → Rerank）
│   │   │   ├── retrievers.py         # BM25 稀疏检索 + Chroma 稠密检索
│   │   │   ├── fusion.py             # RRF (Reciprocal Rank Fusion) 融合
│   │   │   └── reranker.py           # DashScope 重排序 (qwen3-rerank)
│   │   └── mock/                     # Mock 数据持久化
│   │       ├── data.py               # 异步 JSON 文件存储（内存缓存 + 异步刷盘）
│   │       └── seed.py               # 演示种子数据
│   ├── mock/                         # Mock JSON 数据文件
│   ├── chroma/                       # Chroma 向量库持久化目录
│   ├── reports/                      # 生成的报告文件
│   └── tests/                         # 单元测试（27 个，含 Ragas 评测）
│
├── frontend/                         # 前端项目目录
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.js                   # Vue 入口
│       ├── App.vue
│       ├── style.css                 # Tailwind + 自定义样式
│       ├── router/index.js           # 路由配置（8 条路由）
│       ├── stores/                   # Pinia 状态管理（7 个）
│       ├── utils/                    # api.js（fetch 封装）、sse.js
│       ├── components/               # 20 个共享组件
│       └── views/                    # 11 个页面
│
└── docs/
    ├── WEEKLY_PROGRESS.md            # 三周开发进度
    └── superpowers/                  # 设计文档与实现计划
```

## 功能概览

### 合同管理
- 创建合同（标题、商品品类、合同类型、相对方）
- 粘贴合同文本或上传文件（.txt / .docx / .pdf）
- 自动段落级条款拆分（正则 + 关键词分类，10 种条款类型）
- 合同列表（搜索 + 品类筛选 + 风险计数 + 删除）

### 风险审查
- LLM 驱动的条款级风险审查（DeepSeek）
- RAG 三阶段检索管线：BM25 关键词 + Chroma 语义 → RRF 融合 → qwen3-rerank 精排
- SSE 流式输出审查进度，实时前端展示
- 风险等级：高 / 中 / 低 / 无明显风险
- 每条审查结果包含：风险类型、问题说明、修改建议、建议改写文本、RAG 证据来源

### 多角色审查清单
- 法务 / 采购 / 财务三视角自动生成
- 清单项关联条款和风险等级
- 支持行内复核：待确认 / 已确认 / 需修改 / 不适用

### 人工复核
- 审查结果和清单项均支持人工复核
- 角色权限校验（法务 / 采购 / 财务 / 管理员）
- 复核备注记录
- **权限控制（2026-06-24）：** 仅管理员可发起审查、导出报告、管理知识库。角色用户只查看自己角色的审查结果进行核验，操作入口灰掉 + "仅管理员可操作" 提示

### 报告导出
- Markdown 简洁版（合同概况 → 风险统计 → 高风险条款 → 清单摘要）
- Word 完整版（封面 + 合同概况 + 风险统计 + 逐条明细 + 审查清单 + 复核记录 + 证据来源）
- 异步生成 + 状态查询 + 文件下载
- 全局报告仪表盘（统计 + 筛选 + 跨合同查看）

### 审计留痕
- 7 种事件类型：任务创建/完成/失败、复核结果/清单更新、报告生成、合同删除
- 多条件筛选（合同 ID / 事件类型 / 操作人）
- 分页查询，只追加不修改不删除

### 知识库管理
- 知识文档创建与文件上传
- RAG 索引（文本切分 → 向量化 → 写入 Chroma + BM25）
- 支持 .txt / .docx / .pdf 格式
- 一键扩充脚本：`python knowledge_imports/expand_kb.py`（索引全部 10 份专业文档，KB 扩展至 68 chunks）

## API 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| POST | `/api/contracts` | 创建合同 |
| GET | `/api/contracts` | 合同列表 |
| GET | `/api/contracts/{id}` | 合同详情 |
| POST | `/api/contracts/{id}/text` | 粘贴合同文本 |
| POST | `/api/contracts/{id}/upload` | 上传合同文件 |
| GET | `/api/contracts/{id}/clauses` | 查询条款列表 |
| POST | `/api/contracts/{id}/review-tasks` | 创建审查任务 |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE 流 |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 |
| GET | `/api/contracts/{id}/checklists` | 查询角色清单 |
| PATCH | `/api/review-results/{id}` | 人工复核结果 |
| PATCH | `/api/checklists/{item_id}` | 更新清单项状态 |
| POST | `/api/knowledge/documents` | 创建知识文档 |
| GET | `/api/knowledge/documents` | 知识文档列表 |
| POST | `/api/knowledge/documents/{id}/upload` | 上传知识文件 |
| POST | `/api/knowledge/documents/{id}/index` | 索引知识文档 |
| GET | `/api/audit-logs` | 查询审计日志 |
| POST | `/api/contracts/{id}/reports` | 创建报告生成任务 |
| GET | `/api/reports/{id}` | 查询报告状态 |
| GET | `/api/reports/{id}/download` | 下载报告文件 |
| GET | `/api/contracts/{id}/reports` | 合同的所有报告记录 |
| DELETE | `/api/contracts/{id}` | 级联删除合同 |
| GET | `/api/reports` | 全局报告聚合（仪表盘） |

API 文档（Swagger UI）：后端启动后访问 `http://127.0.0.1:8000/docs`

## 快速开始

### 环境要求

- Python 3.12+
- Node.js 18+
- npm 或 pnpm

### 1. 克隆仓库

```bash
git clone https://gitee.com/lingering-yesterday/da-zong-project.git
cd da-zong-project
git checkout dev
```

### 2. 启动后端

```bash
cd backend

# 配置环境变量
cp .env.example .env
# 编辑 .env，填写 API Key：
#   QWEN_API_KEY=<千问 DashScope API Key>
#   QWEN_EMBEDDING_MODEL=text-embedding-v2
#   QWEN_RANK_MODEL=qwen3-rerank
#   API_KEY=<DeepSeek API Key>
#   BASE_URL=https://api.deepseek.com
#   MODEL=<模型名称，如 deepseek-v4-flash>

# 安装依赖
uv sync --dev

# 启动服务
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

后端运行在 `http://127.0.0.1:8000`

### 3. 启动前端

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端运行在 `http://127.0.0.1:5173`，API 请求自动代理到后端 `:8000`

### 4. 运行测试

```bash
cd backend
pytest                              # 运行全部测试（27 个）
pytest tests/test_rag_evaluation.py -v -s  # RAG 检索质量对比评测
```

### 5. 扩充知识库（可选）

```bash
cd backend
python knowledge_imports/expand_kb.py    # 索引全部 10 份专业文档到 Chroma + BM25
```

## 环境变量

`backend/.env`：

```env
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

## 演示数据

启动时自动填充种子数据：

- **4 个用户**: 李法务 (USER-001)、张采购 (USER-002)、王财务 (USER-003)、陈管理 (USER-004)
- **1 份合同**: 山西焦煤集团煤炭采购合同（待解析状态）
- **13 份知识文档** (68 chunks): 采购审查指引、民法典合同编、煤炭纠纷案例汇编 + 钢材质量标准、支付结算指南、定价机制实务、担保制度指引、违约责任实务、交付风险管控 + 国资委十不准、国内贸易交易指引、仓单管理风控、合同全生命周期管理
- **Ragas 评测**: 12 条查询对比 Chroma-Only vs BM25+RRF+Rerank，运行 `pytest tests/test_rag_evaluation.py -v -s`，结果自动写入 `tests/ragas_results_latest.md`

## 前端页面

| 路由 | 页面 | 功能 |
|---|---|---|
| `/contracts` | 合同列表 | 搜索 + 品类筛选 + 毛玻璃卡片 + 风险徽标 + 删除 |
| `/contracts/new` | 新建合同 | 表单 + 验证 |
| `/contracts/:id` | 合同详情 | 4 Tab：条款 / 审查结果 / 角色清单 / 报告 |
| `/knowledge` | 知识库 | 拖拽上传 + 文档卡片 + 索引操作 |
| `/reports` | 报告仪表盘 | 统计卡片 + 筛选 + 报告列表 + 下载 |
| `/audit-logs` | 审计日志 | 筛选 + 表格 + 分页 |

## 核心约束

1. MVP 阶段不接入业务数据库，所有业务数据使用 mock JSON 文件
2. Chroma 只用于 RAG 知识库向量检索，不承担业务数据存储
3. 审查任务必须支持 SSE 流式输出
4. RAG 必须使用 LangChain 组织嵌入 → 向量库 → 检索 → Prompt 全管线
5. 风险审查结果必须包含：风险等级、问题说明、修改建议、证据来源或人工复核标记
6. 法务、采购、财务三类角色清单必须和条款审查结果关联
7. 不引入 PostgreSQL、pgvector 或其他业务数据库

## 开发进度

三期开发全部完成（2026-06-22）：

| 周次 | 日期 | 主题 |
|---|---|---|
| Week 1 | 06/22 - 06/28 | 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环 |
| Week 2 | 06/29 - 07/05 | RAG 知识库 + LLM 审查引擎升级 |
| Week 3 | 07/06 - 07/12 | 报告导出、人工复核、审计留痕、前端全栈开发 |

**性能优化（2026-06-22）：** MockDataStore 重写为异步内存缓存（AsyncMockDataStore），41 条条款审查从 230s 降至 51s（4.5x），进度实时可见。

**RAG 检索管线升级（2026-06-24）：** BM25 关键词检索 + Chroma 语义检索 → RRF 双路融合 → qwen3-rerank Cross-Encoder 重排序，三阶段精排。BM25Retriever 改用 `rank_bm25` 直接调用输出真实分数，知识库从 9 chunks 扩展至 68 chunks（13 份文档，覆盖合规监管、合同法律、质量标准、支付结算、定价风控、担保违约、交付运输、仓单管理、风险全周期等 10 大领域）。

**Ragas 评估体系（2026-06-24）：** context_precision + context_recall 双指标评估，直接构造 `InstructorLLM(max_tokens=4096)` 修复长文本结构化输出截断 Bug。评测脚本 `tests/test_rag_evaluation.py` 每次运行后自动输出结果文档 `tests/ragas_results_latest.md`。

**SSE 弹性和角色过滤修复（2026-06-24）：** 新增 `resumeIfRunning` 机制，审查中切换页面回来自动重连 SSE；修复 SSE 推送缺少 `role_checklist` 导致实时角色过滤失效（条款直到审查结束才出现）；无明显风险条款不再附带 RAG 证据来源，减少噪音。

**角色权限控制（2026-06-24）：** 简化审查流程，仅管理员可发起审查、导出报告、管理知识库（创建/删除/索引）、创建和删除合同。角色用户（法务/采购/财务）登录后自动按角色过滤审查结果，只看到自己需要核验的条款。非管理员操作按钮灰掉 + "仅管理员可操作" tooltip 提示。涉及 7 个前端文件。
