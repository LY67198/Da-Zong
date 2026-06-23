"""检索器模块单测。"""
import pytest
from unittest.mock import MagicMock, PropertyMock

from langchain_core.documents import Document

from app.rag.retrievers import BM25Retriever, ChromaRetriever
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
            (Document(page_content="high", metadata={"chunk_id": "c2"}), 0.1),
            (Document(page_content="low", metadata={"chunk_id": "c1"}), 2.0),
        ]
        retriever = ChromaRetriever(mock_vs)
        results = retriever.invoke("查询")
        # L2 0.1 → 0.909, L2 2.0 → 0.333, 高分在前
        assert results[0].chunk_id == "c2"
        assert results[1].chunk_id == "c1"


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
