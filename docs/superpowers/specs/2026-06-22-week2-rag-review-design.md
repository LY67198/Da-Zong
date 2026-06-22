# Week 2 实现方案：RAG 知识库 + 多角色审查清单

日期：2026-06-22
状态：已确认，待实现

## 概述

将 Week 1 的 mock/占位实现升级为真实的 LangChain + DashScope (千问) + Chroma RAG 管线，并将审查引擎从关键词匹配升级为 LLM + RAG 增强审查。

## 改动范围

### 1. RAG 引擎 (`rag/engine.py`) — mock → 真实 LangChain 管线

**初始化 (`initialize`)：**
- 创建 `DashScopeEmbeddings` 实例（使用 settings 中的 API key + embedding model）
- 创建 `Chroma` VectorStore（持久化到 `settings.chroma_dir`）
- 标记 `_ready = True`

**检索 (`retrieve`)：**
- 调用 `vector_store.as_retriever(search_kwargs={"k": top_k})` 获取 LangChain Retriever
- 执行 `retriever.invoke(query)` 返回相关文档
- 返回格式：`[{chunk_id, document_id, source_type, source_title, chunk_text, similarity}]`

**索引 (`index_document`)：**
- 用 `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)` 切分文本
- 为每个 chunk 附加 metadata（doc_id, title, source_type）
- 通过 `vector_store.add_documents(docs)` 批量写入 Chroma
- 返回实际 chunk 数量

### 2. 审查引擎升级 (`review_service.py`) — 关键词 → LLM + RAG

**替换 `_match_risks`：**
- 改为 `_llm_review(clause, evidence)` — 调用 `ChatTongyi` + PromptTemplate
- Prompt 注入：条款原文、条款类型、RAG 检索到的相关知识片段
- 用 `StrOutputParser` 约束输出为 JSON，通过 `PydanticOutputParser` 校验结构
- JSON 解析失败时重试一次，仍失败则回退到关键词规则

**替换 `_generate_mock_evidence`：**
- 改为调用 `rag_engine.retrieve(clause_text, clause_type, top_k=3)`
- 将检索结果映射为 `EvidenceSource` 列表（含 chunk_id、source_title、similarity 等）

**审查流程变更：**
- `run_review_task` 中，逐条款审查时先调 RAG 检索 → 再调 LLM 分析
- `asyncio.sleep(0.3)` 替换为真实的 LLM API 调用（DashScope HTTP 请求）
- SSE 事件流保持不变（clause_started → clause_completed → task_completed）

**兜底机制：**
- LLM 调用失败 → 回退到 Week 1 关键词规则
- JSON 解析失败 → 重试 1 次，仍失败 → 标记 `need_human_review=true`，使用默认风险判定

### 3. 知识库服务 (`knowledge_service.py`) — 连接 RAG 索引

**`index_document` 方法：**
- 移除 mock 段落切分逻辑
- 调用 `rag_engine.index_document(doc_id, title, source_type, chunks=text)`
- 更新 mock store 中的 `indexed` 和 `chunk_count` 状态

## 不改动的部分

- SSE 服务 (`sse_service.py`) — 不变
- API 路由 — 不变
- Schemas — 不变
- Mock 数据层 (`mock/data.py`, `mock/seed.py`) — 不变
- 前端 — 本期不涉及

## 新增依赖

- `dashscope>=1.20.0` — 已添加至 pyproject.toml 并安装

## 环境变量

已有变量即可覆盖，无需新增：
- `QWEN_API_KEY` → `DASHSCOPE_API_KEY`（DashScope SDK 自动识别）
- `QWEN_EMBEDDING_MODEL` → 嵌入模型名（如 `text-embedding-v3`）
- `QWEN_CHAT_MODEL` → 对话模型名（如 `qwen-plus`）

## 测试验证

1. 启动后端，调用 `POST /api/knowledge/documents` 创建知识文档
2. 上传知识文件 → 调用 `POST /api/knowledge/documents/{id}/index` 触发索引
3. 创建审查任务 → 订阅 SSE → 确认审查结果包含真实 RAG 证据
4. 检查 `compliance_basis` 字段包含 chunk_id、source_title、similarity
