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
    sample_contracts/  # 可上传的示例合同文件（9 份，.txt + .docx + .pdf 三种格式，覆盖 9 品类）
    knowledge_imports/  # 知识库扩充文档和脚本
    tests/
    .env

docs/
  DEVELOPMENT_DOCUMENT.md
  WEEKLY_PROGRESS.md
  CODING_CONVENTIONS.md       # Python 代码注释与类型注解规范
  PROJECT_HISTORY.md          # 开发历史归档（Bug 修复、版本记录等）
  superpowers/                # 设计文档与实现计划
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

## 当前状态

- **三周开发计划全部完成** (Week 1~3 ✅)
- **后端**: FastAPI + RAG 双路检索管线（BM25+Chroma→RRF→Qwen3-Rerank）+ LLM 审查引擎 + SSE 流式 + 异步存储
- **前端**: Vue 3.5 + Vite 6 + Tailwind 3.4，11 页面 + 20+ 组件 + 7 stores，构建零错误
- **API**: 21 个端点全部可用，文档 `http://127.0.0.1:8000/docs`
- **Mock 数据**: 9 份合同（.txt / .docx / .pdf 三种格式）/ 514 条条款 / 19 份知识文档 / 118 Chroma chunks
- **知识库品类覆盖**: 7 类品类专章（钢材 KD-0004、化工品 KD-0014、有色金属 KD-0015、铁矿石 KD-0016、天然橡胶 KD-0017、铜精矿 KD-0018、大豆 KD-0019）+ 通用法规/合规/民法典/定价/担保等 12 篇
- **RAG 管线**: BM25 稀疏检索 + Chroma 稠密检索 → RRF 融合 → DashScope 重排序 → top 3
- **知识库扩充工具**: `backend/knowledge_imports/expand_kb_v2.py`（索引 + `--save-txt` 导出 .txt 源文件）
- **审核流程**: 管理员发起审查 + 导出报告，法务/采购/财务角色各自核验，含人工复核 + 审计留痕
- **报告导出**: Markdown + Word 双格式，含仪表盘聚合
- **角色权限**: 管理员全权限 + 角色用户管核验，非管理员操作按钮灰掉
- **全局 skill**: `claude-md-check`（CLAUDE.md 全生命周期管理）和 `claude-md-slim`（瘦身拆分），含 hook 自动提醒
- **CLAUDE.md 瘦身**: 已拆分为核心档 + `docs/PROJECT_HISTORY.md`（开发历史）+ `docs/CODING_CONVENTIONS.md`（代码规范）

## 仓库信息

- 远程仓库: `https://gitee.com/lingering-yesterday/da-zong-project.git`
- 当前分支: `dev`
- 最新提交: `2ec4ec2` — feat: add 2 sample contracts (Word/PDF) and 6 category knowledge documents（2026-06-28）
- dev 已合并到 main，main 含全部功能

### 他人拉取后启动步骤

```bash
git clone https://gitee.com/lingering-yesterday/da-zong-project.git
cd da-zong-project && git checkout dev
cd backend
cp .env.example .env                        # 编辑 .env 填写千问和 DeepSeek API Key
uv sync --dev
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> **注意:** 后端必须从 `backend/` 目录启动，否则 `.env` 文件无法加载。知识文档在首次启动后需通过 API `POST /api/knowledge/documents/{id}/index` 索引才能用于 RAG 检索。
