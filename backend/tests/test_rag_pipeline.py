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

    def test_retrieve_returns_dict_format(self, mock_vector_store):
        """retrieve() 返回旧格式 dict，保持向后兼容。"""
        from app.rag.engine import rag_engine

        # 注入 mock vector_store
        old_vs = rag_engine._vector_store
        old_ready = rag_engine._ready
        old_chroma_retriever = rag_engine._chroma_retriever
        rag_engine._vector_store = mock_vector_store
        rag_engine._ready = True

        from app.rag.retrievers import ChromaRetriever
        rag_engine._chroma_retriever = ChromaRetriever(mock_vector_store)

        try:
            # 确保 BM25 有数据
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
            rag_engine._chroma_retriever = old_chroma_retriever

    def test_retrieve_not_ready(self):
        """引擎未初始化时返回空列表。"""
        from app.rag.engine import rag_engine

        old_ready = rag_engine._ready
        rag_engine._ready = False

        try:
            results = rag_engine.retrieve("测试")
            assert results == []
        finally:
            rag_engine._ready = old_ready
