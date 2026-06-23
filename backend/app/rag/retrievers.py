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
