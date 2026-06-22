"""Knowledge document management service - upload, store text, prepare for indexing."""
from typing import Optional

from app.mock.data import store
from app.schemas.knowledge import (
    KnowledgeDocumentCreate, KnowledgeDocumentResponse,
)


def create_document(data: KnowledgeDocumentCreate) -> KnowledgeDocumentResponse:
    item = store.insert("knowledge_documents", data.model_dump())
    item.setdefault("indexed", False)
    item.setdefault("chunk_count", 0)
    return KnowledgeDocumentResponse(**item)


def get_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    item = store.get("knowledge_documents", doc_id)
    return KnowledgeDocumentResponse(**item) if item else None


def list_documents() -> list[KnowledgeDocumentResponse]:
    items = store.all("knowledge_documents")
    return [KnowledgeDocumentResponse(**item) for item in items]


def set_document_text(doc_id: str, text: str) -> Optional[KnowledgeDocumentResponse]:
    store.update("knowledge_documents", doc_id, {"raw_text": text})
    return get_document(doc_id)


def index_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    """Placeholder: split document text and index into Chroma.
    Full implementation in Week 2 with LangChain + Qwen Embedding + Chroma."""
    doc = store.get("knowledge_documents", doc_id)
    if not doc:
        return None
    raw = doc.get("raw_text", "")
    if not raw:
        return None

    # Week 2 TODO: LangChain TextSplitter → Qwen Embedding → Chroma VectorStore
    # For now, mock: count chunks by paragraph
    chunks = [p for p in raw.split("\n\n") if p.strip()]
    store.update("knowledge_documents", doc_id, {
        "indexed": True,
        "chunk_count": len(chunks),
    })
    return get_document(doc_id)
