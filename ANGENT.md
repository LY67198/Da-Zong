# ANGENT.md

本文件用于约束后续开发代理和开发者在本项目中的实现方式。开发前必须先阅读：

- `docs/DEVELOPMENT_DOCUMENT.md`

## 项目定位

项目名称：大宗商品交易合同风险审查系统。

项目目标：对大宗商品交易合同进行段落级拆分、RAG 增强检索、条款风险审查、修改建议生成、多角色审查清单生成，并通过审查报告保留可追溯依据。

## 固定技术栈

后续开发必须遵守以下技术选型：

| 模块 | 技术 |
| --- | --- |
| 前端 | Vue3 + Vite |
| 前端状态管理 | Pinia |
| 后端 | Python 3.13 + FastAPI |
| RAG 编排 | LangChain |
| 向量数据库 | Chroma |
| 嵌入模型 | 千问 Embedding |
| 流式输出 | SSE，前端使用 EventSource |
| 业务数据 | Mock JSON 数据 |
| 包管理 | 后端使用 venv/pip 或 uv，前端使用 pnpm |

## 核心约束

1. MVP 阶段不接入业务数据库。
2. 合同、条款、审查任务、审查结果、角色清单、审计记录均使用 mock 数据。
3. Chroma 只用于 RAG 知识库向量检索，不承担业务数据存储。
4. 审查任务必须支持 SSE 流式输出。
5. 前端必须能实时展示审查进度、当前条款、条款级风险结果和任务完成状态。
6. RAG 必须使用 LangChain 组织 DocumentLoader、TextSplitter、Embedding、VectorStore、Retriever、Prompt 和 OutputParser。
7. 嵌入向量必须通过千问 Embedding 生成。
8. 风险审查结果必须包含风险等级、问题说明、修改建议、证据来源或人工复核标记。
9. 法务、采购、财务三类角色清单必须和条款审查结果关联。
10. 开发中不要引入 PostgreSQL、pgvector 或其他业务数据库，除非开发文档后续明确变更。

## 推荐目录结构

```text
backend/
  app/
    api/
    core/
    mock/
    rag/
    review/
    schemas/
    services/
  mock/
  storage/
    chroma/
  tests/
  .env.example
  pyproject.toml

frontend/
  src/
    api/
    assets/
    components/
    pages/
    router/
    stores/
    types/
  .env.example
  package.json
  vite.config.ts

docs/
  DEVELOPMENT_DOCUMENT.md
```

## 环境要求

后端：

```bash
python --version
# 需要 Python 3.13.x
```

前端：

```bash
node --version
pnpm --version
```

建议 Node.js 使用 20.x 或以上 LTS 版本。

## 环境变量

后端 `.env` 至少包含：

```env
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=8000

QWEN_API_KEY=替换为千问 API Key
QWEN_EMBEDDING_MODEL=替换为项目实际使用的千问嵌入模型
QWEN_CHAT_MODEL=替换为项目实际使用的千问对话模型

CHROMA_PERSIST_DIR=storage/chroma
MOCK_DATA_DIR=mock
SSE_HEARTBEAT_SECONDS=15
```

前端 `.env` 至少包含：

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_SSE_BASE_URL=http://127.0.0.1:8000
```

## API 约定

审查流程采用“创建任务 + SSE 订阅”的方式：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/contracts/{id}/review-tasks` | 创建合同审查任务 |
| GET | `/api/review-tasks/{id}/events` | 订阅 SSE 流式审查事件 |
| GET | `/api/review-tasks/{id}` | 查询审查任务状态 |
| GET | `/api/contracts/{id}/review-results` | 查询审查结果 |
| GET | `/api/contracts/{id}/checklists` | 查询角色化审查清单 |

SSE 事件建议：

| 事件 | 说明 |
| --- | --- |
| `task_started` | 审查任务开始 |
| `clause_started` | 开始审查某一条款 |
| `rag_retrieved` | 已召回该条款的知识依据 |
| `review_delta` | 模型生成中的增量内容 |
| `clause_completed` | 单条条款审查完成 |
| `checklist_updated` | 角色化清单增量更新 |
| `task_completed` | 全部条款审查完成 |
| `task_failed` | 审查任务失败 |

## 开发顺序

1. 先实现 FastAPI 后端基础结构、mock 数据读取与写入。
2. 实现合同上传、文本提取和条款拆分。
3. 实现 LangChain + 千问 Embedding + Chroma 的知识库索引和检索。
4. 实现风险审查链路和结构化输出。
5. 实现 SSE 流式推送。
6. 实现 Vue3 前端上传、条款展示、流式结果展示。
7. 实现角色清单、报告导出和 mock 审计记录。

## 验证要求

每次完成功能后至少验证：

1. 后端服务可以启动。
2. 前端服务可以启动。
3. 样例合同可以生成条款列表。
4. RAG 可以从 Chroma 召回知识片段。
5. SSE 可以逐条推送审查事件。
6. 前端可以接收并展示 SSE 结果。
7. 审查报告包含风险结论、修改建议、角色清单和证据来源。

## 周报要求

项目周期为三周。每周周报必须围绕以下内容编写：

1. 本周完成。
2. 本周问题。
3. 下周计划。
4. 阶段成果。

三周时间轴和周报模板以 `docs/DEVELOPMENT_DOCUMENT.md` 为准。
