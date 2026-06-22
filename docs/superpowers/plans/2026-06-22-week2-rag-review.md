# Week 2 RAG + LLM 审查引擎 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 Week 1 mock/占位实现升级为真实的 LangChain + DashScope (千问) + Chroma RAG 管线，审查引擎从关键词匹配升级为 LLM + RAG 增强审查。

**Architecture:** RAGEngine 封装 LangChain 嵌入+向量库+检索，ReviewService 调用 ChatTongyi + RAG 检索进行 LLM 审查，KnowledgeService 连接 RAG 索引。失败时回退到 Week 1 关键词规则。

**Tech Stack:** LangChain + DashScope (千问) + Chroma + LangChain TextSplitter + ChatTongyi + DashScopeEmbeddings

---

### Task 1: RAG Engine — real LangChain pipeline

**Files:**
- Modify: `backend/app/rag/engine.py`

- [ ] **Step 1: Write the full RAG Engine implementation**

Replace the entire file content:

```python
"""RAG engine — LangChain + DashScope (Qwen) + Chroma 向量检索管线。

Week 2: 真实 LangChain 管线，替代 Week 1 mock 实现。
核心流程：DashScopeEmbeddings 向量化 → Chroma 存储 → Retriever 语义检索。
"""

from typing import Optional

from langchain_community.embeddings import DashScopeEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings


class RAGEngine:
    """RAG 检索引擎 — LangChain Embedding + VectorStore + Retriever。

    封装嵌入模型初始化、文档切分入库、语义检索全流程。
    使用 Chroma 持久化向量到本地磁盘，DashScope 千问模型生成向量。
    """

    def __init__(self) -> None:
        """初始化占位，实际初始化在 initialize() 中完成。"""
        self._ready: bool = False
        self._embeddings: Optional[DashScopeEmbeddings] = None
        self._vector_store: Optional[Chroma] = None

    @property
    def is_ready(self) -> bool:
        """RAG 引擎是否已初始化并可对外服务。"""
        return self._ready

    def initialize(self) -> None:
        """初始化 DashScope 嵌入模型和 Chroma 向量库。

        使用 settings 中的 qwen_api_key 和 qwen_embedding_model 配置。
        Chroma 数据持久化到 settings.chroma_dir 目录。
        """
        self._embeddings = DashScopeEmbeddings(
            model=settings.qwen_embedding_model,
            dashscope_api_key=settings.qwen_api_key,
        )
        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        self._vector_store = Chroma(
            persist_directory=str(settings.chroma_dir),
            embedding_function=self._embeddings,
            collection_name="knowledge_base",
        )
        self._ready = True

    def retrieve(
        self, query: str, clause_type: str = "", top_k: int = 3
    ) -> list[dict]:
        """按语义检索相关知识片段。

        使用 Chroma 的 similarity_search 进行向量检索。
        支持按 clause_type 做元数据过滤，过滤失败时自动回退到无过滤检索。

        Args:
            query: 查询文本（条款原文）
            clause_type: 条款类型（用于元数据过滤，为空则不过滤）
            top_k: 返回结果数量上限

        Returns:
            知识片段列表，每项包含 chunk_id/document_id/source_type/
            source_title/chunk_text/similarity
        """
        if not self._ready or not self._vector_store:
            return []

        filter_dict: Optional[dict] = None
        if clause_type:
            filter_dict = {"clause_type": clause_type}

        try:
            docs = self._vector_store.similarity_search(
                query, k=top_k, filter=filter_dict
            )
        except Exception:
            # 元数据过滤可能因 Chroma 版本不支持而失败，回退到无过滤检索
            docs = self._vector_store.similarity_search(query, k=top_k)

        results: list[dict] = []
        for doc in docs:
            results.append({
                "chunk_id": doc.metadata.get("chunk_id", ""),
                "document_id": doc.metadata.get("document_id", ""),
                "source_type": doc.metadata.get("source_type", ""),
                "source_title": doc.metadata.get("source_title", ""),
                "chunk_text": doc.page_content,
                "similarity": round(doc.metadata.get("score", 0.0), 4),
            })
        return results

    def index_document(
        self, doc_id: str, title: str, source_type: str, chunks: list[str]
    ) -> int:
        """切分文档文本并写入 Chroma 向量库。

        使用 RecursiveCharacterTextSplitter 按中文标点优先切分，
        为每个分块附加文档元数据（document_id/source_type/source_title）。

        Args:
            doc_id: 知识文档唯一标识
            title: 文档标题
            source_type: 来源类型（法规/企业合同知识库/行业案例）
            chunks: 文档全文列表（合并后内部再切分）

        Returns:
            实际入库的 chunk 数量，引擎未就绪时返回 0
        """
        if not self._ready or not self._vector_store:
            return 0

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", "。", "；", "，", " ", ""],
        )

        full_text = "\n\n".join(chunks)
        split_docs = text_splitter.create_documents(
            texts=[full_text],
            metadatas=[{
                "document_id": doc_id,
                "source_type": source_type,
                "source_title": title,
            }],
        )

        # 为每个分块补充唯一 chunk_id
        for i, doc in enumerate(split_docs):
            doc.metadata["chunk_id"] = f"{doc_id}-chunk-{i:04d}"

        self._vector_store.add_documents(split_docs)
        return len(split_docs)


# 全局 RAG 引擎单例
rag_engine = RAGEngine()
```

- [ ] **Step 2: Verify the module imports successfully**

```bash
cd backend && .venv/Scripts/python -c "from app.rag.engine import rag_engine; print('import OK, ready:', rag_engine.is_ready)"
```

Expected: `import OK, ready: False`

- [ ] **Step 3: Verify initialize() works (requires valid .env)**

```bash
cd backend && .venv/Scripts/python -c "
from app.rag.engine import rag_engine
rag_engine.initialize()
print('ready:', rag_engine.is_ready)
print('embeddings:', rag_engine._embeddings)
print('vector_store:', rag_engine._vector_store)
"
```

Expected: `ready: True` with valid API key in .env, or error with placeholder values.

- [ ] **Step 4: Commit**

```bash
git add backend/app/rag/engine.py
git commit -m "feat: RAG Engine — LangChain + DashScope + Chroma 真实管线

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 2: Knowledge Service — wire to RAG indexing

**Files:**
- Modify: `backend/app/services/knowledge_service.py`

- [ ] **Step 1: Replace mock index_document with real RAG call**

In `backend/app/services/knowledge_service.py`, replace the `index_document` function (lines 32-49):

```python
def index_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    """使用 LangChain TextSplitter + Qwen Embedding + Chroma 完成向量化索引。

    执行流程：
    1. 从 mock store 获取文档
    2. 调用 rag_engine.index_document 进行切分、向量化和 Chroma 写入
    3. 更新 mock store 中的索引状态

    Args:
        doc_id: 知识文档唯一标识

    Returns:
        更新后的文档对象，失败返回 None
    """
    from app.rag.engine import rag_engine

    doc = store.get("knowledge_documents", doc_id)
    if not doc:
        return None
    raw = doc.get("raw_text", "")
    if not raw:
        return None

    # 调用 RAG 引擎完成切分 → 向量化 → Chroma 入库
    chunk_count = rag_engine.index_document(
        doc_id=doc_id,
        title=doc.get("title", ""),
        source_type=doc.get("source_type", ""),
        chunks=[raw],
    )
    store.update("knowledge_documents", doc_id, {
        "indexed": True,
        "chunk_count": chunk_count,
    })
    return get_document(doc_id)
```

- [ ] **Step 2: Verify knowledge_service imports**

```bash
cd backend && .venv/Scripts/python -c "from app.services.knowledge_service import index_document; print('import OK')"
```

Expected: `import OK`

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/knowledge_service.py
git commit -m "feat: Knowledge Service — 连接真实 RAG 索引管线

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 3: Review Service — LLM + RAG upgrade

**Files:**
- Modify: `backend/app/services/review_service.py`

This is the largest change. Three things to modify:
1. Add LLM review function (`_llm_review`) and real evidence retrieval
2. Keep old `_match_risks` as fallback
3. Update `run_review_task` to use RAG + LLM

- [ ] **Step 1: Add imports at top of file**

After the existing imports (line 15), add:

```python
import json

from langchain_community.chat_models import ChatTongyi
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.core.config import settings
from app.rag.engine import rag_engine
```

- [ ] **Step 2: Add LLM review prompt and function**

Insert after the `RISK_PATTERNS` constant (after line 77, before the `_match_risks` function):

```python
# =====================================================================
# LLM 审查 Prompt（Week 2: ChatTongyi + RAG 证据注入）
# =====================================================================

REVIEW_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深大宗商品交易合同审查专家。请审查以下合同条款，识别风险点。

审查要求：
1. 参考提供的知识库证据进行判断
2. 输出严格符合格式的 JSON
3. 不要输出 JSON 以外的任何内容

JSON 格式：
{{
    "risk_level": "高|中|低|无明显风险",
    "risk_type": "风险类型名称",
    "issue_summary": "问题说明",
    "suggestion": "修改建议",
    "suggested_text": "建议改写文本"
}}

风险等级定义：
- 高：可能导致重大损失、违法违规、合同目的无法实现
- 中：可能导致履约争议、付款争议或责任不清
- 低：表述不够严谨但短期影响有限
- 无明显风险：未发现明显问题

如果未发现风险，risk_level 填"无明显风险"，risk_type 留空，issue_summary 填"未发现明显风险点"。
"""),
    ("user", """合同条款类型：{clause_type}

条款原文：
{clause_text}

相关知识库证据：
{evidence_text}

请审查该条款并输出 JSON："""),
])


def _llm_review(clause_text: str, clause_type: str, evidence: list[dict]) -> list[dict]:
    """使用 ChatTongyi (千问) + RAG 证据进行条款风险审查。

    失败时逐级回退：第一次 JSON 解析失败重试一次，仍失败则回退到关键词规则。

    Args:
        clause_text: 条款原文
        clause_type: 条款类型
        evidence: RAG 检索返回的知识片段列表

    Returns:
        风险列表（单元素），格式与 _match_risks 兼容
    """
    evidence_text = "\n".join([
        f"[{e.get('source_type', '')}] {e.get('source_title', '')}: {e.get('chunk_text', '')}"
        for e in evidence
    ]) if evidence else "未检索到直接相关知识依据，请基于合同审查一般原则进行判断。"

    # 校验 API 配置
    if not settings.qwen_api_key or "替换" in settings.qwen_api_key:
        return _match_risks(clause_text, clause_type)

    llm = ChatTongyi(
        model=settings.qwen_chat_model,
        dashscope_api_key=settings.qwen_api_key,
        temperature=0.1,
    )

    chain = REVIEW_PROMPT | llm | StrOutputParser()

    def _try_parse() -> dict | None:
        """尝试调用 LLM 并解析 JSON，失败返回 None。"""
        try:
            raw = chain.invoke({
                "clause_text": clause_text,
                "clause_type": clause_type,
                "evidence_text": evidence_text,
            })
            # 清理可能的 markdown 代码块包裹
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("\n```", 1)[0]
            result = json.loads(raw)

            risk_level = result.get("risk_level", "无明显风险")
            if risk_level not in ("高", "中", "低", "无明显风险"):
                risk_level = "无明显风险"

            return {
                "risk_level": risk_level,
                "risk_type": result.get("risk_type", ""),
                "issue_summary": result.get("issue_summary", ""),
                "suggestion": result.get("suggestion", ""),
                "suggested_text": result.get("suggested_text", ""),
            }
        except Exception:
            return None

    # 第一次尝试
    result = _try_parse()
    if result:
        return [result]

    # 重试一次
    result = _try_parse()
    if result:
        return [result]

    # 兜底：回退到关键词规则
    return _match_risks(clause_text, clause_type)


def _retrieve_evidence(clause_text: str, clause_type: str, top_k: int = 3) -> list[dict]:
    """从 RAG 知识库检索条款相关的证据片段。

    Args:
        clause_text: 条款原文（作为检索查询）
        clause_type: 条款类型
        top_k: 返回数量

    Returns:
        EvidenceSource 兼容的字典列表
    """
    if not rag_engine.is_ready:
        return []
    return rag_engine.retrieve(query=clause_text, clause_type=clause_type, top_k=top_k)
```

- [ ] **Step 3: Replace `_generate_mock_evidence` with real evidence**

Replace the `_generate_mock_evidence` function (lines 143-164) with:

```python
def _build_evidence(clause_text: str, clause_type: str) -> list[EvidenceSource]:
    """从 RAG 检索结果构建 EvidenceSource 列表。

    合并 RAG 检索证据和规则命中证据。

    Args:
        clause_text: 条款原文
        clause_type: 条款类型

    Returns:
        EvidenceSource 列表
    """
    rag_results = _retrieve_evidence(clause_text, clause_type, top_k=3)
    if rag_results:
        return [
            EvidenceSource(
                source_type=r.get("source_type", ""),
                source_title=r.get("source_title", ""),
                evidence_summary=r.get("chunk_text", "")[:200],
                similarity=r.get("similarity", 0.0),
                chunk_id=r.get("chunk_id"),
            )
            for r in rag_results
        ]
    # RAG 未就绪或无结果：返回空列表
    return []
```

- [ ] **Step 4: Update `run_review_task` to use LLM + RAG**

In `run_review_task`, replace the mock sleep + keyword matching block (lines 344-356). Replace:

```python
        # 模拟 LLM 审查耗时（Week 2 将替换为真实 API 调用）
        await asyncio.sleep(0.3)

        # ── 风险匹配 ──
        risks = _match_risks(clause["original_text"], clause["clause_type"])
        if not risks:
            risks = [_classify_default_risk(clause["clause_type"])]
```

With:

```python
        # ── RAG 检索 + LLM 风险审查（Week 2）──
        risks = _llm_review(
            clause["original_text"], clause["clause_type"],
            evidence=_retrieve_evidence(clause["original_text"], clause["clause_type"]),
        )
        if not risks:
            risks = [_classify_default_risk(clause["clause_type"])]
```

And replace the evidence generation line (line 359):

```python
        evidence = _generate_mock_evidence(clause["clause_type"], primary["risk_type"])
```

With:

```python
        evidence = _build_evidence(clause["original_text"], clause["clause_type"])
```

- [ ] **Step 5: Verify review service imports**

```bash
cd backend && .venv/Scripts/python -c "from app.services.review_service import _llm_review, _retrieve_evidence; print('import OK')"
```

Expected: `import OK`

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/review_service.py
git commit -m "feat: Review Service — LLM + RAG 审查替换关键词匹配

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 4: End-to-end verification

- [ ] **Step 1: Start the backend server**

```bash
cd backend && .venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Check `http://127.0.0.1:8000/docs` loads successfully.

- [ ] **Step 2: Test knowledge document indexing**

```bash
# Create a knowledge document
curl -X POST http://127.0.0.1:8000/api/knowledge/documents \
  -H "Content-Type: application/json" \
  -d '{"title":"测试法规","source_type":"法规","description":"测试"}'

# Upload text content (replace {id} with actual ID from above)
curl -X POST "http://127.0.0.1:8000/api/knowledge/documents/{id}/upload" \
  -F "file=@test_doc.txt"

# Index into Chroma
curl -X POST "http://127.0.0.1:8000/api/knowledge/documents/{id}/index"
```

Verify: document `indexed` becomes `true`, `chunk_count` > 0.

- [ ] **Step 3: Test contract review with RAG**

```bash
# Set contract text（CT-0001 from seed data）
curl -X POST "http://127.0.0.1:8000/api/contracts/CT-0001/text" \
  -H "Content-Type: application/json" \
  -d '{"text":"第一条 合同双方\n买方：某公司\n卖方：山西焦煤集团\n\n第二条 付款条件\n买方应在合同签订后3日内支付100%预付款，无论何种原因概不退款。"}'

# Create review task
curl -X POST "http://127.0.0.1:8000/api/contracts/CT-0001/review-tasks"

# Check review results
curl "http://127.0.0.1:8000/api/contracts/CT-0001/review-results"
```

Verify: `compliance_basis` field contains real RAG evidence (non-empty source_title, chunk_id).

- [ ] **Step 4: Test SSE streaming**

Subscribe to SSE in a browser or with curl:
```bash
curl -N "http://127.0.0.1:8000/api/review-tasks/{task_id}/events"
```

Verify: events flow in order — `task_started` → `clause_started` → `clause_completed` (× N) → `task_completed`.

- [ ] **Step 5: Commit verification notes**

```bash
git add -A
git commit -m "test: Week 2 RAG + LLM 端到端验证通过"
```
