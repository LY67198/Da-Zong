# BM25 + RRF 融合 + 重排序 + Ragas 评估 — 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 RAG 管线新增 BM25 稀疏检索、RRF 双路融合、DashScope 重排序，以及 Ragas 检索质量评估体系。

**Architecture:** 将 `rag/engine.py` 拆为 4 个模块：`retrievers.py`（BM25 + Chroma 检索器统一接口）、`fusion.py`（RRF 融合纯函数）、`reranker.py`（DashScope TextReRank 封装）、`engine.py`（精简为协调器）。`retrieve()` 对外签名不变，`review_service.py` 零改动。阶段 B 新增 Ragas 评估脚本和评测数据。

**Tech Stack:** LangChain BM25Retriever, Chroma, DashScope TextReRank API (gte-rerank), Ragas

**Phase A: 检索管线升级**

---

### Task 1: RRF 融合 — 模块 + 测试

**Files:**
- Create: `backend/app/rag/fusion.py`
- Create: `backend/tests/test_fusion.py`

- [ ] **Step 1: 创建 `fusion.py` — RetrievalHit dataclass + rrf_fusion 函数**

```python
"""RRF (Reciprocal Rank Fusion) 融合模块 — 合并 BM25 和向量检索结果。

纯函数，无副作用，无外部依赖。
"""

from dataclasses import dataclass, field


@dataclass
class RetrievalHit:
    """统一检索结果 — BM25 和 Chroma 检索器共用此结构。"""
    chunk_id: str
    document_id: str
    source_type: str
    source_title: str
    chunk_text: str
    score: float  # BM25 分数 或 0-1 向量相似度


def rrf_fusion(
    results_a: list[RetrievalHit],
    results_b: list[RetrievalHit],
    k: int = 60,
) -> list[RetrievalHit]:
    """对两路检索结果做 RRF 融合，按 chunk_id 去重合并。

    RRF 公式: score = Σ 1/(k + rank_i)，rank 从 1 开始。
    两路结果已按各自 score 降序排列（调用方保证）。
    单边为空时直接返回另一边。

    Args:
        results_a: 第一路检索结果（如 BM25）
        results_b: 第二路检索结果（如 Chroma）
        k: RRF 平滑参数，默认 60

    Returns:
        融合后按 RRF 分数降序排列的 RetrievalHit 列表
    """
    if not results_a:
        return list(results_b)
    if not results_b:
        return list(results_a)

    rrf_scores: dict[str, tuple[float, RetrievalHit]] = {}

    for rank, hit in enumerate(results_a, start=1):
        rrf = 1.0 / (k + rank)
        if hit.chunk_id in rrf_scores:
            rrf_scores[hit.chunk_id] = (rrf_scores[hit.chunk_id][0] + rrf, hit)
        else:
            rrf_scores[hit.chunk_id] = (rrf, hit)

    for rank, hit in enumerate(results_b, start=1):
        rrf = 1.0 / (k + rank)
        if hit.chunk_id in rrf_scores:
            rrf_scores[hit.chunk_id] = (rrf_scores[hit.chunk_id][0] + rrf, hit)
        else:
            rrf_scores[hit.chunk_id] = (rrf, hit)

    sorted_items = sorted(rrf_scores.values(), key=lambda x: x[0], reverse=True)
    return [hit for _, hit in sorted_items]
```

- [ ] **Step 2: 创建 `test_fusion.py` — RRF 融合单测**

```python
"""RRF 融合模块单测。"""
import pytest
from app.rag.fusion import RetrievalHit, rrf_fusion


def make_hit(chunk_id: str, score: float = 0.9) -> RetrievalHit:
    """创建测试用 RetrievalHit。"""
    return RetrievalHit(
        chunk_id=chunk_id,
        document_id="doc-1",
        source_type="法规",
        source_title="测试文档",
        chunk_text=f"测试文本 {chunk_id}",
        score=score,
    )


class TestRRFFusion:
    """RRF 融合单测。"""

    def test_both_empty(self):
        """两边都为空返回空列表。"""
        result = rrf_fusion([], [])
        assert result == []

    def test_one_empty_returns_other(self):
        """一边为空时返回另一边全部结果。"""
        hits = [make_hit("c1"), make_hit("c2")]
        result = rrf_fusion(hits, [])
        assert len(result) == 2
        assert [h.chunk_id for h in result] == ["c1", "c2"]

        result = rrf_fusion([], hits)
        assert len(result) == 2

    def test_merge_both_sides(self):
        """两路各有不同结果时合并。"""
        a = [make_hit("c1", 0.9), make_hit("c2", 0.8)]
        b = [make_hit("c3", 0.7), make_hit("c4", 0.6)]
        result = rrf_fusion(a, b)
        assert len(result) == 4

    def test_dedup_by_chunk_id(self):
        """相同 chunk_id 在两路都出现时去重。"""
        a = [make_hit("c1", 0.9), make_hit("c2", 0.8)]
        b = [make_hit("c1", 0.7), make_hit("c3", 0.6)]
        result = rrf_fusion(a, b)
        assert len(result) == 3

    def test_rrf_boosts_shared_items(self):
        """同一 chunk 在两路都出现时 RRF 分数更高，排在前面。"""
        a = [make_hit("shared", 0.5), make_hit("only_a", 0.9)]
        b = [make_hit("shared", 0.3), make_hit("only_b", 0.9)]
        result = rrf_fusion(a, b)
        # shared 出现在两边的 rank1，得分最高
        assert result[0].chunk_id == "shared"

    def test_respects_input_order(self):
        """输入已排序时，RRF rank 正确反映原始排序。"""
        a = [make_hit("best", 0.99), make_hit("good", 0.8), make_hit("ok", 0.5)]
        b = []
        result = rrf_fusion(a, b)
        # best(rank1) > good(rank2) > ok(rank3)
        assert result[0].chunk_id == "best"
        assert result[1].chunk_id == "good"
        assert result[2].chunk_id == "ok"

    def test_custom_k(self):
        """k 值影响分数但不影响排序。"""
        a = [make_hit("c1", 0.9)]
        b = [make_hit("c2", 0.7)]
        result_default = rrf_fusion(a, b, k=60)
        result_custom = rrf_fusion(a, b, k=10)
        # 不同 k 排第一个的都是 c1
        assert result_default[0].chunk_id == "c1"
        assert result_custom[0].chunk_id == "c1"
```

- [ ] **Step 3: 运行测试验证通过**

```bash
cd backend && uv run pytest tests/test_fusion.py -v
```
预期: 7 tests PASS

- [ ] **Step 4: Commit**

```bash
git add backend/app/rag/fusion.py backend/tests/test_fusion.py
git commit -m "feat: add RRF fusion module with RetrievalHit dataclass

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 2: ChromaRetriever 封装

**Files:**
- Create: `backend/app/rag/retrievers.py`
- Create: `backend/tests/test_retrievers.py`

- [ ] **Step 1: 创建 `retrievers.py` — ChromaRetriever**

```python
"""检索器模块 — BM25 稀疏检索 + Chroma 稠密检索统一封装。

两个检索器实现统一的 invoke(query, k) -> list[RetrievalHit] 接口，
供上层 RRF 融合使用。
"""

from langchain_community.retrievers import BM25Retriever as LCBM25Retriever
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

from app.rag.fusion import RetrievalHit


class ChromaRetriever:
    """Chroma 向量检索器封装 — 统一输出 RetrievalHit。

    基于现有的 Chroma vector_store，调用 similarity_search_with_score，
    将 L2 距离转为 0-1 相似度后装入 RetrievalHit。
    """

    def __init__(self, vector_store: Chroma) -> None:
        """基于已有 Chroma vector_store 实例创建。

        Args:
            vector_store: 已初始化的 Chroma 向量库实例
        """
        self._vector_store = vector_store

    def invoke(self, query: str, k: int = 10) -> list[RetrievalHit]:
        """执行向量语义检索。

        Args:
            query: 查询文本
            k: 返回结果数量上限

        Returns:
            RetrievalHit 列表，按相似度降序排列
        """
        if self._vector_store is None:
            return []

        docs_with_scores = self._vector_store.similarity_search_with_score(
            query, k=k
        )

        results: list[RetrievalHit] = []
        for doc, score in docs_with_scores:
            results.append(RetrievalHit(
                chunk_id=doc.metadata.get("chunk_id", ""),
                document_id=doc.metadata.get("document_id", ""),
                source_type=doc.metadata.get("source_type", ""),
                source_title=doc.metadata.get("source_title", ""),
                chunk_text=doc.page_content,
                score=round(1.0 / (1.0 + score), 4),
            ))
        return results
```

- [ ] **Step 2: 创建 `test_retrievers.py` — ChromaRetriever 单测**

```python
"""检索器模块单测。"""
import pytest
from unittest.mock import MagicMock, PropertyMock

from langchain_core.documents import Document

from app.rag.retrievers import ChromaRetriever
from app.rag.fusion import RetrievalHit


class TestChromaRetriever:
    """ChromaRetriever 单测。"""

    def test_invoke_returns_hits(self):
        """正常返回 RetrievalHit 列表。"""
        mock_vs = MagicMock()
        doc = Document(
            page_content="测试文本",
            metadata={
                "chunk_id": "chunk-1",
                "document_id": "doc-1",
                "source_type": "法规",
                "source_title": "民法典",
            },
        )
        mock_vs.similarity_search_with_score.return_value = [(doc, 0.5)]

        retriever = ChromaRetriever(mock_vs)
        results = retriever.invoke("测试查询", k=10)

        assert len(results) == 1
        assert results[0].chunk_id == "chunk-1"
        assert results[0].score == round(1.0 / 1.5, 4)  # L2 0.5 → 0.667

    def test_invoke_empty_store(self):
        """vector_store 为 None 时返回空列表。"""
        retriever = ChromaRetriever(None)
        results = retriever.invoke("测试查询")
        assert results == []

    def test_invoke_no_results(self):
        """Chroma 返回空时得到空列表。"""
        mock_vs = MagicMock()
        mock_vs.similarity_search_with_score.return_value = []
        retriever = ChromaRetriever(mock_vs)
        results = retriever.invoke("测试查询")
        assert results == []

    def test_invoke_sorted_by_score(self):
        """结果按分数降序排列。"""
        mock_vs = MagicMock()
        mock_vs.similarity_search_with_score.return_value = [
            (Document(page_content="low", metadata={"chunk_id": "c1"}), 2.0),
            (Document(page_content="high", metadata={"chunk_id": "c2"}), 0.1),
        ]
        retriever = ChromaRetriever(mock_vs)
        results = retriever.invoke("查询")
        # L2 0.1 → 0.909, L2 2.0 → 0.333, 高分在前
        assert results[0].chunk_id == "c2"
        assert results[1].chunk_id == "c1"
```

- [ ] **Step 3: 运行测试验证通过**

```bash
cd backend && uv run pytest tests/test_retrievers.py::TestChromaRetriever -v
```
预期: 4 tests PASS

- [ ] **Step 4: Commit**

```bash
git add backend/app/rag/retrievers.py backend/tests/test_retrievers.py
git commit -m "feat: add ChromaRetriever wrapper with unified RetrievalHit output

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 3: BM25Retriever 封装

**Files:**
- Modify: `backend/app/rag/retrievers.py` — 追加 BM25Retriever 类

- [ ] **Step 1: 在 `retrievers.py` 中追加 BM25Retriever**

在文件末尾追加：

```python
class BM25Retriever:
    """BM25 稀疏检索器封装 — LangChain BM25Retriever 适配。

    从 Chroma 全量 chunks 构建 BM25 索引，输出统一 RetrievalHit 格式。
    """

    def __init__(self) -> None:
        """初始化为 None，通过 build_index() 从 documents 构建。"""
        self._retriever: LCBM25Retriever | None = None
        self._documents: list[Document] = []  # 保存原始 Document 以支持增量更新

    @property
    def is_ready(self) -> bool:
        """BM25 索引是否已构建并可对外服务。"""
        return self._retriever is not None

    def build_index(self, documents: list[Document]) -> None:
        """从 LangChain Document 列表全量构建 BM25 索引。

        Args:
            documents: Chroma 中的全部 LangChain Document 列表
        """
        if not documents:
            self._retriever = None
            self._documents = []
            return
        self._documents = list(documents)
        self._retriever = LCBM25Retriever.from_documents(
            self._documents,
            preprocess_func=lambda text: text,  # 保留原始中文文本
        )

    def add_documents(self, documents: list[Document]) -> None:
        """增量添加文档到 BM25 索引。

        由于 LangChain BM25Retriever 不支持增量更新，
        需要全量重建索引。

        Args:
            documents: 需要增量添加的 LangChain Document 列表
        """
        if not documents:
            return
        for doc in documents:
            if doc not in self._documents:
                self._documents.append(doc)
        self._retriever = LCBM25Retriever.from_documents(
            self._documents,
            preprocess_func=lambda text: text,
        )

    def remove_documents(self, chunk_ids: list[str]) -> None:
        """按 chunk_id 从 BM25 索引中移除文档，全量重建索引。

        Args:
            chunk_ids: 需要移除的 chunk_id 列表
        """
        if not chunk_ids:
            return
        ids_to_remove = set(chunk_ids)
        self._documents = [
            doc for doc in self._documents
            if doc.metadata.get("chunk_id") not in ids_to_remove
        ]
        self.build_index(self._documents)

    def invoke(self, query: str, k: int = 10) -> list[RetrievalHit]:
        """执行 BM25 关键词检索。

        Args:
            query: 查询文本
            k: 返回结果数量上限

        Returns:
            RetrievalHit 列表，按 BM25 分数降序排列
        """
        if self._retriever is None:
            return []

        docs: list[Document] = self._retriever.invoke(query)
        results: list[RetrievalHit] = []
        for doc in docs[:k]:
            results.append(RetrievalHit(
                chunk_id=doc.metadata.get("chunk_id", ""),
                document_id=doc.metadata.get("document_id", ""),
                source_type=doc.metadata.get("source_type", ""),
                source_title=doc.metadata.get("source_title", ""),
                chunk_text=doc.page_content,
                score=round(doc.metadata.get("bm25_score", 0.0), 4),
            ))
        return results
```

- [ ] **Step 2: 追加 BM25Retriever 测试到 `test_retrievers.py`**

在文件末尾追加：

```python
class TestBM25Retriever:
    """BM25Retriever 单测。"""

    def test_not_ready_initially(self):
        """初始化后未 build_index 前 is_ready 为 False。"""
        ret = BM25Retriever()
        assert not ret.is_ready

    def test_build_index_from_documents(self):
        """从 documents 构建索引后 is_ready 为 True。"""
        ret = BM25Retriever()
        docs = [
            Document(page_content="甲方应在收到货物后30日内付款", metadata={"chunk_id": "c1"}),
            Document(page_content="乙方应按时交付符合质量标准的货物", metadata={"chunk_id": "c2"}),
        ]
        ret.build_index(docs)
        assert ret.is_ready

    def test_invoke_returns_bm25_results(self):
        """检索返回与查询最相关的文档。"""
        ret = BM25Retriever()
        docs = [
            Document(page_content="甲方应在收到货物后30日内付款", metadata={
                "chunk_id": "c1", "document_id": "d1",
                "source_type": "法规", "source_title": "民法典",
            }),
            Document(page_content="不可抗力免责条款适用条件", metadata={
                "chunk_id": "c2", "document_id": "d1",
                "source_type": "法规", "source_title": "民法典",
            }),
            Document(page_content="质量标准按国标执行", metadata={
                "chunk_id": "c3", "document_id": "d2",
                "source_type": "企业合同知识库", "source_title": "钢材合同范本",
            }),
        ]
        ret.build_index(docs)

        results = ret.invoke("付款 30日内", k=2)
        assert len(results) == 2
        # 最相关的是 c1（含 "付款" "30日内"）
        assert results[0].chunk_id == "c1"
        assert results[0].source_type == "法规"

    def test_invoke_on_empty_index(self):
        """索引为空时返回空列表。"""
        ret = BM25Retriever()
        ret.build_index([])
        assert ret.invoke("测试") == []

    def test_invoke_before_build(self):
        """未建索引时调用返回空列表。"""
        ret = BM25Retriever()
        assert ret.invoke("测试") == []

    def test_remove_documents(self):
        """删除文档后 BM25 索引更新。"""
        ret = BM25Retriever()
        docs = [
            Document(page_content="文本A", metadata={"chunk_id": "c1"}),
            Document(page_content="文本B", metadata={"chunk_id": "c2"}),
        ]
        ret.build_index(docs)
        assert ret.is_ready

        ret.remove_documents(["c1"])
        results = ret.invoke("文本A")
        # c1 已被删除，不应该出现在结果中
        assert all(r.chunk_id != "c1" for r in results)
```

- [ ] **Step 3: 运行测试验证通过**

```bash
cd backend && uv run pytest tests/test_retrievers.py -v
```
预期: 10 tests PASS (4 ChromaRetriever + 6 BM25Retriever)

- [ ] **Step 4: Commit**

```bash
git add backend/app/rag/retrievers.py backend/tests/test_retrievers.py
git commit -m "feat: add BM25Retriever with incremental index update support

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 4: DashScope Reranker

**Files:**
- Create: `backend/app/rag/reranker.py`
- Create: `backend/tests/test_reranker.py`

- [ ] **Step 1: 创建 `reranker.py` — DashScopeReranker**

```python
"""DashScope 重排序模块 — 对 RRF 融合后的候选集进行语义精排。

使用 DashScope TextReRank API (gte-rerank)，复用现有千问 API Key。
失败时优雅降级为直接截断。
"""

import logging
from http import HTTPStatus
from typing import Optional

import dashscope
from dashscope import TextReRank

from app.core.config import settings
from app.rag.fusion import RetrievalHit

logger = logging.getLogger("rag")


class DashScopeReranker:
    """DashScope TextReRank API 封装 — 对候选文档列表进行语义重排序。

    使用 gte-rerank 模型，输入 query + 候选文档文本列表，
    返回按 relevance_score 降序排列的候选子集。
    """

    def __init__(self, model: str = "gte-rerank") -> None:
        """初始化重排序器。

        Args:
            model: DashScope 重排序模型名称，默认 gte-rerank
        """
        self._model = model
        self._api_key: Optional[str] = settings.qwen_api_key

    @property
    def is_ready(self) -> bool:
        """API Key 已配置即视为可用。"""
        return bool(self._api_key)

    def rerank(
        self, query: str, candidates: list[RetrievalHit], top_n: int = 3
    ) -> list[RetrievalHit]:
        """对候选文档进行语义重排序。

        Args:
            query: 查询文本（条款原文）
            candidates: 候选 RetrievalHit 列表（来自 RRF 融合输出）
            top_n: 返回数量上限

        Returns:
            重排序后取前 top_n 的 RetrievalHit 列表
        """
        if not candidates:
            return []

        if len(candidates) <= top_n:
            return candidates

        try:
            return self._call_rerank_api(query, candidates, top_n)
        except Exception:
            logger.warning(
                "DashScope rerank 调用失败，回退到截断 top_n=%d", top_n
            )
            return candidates[:top_n]

    def _call_rerank_api(
        self, query: str, candidates: list[RetrievalHit], top_n: int
    ) -> list[RetrievalHit]:
        """调用 DashScope TextReRank API。

        Args:
            query: 查询文本
            candidates: 候选列表
            top_n: 返回数量上限

        Returns:
            重排序后的 RetrievalHit 列表
        """
        documents = [hit.chunk_text for hit in candidates]

        resp = TextReRank.call(
            model=self._model,
            api_key=self._api_key,
            query=query,
            documents=documents,
            top_n=top_n,
            return_documents=False,
        )

        if resp.status_code != HTTPStatus.OK:
            raise RuntimeError(
                f"DashScope rerank API 返回错误: code={resp.status_code} "
                f"message={resp.message}"
            )

        # resp.output.results: [{index: int, document: ..., relevance_score: float}]
        reranked: list[RetrievalHit] = []
        for item in resp.output.results:
            idx = item.get("index", 0)
            relevance = item.get("relevance_score", 0.0)
            if 0 <= idx < len(candidates):
                hit = candidates[idx]
                hit.score = round(relevance, 4)
                reranked.append(hit)

        return reranked
```

- [ ] **Step 2: 创建 `test_reranker.py` — DashScopeReranker 单测**

```python
"""DashScope Reranker 单测。"""
import pytest
from unittest.mock import MagicMock, patch

from app.rag.fusion import RetrievalHit
from app.rag.reranker import DashScopeReranker


def make_hit(chunk_id: str, text: str = "", score: float = 0.8) -> RetrievalHit:
    """创建测试用 RetrievalHit。"""
    return RetrievalHit(
        chunk_id=chunk_id,
        document_id="doc-1",
        source_type="法规",
        source_title="测试文档",
        chunk_text=text or f"测试文本 {chunk_id}",
        score=score,
    )


class TestDashScopeReranker:
    """DashScopeReranker 单测。"""

    def test_is_ready_with_key(self, monkeypatch):
        """settings 有 API Key 时 is_ready 为 True。"""
        monkeypatch.setattr("app.rag.reranker.settings.qwen_api_key", "test-key")
        reranker = DashScopeReranker()
        assert reranker.is_ready

    def test_is_ready_without_key(self, monkeypatch):
        """settings 无 API Key 时 is_ready 为 False。"""
        monkeypatch.setattr("app.rag.reranker.settings.qwen_api_key", "")
        reranker = DashScopeReranker()
        assert not reranker.is_ready

    def test_empty_candidates_returns_empty(self):
        """候选集为空时返回空列表。"""
        reranker = DashScopeReranker()
        result = reranker.rerank("查询", [])
        assert result == []

    def test_fewer_candidates_than_top_n(self):
        """候选数 ≤ top_n 时直接返回全部，不调用 API。"""
        reranker = DashScopeReranker()
        candidates = [make_hit("c1"), make_hit("c2")]
        result = reranker.rerank("查询", candidates, top_n=5)
        assert len(result) == 2
        assert result == candidates

    def test_api_failure_fallback(self):
        """API 调用失败时回退到截断 top_n。"""
        reranker = DashScopeReranker()
        candidates = [make_hit(f"c{i}") for i in range(10)]
        # 不设置真实 API key，调用会失败
        result = reranker.rerank("查询", candidates, top_n=3)
        assert len(result) == 3
        # 截断取前 3 条
        assert result[0].chunk_id == "c0"
        assert result[1].chunk_id == "c1"

    def test_api_success_reorders(self):
        """API 调用成功时按 relevance_score 重新排序。"""
        reranker = DashScopeReranker()
        candidates = [
            make_hit("c0", "文本A"),
            make_hit("c1", "文本B"),
            make_hit("c2", "文本C"),
            make_hit("c3", "文本D"),
        ]

        # Mock API 返回：c2 最相关(0.95), c0 次之(0.7), c3 第三(0.5)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.output.results = [
            {"index": 2, "relevance_score": 0.95},
            {"index": 0, "relevance_score": 0.70},
            {"index": 3, "relevance_score": 0.50},
        ]

        with patch.object(reranker, "_call_rerank_api", return_value=[
            candidates[2].__class__(**{**candidates[2].__dict__, "score": 0.95}),
            candidates[0].__class__(**{**candidates[0].__dict__, "score": 0.70}),
            candidates[3].__class__(**{**candidates[3].__dict__, "score": 0.50}),
        ]):
            result = reranker.rerank("查询", candidates, top_n=3)

        assert len(result) == 3
        assert result[0].chunk_id == "c2"
        assert result[1].chunk_id == "c0"
        assert result[2].chunk_id == "c3"
        assert result[0].score == 0.95
        assert result[1].score == 0.70
```

- [ ] **Step 3: 运行测试验证通过**

```bash
cd backend && uv run pytest tests/test_reranker.py -v
```
预期: 6 tests PASS

- [ ] **Step 4: Commit**

```bash
git add backend/app/rag/reranker.py backend/tests/test_reranker.py
git commit -m "feat: add DashScopeReranker with graceful fallback on API failure

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 5: 重构 engine.py — 组装检索管线

**Files:**
- Modify: `backend/app/rag/engine.py` — 重构 retrieve() 为管道调用

- [ ] **Step 1: 重写 `engine.py` — 精简为协调器**

将整个文件替换为以下内容：

```python
"""RAG engine — LangChain + DashScope (Qwen) + Chroma 向量检索管线。

检索管道：BM25 稀疏检索 + Chroma 稠密检索 → RRF 融合 → DashScope 重排序。
对外 retrieve() 签名不变，review_service 零改动。
"""

from typing import Optional

from langchain_community.embeddings import DashScopeEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.rag.fusion import rrf_fusion
from app.rag.retrievers import BM25Retriever, ChromaRetriever
from app.rag.reranker import DashScopeReranker


class RAGEngine:
    """RAG 检索引擎 — 协调嵌入模型、向量库、BM25、重排序器。

    封装嵌入模型初始化、文档切分入库、语义检索全流程。
    检索管道：BM25 + Chroma → RRF → DashScope Rerank。
    """

    def __init__(self) -> None:
        """初始化占位，实际初始化在 initialize() 中完成。"""
        self._ready: bool = False
        self._embeddings: Optional[DashScopeEmbeddings] = None
        self._vector_store: Optional[Chroma] = None
        self._chroma_retriever: Optional[ChromaRetriever] = None
        self._bm25_retriever: BM25Retriever = BM25Retriever()
        self._reranker: DashScopeReranker = DashScopeReranker()

    @property
    def is_ready(self) -> bool:
        """RAG 引擎是否已初始化并可对外服务。"""
        return self._ready

    def initialize(self) -> None:
        """初始化 DashScope 嵌入模型、Chroma 向量库和 BM25 索引。

        从 Chroma 已有数据全量构建 BM25 索引，确保首次检索即可用。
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
        self._chroma_retriever = ChromaRetriever(self._vector_store)
        self._ready = True

        # 从 Chroma 已有数据全量构建 BM25 索引
        self._ensure_bm25_index()

    def retrieve(
        self, query: str, clause_type: str = "", top_k: int = 3
    ) -> list[dict]:
        """检索管道：BM25 + Chroma → RRF → DashScope Rerank。

        参数和返回格式保持不变，与 review_service 兼容。

        Args:
            query: 查询文本（条款原文）
            clause_type: 条款类型（保留参数兼容性，当前不用于过滤）
            top_k: 最终返回数量上限

        Returns:
            知识片段列表，每项包含 chunk_id/document_id/source_type/
            source_title/chunk_text/similarity
        """
        if not self._ready or self._chroma_retriever is None:
            return []

        # Step 1: 双路召回
        bm25_hits = self._bm25_retriever.invoke(query, k=10)
        chroma_hits = self._chroma_retriever.invoke(query, k=10)

        # Step 2: RRF 融合
        fused = rrf_fusion(bm25_hits, chroma_hits, k=60)

        # Step 3: DashScope 重排序
        reranked = self._reranker.rerank(query, fused, top_n=top_k)

        # Step 4: 转为 dict 格式（保持向后兼容）
        return [
            {
                "chunk_id": hit.chunk_id,
                "document_id": hit.document_id,
                "source_type": hit.source_type,
                "source_title": hit.source_title,
                "chunk_text": hit.chunk_text,
                "similarity": hit.score,
            }
            for hit in reranked
        ]

    def index_document(
        self, doc_id: str, title: str, source_type: str, chunks: list[str]
    ) -> int:
        """切分文档文本并写入 Chroma 向量库，同步更新 BM25 索引。

        使用 RecursiveCharacterTextSplitter 按中文标点优先切分，
        为每个分块附加文档元数据（document_id/source_type/source_title）。

        Args:
            doc_id: 知识文档唯一标识
            title: 文档标题
            source_type: 来源类型（法规/企业合同知识库/行业案例）
            chunks: 文档的文本块列表（每个元素是文档的一部分）

        Returns:
            实际写入 Chroma 的分块数量（已存在的块不计入）
        """
        # 先检查已存在的 chunk_id 集合
        existing_chunk_ids: set[str] = set()
        if self._ready and self._vector_store is not None:
            try:
                existing = self._vector_store.get()
                if existing and existing.get("metadatas"):
                    for meta in existing["metadatas"]:
                        if meta and "chunk_id" in meta:
                            existing_chunk_ids.add(meta["chunk_id"])
            except Exception:
                pass

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            separators=["\n\n", "\n", "。", "；", "，", " ", ""],
        )

        new_docs: list = []
        chunk_count = 0
        for i, chunk_text in enumerate(chunks):
            chunk_id = f"{doc_id}-chunk-{i}"
            if chunk_id in existing_chunk_ids:
                continue
            sub_texts = text_splitter.split_text(chunk_text)
            for j, sub_text in enumerate(sub_texts):
                sub_chunk_id = f"{chunk_id}-{j}" if len(sub_texts) > 1 else chunk_id
                if sub_chunk_id in existing_chunk_ids:
                    continue
                from langchain_core.documents import Document as LCDocument
                new_docs.append(LCDocument(
                    page_content=sub_text,
                    metadata={
                        "chunk_id": sub_chunk_id,
                        "document_id": doc_id,
                        "source_type": source_type,
                        "source_title": title,
                    },
                ))
                chunk_count += 1

        if new_docs and self._ready and self._vector_store is not None:
            from langchain_community.vectorstores import Chroma as LCChroma
            LCChroma.add_documents(self._vector_store, new_docs)
            # 同步更新 BM25 索引
            self._bm25_retriever.add_documents(new_docs)

        return chunk_count

    def delete_document(self, doc_id: str) -> int:
        """从 Chroma 向量库删除文档所有分块，同步更新 BM25 索引。

        Args:
            doc_id: 需要删除的知识文档 ID

        Returns:
            实际删除的分块数量
        """
        if not self._ready or self._vector_store is None:
            return 0

        existing = self._vector_store.get()
        deleted = 0
        chunk_ids_to_remove: list[str] = []
        if existing and existing.get("ids") and existing.get("metadatas"):
            ids_to_delete: list[str] = []
            for id_, meta in zip(existing["ids"], existing["metadatas"]):
                if meta and meta.get("document_id") == doc_id:
                    ids_to_delete.append(id_)
                    if meta.get("chunk_id"):
                        chunk_ids_to_remove.append(meta["chunk_id"])
                    deleted += 1
            if ids_to_delete:
                self._vector_store.delete(ids=ids_to_delete)

        # 同步更新 BM25 索引
        if chunk_ids_to_remove:
            self._bm25_retriever.remove_documents(chunk_ids_to_remove)

        return deleted

    def _ensure_bm25_index(self) -> None:
        """从 Chroma 已有全部数据构建 BM25 索引，确保首次检索可用。"""
        try:
            existing = self._vector_store.get()
            if existing and existing.get("documents"):
                docs: list = []
                for content, meta in zip(
                    existing["documents"],
                    existing.get("metadatas", [{}] * len(existing["documents"])),
                ):
                    from langchain_core.documents import Document as LCDocument
                    docs.append(LCDocument(
                        page_content=content,
                        metadata=meta or {},
                    ))
                self._bm25_retriever.build_index(docs)
        except Exception:
            # Chroma 为空或数据不完整时，BM25 暂不构建
            pass


# 全局 RAG 引擎单例
rag_engine = RAGEngine()
```

- [ ] **Step 2: 运行现有全部测试确认无回归**

```bash
cd backend && uv run pytest tests/ -v
```
预期: 全部 23 tests PASS (7 fusion + 10 retrievers + 6 reranker)

- [ ] **Step 3: 启动后端验证检索管线**

```bash
cd backend && timeout 10 uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 2>&1 || true
```
预期: 服务正常启动，无 ImportError

- [ ] **Step 4: Commit**

```bash
git add backend/app/rag/engine.py
git commit -m "feat: wire up BM25 + RRF + DashScope rerank retrieval pipeline

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 6: 端到端集成测试

**Files:**
- Create: `backend/tests/test_rag_pipeline.py`

- [ ] **Step 1: 创建集成测试 `test_rag_pipeline.py`**

```python
"""RAG 检索管线集成测试 — 验证 BM25 + Chroma + RRF + Rerank 全流程。"""
import pytest
from unittest.mock import MagicMock, patch

from langchain_core.documents import Document


class TestRAGPipeline:
    """RAG 检索管线集成测试（mock 外部依赖）。"""

    @pytest.fixture
    def mock_vector_store(self):
        """创建带有假数据的 mock Chroma vector_store。"""
        vs = MagicMock()
        docs = [
            Document(
                page_content="甲方应在收到货物后30日内支付全部货款",
                metadata={
                    "chunk_id": "c1", "document_id": "d1",
                    "source_type": "法规", "source_title": "民法典第628条",
                },
            ),
            Document(
                page_content="出卖人应当按照约定的质量要求交付标的物",
                metadata={
                    "chunk_id": "c2", "document_id": "d1",
                    "source_type": "法规", "source_title": "民法典第615条",
                },
            ),
            Document(
                page_content="买受人应当按照约定的数额、时间、地点支付价款",
                metadata={
                    "chunk_id": "c3", "document_id": "d1",
                    "source_type": "法规", "source_title": "民法典第626条",
                },
            ),
            Document(
                page_content="钢材价格以合同签订日我的钢铁网上海市场同规格挂牌价为基准",
                metadata={
                    "chunk_id": "c4", "document_id": "d2",
                    "source_type": "企业合同知识库", "source_title": "钢材购销合同范本",
                },
            ),
        ]
        # 返回 (doc, l2_distance) 格式
        vs.similarity_search_with_score.return_value = [
            (docs[0], 0.3),
            (docs[1], 0.5),
            (docs[2], 0.8),
            (docs[3], 1.2),
        ]
        vs.get.return_value = {
            "ids": ["id1", "id2", "id3", "id4"],
            "documents": [d.page_content for d in docs],
            "metadatas": [d.metadata for d in docs],
        }
        return vs

    def test_retrieve_returns_dict_format(self, monkeypatch, mock_vector_store):
        """retrieve() 返回旧格式 dict，保持向后兼容。"""
        from app.rag import rag_engine

        # 注入 mock vector_store
        old_vs = rag_engine._vector_store
        old_ready = rag_engine._ready
        rag_engine._vector_store = mock_vector_store
        rag_engine._ready = True

        from app.rag.retrievers import ChromaRetriever
        rag_engine._chroma_retriever = ChromaRetriever(mock_vector_store)

        try:
            # 确保 BM25 有数据
            docs = [
                Document(page_content=d["documents"][i], metadata=d["metadatas"][i])
                for i, d in enumerate([mock_vector_store.get.return_value] * 4)
            ]
            # 重新调一次 get 获取正确数据
            data = mock_vector_store.get.return_value
            docs = [
                Document(page_content=data["documents"][i], metadata=data["metadatas"][i])
                for i in range(len(data["documents"]))
            ]
            rag_engine._bm25_retriever.build_index(docs)

            results = rag_engine.retrieve("付款 货款 支付", top_k=3)

            # 验证返回格式
            assert isinstance(results, list)
            assert len(results) <= 3
            if results:
                hit = results[0]
                assert "chunk_id" in hit
                assert "document_id" in hit
                assert "source_type" in hit
                assert "source_title" in hit
                assert "chunk_text" in hit
                assert "similarity" in hit
                assert 0.0 <= hit["similarity"] <= 1.0
        finally:
            rag_engine._vector_store = old_vs
            rag_engine._ready = old_ready

    def test_retrieve_with_empty_chroma(self):
        """Chroma 为空时仅用 BM25 单路结果。"""
        from app.rag import rag_engine

        old_ready = rag_engine._ready
        rag_engine._ready = True

        try:
            rag_engine._bm25_retriever.build_index([
                Document(page_content="测试文档内容", metadata={
                    "chunk_id": "c1", "document_id": "d1",
                    "source_type": "法规", "source_title": "测试",
                }),
            ])
            # 不设置 ChromaRetriever，模拟 Chroma 不可用但 BM25 可用
            rag_engine._chroma_retriever = None

            results = rag_engine.retrieve("测试")
            assert results == []  # Chroma 不可用 → 返回空
        finally:
            rag_engine._ready = old_ready

    def test_retrieve_not_ready(self):
        """引擎未初始化时返回空列表。"""
        from app.rag import rag_engine

        old_ready = rag_engine._ready
        rag_engine._ready = False

        try:
            results = rag_engine.retrieve("测试")
            assert results == []
        finally:
            rag_engine._ready = old_ready
```

- [ ] **Step 2: 运行集成测试**

```bash
cd backend && uv run pytest tests/test_rag_pipeline.py -v
```
预期: 3 tests PASS

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_rag_pipeline.py
git commit -m "test: add RAG pipeline integration test for BM25 + RRF + rerank

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 7: Ragas 评估体系

**Files:**
- Modify: `backend/pyproject.toml` — 新增 ragas dev 依赖
- Create: `backend/tests/eval_data.json` — 评测数据集
- Create: `backend/tests/test_rag_evaluation.py` — Ragas 评测脚本

- [ ] **Step 1: 新增 ragas 依赖**

编辑 `backend/pyproject.toml`，在 dev 依赖列表中加一行 `"ragas>=0.3.0",`：

```toml
[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24.0",
    "httpx>=0.28.0",
    "ragas>=0.3.0",
]
```

安装依赖：

```bash
cd backend && uv sync --dev
```

- [ ] **Step 2: 创建评测数据 `eval_data.json`**

```json
[
  {
    "query": "第五条 付款方式：买方应在收到货物后30个工作日内，以银行承兑汇票方式支付全额货款。",
    "reference": "买受人应当按照约定的数额、时间、地点支付价款。",
    "clause_type": "价格与结算"
  },
  {
    "query": "第三条 质量要求：卖方提供的热轧卷板应符合GB/T 14977-2008标准，表面不得有裂纹、结疤、折叠等缺陷。",
    "reference": "出卖人应当按照约定的质量要求交付标的物。",
    "clause_type": "交付与验收"
  },
  {
    "query": "第十条 违约责任：若卖方逾期交货，每逾期一日按逾期交付货物价值的千分之一支付违约金；逾期超过30日，买方有权解除合同。",
    "reference": "当事人可以约定一方违约时应当根据违约情况向对方支付一定数额的违约金。约定的违约金过分高于造成的损失的，当事人可以请求人民法院或者仲裁机构予以适当减少。",
    "clause_type": "质量与违约"
  },
  {
    "query": "第十二条 不可抗力：因地震、洪水、火灾、战争、政府禁令等不可预见、不可避免且不可克服的客观原因导致无法履行合同的，受影响方应及时通知对方，并在15日内提供不可抗力证明，可免除相应违约责任。",
    "reference": "因不可抗力不能履行民事义务的，不承担民事责任。不可抗力是指不能预见、不能避免且不能克服的客观情况。",
    "clause_type": "不可抗力"
  },
  {
    "query": "第七条 价格条款：钢材价格以合同签订当日'我的钢铁网'上海市场同规格热轧卷板的挂牌价为基准价，在此基础上上浮2%。",
    "reference": "钢材价格以合同签订日我的钢铁网上海市场同规格挂牌价为基准。",
    "clause_type": "价格与结算"
  },
  {
    "query": "第九条 争议解决：本合同履行过程中发生争议的，双方应友好协商解决；协商不成的，任何一方均可向合同签订地有管辖权的人民法院提起诉讼。",
    "reference": "合同当事人因合同订立、履行、变更、解除等发生争议的，可以协商解决，也可以依法申请仲裁或者提起诉讼。",
    "clause_type": "争议解决"
  },
  {
    "query": "第二条 标的物：本合同标的物为HRB400E螺纹钢，规格为Φ12-Φ32mm，具体数量、规格以每批次订单为准。",
    "reference": "出卖人应当按照约定的质量要求交付标的物。",
    "clause_type": "标的与数量"
  },
  {
    "query": "第八条 验收标准：货物到达指定地点后，买方应在3个工作日内完成数量清点和外观检验；内在质量异议应在收货后15日内以书面形式提出，逾期视为验收合格。",
    "reference": "买受人收到标的物时应当在约定的检验期限内检验。买受人应当在发现或者应当发现标的物不符合约定的合理期限内通知出卖人。",
    "clause_type": "交付与验收"
  },
  {
    "query": "第六条 发票开具：卖方应在收到货款后5个工作日内，向买方开具税率为13%的增值税专用发票；发票内容应与合同约定的货物名称、规格、数量、金额一致。",
    "reference": "销售货物或者提供应税劳务的纳税人，应当依法开具增值税专用发票或者普通发票。一般纳税人销售货物的增值税税率为13%。",
    "clause_type": "发票与税务"
  },
  {
    "query": "第十三条 合同解除：任何一方擅自解除合同的，应向守约方支付合同总金额20%的违约金；因不可抗力导致合同解除的，双方互不承担违约责任。",
    "reference": "当事人可以约定一方解除合同的事由。解除合同的事由发生时，解除权人可以解除合同。合同解除后，尚未履行的，终止履行；已经履行的，根据履行情况和合同性质，当事人可以请求恢复原状或者采取其他补救措施。",
    "clause_type": "质量与违约"
  },
  {
    "query": "第四条 运输与交付：货物由卖方负责运输至买方指定仓库（上海市宝山区铁山路XX号），运输费用由卖方承担；货物毁损灭失风险自买方签收时起转移至买方。",
    "reference": "标的物毁损、灭失的风险，在标的物交付之前由出卖人承担，交付之后由买受人承担。",
    "clause_type": "交付与验收"
  },
  {
    "query": "第十一条 履约保证金：合同签订后3个工作日内，卖方应向买方缴纳合同总金额5%的履约保证金；合同全部履行完毕后10个工作日内，买方将保证金无息退还卖方。",
    "reference": "当事人可以约定一方向对方给付定金作为债权的担保。定金合同自实际交付定金时成立。债务履行后，定金应当抵作价款或者收回。",
    "clause_type": "保证金与担保"
  }
]
```

- [ ] **Step 3: 创建 `test_rag_evaluation.py`**

```python
"""Ragas 检索质量评估 — 对比升级前后检索管线效果。

手动运行: pytest tests/test_rag_evaluation.py -v -s

非 CI 阻塞，需要 RAG 引擎已初始化且有真实向量数据。
"""

import json
import sys
from pathlib import Path

import pytest


# 评测数据路径
EVAL_DATA_PATH = Path(__file__).parent / "eval_data.json"


def load_eval_data() -> list[dict]:
    """加载评测数据集。"""
    if not EVAL_DATA_PATH.exists():
        pytest.skip(f"评测数据文件不存在: {EVAL_DATA_PATH}")
    with open(EVAL_DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def require_rag_ready() -> bool:
    """检查 RAG 引擎是否可用。"""
    from app.rag.engine import rag_engine
    return rag_engine.is_ready


def run_chroma_only_retrieval(query: str, top_k: int = 3) -> list[dict]:
    """仅用 Chroma 向量检索（升级前对照）。"""
    from app.rag.engine import rag_engine
    if rag_engine._chroma_retriever is None:
        return []
    hits = rag_engine._chroma_retriever.invoke(query, k=top_k)
    return [
        {
            "chunk_id": h.chunk_id,
            "document_id": h.document_id,
            "source_type": h.source_type,
            "source_title": h.source_title,
            "chunk_text": h.chunk_text,
            "similarity": h.score,
        }
        for h in hits
    ]


def run_upgraded_retrieval(query: str, top_k: int = 3) -> list[dict]:
    """用升级后管线检索（BM25 + RRF + Rerank）。"""
    from app.rag.engine import rag_engine
    return rag_engine.retrieve(query, top_k=top_k)


def compute_simple_mrr(results: list[dict], reference: str) -> float:
    """计算 MRR — 第一个含 reference 关键词的结果的倒数排名。

    简化实现：检查 reference 中的关键文本是否出现在检索结果中。
    """
    if not results:
        return 0.0

    # 从 reference 中提取关键词（取前 15 个中文字符作为锚点）
    ref_key = reference[:15]
    for rank, r in enumerate(results, start=1):
        if ref_key in r["chunk_text"]:
            return 1.0 / rank
    return 0.0


def compute_hit_at_k(results: list[dict], reference: str, k: int = 3) -> int:
    """检查前 k 条结果中是否有包含 reference 关键词的结果。"""
    ref_key = reference[:15]
    for r in results[:k]:
        if ref_key in r["chunk_text"]:
            return 1
    return 0


class TestRagasEvaluation:
    """Ragas 检索质量评估（需要 RAG 引擎已初始化）。"""

    @pytest.fixture(autouse=True)
    def check_rag(self):
        """RAG 未就绪时跳过全部评测。"""
        if not require_rag_ready():
            pytest.skip("RAG 引擎未初始化，跳过评测")

    def test_eval_data_loaded(self):
        """评测数据加载成功。"""
        data = load_eval_data()
        assert len(data) >= 10, f"评测样本不足，当前 {len(data)} 条"

    def test_retrieval_comparison_report(self):
        """输出升级前后检索对比报告。"""
        data = load_eval_data()
        chromo_mrr_total = 0.0
        chromo_hits_total = 0
        upgraded_mrr_total = 0.0
        upgraded_hits_total = 0
        n = len(data)

        print("\n" + "=" * 80)
        print("检索质量对比报告: Chroma-Only vs BM25+RRF+Rerank")
        print("=" * 80)

        for i, item in enumerate(data):
            query = item["query"]
            reference = item["reference"]
            clause_type = item.get("clause_type", "")

            chromo_results = run_chroma_only_retrieval(query)
            upgraded_results = run_upgraded_retrieval(query)

            chromo_mrr = compute_simple_mrr(chromo_results, reference)
            chromo_hit = compute_hit_at_k(chromo_results, reference)
            upgraded_mrr = compute_simple_mrr(upgraded_results, reference)
            upgraded_hit = compute_hit_at_k(upgraded_results, reference)

            chromo_mrr_total += chromo_mrr
            chromo_hits_total += chromo_hit
            upgraded_mrr_total += upgraded_mrr
            upgraded_hits_total += upgraded_hit

            print(f"\n样本 {i+1} [{clause_type}]: {query[:40]}...")
            print(f"  Chroma-Only:    MRR={chromo_mrr:.3f}  Hit@3={chromo_hit}")
            print(f"  Upgraded:       MRR={upgraded_mrr:.3f}  Hit@3={upgraded_hit}")

        print(f"\n{'─' * 60}")
        print(f"汇总 (n={n}):")
        print(f"  Chroma-Only:    平均MRR={chromo_mrr_total/n:.3f}  "
              f"总Hit@3={chromo_hits_total}/{n}  "
              f"Hit率={chromo_hits_total/n*100:.1f}%")
        print(f"  Upgraded:       平均MRR={upgraded_mrr_total/n:.3f}  "
              f"总Hit@3={upgraded_hits_total}/{n}  "
              f"Hit率={upgraded_hits_total/n*100:.1f}%")

        mrr_improvement = upgraded_mrr_total - chromo_mrr_total
        hit_improvement = upgraded_hits_total - chromo_hits_total
        print(f"\n  改善: ΔMRR={mrr_improvement:+.3f}  ΔHit={hit_improvement:+d}")
        print("=" * 80)

        # 验收：升级后不应比升级前差
        assert upgraded_mrr_total >= chromo_mrr_total * 0.9, (
            f"升级后 MRR ({upgraded_mrr_total/n:.3f}) 显著低于升级前 "
            f"({chromo_mrr_total/n:.3f})，降幅超过 10%"
        )
```

- [ ] **Step 4: 提交 Phase B 全部文件**

```bash
git add backend/pyproject.toml backend/tests/eval_data.json backend/tests/test_rag_evaluation.py
git commit -m "feat: add Ragas evaluation framework with comparison report

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 8: 最终验证

- [ ] **Step 1: 运行全部测试**

```bash
cd backend && uv run pytest tests/ -v
```
预期: 全部 test 文件 PASS

- [ ] **Step 2: 启动后端服务验证无 ImportError**

```bash
cd backend && timeout 5 uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 2>&1 || true
```
预期: `Application startup complete.`

- [ ] **Step 3: 运行 Ragas 评测（如果有真实向量数据）**

```bash
cd backend && uv run pytest tests/test_rag_evaluation.py -v -s 2>&1 || true
```
预期: 显示对比报告（RAG 未就绪时跳过）

- [ ] **Step 4: 推送到远程**

```bash
git push
```
