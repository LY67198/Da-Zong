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
            (Document(page_content="high", metadata={"chunk_id": "c2"}), 0.1),
            (Document(page_content="low", metadata={"chunk_id": "c1"}), 2.0),
        ]
        retriever = ChromaRetriever(mock_vs)
        results = retriever.invoke("查询")
        # L2 0.1 → 0.909, L2 2.0 → 0.333, 高分在前
        assert results[0].chunk_id == "c2"
        assert results[1].chunk_id == "c1"
