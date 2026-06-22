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
| 嵌入/对话模型 | 千问 (Qwen) |
| 流式输出 | SSE（后端 sse-starlette，前端 EventSource） |
| 文档解析 | python-docx, pypdf |
| 前端包管理 | pnpm |
| 后端包管理 | uv |

## 目录结构

```
backend/
  app/
    api/          # FastAPI 路由
    core/         # 配置 (pydantic-settings)
    mock/         # Mock 数据存储和种子数据
    rag/          # RAG 引擎 (LangChain + Chroma)
    review/       # 审查引擎
    schemas/      # Pydantic 模型
    services/     # 业务逻辑层
  mock/           # Mock JSON 数据文件
  storage/chroma/ # Chroma 持久化目录
  tests/
  .env
  pyproject.toml

frontend/
  src/
    api/
    components/
    pages/
    router/
    stores/
    types/
  package.json
  vite.config.ts

docs/
  DEVELOPMENT_DOCUMENT.md  # 990+ 行完整开发文档
```

## 核心约束

1. MVP 阶段不接入业务数据库，所有业务数据使用 mock JSON 文件
2. Chroma 只用于 RAG 知识库向量检索，不承担业务数据存储
3. 审查任务必须支持 SSE 流式输出
4. RAG 必须使用 LangChain 组织 DocumentLoader、TextSplitter、Embedding、VectorStore、Retriever、Prompt 和 OutputParser
5. 风险审查结果必须包含：风险等级、问题说明、修改建议、证据来源或人工复核标记
6. 法务、采购、财务三类角色清单必须和条款审查结果关联
7. 不要引入 PostgreSQL、pgvector 或其他业务数据库

## 环境变量 (backend/.env)

```
APP_ENV=local
APP_HOST=127.0.0.1
APP_PORT=8000
QWEN_API_KEY=<千问 API Key>
QWEN_EMBEDDING_MODEL=<千问嵌入模型>
QWEN_CHAT_MODEL=<千问对话模型>
CHROMA_PERSIST_DIR=storage/chroma
MOCK_DATA_DIR=mock
SSE_HEARTBEAT_SECONDS=15
```

## 常用命令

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
| POST | `/api/knowledge/documents` | 导入知识文档 |

## 三周开发计划

- **Week 1** (06/22-06/28): 基础框架、合同录入、条款拆分、初版风险审查 + SSE 闭环 ✅ 已完成
- **Week 2** (06/29-07/05): RAG 知识库 + 多角色清单（Week 2 占位已就绪）
- **Week 3** (07/06-07/12): 报告导出、人工复核、审计留痕、联调演示

## 当前状态

### 后端 Week 1（✅ 已完成）
- 功能完整可用，运行在 `http://127.0.0.1:8000`
- API 文档: `http://127.0.0.1:8000/docs`
- 全部 13 个 Python 文件已添加中文注释和完整类型注解（2026-06-22）:
  - `main.py`, `core/config.py`
  - `api/contracts.py`, `api/review.py`
  - `schemas/contract.py`, `schemas/clause.py`, `schemas/review.py`, `schemas/checklist.py`
  - `services/contract_service.py`, `services/review_service.py`, `services/sse_service.py`
  - `mock/data.py`, `mock/seed.py`

### 前端
- 尚未开始

### Week 2（待实现）
- RAG 模块（`app/rag/engine.py`）和知识库服务（`app/services/knowledge_service.py`）已有占位
- 知识库 API 路由（`app/api/knowledge.py`）和模型（`app/schemas/knowledge.py`）已定义

### Week 3（待实现）
- 报告导出、人工复核、审计留痕、联调演示

### 仓库信息
- 远程仓库: `https://gitee.com/lingering-yesterday/da-zong-project.git`
- 当前分支: `dev`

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
