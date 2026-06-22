"""Knowledge document management service - upload, store text, prepare for indexing."""
from typing import Optional

from app.mock.data import store
from app.schemas.knowledge import (
    KnowledgeDocumentCreate, KnowledgeDocumentResponse,
)


async def create_document(data: KnowledgeDocumentCreate) -> KnowledgeDocumentResponse:
    item = await store.insert("knowledge_documents", data.model_dump(mode="json"))
    item.setdefault("indexed", False)
    item.setdefault("chunk_count", 0)
    return KnowledgeDocumentResponse(**item)


async def get_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    item = await store.get("knowledge_documents", doc_id)
    return KnowledgeDocumentResponse(**item) if item else None


async def list_documents() -> list[KnowledgeDocumentResponse]:
    items = await store.all("knowledge_documents")
    return [KnowledgeDocumentResponse(**item) for item in items]


async def set_document_text(doc_id: str, text: str) -> Optional[KnowledgeDocumentResponse]:
    await store.update("knowledge_documents", doc_id, {"raw_text": text})
    return await get_document(doc_id)


async def index_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    """使用 LangChain TextSplitter + Qwen Embedding + Chroma 完成向量化索引。

    执行流程：
    1. 从 mock store 获取文档元数据和原文
    2. 调用 rag_engine.index_document 进行切分、向量化和 Chroma 写入
    3. 更新 mock store 中的索引状态

    Args:
        doc_id: 知识文档唯一标识

    Returns:
        更新后的文档对象，文档不存在/无内容时返回 None
    """
    from app.rag.engine import rag_engine

    doc = await store.get("knowledge_documents", doc_id)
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
    await store.update("knowledge_documents", doc_id, {
        "indexed": True,
        "chunk_count": chunk_count,
    })
    return await get_document(doc_id)
