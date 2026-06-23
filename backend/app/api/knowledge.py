from fastapi import APIRouter, UploadFile, File, HTTPException
from app.schemas.knowledge import (
    KnowledgeDocumentCreate, KnowledgeDocumentResponse, KnowledgeDocumentContent,
)
from app.services import knowledge_service

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@router.post("/documents", response_model=KnowledgeDocumentResponse, status_code=201)
async def create_knowledge_document(data: KnowledgeDocumentCreate):
    return await knowledge_service.create_document(data)


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
async def list_knowledge_documents():
    return await knowledge_service.list_documents()


@router.get("/documents/{doc_id}", response_model=KnowledgeDocumentResponse)
async def get_knowledge_document(doc_id: str):
    doc = await knowledge_service.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    return doc


@router.post("/documents/{doc_id}/upload", response_model=KnowledgeDocumentResponse)
async def upload_knowledge_file(doc_id: str, file: UploadFile = File(...)):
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
    """返回文档完整正文内容，用于前端详情展示和下载。"""
    result = await knowledge_service.get_document_content(doc_id)
    if not result:
        raise HTTPException(status_code=404, detail="知识文档不存在或无正文内容")
    return KnowledgeDocumentContent(**result)


@router.post("/documents/{doc_id}/index", response_model=KnowledgeDocumentResponse)
async def index_knowledge_document(doc_id: str):
    """Split and vectorize a knowledge document into Chroma."""
    result = await knowledge_service.index_document(doc_id)
    if not result:
        raise HTTPException(status_code=404, detail="知识文档不存在或无内容可索引")
    return result


@router.delete("/documents/{doc_id}")
async def delete_knowledge_document(doc_id: str) -> dict:
    """级联删除知识文档及其 Chroma 向量分块。

    审计日志保留不删，并记录 knowledge_document_deleted 事件。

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

    # 审计埋点
    await audit_service.log_event(
        event_type=AuditEventType.KNOWLEDGE_DOCUMENT_DELETED,
        entity_type="knowledge_document",
        entity_id=doc_id,
        actor_id="system",
    )

    return {"deleted": True, "doc_id": doc_id}
