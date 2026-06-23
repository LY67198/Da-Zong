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
