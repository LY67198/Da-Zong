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
            docs_with_scores = self._vector_store.similarity_search_with_score(
                query, k=top_k, filter=filter_dict
            )
        except Exception:
            # 元数据过滤可能因 Chroma 版本不支持而失败，回退到无过滤检索
            docs_with_scores = self._vector_store.similarity_search_with_score(
                query, k=top_k
            )

        results: list[dict] = []
        for doc, score in docs_with_scores:
            results.append({
                "chunk_id": doc.metadata.get("chunk_id", ""),
                "document_id": doc.metadata.get("document_id", ""),
                "source_type": doc.metadata.get("source_type", ""),
                "source_title": doc.metadata.get("source_title", ""),
                "chunk_text": doc.page_content,
                "similarity": round(score, 4),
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

    def delete_document(self, doc_id: str) -> int:
        """从 Chroma 向量库中删除指定文档的所有分块。

        通过 document_id 元数据字段精确匹配，删除该文档对应的全部向量。
        未索引的文档（无匹配分块）不会报错，返回 0。

        Args:
            doc_id: 知识文档唯一标识

        Returns:
            实际删除的 chunk 数量，引擎未就绪时返回 0
        """
        if not self._ready or not self._vector_store:
            return 0

        collection = self._vector_store._collection
        # 先查询匹配的分块数量
        existing = collection.get(where={"document_id": doc_id})
        count = len(existing.get("ids", [])) if existing else 0

        if count > 0:
            collection.delete(where={"document_id": doc_id})

        return count


# 全局 RAG 引擎单例
rag_engine = RAGEngine()
