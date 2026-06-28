"""知识库 API 路由 — 文档 CRUD、文件上传解析、向量化索引、级联删除。

知识文档入库流程：
1. POST /documents → 创建空壳记录（只有元数据，无内容）
2. POST /documents/{id}/upload → 上传文件（.txt/.docx/.pdf）并解析存储原文
3. POST /documents/{id}/index → 触发 RAG 引擎切分→向量化→入库

删除时级联清理 mock 记录 + Chroma 向量 + BM25 索引。
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
from app.schemas.knowledge import (
    KnowledgeDocumentCreate, KnowledgeDocumentResponse, KnowledgeDocumentContent,
)
from app.services import knowledge_service

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


# ── 知识文档 CRUD ──

@router.post("/documents", response_model=KnowledgeDocumentResponse, status_code=201)
async def create_knowledge_document(data: KnowledgeDocumentCreate):
    """创建知识文档记录（仅元数据，不含内容）。

    此时 indexed=false，raw_text 为空，前端展示为"空壳卡片"。
    需后续调用 upload + index 完成入库。
    """
    return await knowledge_service.create_document(data)


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
async def list_knowledge_documents():
    """获取所有知识文档列表。

    每条记录包含 indexed 状态和 has_file 计算字段，
    前端据此渲染索引徽标和操作按钮。
    """
    return await knowledge_service.list_documents()


@router.get("/documents/{doc_id}", response_model=KnowledgeDocumentResponse)
async def get_knowledge_document(doc_id: str):
    """按 ID 查询单个知识文档详情。

    Args:
        doc_id: 知识文档唯一标识
    """
    doc = await knowledge_service.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    return doc


# ── 文件上传与内容管理 ──

@router.post("/documents/{doc_id}/upload", response_model=KnowledgeDocumentResponse)
async def upload_knowledge_file(doc_id: str, file: UploadFile = File(...)):
    """上传知识文档文件并自动解析提取文本。

    根据文件扩展名选择不同的解析器：
    - .txt: 直接 UTF-8 解码
    - .docx: 使用 python-docx 逐段落提取
    - .pdf: 使用 pypdf 逐页提取

    解析后的纯文本存入 store.raw_text，文档状态变为 has_file=true。
    此时尚未向量化，需前端再调用 /index 触发索引。

    Args:
        doc_id: 知识文档唯一标识
        file: 上传的文件对象
    """
    doc = await knowledge_service.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="知识文档不存在")

    content = await file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".txt"):
        text = content.decode("utf-8", errors="replace")
    elif filename.endswith(".docx"):
        try:
            from io import BytesIO
            from docx import Document
            docx = Document(BytesIO(content))
            text = "\n".join(p.text for p in docx.paragraphs if p.text.strip())
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Word文档解析失败: {e}")
    elif filename.endswith(".pdf"):
        try:
            from io import BytesIO
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(content))
            text = "\n".join(
                page.extract_text() or "" for page in reader.pages
            )
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"PDF解析失败: {e}")
    else:
        raise HTTPException(status_code=400, detail="不支持的文件格式")

    if not text.strip():
        raise HTTPException(status_code=400, detail="未能从文件中提取到文本内容")

    result = await knowledge_service.set_document_text(doc_id, text)
    if not result:
        raise HTTPException(status_code=500, detail="文档处理失败")
    return result


@router.get("/documents/{doc_id}/content", response_model=KnowledgeDocumentContent)
async def get_knowledge_document_content(doc_id: str) -> KnowledgeDocumentContent:
    """返回文档完整正文内容，用于前端详情弹窗展示和文本下载。

    Args:
        doc_id: 知识文档唯一标识
    """
    result = await knowledge_service.get_document_content(doc_id)
    if not result:
        raise HTTPException(status_code=404, detail="知识文档不存在或无正文内容")
    return KnowledgeDocumentContent(**result)


# ── 向量化索引与删除 ──

@router.post("/documents/{doc_id}/index", response_model=KnowledgeDocumentResponse)
async def index_knowledge_document(doc_id: str):
    """对文档文本进行切分→向量化→写入 Chroma，并同步 BM25 索引。

    调用链：knowledge_service.index_document() → rag_engine.index_document()
    完成后更新 store 中的 indexed=true 和 chunk_count 真实值。

    Args:
        doc_id: 知识文档唯一标识
    """
    result = await knowledge_service.index_document(doc_id)
    if not result:
        raise HTTPException(status_code=404, detail="知识文档不存在或无内容可索引")
    return result


@router.delete("/documents/{doc_id}")
async def delete_knowledge_document(doc_id: str) -> dict:
    """级联删除知识文档及其 Chroma 向量分块和 BM25 索引。

    删除顺序：Chroma 向量清理 → mock 记录删除。
    审计日志按"只追加不删除"原则保留，并记录 knowledge_document_deleted 事件。

    Args:
        doc_id: 知识文档唯一标识
    """
    from app.services.audit_service import audit_service
    from app.schemas.audit import AuditEventType

    doc = await knowledge_service.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="知识文档不存在")

    success = await knowledge_service.delete_document(doc_id)
    if not success:
        raise HTTPException(status_code=500, detail="删除失败")

    # 审计埋点：知识文档删除
    await audit_service.log_event(
        event_type=AuditEventType.KNOWLEDGE_DOCUMENT_DELETED,
        entity_type="knowledge_document",
        entity_id=doc_id,
        actor_id="system",
    )

    return {"deleted": True, "doc_id": doc_id}
