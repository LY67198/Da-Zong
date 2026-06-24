# AGENT.MD

本文件用于约束后续开发代理和开发者在本项目中的实现方式。进入项目后先阅读本文件，再按任务需要阅读 `README.md`、`CLAUDE.md`、`docs/WEEKLY_PROGRESS.md` 和 `docs/DEVELOPMENT_DOCUMENT.md`。

## 项目定位

项目名称：大宗商品交易合同风险审查系统。

项目目标：对大宗商品交易合同进行合同录入、段落级条款拆分、RAG 增强检索、LLM 条款风险审查、修改建议生成、多角色审查清单生成、人工复核、报告导出和审计留痕。

当前状态：三期 MVP 功能已基本闭环，项目包含 FastAPI 后端、Vue 3 前端、Mock JSON 业务数据、Chroma 知识库向量检索、SSE 审查进度流、Markdown/Word 报告导出和演示数据。

## 技术栈现状

| 模块 | 技术 |
| --- | --- |
| 前端 | Vue 3.5 + Vite 6 + Tailwind 3.4 + Pinia + vue-router 4 |
| 图标 | `@phosphor-icons/vue` |
| 后端 | Python 3.13 + FastAPI |
| 后端包管理 | uv |
| 前端包管理 | npm（仓库已有 `package-lock.json`；pnpm 仅作为可选替代） |
| RAG 编排 | LangChain + langchain-community |
| 向量数据库 | Chroma |
| 嵌入模型 | 千问 DashScope Embedding |
| 对话模型 | DeepSeek / OpenAI 兼容 Chat API |
| 流式输出 | SSE，后端 `sse-starlette`，前端 `EventSource` |
| 文档解析 | python-docx, pypdf |
| 业务数据 | Mock JSON 文件，不接业务数据库 |

## 重要目录

```text
backend/
  app/
    main.py                 # FastAPI 入口、lifespan、路由注册
    core/config.py          # pydantic-settings 配置，从 backend/.env 读取
    api/                    # contracts / review / knowledge / audit / report 路由
    services/               # 合同、审查、SSE、知识库、审计、报告服务
    schemas/                # Pydantic 请求/响应模型
    rag/engine.py           # LangChain + Qwen Embedding + Chroma RAG 引擎
    mock/                   # AsyncMockDataStore 与种子数据
  mock/                     # Mock JSON 业务数据
  chroma/                   # Chroma 持久化目录
  reports/                  # 生成的报告文件
  sample_contracts/         # 可上传演示合同
  tests/
  .env.example
  pyproject.toml

frontend/
  src/
    router/index.js         # 路由：contracts / knowledge / reports / audit-logs
    stores/                 # Pinia stores
    utils/api.js            # fetch API 封装
    utils/sse.js            # SSE EventSource helper
    components/             # 共享组件
    views/                  # 页面视图
  package.json
  package-lock.json
  vite.config.js

docs/
  DEVELOPMENT_DOCUMENT.md
  WEEKLY_PROGRESS.md
  superpowers/              # 历史设计文档与实现计划
```

## 不可破坏的架构约束

1. MVP 阶段不接入 PostgreSQL、MySQL、MongoDB、pgvector 或其他业务数据库。
2. 合同、条款、审查任务、审查结果、角色清单、报告任务、审计日志和用户均使用 `backend/mock/*.json`。
3. Chroma 只用于知识库 RAG 向量检索，不承担业务数据存储。
4. 审查任务必须保留“创建任务 + SSE 订阅”的交互方式。
5. 前端必须能实时展示审查进度、当前条款、条款级风险结果、角色清单联动和任务完成状态。
6. RAG 必须保持 LangChain 管线：文本切分、Embedding、VectorStore、Retriever、Prompt/OutputParser 或等价链路。
7. 嵌入向量必须通过千问 DashScope Embedding 生成，除非项目文档明确变更。
8. 条款风险结果必须包含风险等级、风险类型、问题说明、修改建议、建议改写、证据来源或人工复核标记。
9. 法务、采购、财务三类角色清单必须和条款审查结果关联；人工复核必须保留角色权限校验。
10. 审计日志只追加，不修改、不删除；合同删除时保留审计痕迹。

## 常用命令

后端必须从 `backend/` 目录启动，否则 `.env`、mock 数据和 Chroma 路径容易错位。

```bash
cd backend
uv sync --dev
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pytest
```

前端：

```bash
cd frontend
npm install
npm run dev
npm run build
```

默认访问地址：

| 服务 | 地址 |
| --- | --- |
| 后端 | `http://127.0.0.1:8000` |
| Swagger UI | `http://127.0.0.1:8000/docs` |
| 前端 | `http://127.0.0.1:5173` |

## 环境变量

`backend/.env` 至少包含：

```env
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=8000

QWEN_API_KEY=
QWEN_EMBEDDING_MODEL=

API_KEY=
BASE_URL=
MODEL=

CHROMA_PERSIST_DIR=chroma
MOCK_DATA_DIR=mock
SSE_HEARTBEAT_SECONDS=15
```

`QWEN_*` 用于知识库向量化；`API_KEY`、`BASE_URL`、`MODEL` 用于 DeepSeek 或其他 OpenAI 兼容 Chat 模型。

## 核心 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| POST | `/api/contracts` | 创建合同 |
| GET | `/api/contracts` | 合同列表 |
| GET | `/api/contracts/{id}` | 合同详情 |
| DELETE | `/api/contracts/{id}` | 级联删除合同 |
| POST | `/api/contracts/{id}/text` | 粘贴合同文本并拆分条款 |
| POST | `/api/contracts/{id}/upload` | 上传合同文件并拆分条款 |
| GET | `/api/contracts/{id}/clauses` | 查询条款 |
| PATCH | `/api/contracts/clauses/{clause_id}/type` | 修正条款类型 |
| POST | `/api/contracts/{id}/review-tasks` | 创建审查任务 |
| GET | `/api/review-tasks/{id}` | 查询审查任务 |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE 审查事件 |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 |
| PATCH | `/api/review-results/{id}` | 人工复核审查结果 |
| GET | `/api/contracts/{id}/checklists` | 查询角色清单 |
| PATCH | `/api/checklists/{item_id}` | 更新清单项状态 |
| POST | `/api/knowledge/documents` | 创建知识文档 |
| GET | `/api/knowledge/documents` | 知识文档列表 |
| GET | `/api/knowledge/documents/{id}` | 知识文档详情 |
| DELETE | `/api/knowledge/documents/{id}` | 删除知识文档并清理向量 |
| GET | `/api/knowledge/documents/{id}/content` | 查询知识文档正文 |
| POST | `/api/knowledge/documents/{id}/upload` | 上传知识文件 |
| POST | `/api/knowledge/documents/{id}/index` | 索引知识文档 |
| GET | `/api/audit-logs` | 查询审计日志 |
| POST | `/api/contracts/{id}/reports` | 创建报告生成任务 |
| GET | `/api/reports` | 全局报告聚合 |
| GET | `/api/reports/{id}` | 查询报告状态 |
| GET | `/api/reports/{id}/download` | 下载报告 |
| GET | `/api/contracts/{id}/reports` | 查询合同报告列表 |

## SSE 约定

审查流程采用 `POST /api/contracts/{id}/review-tasks` 创建任务，再用 `GET /api/review-tasks/{id}/events` 订阅事件。

前端 store 和组件已经依赖当前事件字段，调整后端事件名或 payload 时必须同步更新 `frontend/src/stores/review.js`、`frontend/src/utils/sse.js` 和相关进度组件。

常见事件包括：

| 事件 | 说明 |
| --- | --- |
| `task_started` | 审查任务开始 |
| `progress_update` | 审查进度更新 |
| `clause_started` | 开始审查某一条款 |
| `rag_retrieved` | 已召回知识依据 |
| `review_delta` | 模型生成中的增量内容 |
| `clause_completed` | 单条条款审查完成 |
| `checklist_updated` | 角色清单更新 |
| `task_completed` | 全部条款审查完成 |
| `task_failed` | 审查任务失败 |
| `heartbeat` | 长连接保活 |

## 开发规范

### 后端

1. 新增业务能力优先放在 `services/`，路由层只做参数接收、权限/错误映射和响应。
2. 所有业务持久化通过 `app.mock.data.store`，遵循 AsyncMockDataStore 的 async/await 写法。
3. 避免同步文件 I/O 阻塞事件循环；写 JSON 需要走已有 store。
4. LLM 调用必须有失败兜底，保留关键词规则或结构化解析失败回退路径。
5. 审查并发继续受 `Semaphore` 控制，避免一次性打爆模型接口。
6. 新增 Pydantic 模型字段时同步检查 mock JSON、前端 store、报告导出和审计记录。
7. Python 代码沿用中文模块/类/函数文档字符串和显式类型注解风格。
8. 使用 `Optional[...]` 维持当前风格一致，不在局部改成 `| None`。

### 前端

1. 使用现有 Vue 3 Composition API、Pinia store、fetch wrapper 和组件拆分方式。
2. API 调用统一从 `frontend/src/utils/api.js` 进入；SSE 逻辑统一从 `frontend/src/utils/sse.js` 进入。
3. 页面状态必须覆盖 loading、empty、error 和成功态。
4. 修改审查、清单、报告、知识库流程时，同步更新对应 store，避免只改页面组件。
5. 视觉风格保持当前工作台式后台产品：信息密度适中、操作明确、少装饰。
6. 仓库当前以前端 npm lock 为准，新增依赖后提交 `package-lock.json`。

## 数据与演示资产

关键 mock 表位于 `backend/mock/`：

```text
contracts.json
clauses.json
review_tasks.json
review_results.json
checklists.json
audit_logs.json
report_tasks.json
users.json
knowledge_documents.json
```

演示合同位于 `backend/sample_contracts/`，知识库导入样例位于 `backend/knowledge_imports/`，生成报告位于 `backend/reports/`。

不要手工编辑 Chroma 二进制文件。需要更新知识库向量时，通过知识库 API 或 `knowledge_service` 重新索引。

## 验证要求

按改动范围选择验证，不要声称完成却没有跑对应命令。

| 改动范围 | 最低验证 |
| --- | --- |
| 后端模型、服务、API | `cd backend && pytest`，并手动或脚本验证相关 API |
| RAG / LLM / 知识库 | 后端启动成功，知识文档可索引，审查结果有证据来源或合理回退 |
| SSE 审查流程 | 创建审查任务，前端或 curl 订阅事件，确认任务完成/失败路径 |
| 前端组件、页面、store | `cd frontend && npm run build`，必要时启动 Vite 目测关键页面 |
| 报告导出 | 创建 md/docx 报告，确认状态完成且下载可用 |
| 文档-only | 检查文档与 README/CLAUDE/实际目录不冲突 |

## 已知注意点

1. 根目录也有 `.venv`，后端完整依赖在 `backend/.venv`；IDE 解释器应选 `backend\.venv\Scripts\python.exe`。
2. `backend/tests/` 当前测试覆盖较薄，不能把 pytest 通过等同于端到端通过。
3. `langchain_community.vectorstores.Chroma` 存在迁移到 `langchain-chroma` 的后续优化空间。
4. LLM 审查依赖外部 API Key，缺少配置时必须走可解释的失败提示或规则回退。
5. 前端端口默认为 5173，后端 CORS 当前只显式允许 5173；若 Vite 自动递增端口，可能需要同步调整 CORS。
6. 仓库中已有演示 mock、报告、Chroma 数据和样例合同，做清理或重置前必须确认不会破坏演示场景。

## 接手任务建议流程

1. 先看 `git status --short`，确认用户已有改动。
2. 读本文件、README 和与任务相关的 service/store/component。
3. 找到数据流：API 路由 -> service -> mock/RAG -> schema -> frontend api/store -> component/view。
4. 小步修改，尽量不跨模块重构。
5. 跑与改动范围匹配的验证命令。
6. 最后总结修改点、验证结果和仍需人工关注的外部依赖。
