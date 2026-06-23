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
