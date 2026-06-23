"""检索器模块 — BM25 稀疏检索 + Chroma 稠密检索统一封装。

两个检索器实现统一的 invoke(query, k) -> list[RetrievalHit] 接口，
供上层 RRF 融合使用。
"""

import re

from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.rag.fusion import RetrievalHit


# 中文文本简单分词：中文字符单独切分 + 英文/数字连续字符作为 token
_CHINESE_CHAR_PATTERN = re.compile(r"[\u4e00-\u9fff]|[^\u4e00-\u9fff\s]+", re.UNICODE)


def _tokenize(text: str) -> list[str]:
    """中文文本分词 — 按中文字符切分，保留英文/数字连续字符为 token。

    BM25 需要 token 列表输入，中文无空格分隔，故按字符粒度和连续
    字母/数字混合切分。
    """
    tokens = _CHINESE_CHAR_PATTERN.findall(text)
    return [t.lower() for t in tokens]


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
    """BM25 稀疏检索器封装 — rank_bm25.BM25Okapi 直接调用，输出真实 BM25 分数。

    从 Chroma 全量 chunks 构建 BM25 索引，中文按字符+连续字母数字分词。
    """

    def __init__(self) -> None:
        """初始化为 None，通过 build_index() 从 documents 构建。"""
        self._bm25: BM25Okapi | None = None
        self._documents: list[Document] = []
        self._tokenized_corpus: list[list[str]] = []

    @property
    def is_ready(self) -> bool:
        """BM25 索引是否已构建并可对外服务。"""
        return self._bm25 is not None

    def build_index(self, documents: list[Document]) -> None:
        """从 LangChain Document 列表全量构建 BM25 索引。

        Args:
            documents: Chroma 中的全部 LangChain Document 列表
        """
        if not documents:
            self._bm25 = None
            self._documents = []
            self._tokenized_corpus = []
            return
        self._documents = list(documents)
        self._tokenized_corpus = [_tokenize(doc.page_content) for doc in self._documents]
        self._bm25 = BM25Okapi(self._tokenized_corpus)

    def add_documents(self, documents: list[Document]) -> None:
        """增量添加文档到 BM25 索引（全量重建）。

        Args:
            documents: 需要增量添加的 LangChain Document 列表
        """
        if not documents:
            return
        for doc in documents:
            if doc not in self._documents:
                self._documents.append(doc)
                self._tokenized_corpus.append(_tokenize(doc.page_content))
        self._bm25 = BM25Okapi(self._tokenized_corpus)

    def remove_documents(self, chunk_ids: list[str]) -> None:
        """按 chunk_id 从 BM25 索引中移除文档，全量重建。

        Args:
            chunk_ids: 需要移除的 chunk_id 列表
        """
        if not chunk_ids:
            return
        ids_to_remove = set(chunk_ids)
        new_docs: list[Document] = []
        new_corpus: list[list[str]] = []
        for doc, tokens in zip(self._documents, self._tokenized_corpus):
            if doc.metadata.get("chunk_id") not in ids_to_remove:
                new_docs.append(doc)
                new_corpus.append(tokens)
        self._documents = new_docs
        self._tokenized_corpus = new_corpus
        self._bm25 = BM25Okapi(self._tokenized_corpus) if self._tokenized_corpus else None

    def invoke(self, query: str, k: int = 10) -> list[RetrievalHit]:
        """执行 BM25 关键词检索，返回真实 BM25 分数。

        Args:
            query: 查询文本
            k: 返回结果数量上限

        Returns:
            RetrievalHit 列表，按 BM25 分数降序排列
        """
        if self._bm25 is None:
            return []

        tokenized_query = _tokenize(query)
        scores = self._bm25.get_scores(tokenized_query)

        # 按分数降序取 top-k 索引
        if k >= len(scores):
            ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        else:
            ranked_indices = sorted(
                range(len(scores)), key=lambda i: scores[i], reverse=True
            )[:k]

        results: list[RetrievalHit] = []
        for idx in ranked_indices:
            doc = self._documents[idx]
            results.append(RetrievalHit(
                chunk_id=doc.metadata.get("chunk_id", ""),
                document_id=doc.metadata.get("document_id", ""),
                source_type=doc.metadata.get("source_type", ""),
                source_title=doc.metadata.get("source_title", ""),
                chunk_text=doc.page_content,
                score=round(float(scores[idx]), 4),
            ))
        return results
