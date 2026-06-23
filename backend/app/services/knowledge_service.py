"""知识文档管理服务 — 上传、存储文本、索引编排。"""
from typing import Optional

from app.mock.data import store
from app.schemas.knowledge import (
    KnowledgeDocumentCreate, KnowledgeDocumentResponse,
)


def _to_response(item: dict) -> KnowledgeDocumentResponse:
    """将存储 dict 转为响应模型，自动计算 has_file。"""
    return KnowledgeDocumentResponse(
        **item,
        has_file=bool(item.get("raw_text", "").strip()),
    )


async def create_document(data: KnowledgeDocumentCreate) -> KnowledgeDocumentResponse:
    """创建知识文档记录。

    Args:
        data: 文档创建请求体

    Returns:
        创建后的文档响应对象
    """
    payload = data.model_dump(mode="json")
    # 去除 None 值，避免覆盖后端默认值
    payload = {k: v for k, v in payload.items() if v is not None}
    item = await store.insert("knowledge_documents", payload)
    return _to_response(item)


async def get_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    """根据 ID 获取单个知识文档。

    Args:
        doc_id: 文档唯一标识

    Returns:
        文档响应对象，未找到返回 None
    """
    item = await store.get("knowledge_documents", doc_id)
    return _to_response(item) if item else None


async def list_documents() -> list[KnowledgeDocumentResponse]:
    """获取所有知识文档列表。

    Returns:
        文档响应对象列表
    """
    items = await store.all("knowledge_documents")
    return [_to_response(item) for item in items]


async def set_document_text(doc_id: str, text: str) -> Optional[KnowledgeDocumentResponse]:
    """设置文档正文内容（文件上传后调用）。

    Args:
        doc_id: 文档唯一标识
        text: 从文件中提取的文本内容

    Returns:
        更新后的文档响应对象，文档不存在返回 None
    """
    await store.update("knowledge_documents", doc_id, {"raw_text": text})
    return await get_document(doc_id)


async def get_document_content(doc_id: str) -> Optional[dict]:
    """获取文档完整正文内容。

    Args:
        doc_id: 文档唯一标识

    Returns:
        包含 doc_id, title, raw_text 的字典，文档不存在或无内容返回 None
    """
    item = await store.get("knowledge_documents", doc_id)
    if not item:
        return None
    raw_text = item.get("raw_text", "")
    if not raw_text:
        return None
    return {
        "doc_id": doc_id,
        "title": item.get("title", ""),
        "raw_text": raw_text,
    }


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


async def delete_document(doc_id: str) -> bool:
    """级联删除知识文档：Chroma 向量 + mock 记录。

    执行流程：
    1. 从 Chroma 删除该文档的所有向量分块
    2. 从 mock store 删除文档记录

    Args:
        doc_id: 知识文档唯一标识

    Returns:
        是否成功删除（文档不存在返回 False）
    """
    from app.rag.engine import rag_engine

    doc = await store.get("knowledge_documents", doc_id)
    if not doc:
        return False

    # 删除 Chroma 向量分块
    rag_engine.delete_document(doc_id)

    # 删除 mock 记录
    return await store.delete("knowledge_documents", doc_id)
